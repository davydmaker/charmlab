import { spawn } from "node:child_process";

/** Runs the project's wrangler, showing its output. Secrets go through `input`, never through the arguments. */
export function wrangler(args, input) {
  return new Promise((resolve, reject) => {
    const p = spawn("npx", ["wrangler", ...args], { stdio: [input === undefined ? "inherit" : "pipe", "pipe", "inherit"] });
    let out = "";
    p.stdout.on("data", (d) => {
      out += d;
      process.stdout.write(d);
    });
    p.on("error", reject);
    p.on("close", (code) => (code === 0 ? resolve(out) : reject(new Error(`wrangler ${args[0]} failed`))));
    if (input !== undefined) p.stdin.end(input);
  });
}
