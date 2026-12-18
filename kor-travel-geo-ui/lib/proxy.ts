import {
  buildBffTarget,
  filterBffResponseHeaders,
  forwardBffRequestHeaders
} from "@kor-travel/ui/admin-bff";
import { KNOWN_ADMIN_ROLES, type AdminRole, type SessionRole } from "@/lib/roles";

// BFF route(`app/api/proxy/[...path]`)는 공용 `createBffHandler`(@kor-travel/ui/admin-bff)로 돈다. 이 파일은
// Geo 고유 설정 — 허용 경로·전달 헤더 목록, 행위자·역할·내부 비밀 헤더, Origin 선택 전달 — 만 둔다.

// `idempotency-key`는 운영 콘솔 동작(`POST /v1/ops/actions`)의 멱등 키다(같은 의도의 재시도는 같은 키).
export const ALLOWED_FORWARD_HEADERS: readonly string[] = ["accept", "content-type", "user-agent", "idempotency-key"];
// 브라우저 `Origin`은 실시간 채널 ticket 발급에만 넘긴다. API가 허용 목록과 대조하고 ticket을 그 origin에
// 묶는다. 다른 경로에 넘기면 API의 Origin 판정(CSRF 등)이 BFF 뒤에서 뜻하지 않게 바뀔 수 있어 넘기지 않는다.
const ORIGIN_FORWARD_ROUTES = new Set(["POST /v1/ops/live/ticket"]);
// Response headers safe to relay verbatim from the backend to the browser. Deliberately
// excludes content-length/content-encoding/transfer-encoding: the Next.js runtime's fetch
// already transparently decompresses the upstream body before we re-wrap it in a new
// Response, so copying content-encoding would claim a compression the bytes no longer have
// (ERR_CONTENT_DECODING_FAILED in the browser), and content-length for a re-streamed body is
// the runtime's job, not ours to restate.
export const ALLOWED_RESPONSE_HEADERS: readonly string[] = [
  "content-type",
  "cache-control",
  "retry-after",
  "content-disposition",
  // 운영 콘솔 동작 재생 표시(같은 멱등 키의 저장된 결과)와 HTTP 상관 키.
  "idempotency-replayed",
  "x-request-id"
];
const KNOWN_ADMIN_ROLE_SET = new Set<string>(KNOWN_ADMIN_ROLES);

const LIVE_E2E_ADMIN_PROXY_ENV = "KTG_LIVE_E2E_ADMIN_PROXY";
const LIVE_E2E_ADMIN_ACTOR_ENV = "KTG_LIVE_E2E_ADMIN_ACTOR";
const LIVE_E2E_ADMIN_ROLES_ENV = "KTG_LIVE_E2E_ADMIN_ROLES";
const ADMIN_PROXY_SECRET_ENV = "KTG_ADMIN_PROXY_SECRET";

/** BFF가 내부 API로 보내는 경로 접두. */
export const PROXY_ALLOW_PREFIXES: readonly string[] = ["/v1/", "/v2/"];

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
  try {
    // segment의 `/`·`\`·`.`·`..`·제어 문자와 /v1/·/v2/ 밖 경로는 공용 검증이 거절한다.
    return buildBffTarget(pathSegments, search, internalBase, { allowPrefixes: PROXY_ALLOW_PREFIXES });
  } catch {
    return null;
  }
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

/** 이 요청에 브라우저 `Origin`을 넘기는가(실시간 채널 ticket 발급만). `pathname`은 내부 API 경로다. */
export function shouldForwardOrigin(method: string, pathname: string): boolean {
  return ORIGIN_FORWARD_ROUTES.has(`${method.toUpperCase()} ${pathname}`);
}

/**
 * 내부 요청에 서버가 새로 붙이는 헤더(브라우저 값은 허용 목록 복사에서 이미 버려진다): 선택 Origin,
 * 행위자·역할, 운영 admin proxy 비밀. `createBffHandler`의 `authorize` 결과 `headers`로 쓴다.
 */
export function proxyIdentityHeaders(
  source: Headers,
  env: Env = process.env,
  sessionIdentity: LiveE2EAdminIdentity | null = null,
  options: { forwardOrigin?: boolean } = {}
): Record<string, string> {
  const headers: Record<string, string> = {};
  if (options.forwardOrigin) {
    const origin = source.get("origin");
    if (origin) {
      headers.origin = origin;
    }
  }
  const identity = sessionIdentity ?? liveE2EAdminIdentityFromEnv(env);
  if (identity !== null) {
    headers["X-KTG-Actor"] = identity.actor;
    headers["X-KTG-Roles"] = identity.roles.join(",");
    const proxySecret = env[ADMIN_PROXY_SECRET_ENV]?.trim();
    if (proxySecret) {
      headers["X-KTG-Admin-Proxy-Secret"] = proxySecret;
    }
  }
  return headers;
}

export function forwardedProxyHeaders(
  source: Headers,
  env: Env = process.env,
  sessionIdentity: LiveE2EAdminIdentity | null = null,
  options: { forwardOrigin?: boolean } = {}
): Headers {
  return forwardBffRequestHeaders(source, {
    allow: ALLOWED_FORWARD_HEADERS,
    set: proxyIdentityHeaders(source, env, sessionIdentity, options)
  });
}

export function filteredResponseHeaders(upstream: Headers): Headers {
  const headers = filterBffResponseHeaders(upstream, { allow: ALLOWED_RESPONSE_HEADERS });
  if (!headers.has("content-type")) {
    headers.set("content-type", "application/json");
  }
  return headers;
}
