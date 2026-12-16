import type { Alert } from "./alert";
import { ChannelNotConfigured, type ChannelName, type Env, type Fetch, ROUTES, send, type TelegramSender } from "./channels";

export interface Failure {
  channel: ChannelName;
  error: string;
}

export interface Delivery {
  delivered: ChannelName[];
  failed: Failure[];
  skipped: ChannelName[];
}

/** Sends an alert to every channel of its level. A channel without its secrets is skipped, not failed. */
export async function deliver(alert: Alert, env: Env, fetch: Fetch, telegram: TelegramSender): Promise<Delivery> {
  const channels = ROUTES[alert.level];
  const results = await Promise.allSettled(channels.map((channel) => send(channel, env, alert, fetch, telegram)));

  const delivery: Delivery = { delivered: [], failed: [], skipped: [] };
  results.forEach((result, index) => {
    const channel = channels[index] as ChannelName;
    if (result.status === "fulfilled") {
      delivery.delivered.push(channel);
    } else if (result.reason instanceof ChannelNotConfigured) {
      delivery.skipped.push(channel);
    } else {
      const error = result.reason instanceof Error ? result.reason.message : String(result.reason);
      console.error(`alert delivery failed on ${channel}: ${error}`);
      delivery.failed.push({ channel, error });
    }
  });
  return delivery;
}
