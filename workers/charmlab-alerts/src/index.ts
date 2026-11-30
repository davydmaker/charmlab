import { parseAlert } from "./alert";
import { isAuthorized } from "./auth";
import {
  ChannelNotConfigured,
  type ChannelName,
  type Env,
  type Fetch,
  ROUTES,
  send,
} from "./channels";

export type { Env } from "./channels";

const MAX_BODY_BYTES = 16 * 1024;

interface Failure {
  channel: ChannelName;
  error: string;
}

const SECURITY_HEADERS = {
  "cache-control": "no-store",
  "x-content-type-options": "nosniff",
  "referrer-policy": "no-referrer",
};

function json(status: number, body: unknown, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", ...SECURITY_HEADERS, ...headers },
  });
}

async function readJson(request: Request): Promise<unknown> {
  const text = await request.text();
  if (new TextEncoder().encode(text).byteLength > MAX_BODY_BYTES) {
    throw new Error("body too large");
  }
  return JSON.parse(text);
}

async function handleAlert(request: Request, env: Env, fetch: Fetch): Promise<Response> {
  if (env.RATE_LIMITER) {
    const key = request.headers.get("cf-connecting-ip") ?? "unknown";
    const { success } = await env.RATE_LIMITER.limit({ key });
    if (!success) {
      return json(429, { error: "rate_limited" }, { "retry-after": "60" });
    }
  }

  if (!(await isAuthorized(request, env.ALERTS_TOKEN))) {
    return json(401, { error: "unauthorized" });
  }

  const contentType = request.headers.get("content-type") ?? "";
  if (!/^application\/json\s*(;|$)/i.test(contentType)) {
    return json(415, { error: "unsupported_media_type" });
  }

  const declaredLength = Number(request.headers.get("content-length") ?? "0");
  if (declaredLength > MAX_BODY_BYTES) {
    return json(413, { error: "body_too_large" });
  }

  let body: unknown;
  try {
    body = await readJson(request);
  } catch {
    return json(400, { error: "invalid_body", details: ["body must be valid JSON up to 16 KiB"] });
  }

  const parsed = parseAlert(body);
  if (!parsed.ok) {
    return json(400, { error: "invalid_body", details: parsed.details });
  }

  const channels = ROUTES[parsed.alert.level];
  const results = await Promise.allSettled(
    channels.map((channel) => send(channel, env, parsed.alert, fetch)),
  );

  const delivered: ChannelName[] = [];
  const skipped: ChannelName[] = [];
  const failed: Failure[] = [];
  results.forEach((result, index) => {
    const channel = channels[index] as ChannelName;
    if (result.status === "fulfilled") {
      delivered.push(channel);
    } else if (result.reason instanceof ChannelNotConfigured) {
      skipped.push(channel);
    } else {
      const error = result.reason instanceof Error ? result.reason.message : String(result.reason);
      console.error(`alert delivery failed on ${channel}: ${error}`);
      failed.push({ channel, error });
    }
  });

  return json(delivered.length > 0 ? 202 : 502, { delivered, failed, skipped });
}

/** Routes a request. `fetch` is injectable for tests. */
export async function handleRequest(
  request: Request,
  env: Env,
  fetch: Fetch = globalThis.fetch,
): Promise<Response> {
  const { pathname } = new URL(request.url);
  if (pathname !== "/alerts") {
    return json(404, { error: "not_found" });
  }
  if (request.method !== "POST") {
    return json(405, { error: "method_not_allowed" }, { allow: "POST" });
  }
  return handleAlert(request, env, fetch);
}

export default {
  fetch(request, env) {
    return handleRequest(request, env);
  },
} satisfies ExportedHandler<Env>;
