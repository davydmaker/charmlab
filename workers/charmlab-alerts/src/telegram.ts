import { type Alert, type Level, formatAlert } from "./alert";
import type { Env, Fetch } from "./channels";
import type { Language } from "./monitors";
import { duration, languageOf, t } from "./texts";

const REQUEST_TIMEOUT_MS = 10_000;
const MAX_EVENTS = 12;
const DAY_MS = 24 * 3_600_000;

const CIRCLES: Record<Level, string> = { critical: "🔴", warning: "🟡", resolved: "🟢" };

/** A problem whose card is in the chat and is not solved yet. */
export interface Incident {
  number: number;
  messageId: number;
  title: string;
  level: Level;
  since: number;
  /** Values under the title of the card, such as the name of the node. */
  facts: string[];
  events: { at: number; text: string }[];
}

/** The part of the Durable Object storage used here. */
export interface IncidentStore {
  get<T>(key: string): Promise<T | undefined>;
  put<T>(key: string, value: T): Promise<void>;
  delete(key: string): Promise<unknown>;
}

export class TelegramError extends Error {
  constructor(
    readonly status: number,
    detail: string,
  ) {
    super(`telegram answered ${status}: ${detail.slice(0, 200)}`);
    this.name = "TelegramError";
  }
}

async function call(env: Env, fetch: Fetch, method: string, body: Record<string, unknown>): Promise<{ message_id?: number }> {
  const response = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/${method}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, ...body }),
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  if (!response.ok) {
    throw new TelegramError(response.status, await response.text());
  }
  const { result } = (await response.json()) as { result?: { message_id?: number } };
  return result ?? {};
}

function escapeHtml(text: string): string {
  return text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
}

/** A time that each phone shows in its own time zone. The date appears when the incident is a day old. */
function clock(at: number, now: number): string {
  const utc = new Date(at).toISOString();
  return `<tg-time unix="${Math.floor(at / 1000)}" format="${now - at < DAY_MS ? "t" : "dt"}">${utc.slice(11, 16)} UTC</tg-time>`;
}

const factsOf = (alert: Alert): string[] => (alert.fields ?? []).map((f) => f.value);

const paragraphs = (text: string): string =>
  text
    .split(/\n\s*\n/)
    .filter((p) => p.trim())
    .map((p) => `<p>${escapeHtml(p.trim()).replace(/`([^`\n]+)`/g, "<code>$1</code>").replaceAll("\n", "<br>")}</p>`)
    .join("");

/** Card of a problem that is going on, or of an alert that is not part of an incident. */
export function openCard(alert: Alert, incident: Incident | undefined, now: number, language: Language): string {
  const [body = "", ...advice] = alert.message.split(/\n\s*\n/);
  const title = `<h3>${CIRCLES[alert.level]} ${escapeHtml(alert.title)}</h3>`;
  if (!incident) {
    const facts = factsOf(alert).map(escapeHtml).join(" · ");
    return title + (facts ? `<p>${facts}</p>` : paragraphs(body)) + paragraphs(advice.join("\n\n"));
  }
  const meta = [`#${incident.number}`, ...incident.facts.map(escapeHtml), `${t("since_at", language)} ${clock(incident.since, now)}`];
  return `${title}<p>${meta.join(" · ")}</p>${paragraphs(advice.join("\n\n"))}`;
}

/** The same card after the problem is over: how it ended on top, what happened below. */
export function solvedCard(alert: Alert, incident: Incident, now: number, language: Language): string {
  const { title } = alert;
  const facts = factsOf(alert);
  const meta = [`#${incident.number}`, ...facts.map(escapeHtml), `${t("resolved_at", language)} ${clock(now, now)}`];
  // what was only true during the problem, such as the HTTP answer, goes with its first line
  const [first, ...later] = incident.events;
  const start = first && { at: first.at, text: [first.text, ...incident.facts.filter((f) => !facts.includes(f))].join(" · ") };
  const rows = [...(start ? [start] : []), ...later, { at: now, text: title }].map((e) => `<tr><td>${clock(e.at, now)}</td><td>${escapeHtml(e.text)}</td></tr>`).join("");
  return (
    `<h3>${CIRCLES.resolved} ${escapeHtml(title)}</h3><p>${meta.join(" · ")}</p>` +
    `<p>${t("lasted", language)} <b>${duration(now - incident.since)}</b></p>` +
    `<details open><summary>${t("what_happened", language)}</summary><table compact>${rows}</table></details>`
  );
}

/** A button that copies the first command of the alert. */
function copyButton(alert: Alert, language: Language): Record<string, unknown> {
  const command = alert.level === "resolved" ? undefined : /`([^`\n]{1,256})`/.exec(alert.message)?.[1];
  return command ? { reply_markup: { inline_keyboard: [[{ text: t("copy_command", language), copy_text: { text: command } }]] } } : {};
}

/** Sends a card. If Telegram refuses the format, the alert still goes out as plain text. */
async function sendCard(env: Env, fetch: Fetch, alert: Alert, html: string, language: Language): Promise<number> {
  const options = { disable_notification: alert.level === "resolved" };
  try {
    const sent = await call(env, fetch, "sendRichMessage", { rich_message: { html }, ...copyButton(alert, language), ...options });
    return sent.message_id ?? 0;
  } catch (e) {
    if (!(e instanceof TelegramError) || (e.status !== 400 && e.status !== 404)) throw e;
    console.error(`card refused, sending text: ${e.message}`);
    return (await call(env, fetch, "sendMessage", { text: formatAlert(alert), ...options })).message_id ?? 0;
  }
}

/** Changes a card already sent. One that was deleted or is already like this is left alone. */
async function editCard(env: Env, fetch: Fetch, messageId: number, html: string, extra: Record<string, unknown>): Promise<void> {
  try {
    await call(env, fetch, "editMessageText", { message_id: messageId, rich_message: { html }, ...extra });
  } catch (e) {
    if (!(e instanceof TelegramError) || e.status !== 400) throw e;
    console.error(`card not changed: ${e.message}`);
  }
}

/** A short answer to the card, because Telegram does not notify when a message is edited. */
async function reply(env: Env, fetch: Fetch, messageId: number, text: string, silent: boolean): Promise<void> {
  await call(env, fetch, "sendMessage", {
    text,
    disable_notification: silent,
    reply_parameters: { message_id: messageId, allow_sending_without_reply: true },
  });
}

/**
 * Delivers an alert to Telegram. With an id and a store, each problem is one incident: a numbered card that is updated
 * in place and turns green at the end. The state changes only after Telegram accepts, so a failed delivery can be tried
 * again.
 */
export async function sendTelegram(env: Env, alert: Alert, fetch: Fetch, store: IncidentStore | undefined, now: number): Promise<void> {
  const language = languageOf(env.MONITORS);
  const key = alert.id === undefined ? undefined : `incident:${alert.source}:${alert.id}`;
  const open = key && store ? await store.get<Incident>(key) : undefined;

  if (!key || !store || (alert.level === "resolved" && !open)) {
    await sendCard(env, fetch, alert, openCard(alert, undefined, now, language), language);
    return;
  }

  const since = Math.min(alert.since === undefined ? now : alert.since * 1000, now);

  if (!open) {
    const number = ((await store.get<number>("incidents")) ?? 0) + 1;
    const events = [{ at: since, text: alert.title }];
    if (now - since >= 60_000) events.push({ at: now, text: t("alert_sent", language) });
    const incident: Incident = { number, messageId: 0, title: alert.title, level: alert.level, since, facts: factsOf(alert), events };
    incident.messageId = await sendCard(env, fetch, alert, openCard(alert, incident, now, language), language);
    await store.put("incidents", number);
    await store.put(key, incident);
    return;
  }

  if (alert.level === "resolved") {
    await editCard(env, fetch, open.messageId, solvedCard(alert, open, now, language), {});
    const lasted = duration(now - open.since);
    await reply(env, fetch, open.messageId, `${CIRCLES.resolved} #${open.number} ${t("resolved_after", language, { duration: lasted })}`, true);
    await store.delete(key);
    return;
  }

  const changed = alert.title !== open.title;
  const text: string = changed ? alert.title : t("reminder", language);
  // the first event says how it started, so it is never the one dropped
  const events = [...open.events.slice(0, 1), ...[...open.events.slice(1), { at: now, text }].slice(1 - MAX_EVENTS)];
  const incident: Incident = { ...open, title: alert.title, level: alert.level, facts: factsOf(alert), events };
  await editCard(env, fetch, open.messageId, openCard(alert, incident, now, language), copyButton(alert, language));
  const news = changed ? alert.title : t("still_going", language, { duration: duration(now - open.since) });
  await reply(env, fetch, open.messageId, `${CIRCLES[alert.level]} #${open.number} ${news}`, false);
  await store.put(key, incident);
}
