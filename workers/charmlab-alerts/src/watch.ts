import type { Alert, Field } from "./alert";
import type { Env, Fetch, TelegramSender } from "./channels";
import { deliver } from "./deliver";
import { type Monitor, parseMonitors, type WatchConfig } from "./monitors";
import { type IncidentStore, sendTelegram, TelegramError } from "./telegram";
import { duration, t, type TextKey } from "./texts";

const CHECK_TIMEOUT_MS = 10_000;
const REPEAT_MS = 6 * 3_600_000;
// the schedule runs once a minute, a little early or late
const JITTER_MS = 10_000;

/** What is remembered about a monitor that is down. Nothing is stored while it is up. */
export interface Outage {
  since: number;
  alertedAt?: number;
}

/** `status` is 0 when there was no HTTP answer at all. */
export interface Check {
  ok: boolean;
  status: number;
}

export async function check(monitor: Monitor, healthToken: string | undefined, fetch: Fetch): Promise<Check> {
  const headers: Record<string, string> = { "user-agent": "charmlab-alerts", "cache-control": "no-cache" };
  if (monitor.node && healthToken) {
    headers["x-charmlab-token"] = healthToken;
  }
  try {
    // redirects are not followed, so the token never goes to another address
    const response = await fetch(monitor.url, { headers, redirect: "manual", signal: AbortSignal.timeout(CHECK_TIMEOUT_MS) });
    await response.body?.cancel();
    const { status } = response;
    return { ok: monitor.node ? status === 200 : status >= 200 && status < 400, status };
  } catch {
    return { ok: false, status: 0 };
  }
}

function hint(monitor: Monitor, status: number): TextKey {
  if (!monitor.node) return "hint_site";
  if (status === 502 || status === 503) return "hint_service";
  return status >= 200 && status < 500 ? "hint_token" : "hint_offline";
}

function makeAlert(monitor: Monitor, config: WatchConfig, outage: Outage, result: Check, now: number): Alert {
  const { language, timeZone } = config;
  const { name } = monitor;
  const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone }).format(outage.since);
  const lasted = duration(now - outage.since);
  const field = (key: TextKey, value: string): Field => ({ name: t(key, language), value });

  const base = { source: "charmlab-watch", id: name, since: Math.floor(outage.since / 1000) } as const;
  const address = monitor.node ? [] : [field("field_address", new URL(monitor.url).host.slice(0, 120))];
  if (result.ok) {
    return {
      ...base,
      level: "resolved",
      title: t("back", language, { name }),
      message: t("after", language, { name, duration: lasted }),
      fields: address,
    };
  }
  const when = outage.alertedAt === undefined ? t("since", language, { name, time }) : t("still", language, { name, duration: lasted });
  return {
    ...base,
    level: "critical",
    title: t("down", language, { name }),
    message: `${when}\n\n${t(hint(monitor, result.status), language)}`,
    fields: [...address, field("field_answer", result.status ? `HTTP ${result.status}` : t("no_answer", language))],
  };
}

async function watchOne(monitor: Monitor, config: WatchConfig, store: IncidentStore, env: Env, fetch: Fetch, telegram: TelegramSender, now: number): Promise<void> {
  const result = await check(monitor, env.HEALTH_TOKEN, fetch);
  const key = `outage:${monitor.name}`;
  const saved = await store.get<Outage>(key);

  if (result.ok && !saved) return;
  const outage = saved ?? { since: now };
  if (result.ok && outage.alertedAt === undefined) {
    await store.delete(key);
    return;
  }

  const due =
    outage.alertedAt === undefined
      ? now - outage.since >= monitor.afterMinutes * 60_000 - JITTER_MS
      : now - outage.alertedAt >= REPEAT_MS - JITTER_MS;
  if (!result.ok && !due) {
    if (!saved) await store.put(key, outage);
    return;
  }

  const { delivered, failed } = await deliver(makeAlert(monitor, config, outage, result, now), env, fetch, telegram);
  // nothing got out: keep the state, so the next round tries again
  if (delivered.length === 0 && failed.length > 0) return;
  if (result.ok) await store.delete(key);
  else await store.put(key, { ...outage, alertedAt: now });
}

/** One round of checks. Without the MONITORS secret there is nothing to watch. */
export async function watch(store: IncidentStore, env: Env, fetch: Fetch, telegram: TelegramSender, now: number): Promise<void> {
  if (!env.MONITORS) return;
  let config: WatchConfig;
  try {
    config = parseMonitors(env.MONITORS);
  } catch (e) {
    console.error(`MONITORS is not valid: ${e instanceof Error ? e.message : String(e)}`);
    return;
  }
  const results = await Promise.allSettled(config.monitors.map((m) => watchOne(m, config, store, env, fetch, telegram, now)));
  for (const result of results) {
    if (result.status === "rejected") console.error(`check failed: ${String(result.reason)}`);
  }
}

/**
 * Durable Object that runs the checks and remembers the outages and the open incidents between them. Telegram messages
 * go out one at a time, so two alerts never get the same number.
 */
export class Watcher implements DurableObject {
  private last: Promise<unknown> = Promise.resolve();

  constructor(
    private readonly state: DurableObjectState,
    private readonly env: Env,
  ) {}

  private readonly doFetch: Fetch = (input, init) => globalThis.fetch(input, init);

  private readonly telegram: TelegramSender = (alert) => {
    const sent = this.last.then(() => sendTelegram(this.env, alert, this.doFetch, this.state.storage, Date.now()));
    this.last = sent.catch(() => {});
    return sent;
  };

  async fetch(request: Request): Promise<Response> {
    if (new URL(request.url).pathname === "/watch") {
      await watch(this.state.storage, this.env, this.doFetch, this.telegram, Date.now());
      return new Response(null, { status: 204 });
    }
    try {
      await this.telegram(await request.json<Alert>());
      return new Response(null, { status: 204 });
    } catch (e) {
      console.error(`telegram delivery failed: ${e instanceof Error ? e.message : "unknown error"}`);
      const reason = e instanceof TelegramError ? `telegram answered ${e.status}` : "telegram did not answer";
      return new Response(reason, { status: 502 });
    }
  }
}

/** The only instance of the Durable Object. */
export function watcher(namespace: DurableObjectNamespace): DurableObjectStub {
  return namespace.get(namespace.idFromName("watcher"));
}

/** Sends to Telegram through the Durable Object, or without incidents where there is none. */
export function telegramSender(env: Env, fetch: Fetch): TelegramSender {
  const { WATCHER } = env;
  if (!WATCHER) return (alert) => sendTelegram(env, alert, fetch, undefined, Date.now());
  return async (alert) => {
    const response = await watcher(WATCHER).fetch("https://watcher/telegram", { method: "POST", body: JSON.stringify(alert) });
    if (!response.ok) throw new Error(await response.text());
  };
}
