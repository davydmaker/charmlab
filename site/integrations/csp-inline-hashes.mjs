// Adds the hashes of inline scripts that Astro's CSP does not cover (Starlight's is:inline scripts)
// to the script-src of the CSP <meta> in every built page.
import { createHash } from "node:crypto";
import { readdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const META = /(<meta http-equiv="content-security-policy" content=")([^"]*)(")/;
const INLINE_SCRIPT = /<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g;

async function* htmlFiles(dir) {
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) yield* htmlFiles(path);
    else if (entry.name.endsWith(".html")) yield path;
  }
}

function addHashes(html) {
  const meta = html.match(META);
  if (!meta) return html;
  const hashes = new Set();
  for (const [, body] of html.matchAll(INLINE_SCRIPT)) {
    if (body.trim()) hashes.add(`'sha256-${createHash("sha256").update(body).digest("base64")}'`);
  }
  const policy = meta[2].split(";").map((directive) => {
    const trimmed = directive.trim();
    if (!trimmed.startsWith("script-src")) return directive;
    const missing = [...hashes].filter((hash) => !trimmed.includes(hash));
    return missing.length ? `${directive} ${missing.join(" ")}` : directive;
  });
  return html.replace(META, `$1${policy.join(";")}$3`);
}

export default function cspInlineHashes() {
  return {
    name: "csp-inline-hashes",
    hooks: {
      "astro:build:done": async ({ dir }) => {
        for await (const file of htmlFiles(fileURLToPath(dir))) {
          const html = await readFile(file, "utf8");
          const updated = addHashes(html);
          if (updated !== html) await writeFile(file, updated);
        }
      },
    },
  };
}
