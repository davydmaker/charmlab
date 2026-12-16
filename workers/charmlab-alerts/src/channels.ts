import { type Alert, type Level, formatAlert } from "./alert";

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
  /** What to watch from outside, in the format of monitors.example.json. */
  MONITORS?: string;
  /** HEALTH_TOKEN of the node, sent only to the monitor marked as the node. */
  HEALTH_TOKEN?: string;
  WATCHER?: DurableObjectNamespace;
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

/** How an alert gets to Telegram: straight from here, or through the Durable Object that remembers the incidents. */
export type TelegramSender = (alert: Alert) => Promise<void>;

export async function send(
  channel: ChannelName,
  env: Env,
  alert: Alert,
  fetch: Fetch,
  telegram: TelegramSender,
): Promise<void> {
  switch (channel) {
    case "telegram":
      if (!env.TELEGRAM_TOKEN || !env.TELEGRAM_CHAT_ID) {
        throw new ChannelNotConfigured("telegram");
      }
      return telegram(alert);
    case "whatsapp":
      return sendWhatsApp(env, alert, fetch);
    case "email":
      return sendEmail(env, alert);
  }
}
