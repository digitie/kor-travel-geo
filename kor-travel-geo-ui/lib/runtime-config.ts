import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

const PYTHON_VWORLD_KEY = "KTG_VWORLD_API_KEY";
const UI_VWORLD_KEY = "NEXT_PUBLIC_VWORLD_API_KEY";

type RuntimeEnv = Partial<NodeJS.ProcessEnv>;

export function resolveVWorldApiKey(
  env: RuntimeEnv = process.env,
  cwd?: string
): string {
  return (
    normalizeEnvValue(env[PYTHON_VWORLD_KEY]) ||
    readDotenvKey(PYTHON_VWORLD_KEY, cwd) ||
    normalizeEnvValue(env[UI_VWORLD_KEY]) ||
    readDotenvKey(UI_VWORLD_KEY, cwd)
  );
}

const PYTHON_DAGSTER_URL_KEY = "KTG_DAGSTER_PUBLIC_URL";
const UI_DAGSTER_URL_KEY = "NEXT_PUBLIC_DAGSTER_URL";

// The browser-facing Dagster UI URL (geo-dagster public domain). Resolved the same
// way as the VWorld key so an operator sets it once in the backend .env. A browser must
// never embed `KTG_DAGSTER_URL`: it is an internal service address and is commonly an
// unreachable loopback URL. If no browser-facing URL is configured, DagsterEmbed renders
// its configuration guidance instead. This value is NOT used for backend GraphQL.
export function resolveDagsterPublicUrl(
  env: RuntimeEnv = process.env,
  cwd?: string
): string {
  return (
    normalizeEnvValue(env[PYTHON_DAGSTER_URL_KEY]) ||
    readDotenvKey(PYTHON_DAGSTER_URL_KEY, cwd) ||
    normalizeEnvValue(env[UI_DAGSTER_URL_KEY]) ||
    readDotenvKey(UI_DAGSTER_URL_KEY, cwd)
  );
}

// 브라우저가 실시간 운영 채널(`wss://<API 공개 origin>/v1/ops/live`)에 직접 붙을 API 공개 URL.
// Next route handler는 WebSocket upgrade를 중계하지 못하므로 BFF 대신 API origin에 붙는다(common 설계 §5.1).
// 내부 주소(`KTG_API_INTERNAL_URL`)는 브라우저에 주지 않는다. 값이 없거나 잘못되면 빈 문자열이고, 화면은
// WebSocket 없이 BFF를 거친 polling(`GET /v1/ops/live/events`)으로만 갱신한다.
const PUBLIC_API_URL_KEY = "KTG_PUBLIC_API_URL";
const OPS_LIVE_PATH = "v1/ops/live";

export function resolveOpsLiveUrl(env: RuntimeEnv = process.env, cwd?: string): string {
  const raw = normalizeEnvValue(env[PUBLIC_API_URL_KEY]) || readDotenvKey(PUBLIC_API_URL_KEY, cwd);
  return opsLiveUrlFromPublicApiUrl(raw);
}

/** API 공개 URL(http·https) → 실시간 채널 WebSocket URL. 자격 증명·query·fragment가 있거나 잘못되면 빈 문자열. */
export function opsLiveUrlFromPublicApiUrl(raw: string): string {
  if (!raw) return "";
  let base: URL;
  try {
    base = new URL(raw);
  } catch {
    return "";
  }
  if (!["http:", "https:"].includes(base.protocol) || base.username || base.password || base.search || base.hash) {
    return "";
  }
  if (!base.pathname.endsWith("/")) base.pathname = `${base.pathname}/`;
  const url = new URL(OPS_LIVE_PATH, base);
  url.protocol = base.protocol === "https:" ? "wss:" : "ws:";
  return url.toString();
}

function readDotenvKey(key: string, cwd?: string): string {
  const candidates = cwd
    ? [join(cwd, "..", ".env"), join(cwd, ".env"), join(cwd, ".env.local")]
    : [
        join(/*turbopackIgnore: true*/ process.cwd(), "..", ".env"),
        join(/*turbopackIgnore: true*/ process.cwd(), ".env"),
        join(/*turbopackIgnore: true*/ process.cwd(), ".env.local")
      ];
  for (const path of candidates) {
    if (!existsSync(path)) continue;
    const value = parseDotenvValue(readFileSync(path, "utf8"), key);
    if (value) return value;
  }
  return "";
}

export function parseDotenvValue(contents: string, key: string): string {
  for (const rawLine of contents.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const separator = line.indexOf("=");
    if (separator < 1) continue;
    if (line.slice(0, separator).trim() !== key) continue;
    return normalizeEnvValue(line.slice(separator + 1));
  }
  return "";
}

function normalizeEnvValue(value: string | undefined): string {
  if (!value) return "";
  const trimmed = value.trim();
  if (
    (trimmed.startsWith('"') && trimmed.endsWith('"')) ||
    (trimmed.startsWith("'") && trimmed.endsWith("'"))
  ) {
    return trimmed.slice(1, -1).trim();
  }
  return trimmed;
}
