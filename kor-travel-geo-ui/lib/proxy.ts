import { KNOWN_ADMIN_ROLES, type AdminRole, type SessionRole } from "@/lib/roles";

// `idempotency-key`는 운영 콘솔 동작(`POST /v1/ops/actions`)의 멱등 키다(같은 의도의 재시도는 같은 키).
const ALLOWED_FORWARD_HEADERS = new Set(["accept", "content-type", "user-agent", "idempotency-key"]);
// 브라우저 `Origin`은 실시간 채널 ticket 발급에만 넘긴다. API가 허용 목록과 대조하고 ticket을 그 origin에
// 묶는다. 다른 경로에 넘기면 API의 Origin 판정(CSRF 등)이 BFF 뒤에서 뜻하지 않게 바뀔 수 있어 넘기지 않는다.
const ORIGIN_FORWARD_ROUTES = new Set(["POST /v1/ops/live/ticket"]);
// Response headers safe to relay verbatim from the backend to the browser. Deliberately
// excludes content-length/content-encoding/transfer-encoding: the Next.js runtime's fetch
// already transparently decompresses the upstream body before we re-wrap it in a new
// Response, so copying content-encoding would claim a compression the bytes no longer have
// (ERR_CONTENT_DECODING_FAILED in the browser), and content-length for a re-streamed body is
// the runtime's job, not ours to restate.
const ALLOWED_RESPONSE_HEADERS = new Set([
  "content-type",
  "cache-control",
  "retry-after",
  "content-disposition",
  // 운영 콘솔 동작 재생 표시(같은 멱등 키의 저장된 결과)와 HTTP 상관 키.
  "idempotency-replayed",
  "x-request-id"
]);
const KNOWN_ADMIN_ROLE_SET = new Set<string>(KNOWN_ADMIN_ROLES);

const LIVE_E2E_ADMIN_PROXY_ENV = "KTG_LIVE_E2E_ADMIN_PROXY";
const LIVE_E2E_ADMIN_ACTOR_ENV = "KTG_LIVE_E2E_ADMIN_ACTOR";
const LIVE_E2E_ADMIN_ROLES_ENV = "KTG_LIVE_E2E_ADMIN_ROLES";
const ADMIN_PROXY_SECRET_ENV = "KTG_ADMIN_PROXY_SECRET";

export type ProxyRequestInit = RequestInit & { duplex?: "half" };
type Env = Record<string, string | undefined>;

export type LiveE2EAdminIdentity = {
  actor: string;
  roles: readonly SessionRole[];
};

export function buildProxyTarget(
  pathSegments: string[],
  search: string,
  internalBase: string
): URL | null {
  const target = new URL(`/${pathSegments.join("/")}`, internalBase);
  target.search = search;
  return target.pathname.startsWith("/v1/") || target.pathname.startsWith("/v2/")
    ? target
    : null;
}

function isEnabled(value: string | undefined): boolean {
  return value === "1" || value?.toLowerCase() === "true";
}

function parseLiveE2EAdminRoles(raw: string | undefined): AdminRole[] {
  if (!raw) {
    return [];
  }
  const roles = raw
    .split(",")
    .map((role) => role.trim())
    .filter((role): role is AdminRole => KNOWN_ADMIN_ROLE_SET.has(role));
  return [...new Set(roles)];
}

export function liveE2EAdminIdentityFromEnv(
  env: Env = process.env
): LiveE2EAdminIdentity | null {
  if (!isEnabled(env[LIVE_E2E_ADMIN_PROXY_ENV])) {
    return null;
  }
  const actor = (env[LIVE_E2E_ADMIN_ACTOR_ENV] ?? "").trim();
  if (!actor) {
    return null;
  }
  const roles = parseLiveE2EAdminRoles(env[LIVE_E2E_ADMIN_ROLES_ENV]);
  if (roles.length === 0) {
    return null;
  }
  return { actor, roles };
}

/** 이 요청에 브라우저 `Origin`을 넘기는가(실시간 채널 ticket 발급만). */
export function shouldForwardOrigin(method: string, target: URL): boolean {
  return ORIGIN_FORWARD_ROUTES.has(`${method.toUpperCase()} ${target.pathname}`);
}

export function forwardedProxyHeaders(
  source: Headers,
  env: Env = process.env,
  sessionIdentity: LiveE2EAdminIdentity | null = null,
  options: { forwardOrigin?: boolean } = {}
): Headers {
  const headers = new Headers();
  source.forEach((value, key) => {
    if (ALLOWED_FORWARD_HEADERS.has(key.toLowerCase())) {
      headers.set(key, value);
    }
  });
  if (options.forwardOrigin) {
    const origin = source.get("origin");
    if (origin) {
      headers.set("origin", origin);
    }
  }
  const identity = sessionIdentity ?? liveE2EAdminIdentityFromEnv(env);
  if (identity !== null) {
    headers.set("X-KTG-Actor", identity.actor);
    headers.set("X-KTG-Roles", identity.roles.join(","));
    const proxySecret = env[ADMIN_PROXY_SECRET_ENV]?.trim();
    if (proxySecret) {
      headers.set("X-KTG-Admin-Proxy-Secret", proxySecret);
    }
  }
  return headers;
}

export function filteredResponseHeaders(upstream: Headers): Headers {
  const headers = new Headers();
  upstream.forEach((value, key) => {
    if (ALLOWED_RESPONSE_HEADERS.has(key.toLowerCase())) {
      headers.set(key, value);
    }
  });
  if (!headers.has("content-type")) {
    headers.set("content-type", "application/json");
  }
  return headers;
}

export function buildProxyRequestInit(
  method: string,
  headers: Headers,
  body: ReadableStream<Uint8Array> | null,
  signal?: AbortSignal
): ProxyRequestInit {
  const init: ProxyRequestInit = {
    method,
    headers,
    cache: "no-store",
    // Propagate the client's abort to the upstream fetch. Without this, a
    // cancelled/navigated-away request leaks the undici connection (the backend
    // keeps running and the response stream is never drained) — repeated leaks
    // exhaust the pool and later requests stall. (cf. kor-travel-concierge #111)
    signal
  };
  if (method !== "GET" && method !== "HEAD" && body !== null) {
    init.body = body;
    init.duplex = "half";
  }
  return init;
}
