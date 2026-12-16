// Deploys the Worker and sets its secrets, asking for what it needs. Safe to run again: empty answers change nothing.
// The alerts token is generated here and saved in .alerts-token (ignored by git), to be sent to the node.
// Usage: npm run setup

import { spawn } from "node:child_process";
import { randomBytes, randomInt } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { createInterface } from "node:readline";

const TELEGRAM = process.env.TELEGRAM_API ?? "https://api.telegram.org";
const TOKEN_FILE = new URL("../.alerts-token", import.meta.url);
const HOST_FILE = new URL("../.alerts-host", import.meta.url);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function ask(question, { hidden = false } = {}) {
  return new Promise((resolve) => {
    const rl = createInterface({ input: process.stdin, output: process.stdout, terminal: true });
    const write = rl._writeToOutput.bind(rl);
    let asked = false;
    rl._writeToOutput = (text) => {
      if (!hidden || !asked || text === "\r\n") write(text);
    };
    rl.question(question, (answer) => {
      rl.close();
      if (hidden) process.stdout.write("\n");
      resolve(answer.trim());
    });
    asked = true;
  });
}

function wrangler(args, input) {
  return new Promise((resolve, reject) => {
    const p = spawn("npx", ["wrangler", ...args], { stdio: [input === undefined ? "inherit" : "pipe", "pipe", "inherit"] });
    let out = "";
    p.stdout.on("data", (d) => {
      out += d;
      process.stdout.write(d);
    });
    p.on("error", reject);
    p.on("close", (code) => (code === 0 ? resolve(out) : reject(new Error(`wrangler ${args[0]} failed`))));
    if (input !== undefined) p.stdin.end(input);
  });
}

async function telegram(token, method, body = {}) {
  let answer;
  try {
    const r = await fetch(`${TELEGRAM}/bot${token}/${method}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(40_000),
    });
    answer = await r.json();
  } catch {
    // the address has the token, so the original error is not shown
    throw new Error("Telegram did not answer");
  }
  if (!answer.ok) throw new Error(`Telegram: ${answer.description}`);
  return answer.result;
}

/** Finds the chat by a code that only the person at this terminal sees, so a stranger cannot receive the alerts. */
async function findChat(token, bot) {
  const code = String(randomInt(100000, 1000000));
  console.log(`\nIn Telegram, open https://t.me/${bot}, press Start and send this code: ${code}`);
  let offset;
  for (const end = Date.now() + 5 * 60_000; Date.now() < end; ) {
    for (const update of await telegram(token, "getUpdates", { offset, timeout: 25, allowed_updates: ["message"] })) {
      offset = update.update_id + 1;
      if (update.message?.text?.trim() === code) {
        await telegram(token, "getUpdates", { offset });
        return String(update.message.chat.id);
      }
    }
  }
  throw new Error("The code did not arrive in 5 minutes");
}

async function askTelegram() {
  for (;;) {
    const token = await ask("\nTelegram bot token, from @BotFather (not shown; empty to skip): ", { hidden: true });
    if (!token) return {};
    if (!/^\d+:[\w-]{30,}$/.test(token)) {
      console.log("That does not look like a bot token.");
      continue;
    }
    try {
      const { username } = await telegram(token, "getMe");
      return { TELEGRAM_TOKEN: token, TELEGRAM_CHAT_ID: await findChat(token, username) };
    } catch (e) {
      console.log(e.message);
    }
  }
}

async function askOthers() {
  const secrets = {};
  const from = await ask("\nEmail sender on a domain with Email Routing (empty to skip email): ");
  const to = from && (await ask("Email recipient, already verified in Email Routing: "));
  if (from && to) Object.assign(secrets, { EMAIL_FROM: from, EMAIL_TO: to });
  const phone = await ask("\nWhatsApp number with country code, such as +55... (empty to skip WhatsApp): ");
  const key = phone && (await ask("CallMeBot API key (not shown): ", { hidden: true }));
  if (phone && key) Object.assign(secrets, { CALLMEBOT_PHONE: phone, CALLMEBOT_KEY: key });
  return secrets;
}

/** Host of the Worker on the user's own domain, remembered between runs. Empty means workers.dev. */
async function askHost() {
  const saved = existsSync(HOST_FILE) ? readFileSync(HOST_FILE, "utf8").trim() : "";
  for (;;) {
    const host = (await ask(`Host on your domain in Cloudflare, such as charmlab.<domain> (empty for ${saved || "workers.dev"}): `)).toLowerCase() || saved;
    if (!host) return "";
    if (/^([a-z0-9-]+\.){2,}[a-z]{2,}$/.test(host)) {
      writeFileSync(HOST_FILE, `${host}\n`);
      return host;
    }
    console.log("Type only the host, without https:// and without a path.");
  }
}

async function sendTest(endpoint, token) {
  const body = JSON.stringify({ level: "critical", title: "Test", message: "Alerts from charmlab are working.", source: "setup" });
  // a new address and new secrets take a moment to reach every Cloudflare location
  for (let i = 0; i < 12; i++) {
    const r = await fetch(endpoint, { method: "POST", headers: { authorization: `Bearer ${token}`, "content-type": "application/json" }, body, signal: AbortSignal.timeout(30_000) }).catch(() => null);
    if (r?.status === 202 || r?.status === 502) return r.json();
    await sleep(5000);
  }
  throw new Error("The Worker did not answer the test");
}

const alertsToken = existsSync(TOKEN_FILE) ? readFileSync(TOKEN_FILE, "utf8").trim() : randomBytes(32).toString("hex");
writeFileSync(TOKEN_FILE, alertsToken, { mode: 0o600 });

try {
  console.log("==> address");
  const host = await askHost();
  console.log("\n==> deploy");
  const output = await wrangler(host ? ["deploy", "--route", `${host}/alerts`] : ["deploy"]);
  const url = host ? `https://${host}` : /https:\/\/[\w.-]+\.workers\.dev/.exec(output)?.[0];
  const base = url ?? (await ask("Address of the Worker (https://...): "));
  const endpoint = `${base.replace(/\/+$/, "")}/alerts`;

  console.log("\n==> channels");
  const secrets = { ALERTS_TOKEN: alertsToken, ...(await askTelegram()), ...(await askOthers()) };
  console.log("\n==> secrets");
  await wrangler(["secret", "bulk"], JSON.stringify(secrets));

  console.log("\n==> test");
  const { delivered, failed, skipped } = await sendTest(endpoint, alertsToken);
  console.log(`delivered: ${delivered.join(", ") || "none"}`);
  console.log(`not configured: ${skipped.join(", ") || "none"}`);
  for (const f of failed) console.log(`failed: ${f.error}`);
  console.log(`\nEndpoint for the node: ${endpoint}`);
  process.exitCode = delivered.length ? 0 : 1;
} catch (e) {
  console.error(`\n${e.message}`);
  process.exitCode = 1;
}
