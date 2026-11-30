export const LEVELS = ["critical", "warning", "resolved"] as const;
export type Level = (typeof LEVELS)[number];

export interface Alert {
  level: Level;
  title: string;
  message: string;
  source: string;
}

export const LIMITS = {
  title: 120,
  message: 2000,
  source: 64,
} as const;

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

/** Validates an untrusted request body against the POST /alerts contract. */
export function parseAlert(body: unknown): ParseResult {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    return { ok: false, details: ["body must be a JSON object"] };
  }

  const { level, title, message, source } = body as Record<string, unknown>;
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

  if (details.length > 0 || !isLevel(level) || !titleOk || !messageOk || !sourceOk) {
    return { ok: false, details };
  }
  return {
    ok: true,
    alert: { level, title: title.trim(), message: message.trim(), source },
  };
}

/** Plain-text rendering shared by every channel. */
export function formatAlert(alert: Alert): string {
  return `[${alert.level}] ${alert.title}\n${alert.message}\n(${alert.source})`;
}
