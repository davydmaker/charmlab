export const LEVELS = ["critical", "warning", "resolved"] as const;
export type Level = (typeof LEVELS)[number];

export interface Alert {
  level: Level;
  title: string;
  message: string;
  source: string;
  fields?: Field[];
}

/** A short fact about the alert, such as the node or the temperature. */
export interface Field {
  name: string;
  value: string;
}

export const LIMITS = {
  title: 120,
  message: 2000,
  source: 64,
} as const;

const MAX_FIELDS = 8;
const FIELD_LIMITS = { name: 32, value: 120 } as const;

const SOURCE_PATTERN = /^[A-Za-z0-9._-]+$/;

export type ParseResult =
  | { ok: true; alert: Alert }
  | { ok: false; details: string[] };

function isLevel(value: unknown): value is Level {
  return typeof value === "string" && (LEVELS as readonly string[]).includes(value);
}

function checkText(
  details: string[],
  field: keyof typeof LIMITS,
  value: unknown,
): value is string {
  if (typeof value !== "string") {
    details.push(`${field} must be a string`);
    return false;
  }
  const length = value.trim().length;
  if (length === 0 || value.length > LIMITS[field]) {
    details.push(`${field} must have 1 to ${LIMITS[field]} characters`);
    return false;
  }
  return true;
}

function parseFields(details: string[], value: unknown): Field[] {
  if (value === undefined) {
    return [];
  }
  const valid = (text: unknown, limit: number): text is string =>
    typeof text === "string" && text.trim().length > 0 && text.length <= limit && !text.includes("\n");
  if (
    !Array.isArray(value) ||
    value.length > MAX_FIELDS ||
    !value.every((f) => valid(f?.name, FIELD_LIMITS.name) && valid(f?.value, FIELD_LIMITS.value))
  ) {
    details.push(`fields must be up to ${MAX_FIELDS} items with a name and a value of one line`);
    return [];
  }
  return value.map((f) => ({ name: f.name.trim(), value: f.value.trim() }));
}

/** Validates an untrusted request body against the POST /alerts contract. */
export function parseAlert(body: unknown): ParseResult {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    return { ok: false, details: ["body must be a JSON object"] };
  }

  const { level, title, message, source, fields: rawFields } = body as Record<string, unknown>;
  const details: string[] = [];

  if (!isLevel(level)) {
    details.push(`level must be one of: ${LEVELS.join(", ")}`);
  }
  const titleOk = checkText(details, "title", title);
  const messageOk = checkText(details, "message", message);
  const sourceOk = checkText(details, "source", source);
  if (sourceOk && !SOURCE_PATTERN.test(source)) {
    details.push("source may only contain letters, digits, '.', '_' and '-'");
  }

  const fields = parseFields(details, rawFields);

  if (details.length > 0 || !isLevel(level) || !titleOk || !messageOk || !sourceOk) {
    return { ok: false, details };
  }
  return {
    ok: true,
    alert: {
      level,
      title: title.trim(),
      message: message.trim(),
      source,
      ...(fields.length > 0 ? { fields } : {}),
    },
  };
}

/** Plain-text rendering shared by every channel. */
export function formatAlert(alert: Alert): string {
  return `[${alert.level}] ${alert.title}\n${alert.message}\n(${alert.source})`;
}

const CIRCLES: Record<Level, string> = { critical: "🔴", warning: "🟡", resolved: "🟢" };

function escapeHtml(text: string): string {
  return text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

/**
 * HTML for Telegram, as a small status card: the title, the facts in a quote and, after the first blank line of the
 * message, what to do. Commands between backticks become code, which is copied with a tap.
 */
export function formatTelegram(alert: Alert): string {
  const [when = "", ...rest] = alert.message.split(/\n\s*\n/);
  const facts = alert.fields?.length
    ? alert.fields.map((f) => `<b>${escapeHtml(f.name)}:</b> ${escapeHtml(f.value)}`).join("\n")
    : escapeHtml(when);
  const advice = escapeHtml(rest.join("\n\n")).replace(/`([^`\n]+)`/g, "<code>$1</code>");
  const card = `${CIRCLES[alert.level]} <b>${escapeHtml(alert.title)}</b>\n\n<blockquote>${facts}</blockquote>`;
  return advice ? `${card}\n\n${advice}` : card;
}
