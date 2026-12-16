import { type Alert, type Level, formatAlert, formatTelegram } from "./alert";

export type ChannelName = "telegram" | "email" | "whatsapp";

/** Channels used for each level, from the routing table in docs/alerts.md. */
export const ROUTES: Record<Level, readonly ChannelName[]> = {
  critical: ["telegram", "email", "whatsapp"],
  warning: ["telegram", "email"],
  resolved: ["telegram"],
};

export interface Env {
  ALERTS_TOKEN: string;
  TELEGRAM_TOKEN?: string;
  TELEGRAM_CHAT_ID?: string;
  CALLMEBOT_PHONE?: string;
  CALLMEBOT_KEY?: string;
  EMAIL_FROM?: string;
  EMAIL_TO?: string;
  EMAIL?: SendEmail;
  RATE_LIMITER?: RateLimit;
}

export type Fetch = (input: string | URL, init?: RequestInit) => Promise<Response>;

const REQUEST_TIMEOUT_MS = 10_000;

export class ChannelNotConfigured extends Error {
  constructor(channel: ChannelName) {
    super(`${channel} is not configured`);
    this.name = "ChannelNotConfigured";
  }
}

async function expectOk(response: Response, channel: ChannelName): Promise<void> {
  if (!response.ok) {
    const detail = (await response.text()).slice(0, 200);
    throw new Error(`${channel} answered ${response.status}: ${detail}`);
  }
}

async function sendTelegram(env: Env, alert: Alert, fetch: Fetch): Promise<void> {
  if (!env.TELEGRAM_TOKEN || !env.TELEGRAM_CHAT_ID) {
    throw new ChannelNotConfigured("telegram");
  }
  const response = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      chat_id: env.TELEGRAM_CHAT_ID,
      text: formatTelegram(alert),
      parse_mode: "HTML",
      disable_web_page_preview: true,
      disable_notification: alert.level === "resolved",
    }),
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  await expectOk(response, "telegram");
}

async function sendWhatsApp(env: Env, alert: Alert, fetch: Fetch): Promise<void> {
  if (!env.CALLMEBOT_PHONE || !env.CALLMEBOT_KEY) {
    throw new ChannelNotConfigured("whatsapp");
  }
  const url = new URL("https://api.callmebot.com/whatsapp.php");
  url.searchParams.set("phone", env.CALLMEBOT_PHONE);
  url.searchParams.set("apikey", env.CALLMEBOT_KEY);
  url.searchParams.set("text", formatAlert(alert));
  const response = await fetch(url, { signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
  await expectOk(response, "whatsapp");
}

async function sendEmail(env: Env, alert: Alert): Promise<void> {
  if (!env.EMAIL || !env.EMAIL_FROM || !env.EMAIL_TO) {
    throw new ChannelNotConfigured("email");
  }
  await env.EMAIL.send({
    from: { name: "charmlab", email: env.EMAIL_FROM },
    to: env.EMAIL_TO,
    subject: `[${alert.level}] ${alert.title}`,
    text: formatAlert(alert),
  });
}

export function send(
  channel: ChannelName,
  env: Env,
  alert: Alert,
  fetch: Fetch,
): Promise<void> {
  switch (channel) {
    case "telegram":
      return sendTelegram(env, alert, fetch);
    case "whatsapp":
      return sendWhatsApp(env, alert, fetch);
    case "email":
      return sendEmail(env, alert);
  }
}
