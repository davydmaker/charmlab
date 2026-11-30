const encoder = new TextEncoder();

async function sha256(value: string): Promise<Uint8Array> {
  return new Uint8Array(await crypto.subtle.digest("SHA-256", encoder.encode(value)));
}

/**
 * Compares two secrets in constant time. Both values are hashed first so the
 * comparison does not leak the expected length.
 */
export async function secretsEqual(received: string, expected: string): Promise<boolean> {
  const [a, b] = await Promise.all([sha256(received), sha256(expected)]);
  let diff = 0;
  for (let i = 0; i < a.length; i++) {
    diff |= (a[i] ?? 0) ^ (b[i] ?? 0);
  }
  return diff === 0;
}

/** Checks `Authorization: Bearer <token>` against the configured token. */
export async function isAuthorized(request: Request, token: string | undefined): Promise<boolean> {
  if (!token) {
    return false;
  }
  const header = request.headers.get("authorization") ?? "";
  const match = /^Bearer\s+(.+)$/i.exec(header);
  if (!match?.[1]) {
    return false;
  }
  return secretsEqual(match[1].trim(), token);
}
