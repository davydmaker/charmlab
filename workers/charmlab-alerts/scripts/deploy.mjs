// Deploys the Worker to the address chosen in npm run setup. With an own host, the workers.dev address stays off.
// Usage: npm run deploy

import { fileURLToPath } from "node:url";

import { readIfExists } from "./files.mjs";
import { wrangler } from "./wrangler.mjs";

export const HOST_FILE = new URL("../.alerts-host", import.meta.url);

/** Host saved by npm run setup. Empty means workers.dev. */
export const savedHost = () => readIfExists(HOST_FILE).trim();

export const deploy = (host) => wrangler(host ? ["deploy", "--route", `${host}/alerts`] : ["deploy"]);

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  try {
    await deploy(savedHost());
  } catch (e) {
    console.error(`\n${e.message}`);
    process.exitCode = 1;
  }
}
