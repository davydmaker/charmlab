// No imports, so scripts/monitors.mjs can load this file directly in Node.

export type Language = "en" | "pt-BR";

export interface Monitor {
  name: string;
  url: string;
  /** Minutes without an answer before the alert. */
  afterMinutes: number;
  /** The charmlab node itself: sends the health token and accepts only 200. */
  node: boolean;
}

export interface WatchConfig {
  language: Language;
  timeZone: string;
  monitors: Monitor[];
}

const MAX_MONITORS = 20;
const DEFAULT_AFTER_MINUTES = 5;

function parseMonitor(value: unknown, index: number): Monitor {
  const { name, url, after_minutes: after = DEFAULT_AFTER_MINUTES, node = false } = (value ?? {}) as Record<string, unknown>;
  const where = `monitors[${index}]`;
  if (typeof name !== "string" || !/^[^\n]{1,64}$/.test(name.trim())) {
    throw new Error(`${where}.name must have 1 to 64 characters in one line`);
  }
  if (typeof url !== "string" || !URL.canParse(url) || new URL(url).protocol !== "https:") {
    throw new Error(`${where}.url must be an https:// address`);
  }
  if (typeof after !== "number" || !Number.isInteger(after) || after < 1 || after > 1440) {
    throw new Error(`${where}.after_minutes must be a whole number from 1 to 1440`);
  }
  if (typeof node !== "boolean") {
    throw new Error(`${where}.node must be true or false`);
  }
  return { name: name.trim(), url, afterMinutes: after, node };
}

/** Reads the MONITORS secret, whose format is in monitors.example.json. Throws with the reason when it is not valid. */
export function parseMonitors(text: string): WatchConfig {
  const { language = "en", time_zone: timeZone = "UTC", monitors } = JSON.parse(text) as Record<string, unknown>;
  if (language !== "en" && language !== "pt-BR") {
    throw new Error("language must be en or pt-BR");
  }
  if (typeof timeZone !== "string") {
    throw new Error("time_zone must be a name such as America/Sao_Paulo");
  }
  try {
    new Intl.DateTimeFormat("en", { timeZone });
  } catch {
    throw new Error(`time_zone is not known: ${timeZone}`);
  }
  if (!Array.isArray(monitors) || monitors.length === 0 || monitors.length > MAX_MONITORS) {
    throw new Error(`monitors must be a list of 1 to ${MAX_MONITORS} items`);
  }
  const parsed = monitors.map(parseMonitor);
  if (new Set(parsed.map((m) => m.name)).size !== parsed.length) {
    throw new Error("each monitor needs its own name");
  }
  return { language, timeZone, monitors: parsed };
}
