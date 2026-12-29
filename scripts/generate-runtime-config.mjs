#!/usr/bin/env node
/**
 * Generates frontend/env-config.js at build time with ONLY the public API base URL.
 * Never reads or exposes unrelated environment variables or secrets.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "..");
const outPath = path.join(repoRoot, "frontend", "env-config.js");

function resolveApiUrl(env) {
  const vercelEnv = String(env.VERCEL_ENV || "").trim().toLowerCase();
  let raw = "";
  if (vercelEnv === "preview") {
    raw = env.SONIC_API_URL_PREVIEW || env.SONIC_API_URL || env.VITE_API_BASE_URL || "";
  } else if (vercelEnv === "production") {
    raw = env.SONIC_API_URL_PRODUCTION || env.SONIC_API_URL || env.VITE_API_BASE_URL || "";
  } else {
    raw = env.SONIC_API_URL || env.VITE_API_BASE_URL || "";
  }
  const trimmed = String(raw).trim().replace(/\/+$/, "");
  if (!trimmed) return "";
  let parsed;
  try {
    parsed = new URL(trimmed);
  } catch {
    throw new Error(`Invalid API base URL configured: "${trimmed}"`);
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error(`API base URL must use http: or https:, got "${parsed.protocol}"`);
  }
  return trimmed;
}

const apiUrl = resolveApiUrl(process.env);
const vercelEnv = String(process.env.VERCEL_ENV || "local").trim();

const contents = `/* Auto-generated at build time by scripts/generate-runtime-config.mjs.
 * Contains ONLY the public API base URL (no secrets).
 */
(function () {
  var injectedApiUrl = ${JSON.stringify(apiUrl)};
  if (injectedApiUrl && !window.SONIC_API_URL) {
    window.SONIC_API_URL = injectedApiUrl;
  }
  window.SONIC_DEPLOY_ENV = ${JSON.stringify(vercelEnv)};
})();
`;

fs.mkdirSync(path.dirname(outPath), { recursive: true });
fs.writeFileSync(outPath, contents, "utf8");
console.log(
  `[generate-runtime-config] Wrote frontend/env-config.js (env=${vercelEnv}, apiConfigured=${Boolean(apiUrl)})`
);
