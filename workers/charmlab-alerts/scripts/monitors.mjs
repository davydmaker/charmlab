// Sends monitors.json, and the health token of the node when .health-token exists, to the Worker. The token file is
// deleted afterwards. Usage: npm run monitors

import { existsSync, readFileSync, rmSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { parseMonitors } from "../src/monitors.ts";
import { wrangler } from "./wrangler.mjs";

const MONITORS_FILE = new URL("../monitors.json", import.meta.url);
const TOKEN_FILE = new URL("../.health-token", import.meta.url);

/** Secrets of the outside watch, checked before they are sent. Empty when there is no monitors.json. */
export function monitorSecrets() {
  if (!existsSync(MONITORS_FILE)) return {};
  const text = readFileSync(MONITORS_FILE, "utf8");
  try {
    parseMonitors(text);
  } catch (e) {
    throw new Error(`monitors.json: ${e.message}`);
  }
  const secrets = { MONITORS: JSON.stringify(JSON.parse(text)) };
  if (existsSync(TOKEN_FILE)) {
    const token = readFileSync(TOKEN_FILE, "utf8").trim();
    if (!/^[0-9a-f]{64}$/.test(token)) throw new Error(".health-token does not have the HEALTH_TOKEN of the node");
    secrets.HEALTH_TOKEN = token;
  }
  return secrets;
}

export const deleteHealthToken = () => rmSync(TOKEN_FILE, { force: true });

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  try {
    const secrets = monitorSecrets();
    if (!secrets.MONITORS) throw new Error("monitors.json not found: copy monitors.example.json and fill it in");
    await wrangler(["secret", "bulk"], JSON.stringify(secrets));
    deleteHealthToken();
    console.log(`\nwatching: ${JSON.parse(secrets.MONITORS).monitors.map((m) => m.name).join(", ")}`);
  } catch (e) {
    console.error(`\n${e.message}`);
    process.exitCode = 1;
  }
}
