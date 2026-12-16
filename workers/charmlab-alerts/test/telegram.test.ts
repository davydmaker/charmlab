import { describe, expect, it, vi } from "vitest";

import type { Alert } from "../src/alert";
import type { Env, Fetch } from "../src/channels";
import { type Incident, sendTelegram } from "../src/telegram";

const START = Date.UTC(2026, 11, 16, 13, 6);
const MINUTE = 60_000;

const DOCKER: Alert = {
  level: "critical",
  title: "Docker stopped",
  message: "rock-01, since 10:06\n\nEvery service is down. Try: `sudo systemctl restart docker`",
  source: "charmlab-status",
  fields: [{ name: "Node", value: "rock-01" }],
  id: "rock-01:docker",
  since: START / 1000,
};
const DOCKER_BACK: Alert = { ...DOCKER, level: "resolved", title: "Docker is back", message: "rock-01, after 8 min" };

/** A chat that remembers what each call did, and can refuse a method. */
function chat(monitors?: string) {
  const saved = new Map<string, unknown>();
  const store = {
    get: async <T>(key: string) => structuredClone(saved.get(key)) as T | undefined,
    put: async <T>(key: string, value: T) => void saved.set(key, structuredClone(value)),
    delete: async (key: string) => saved.delete(key),
  };
  const env = { ALERTS_TOKEN: "x", TELEGRAM_TOKEN: "bot", TELEGRAM_CHAT_ID: "42", MONITORS: monitors } as Env;
  const refuse = new Map<string, number>();
  const calls: { method: string; body: Record<string, any> }[] = [];
  const fetch: Fetch = async (input, init) => {
    const method = String(input).split("/").pop() ?? "";
    const status = refuse.get(method);
    if (status) return new Response("refused", { status });
    calls.push({ method, body: JSON.parse(String(init?.body)) });
    return Response.json({ ok: true, result: { message_id: 100 + calls.length } });
  };
  const send = (alert: Alert, minute = 0) => sendTelegram(env, alert, fetch, store, START + minute * MINUTE);
  return { saved, refuse, calls, send, env, fetch };
}

const time = (minute: number, text: string) => `<tg-time unix="${START / 1000 + minute * 60}" format="t">${text} UTC</tg-time>`;

describe("incidents", () => {
  it("opens a numbered card without a quote, with a button for the command", async () => {
    const c = chat();
    await c.send(DOCKER);
    expect(c.calls).toEqual([
      {
        method: "sendRichMessage",
        body: {
          chat_id: "42",
          rich_message: {
            html: `<h3>🔴 Docker stopped</h3><p>#1 · rock-01 · since ${time(0, "13:06")}</p><p>Every service is down. Try: <code>sudo systemctl restart docker</code></p>`,
          },
          reply_markup: { inline_keyboard: [[{ text: "Copy command", copy_text: { text: "sudo systemctl restart docker" } }]] },
          disable_notification: false,
        },
      },
    ]);
  });

  it("turns the same card green, keeps the history and answers it without sound", async () => {
    const c = chat();
    await c.send(DOCKER);
    await c.send(DOCKER_BACK, 8);
    expect(c.calls.slice(1)).toEqual([
      {
        method: "editMessageText",
        body: {
          chat_id: "42",
          message_id: 101,
          rich_message: {
            html:
              `<h3>🟢 Docker is back</h3><p>#1 · rock-01 · resolved at ${time(8, "13:14")}</p><p>It lasted <b>8 min</b></p>` +
              `<details open><summary>What happened</summary><table compact><tr><td>${time(0, "13:06")}</td><td>Docker stopped</td></tr>` +
              `<tr><td>${time(8, "13:14")}</td><td>Docker is back</td></tr></table></details>`,
          },
        },
      },
      {
        method: "sendMessage",
        body: {
          chat_id: "42",
          text: "🟢 #1 resolved after 8 min",
          disable_notification: true,
          reply_parameters: { message_id: 101, allow_sending_without_reply: true },
        },
      },
    ]);
    expect([...c.saved.keys()]).toEqual(["incidents"]);
  });

  it("numbers each problem and keeps them apart", async () => {
    const c = chat();
    await c.send(DOCKER);
    await c.send({ ...DOCKER, id: "rock-01:tunnel", title: "Tunnel down", level: "warning" });
    await c.send(DOCKER_BACK, 2);
    await c.send(DOCKER, 3);
    const numbers = c.calls.filter((x) => x.method === "sendRichMessage").map((x) => /#\d+/.exec(x.body.rich_message.html)?.[0]);
    expect(numbers).toEqual(["#1", "#2", "#3"]);
    expect(c.calls.find((x) => x.method === "editMessageText")?.body.message_id).toBe(101);
  });

  it("updates the card and reminds with sound while the problem goes on", async () => {
    const c = chat();
    await c.send(DOCKER);
    await c.send(DOCKER, 360);
    expect(c.calls.map((x) => x.method)).toEqual(["sendRichMessage", "editMessageText", "sendMessage"]);
    expect(c.calls[1]?.body.reply_markup).toBeDefined();
    expect(c.calls[2]?.body).toMatchObject({ text: "🔴 #1 still going after 6 h", disable_notification: false });
  });

  it("says when a problem gets worse", async () => {
    const c = chat();
    const warm: Alert = { ...DOCKER, id: "rock-01:temp", level: "warning", title: "Temperature 74 °C" };
    await c.send(warm);
    await c.send({ ...warm, level: "critical", title: "Temperature 82 °C" }, 5);
    expect(c.calls[1]?.body.rich_message.html).toContain("🔴 Temperature 82 °C");
    expect(c.calls[2]?.body.text).toBe("🔴 #1 Temperature 82 °C");
  });

  it("keeps what was seen at the start and when the alert was sent", async () => {
    const c = chat();
    const down: Alert = { ...DOCKER, id: "rock-01", title: "rock-01 unreachable", fields: [{ name: "Answer", value: "HTTP 530" }] };
    await c.send(down, 5);
    await c.send({ level: "resolved", title: "rock-01 is back", message: "x", source: DOCKER.source, id: "rock-01" }, 8);
    const html = c.calls[1]?.body.rich_message.html;
    expect(html).toContain("<p>#1 · resolved at");
    expect(html).toContain("rock-01 unreachable · HTTP 530</td>");
    expect(html).toContain(`<td>${time(5, "13:11")}</td><td>Alert sent</td>`);
  });

  it("limits the history of a long incident and then shows dates", async () => {
    const c = chat();
    for (let i = 0; i <= 30; i++) await c.send(DOCKER, i * 360);
    const incident = c.saved.get("incident:charmlab-status:rock-01:docker") as Incident;
    expect(incident.events).toHaveLength(12);
    expect(incident.events[0]?.text).toBe("Docker stopped");
    expect(c.calls.at(-2)?.body.rich_message.html).toContain('format="dt"');
  });

  it("can be tried again when Telegram fails in the middle", async () => {
    const c = chat();
    c.refuse.set("sendRichMessage", 500);
    await expect(c.send(DOCKER)).rejects.toThrow("telegram answered 500");
    expect(c.saved.size).toBe(0);
    c.refuse.clear();
    await c.send(DOCKER, 1);
    c.refuse.set("sendMessage", 429);
    await expect(c.send(DOCKER_BACK, 2)).rejects.toThrow("429");
    c.refuse.clear();
    await c.send(DOCKER_BACK, 3);
    expect(c.calls.at(-1)?.body.text).toContain("#1 resolved");
    expect([...c.saved.keys()]).toEqual(["incidents"]);
  });

  it("still says it is over when the card was deleted", async () => {
    vi.spyOn(console, "error").mockImplementationOnce(() => {});
    const c = chat();
    await c.send(DOCKER);
    c.refuse.set("editMessageText", 400);
    await c.send(DOCKER_BACK, 8);
    expect(c.calls.at(-1)?.body.text).toBe("🟢 #1 resolved after 8 min");
  });

  it("falls back to plain text when the card is refused", async () => {
    vi.spyOn(console, "error").mockImplementationOnce(() => {});
    const c = chat();
    c.refuse.set("sendRichMessage", 400);
    await c.send(DOCKER);
    expect(c.calls[0]).toMatchObject({ method: "sendMessage", body: { text: expect.stringContaining("[critical] Docker stopped") } });
  });

  it("uses the language of the monitors", async () => {
    const c = chat(JSON.stringify({ language: "pt-BR" }));
    await c.send(DOCKER);
    await c.send(DOCKER_BACK, 8);
    expect(c.calls[0]?.body.rich_message.html).toContain("· desde ");
    expect(c.calls[2]?.body.text).toBe("🟢 #1 resolvido depois de 8 min");
  });
});

describe("alerts outside an incident", () => {
  const html = async (alert: Alert) => {
    const c = chat();
    await c.send(alert);
    expect(c.saved.size).toBe(0);
    return c.calls[0]?.body.rich_message.html;
  };
  const { id: _id, since: _since, ...plain } = DOCKER;

  it("have no number", async () => {
    expect(await html(plain)).toBe("<h3>🔴 Docker stopped</h3><p>rock-01</p><p>Every service is down. Try: <code>sudo systemctl restart docker</code></p>");
    expect(await html(DOCKER_BACK)).toBe("<h3>🟢 Docker is back</h3><p>rock-01</p>");
  });

  it("show the message when there are no facts", async () => {
    const { fields: _fields, ...bare } = plain;
    expect(await html({ ...bare, level: "resolved", title: "Solved while offline: 2", message: "- a\n- b" })).toBe(
      "<h3>🟢 Solved while offline: 2</h3><p>- a<br>- b</p>",
    );
  });

  it("escape text that would break or forge the card", async () => {
    expect(await html({ ...plain, title: "<b>&", message: "x\n\n</p>`<a>`", fields: [{ name: "a", value: "</h3>" }] })).toBe(
      "<h3>🔴 &lt;b&gt;&amp;</h3><p>&lt;/h3&gt;</p><p>&lt;/p&gt;<code>&lt;a&gt;</code></p>",
    );
  });
});
