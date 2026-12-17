import { readFileSync } from "node:fs";

import { afterEach, describe, expect, it, vi } from "vitest";

import type { Alert } from "../src/alert";
import type { Env, Fetch } from "../src/channels";
import { parseMonitors } from "../src/monitors";
import { duration } from "../src/texts";
import type { IncidentStore } from "../src/telegram";
import { check, watch, Watcher } from "../src/watch";

const NODE = { name: "rock-01", url: "https://charmlab.example.com/health", after_minutes: 5, node: true };
const SITE = { name: "site", url: "https://site.example.com/", after_minutes: 3 };
const START = Date.UTC(2026, 11, 16, 17, 32);
const MINUTE = 60_000;

/** A world with monitored addresses, the alerts sent and the stored outages, where each round is one minute. */
function world(config: object = { time_zone: "America/Recife", monitors: [NODE] }) {
  const saved = new Map<string, unknown>();
  const store: IncidentStore = {
    get: async <T>(key: string) => saved.get(key) as T | undefined,
    put: async (key, value) => void saved.set(key, structuredClone(value)),
    delete: async (key) => saved.delete(key),
  };
  const env = { ALERTS_TOKEN: "x", TELEGRAM_TOKEN: "bot", TELEGRAM_CHAT_ID: "42", HEALTH_TOKEN: "secret", MONITORS: JSON.stringify(config) } as Env;
  const answers = new Map<string, number>();
  const w = { saved, env, answers, sent: [] as Alert[], requests: [] as [string, RequestInit | undefined][], working: true, minute: 0, rounds };
  const fetch: Fetch = async (input, init) => {
    const url = String(input);
    w.requests.push([url, init]);
    const status = answers.get(url) ?? 200;
    if (status === 0) throw new TypeError("network");
    return new Response(null, { status });
  };
  const telegram = async (alert: Alert) => {
    if (!w.working) throw new Error("telegram answered 500");
    w.sent.push(alert);
  };
  async function rounds(count: number): Promise<void> {
    for (let i = 0; i < count; i++) await watch(store, env, fetch, telegram, START + w.minute++ * MINUTE);
  }
  return w;
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("watch", () => {
  it("stores and sends nothing while everything answers", async () => {
    const w = world();
    await w.rounds(10);
    expect(w.sent).toEqual([]);
    expect(w.saved.size).toBe(0);
  });

  it("alerts once after 5 minutes down and once when it is back", async () => {
    const w = world();
    w.answers.set(NODE.url, 530);
    await w.rounds(5);
    expect(w.sent).toEqual([]);
    await w.rounds(10);
    const base = { source: "charmlab-watch", id: "rock-01", since: START / 1000 };
    expect(w.sent).toEqual([
      {
        ...base,
        level: "critical",
        title: "rock-01 unreachable",
        message: "rock-01, since 14:32\n\nThe node is off, frozen or without internet. Check its power and the router.",
        fields: [{ name: "Answer", value: "HTTP 530" }],
      },
    ]);
    w.answers.clear();
    await w.rounds(3);
    expect(w.sent).toHaveLength(2);
    expect(w.sent[1]).toEqual({ ...base, level: "resolved", title: "rock-01 is back", message: "rock-01, after 15 min", fields: [] });
    expect(w.saved.size).toBe(0);
  });

  it("ignores a short outage and starts counting again", async () => {
    const w = world();
    for (let i = 0; i < 3; i++) {
      w.answers.set(NODE.url, 0);
      await w.rounds(4);
      w.answers.clear();
      await w.rounds(1);
    }
    expect(w.sent).toEqual([]);
  });

  it("repeats every 6 hours while it is down", async () => {
    const w = world();
    w.answers.set(NODE.url, 0);
    await w.rounds(6 + 6 * 60);
    expect(w.sent).toHaveLength(2);
    expect(w.sent[1]?.message).toContain("still going after 6 h 5 min");
    expect(w.sent[1]?.fields?.[0]?.value).toBe("no answer");
  });

  it("tries again when the alert or the recovery could not be delivered", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const w = world();
    w.answers.set(NODE.url, 530);
    w.working = false;
    await w.rounds(8);
    w.working = true;
    await w.rounds(2);
    expect(w.sent).toHaveLength(1);
    w.answers.clear();
    w.working = false;
    await w.rounds(2);
    w.working = true;
    await w.rounds(2);
    expect(w.sent).toHaveLength(2);
  });

  it("tells a stopped service and a refused token from a node that is off", async () => {
    for (const [status, text] of [[502, "restart charmlab-status"], [503, "restart charmlab-status"], [404, "health token"], [530, "off, frozen"], [0, "off, frozen"]] as const) {
      const w = world();
      w.answers.set(NODE.url, status);
      await w.rounds(6);
      expect(w.sent[0]?.message, String(status)).toContain(text);
    }
  });

  it("follows each monitor on its own, in the chosen language", async () => {
    const w = world({ language: "pt-BR", time_zone: "America/Recife", monitors: [NODE, SITE] });
    w.answers.set(SITE.url, 500);
    await w.rounds(4);
    expect(w.sent).toHaveLength(1);
    expect(w.sent[0]).toMatchObject({ title: "site fora do ar", fields: [{ name: "Endereço", value: "site.example.com" }, { name: "Resposta", value: "HTTP 500" }] });
  });

  it("does nothing without monitors and reports an invalid list", async () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const w = world();
    delete w.env.MONITORS;
    await w.rounds(1);
    expect(error).not.toHaveBeenCalled();
    w.env.MONITORS = "{}";
    await w.rounds(1);
    expect(error).toHaveBeenCalledOnce();
    expect(w.requests).toEqual([]);
  });
});

describe("check", () => {
  const [node, site] = parseMonitors(JSON.stringify({ monitors: [NODE, SITE] })).monitors;

  it("sends the health token only to the node and follows no redirect", async () => {
    const w = world({ monitors: [NODE, SITE] });
    await w.rounds(1);
    const headers = w.requests.map(([, init]) => (init?.headers as Record<string, string>)["x-charmlab-token"]);
    expect(headers).toEqual(["secret", undefined]);
    expect(w.requests.every(([, init]) => init?.redirect === "manual")).toBe(true);
  });

  it("accepts only 200 from the node and any answer below 400 from a site", async () => {
    const answer = (status: number): Fetch => async () => new Response(null, { status });
    expect((await check(node!, "x", answer(302))).ok).toBe(false);
    expect((await check(site!, "x", answer(302))).ok).toBe(true);
    expect((await check(site!, "x", answer(404))).ok).toBe(false);
  });
});

describe("parseMonitors", () => {
  const parse = (value: object) => () => parseMonitors(JSON.stringify(value));

  it("fills in the defaults", () => {
    expect(parse({ monitors: [{ name: "a", url: "https://a.example" }] })()).toEqual({
      language: "en",
      timeZone: "UTC",
      monitors: [{ name: "a", url: "https://a.example", afterMinutes: 5, node: false }],
    });
  });

  it("refuses what it cannot watch", () => {
    expect(parse({})).toThrow("monitors");
    expect(parse({ monitors: [] })).toThrow("monitors");
    expect(parse({ monitors: [{ ...SITE, url: "http://site.example.com" }] })).toThrow("https");
    expect(parse({ monitors: [{ ...SITE, after_minutes: 0 }] })).toThrow("after_minutes");
    expect(parse({ monitors: [SITE, SITE] })).toThrow("own name");
    expect(parse({ monitors: [null] })).toThrow("name");
    expect(parse({ time_zone: "Mars/Base", monitors: [SITE] })).toThrow("time_zone");
    expect(parse({ language: "fr", monitors: [SITE] })).toThrow("language");
  });

  it("accepts the example once the placeholders are filled in", () => {
    const text = readFileSync("monitors.example.json", "utf8");
    const filled = text.replaceAll("<time-zone>", "America/Recife").replaceAll("<domain>", "example.com").replaceAll("<service>", "app");
    expect(parseMonitors(filled).monitors.map((m) => m.node)).toEqual([true, false]);
  });
});

describe("duration", () => {
  it("is short", () => {
    expect([0.5, 1, 60, 72, 26 * 60, 48 * 60].map((m) => duration(m * MINUTE))).toEqual(["30 s", "1 min", "1 h", "1 h 12 min", "1 d 2 h", "2 d"]);
  });
});

describe("Watcher", () => {
  const deliver = (answer: () => Promise<Response>) => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    vi.stubGlobal("fetch", answer);
    const storage = { get: async () => undefined, put: async () => {}, delete: async () => true };
    const alert: Alert = { level: "critical", title: "a", message: "b", source: "c", id: "d" };
    return new Watcher({ storage } as never, { TELEGRAM_TOKEN: "secret-bot", TELEGRAM_CHAT_ID: "42" } as Env).fetch(
      new Request("https://watcher/telegram", { method: "POST", body: JSON.stringify(alert) }),
    );
  };

  it("reports a failed delivery without the details of the error", async () => {
    const refused = await deliver(async () => new Response("internal text", { status: 500 }));
    expect([refused.status, await refused.text()]).toEqual([502, "telegram answered 500"]);
    const lost = await deliver(async () => Promise.reject(new TypeError("https://api.telegram.org/botsecret-bot")));
    expect([lost.status, await lost.text()]).toEqual([502, "telegram did not answer"]);
    expect((await deliver(async () => Response.json({ result: { message_id: 1 } }))).status).toBe(204);
  });
});
