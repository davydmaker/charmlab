import { describe, expect, it, vi } from "vitest";

import { formatAlert, formatTelegram, parseAlert } from "../src/alert";
import { isAuthorized, secretsEqual } from "../src/auth";
import type { Env, Fetch } from "../src/channels";
import { handleRequest } from "../src/index";

const TOKEN = "test-token-0123456789";

const validAlert = {
  level: "critical",
  title: "SSD disconnected",
  message: "rock-01: /srv missing since 14:32",
  source: "charmlab-status",
};

function makeEnv(overrides: Partial<Env> = {}): Env & { sent: unknown[] } {
  const sent: unknown[] = [];
  return {
    ALERTS_TOKEN: TOKEN,
    TELEGRAM_TOKEN: "bot-token",
    TELEGRAM_CHAT_ID: "42",
    CALLMEBOT_PHONE: "+5500000000000",
    CALLMEBOT_KEY: "key",
    EMAIL_FROM: "alerts@example.com",
    EMAIL_TO: "me@example.com",
    EMAIL: {
      send: vi.fn(async (message: unknown) => {
        sent.push(message);
        return { messageId: "id" };
      }),
    } as unknown as SendEmail,
    sent,
    ...overrides,
  };
}

function okFetch(): Fetch & ReturnType<typeof vi.fn> {
  return vi.fn(async () => new Response("ok", { status: 200 })) as never;
}

function post(body: unknown, token: string | null = TOKEN, path = "/alerts"): Request {
  const headers: Record<string, string> = { "content-type": "application/json" };
  if (token !== null) {
    headers.authorization = `Bearer ${token}`;
  }
  return new Request(`https://alerts.example.com${path}`, {
    method: "POST",
    headers,
    body: typeof body === "string" ? body : JSON.stringify(body),
  });
}

describe("parseAlert", () => {
  it("accepts a valid alert and trims text", () => {
    const result = parseAlert({ ...validAlert, title: "  SSD disconnected  " });
    expect(result).toEqual({ ok: true, alert: { ...validAlert } });
  });

  it("rejects non-objects", () => {
    expect(parseAlert(null).ok).toBe(false);
    expect(parseAlert([validAlert]).ok).toBe(false);
    expect(parseAlert("text").ok).toBe(false);
  });

  it("reports every invalid field", () => {
    const result = parseAlert({ level: "info", title: "", message: 3, source: "bad source!" });
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.details).toHaveLength(4);
    }
  });

  it("enforces length limits", () => {
    expect(parseAlert({ ...validAlert, title: "x".repeat(121) }).ok).toBe(false);
    expect(parseAlert({ ...validAlert, message: "x".repeat(2001) }).ok).toBe(false);
    expect(parseAlert({ ...validAlert, title: "x".repeat(120) }).ok).toBe(true);
  });
});

describe("formatTelegram", () => {
  const alert = {
    level: "critical",
    title: "Docker stopped",
    message: "rock-01, since 14:32\n\nTry: `sudo systemctl restart docker`",
    source: "x",
    fields: [{ name: "Node", value: "rock-01" }, { name: "Since", value: "14:32" }],
  } as const;
  const format = (extra: object) => formatTelegram({ ...alert, ...extra } as never);

  it("shows the facts in a quote and the command as code", () => {
    expect(format({})).toBe(
      "🔴 <b>Docker stopped</b>\n\n<blockquote><b>Node:</b> rock-01\n<b>Since:</b> 14:32</blockquote>\n\nTry: <code>sudo systemctl restart docker</code>",
    );
  });

  it("works without facts and without advice", () => {
    expect(format({ level: "resolved", title: "Resolved: a", message: "rock-01, after 4 min", fields: undefined })).toBe(
      "🟢 <b>Resolved: a</b>\n\n<blockquote>rock-01, after 4 min</blockquote>",
    );
  });

  it("escapes text that would break or forge the message", () => {
    const text = format({ title: "<b>&", message: "x\n\n</code>`<a>`", fields: [{ name: "<i>", value: "</blockquote>" }] });
    expect(text).toBe(
      "🔴 <b>&lt;b&gt;&amp;</b>\n\n<blockquote><b>&lt;i&gt;:</b> &lt;/blockquote&gt;</blockquote>\n\n&lt;/code&gt;<code>&lt;a&gt;</code>",
    );
  });
});

describe("fields", () => {
  it("are optional and checked", () => {
    const ok = parseAlert({ ...validAlert, fields: [{ name: " Node ", value: "rock-01" }] });
    expect(ok.ok && ok.alert.fields).toEqual([{ name: "Node", value: "rock-01" }]);
    for (const fields of ["x", [null], [{ name: "a" }], [{ name: "a", value: "b\nc" }], [{ name: "", value: "b" }], Array(9).fill({ name: "a", value: "b" })]) {
      expect(parseAlert({ ...validAlert, fields }).ok).toBe(false);
    }
  });
});

describe("formatAlert", () => {
  it("renders level, title, message and source", () => {
    expect(formatAlert({ ...validAlert, level: "warning" })).toBe(
      "[warning] SSD disconnected\nrock-01: /srv missing since 14:32\n(charmlab-status)",
    );
  });
});

describe("auth", () => {
  it("compares secrets", async () => {
    expect(await secretsEqual("abc", "abc")).toBe(true);
    expect(await secretsEqual("abc", "abd")).toBe(false);
    expect(await secretsEqual("abc", "abcd")).toBe(false);
  });

  it("requires a bearer token", async () => {
    expect(await isAuthorized(post(validAlert), TOKEN)).toBe(true);
    expect(await isAuthorized(post(validAlert, "wrong"), TOKEN)).toBe(false);
    expect(await isAuthorized(post(validAlert, null), TOKEN)).toBe(false);
    expect(await isAuthorized(post(validAlert), undefined)).toBe(false);
  });
});

describe("handleRequest", () => {
  it("returns 404 for other paths and 405 for other methods", async () => {
    const env = makeEnv();
    expect((await handleRequest(post(validAlert, TOKEN, "/other"), env, okFetch())).status).toBe(404);
    const get = new Request("https://alerts.example.com/alerts");
    const response = await handleRequest(get, env, okFetch());
    expect(response.status).toBe(405);
    expect(response.headers.get("allow")).toBe("POST");
  });

  it("returns 401 without a valid token and sends nothing", async () => {
    const fetch = okFetch();
    const response = await handleRequest(post(validAlert, "wrong"), makeEnv(), fetch);
    expect(response.status).toBe(401);
    expect(fetch).not.toHaveBeenCalled();
  });

  it("returns 400 for invalid JSON and invalid fields", async () => {
    const env = makeEnv();
    expect((await handleRequest(post("{not json"), env, okFetch())).status).toBe(400);
    const response = await handleRequest(post({ ...validAlert, level: "info" }), env, okFetch());
    expect(response.status).toBe(400);
    expect(await response.json()).toMatchObject({ error: "invalid_body" });
  });

  it("returns 415 without a JSON content type", async () => {
    const request = new Request("https://alerts.example.com/alerts", {
      method: "POST",
      headers: { authorization: `Bearer ${TOKEN}`, "content-type": "text/plain" },
      body: JSON.stringify(validAlert),
    });
    expect((await handleRequest(request, makeEnv(), okFetch())).status).toBe(415);
  });

  it("returns 413 when the declared body is too large", async () => {
    const request = new Request("https://alerts.example.com/alerts", {
      method: "POST",
      headers: {
        authorization: `Bearer ${TOKEN}`,
        "content-type": "application/json",
        "content-length": String(64 * 1024),
      },
      body: JSON.stringify(validAlert),
    });
    expect((await handleRequest(request, makeEnv(), okFetch())).status).toBe(413);
  });

  it("returns 429 when the rate limiter refuses, before checking the token", async () => {
    const limit = vi.fn(async () => ({ success: false }));
    const env = makeEnv({ RATE_LIMITER: { limit } as unknown as RateLimit });
    const response = await handleRequest(post(validAlert, "wrong"), env, okFetch());
    expect(response.status).toBe(429);
    expect(response.headers.get("retry-after")).toBe("60");
    expect(limit).toHaveBeenCalledOnce();
  });

  it("sends security headers on every answer", async () => {
    const response = await handleRequest(post(validAlert, "wrong"), makeEnv(), okFetch());
    expect(response.headers.get("x-content-type-options")).toBe("nosniff");
    expect(response.headers.get("cache-control")).toBe("no-store");
  });

  it("delivers critical alerts to every channel", async () => {
    const env = makeEnv();
    const fetch = okFetch();
    const response = await handleRequest(post(validAlert), env, fetch);
    expect(response.status).toBe(202);
    expect(await response.json()).toEqual({
      delivered: ["telegram", "email", "whatsapp"],
      failed: [],
      skipped: [],
    });

    const urls = fetch.mock.calls.map(([url]) => String(url));
    expect(urls[0]).toBe("https://api.telegram.org/botbot-token/sendMessage");
    expect(JSON.parse(String(fetch.mock.calls[0]?.[1]?.body))).toMatchObject({
      text: formatTelegram(validAlert as never),
      parse_mode: "HTML",
    });
    const whatsapp = new URL(urls[1] ?? "");
    expect(whatsapp.hostname).toBe("api.callmebot.com");
    expect(whatsapp.searchParams.get("text")).toBe(formatAlert(validAlert as never));
    expect(env.sent).toEqual([
      {
        from: { name: "charmlab", email: "alerts@example.com" },
        to: "me@example.com",
        subject: "[critical] SSD disconnected",
        text: formatAlert(validAlert as never),
      },
    ]);
  });

  it("routes warning and resolved alerts", async () => {
    const warning = await handleRequest(post({ ...validAlert, level: "warning" }), makeEnv(), okFetch());
    expect(await warning.json()).toMatchObject({ delivered: ["telegram", "email"] });

    const fetch = okFetch();
    const resolved = await handleRequest(post({ ...validAlert, level: "resolved" }), makeEnv(), fetch);
    expect(await resolved.json()).toMatchObject({ delivered: ["telegram"] });
    const init = fetch.mock.calls[0]?.[1] as RequestInit;
    expect(JSON.parse(String(init.body))).toMatchObject({ chat_id: "42", disable_notification: true });
  });

  it("skips channels that are not configured", async () => {
    const env = makeEnv({ CALLMEBOT_KEY: undefined as never, EMAIL: undefined as never });
    const response = await handleRequest(post(validAlert), env, okFetch());
    expect(response.status).toBe(202);
    expect(await response.json()).toEqual({
      delivered: ["telegram"],
      failed: [],
      skipped: ["email", "whatsapp"],
    });
  });

  it("returns 502 when every channel fails", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const fetch = vi.fn(async () => new Response("nope", { status: 500 }));
    const env = makeEnv({ EMAIL: undefined as never });
    const response = await handleRequest(post({ ...validAlert, level: "resolved" }), env, fetch);
    expect(response.status).toBe(502);
    expect(await response.json()).toEqual({
      delivered: [],
      failed: [{ channel: "telegram", error: "telegram answered 500: nope" }],
      skipped: [],
    });
  });
});
