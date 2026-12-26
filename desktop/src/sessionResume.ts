import { sha256 } from "@noble/hashes/sha2.js";
import { bytesToHex } from "@noble/hashes/utils.js";

// Pass a project locator through the updater without exposing local paths.
// A match never grants access. The normal project open checks still apply.
export function projectToken(path: string) {
  return bytesToHex(sha256(new TextEncoder().encode(path)));
}

export function resumeEntry<T extends { path: string }>(
  items: T[],
  mode: string,
) {
  if (mode === "recent") return items[0];
  if (!/^restore:[a-f0-9]{64}$/.test(mode)) return undefined;
  return items.find((item) => projectToken(item.path) === mode.slice(8));
}
