import { readFileSync } from "node:fs";

/** Content of a file, or an empty text when there is none. */
export function readIfExists(file) {
  try {
    return readFileSync(file, "utf8");
  } catch (e) {
    if (e.code === "ENOENT") return "";
    throw e;
  }
}
