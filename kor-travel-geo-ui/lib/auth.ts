// 관리 UI 인증 경계. 로그인·로그아웃·비밀번호 변경의 순서와 응답은 @kor-travel/ui/admin-auth, 세션 쿠키는
// admin-session, Origin 판정은 admin-request가 맡는다. 여기에는 Geo 고유 값만 남는다: 환경 변수 이름·audience·쿠키
// 이름, 감사 행 기반 durable 제한, 로그인 뒤 이동 경로 정리.
import type { NextRequest } from "next/server";
import { PasswordMisconfiguredError, type AdminAuthOptions } from "@kor-travel/ui/admin-auth";
import { createPasswordRotation } from "@kor-travel/ui/admin-password-rotation";
import {
  createAdminSession,
  createMemoryRevocationStore,
  type AdminSession,
  type SessionSource
} from "@kor-travel/ui/admin-session";
import {
  createAdminLoginLimit,
  type AdminLoginLimit,
  type LoginLimitDecision
} from "@kor-travel/ui/admin-login-limit";
import { isSameOriginRequest, parseOriginList, type SameOriginOptions } from "@kor-travel/ui/admin-request";
import { createLoginPathSanitizer } from "@kor-travel/ui/navigation";
import { recordAuthEvent } from "@/lib/auth-audit";
import { trustedProxyHops } from "@/lib/request-ip";

export const SESSION_COOKIE_NAME = "ktg_ui_session";
export const SESSION_TTL_SECONDS = 8 * 60 * 60;

const ADMIN_USERNAME_ENV = "KTG_UI_ADMIN_USERNAME";
const ADMIN_PASSWORD_HASH_ENV = "KTG_UI_ADMIN_PASSWORD_HASH";
const SESSION_SECRET_ENV = "KTG_UI_SESSION_SECRET";
const INTERNAL_BASE_ENV = "KTG_API_INTERNAL_URL";
const ADMIN_PROXY_SECRET_ENV = "KTG_ADMIN_PROXY_SECRET";
const PUBLIC_ORIGINS_ENV = "KTG_UI_PUBLIC_ORIGINS";
const AUTH_AUDIT_ACTOR = "ui-auth-rate-limit";
const AUTH_AUDIT_ROLES = "source_file_viewer";
// 이관 전 발급한 쿠키도 그대로 검증되도록 audience·version·쿠키 이름을 바꾸지 않는다.
const SESSION_AUDIENCE = "kor-travel-geo-ui";
const SESSION_VERSION = 1;
const LOGIN_FAILURE_WINDOW = { limit: 5, windowSeconds: 10 * 60 };

type Env = Record<string, string | undefined>;
type HeaderReader = { get(name: string): string | null };
type RequestLike = { headers: HeaderReader; url?: string };

type AuditRow = {
  occurred_at?: string;
  outcome?: string;
  client_ip_hash?: string | null;
  payload_redacted?: {
    reason?: unknown;
  } | null;
};

export function adminUsernameFromEnv(env: Env = process.env): string {
  return (env[ADMIN_USERNAME_ENV] ?? "admin").trim() || "admin";
}

/**
 * 세션 하나를 구성한다. 환경과 시계를 호출마다 주입할 수 있게(시험·Node 재검증) 매번 만든다 — 만드는
 * 비용은 객체 하나다. 폐기 저장소는 `createMemoryRevocationStore({ key })`가 `globalThis`의 같은 Map을
 * 쓰므로 번들 층(route·페이지·proxy)과 호출마다 하나를 공유한다(#513). UI는 단일 컨테이너라 공유
 * 저장소를 두지 않는다 — 재시작하면 폐기 기록이 사라지는 한계는 `lib/session-guard.ts`에 적었다.
 */
function adminSessionFor(env: Env = process.env, now: () => number = Date.now): AdminSession {
  return createAdminSession({
    audience: SESSION_AUDIENCE,
    cookieName: SESSION_COOKIE_NAME,
    secret: env[SESSION_SECRET_ENV],
    ttlSeconds: SESSION_TTL_SECONDS,
    version: SESSION_VERSION,
    expectedSubject: adminUsernameFromEnv(env),
    // 비밀번호를 바꾸면 먼저 발급한 세션이 끝난다. 변경 기능을 켜지 않았거나 바꾼 적이 없으면 null이다.
    validFrom: () => adminPasswordRotation(env).changedAt(),
    // 기존 Geo처럼 앞단 프록시의 x-forwarded-proto를 믿어 Secure를 정한다.
    https: { trustForwardedHeaders: true },
    revocations: createMemoryRevocationStore({ key: SESSION_AUDIENCE, now }),
    now
  });
}

// 저장소를 설정한 뒤에는 파일 손상·누락 시 초기 해시로 돌아가지 않는다.
export function adminPasswordRotation(env: Env = process.env) {
  return createPasswordRotation({
    path: env.KTG_UI_PASSWORD_DB,
    actor: adminUsernameFromEnv(env),
    bootstrapHash: env[ADMIN_PASSWORD_HASH_ENV]?.trim()
  });
}

/** 비밀번호만 확인한다. 저장소를 읽지 못하면 예외이고 로그인은 503이다. 실패 횟수에는 넣지 않는다. */
export async function verifyConfiguredAdminPassword(password: string): Promise<boolean> {
  if (process.env.KTG_UI_PASSWORD_DB === undefined && !process.env[ADMIN_PASSWORD_HASH_ENV]?.trim()) {
    throw new PasswordMisconfiguredError();
  }
  return adminPasswordRotation().verify(password);
}

export async function createSessionCookieValue(
  source: SessionSource = null,
  env: Env = process.env,
  nowMs = Date.now()
): Promise<string> {
  return adminSessionFor(env, () => nowMs).issue(adminUsernameFromEnv(env), source);
}

export async function verifySessionCookieValue(
  value: string | undefined,
  env: Env = process.env,
  nowMs = Date.now(),
  source: SessionSource = null
): Promise<boolean> {
  const result = await adminSessionFor(env, () => nowMs).verify(value, source);
  return result.status === "valid";
}

export function verifySessionCookieValueNow(
  value: string | undefined,
  env: Env = process.env,
  source: SessionSource = null
): Promise<boolean> {
  return verifySessionCookieValue(value, env, Date.now(), source);
}

/**
 * 이 앱이 발급한 유효 쿠키만 폐기 기록에 남긴다. 공용 판정은 서명·만료·계정과 함께 User-Agent
 * 지문도 확인하므로 `source`(그 쿠키를 보낸 요청)를 넘겨야 한다. 결과와 무관하게 호출자는 쿠키를 지운다.
 */
export async function revokeSessionCookieValue(
  value: string | undefined,
  source: SessionSource,
  env: Env = process.env,
  nowMs = Date.now()
): Promise<boolean> {
  return (await adminSessionFor(env, () => nowMs).revoke(value, source)) === "revoked";
}

export async function requestHasValidSession(
  request: NextRequest,
  env: Env = process.env
): Promise<boolean> {
  // misconfigured(비밀 없음)·unavailable(폐기 저장소 오류)도 기존처럼 거절(false)로 다룬다.
  const result = await adminSessionFor(env).verify(
    request.cookies.get(SESSION_COOKIE_NAME)?.value,
    request
  );
  return result.status === "valid";
}

/**
 * 상태를 바꾸는 요청의 CSRF 방어(로그인·로그아웃·BFF). Origin이 없으면 허용(기존 Geo 동작), 요청이 도착한 origin(앞단
 * 프록시의 x-forwarded-proto·host 포함) 또는 `KTG_UI_PUBLIC_ORIGINS`와 같으면 허용한다.
 * `Sec-Fetch-Site: cross-site`는 공용 판정이 항상 거절한다.
 */
export function requestHasSameOrigin(
  request: RequestLike,
  env: Env = process.env,
  { requireOrigin = false }: { requireOrigin?: boolean } = {}
): boolean {
  return isSameOriginRequest(request, { ...originOptions(env), allowMissingOrigin: !requireOrigin });
}

/** 브라우저는 POST에 Origin을 항상 붙인다. 브라우저만 부르는 경로는 `requireOrigin`으로 Origin 없는 요청을 거절한다. */
function originOptions(env: Env = process.env): SameOriginOptions {
  return {
    publicOrigins: parseOriginList(env[PUBLIC_ORIGINS_ENV]),
    allowMissingOrigin: true,
    trustForwardedHeaders: true
  };
}

/** 로그인과 로그아웃이 함께 쓰는 설정. */
export const adminAuthOptions: AdminAuthOptions = {
  session: () => adminSessionFor(),
  username: () => adminUsernameFromEnv(),
  origin: () => originOptions(),
  // 공용 해석은 옛 참·거짓 값도 읽는다. Geo는 정수만 받으므로 판정한 값을 넘긴다.
  trustedProxyHops: () => String(trustedProxyHops()),
  record: recordAuthEvent,
  // 감사 행과 API 로그를 잇는 서버 발급 ID(브라우저 x-request-id는 믿지 않는다).
  requestId: () => crypto.randomUUID()
};

const memoryLoginLimit = createAdminLoginLimit({
  key: SESSION_AUDIENCE,
  client: LOGIN_FAILURE_WINDOW,
  // 접속 주소를 모르면 모두 한 묶음이다. 공용 기본값(1분 20번)보다 좁은 이전 한도를 지킨다.
  shared: LOGIN_FAILURE_WINDOW
});

/**
 * 로그인 실패 제한: 감사 행(재시작해도 남음) 다음에 프로세스 메모리.
 *
 * 감사 행에는 주소 전체의 해시만 있다. 공용 저장소로 연결하면 IPv6는 `/64` 묶음으로 물어 와 해시가 하나도 맞지 않으므로
 * 여기서 주소 전체로 먼저 센다. 감사 행을 읽지 못하면 메모리 제한만 쓴다.
 */
export const loginLimit: AdminLoginLimit = {
  perAccount: false,
  async attempt(clientIp, verify) {
    const recorded = await durableLoginDecision(clientIp, process.env, Date.now());
    if (recorded && !recorded.allowed) {
      return { outcome: "limited", retryAfterSeconds: recorded.retryAfterSeconds };
    }
    return memoryLoginLimit.attempt(clientIp, verify);
  }
};

export async function durableLoginDecision(
  trustedIp: string | null,
  env: Env,
  nowMs: number
): Promise<LoginLimitDecision | null> {
  const rows = await fetchLoginAuditRows(env);
  if (rows === null) {
    return null;
  }
  const nowSeconds = Math.floor(nowMs / 1000);
  const bucketHash = trustedIp === null ? null : await sha256Hex(trustedIp);
  const windowStart = nowSeconds - LOGIN_FAILURE_WINDOW.windowSeconds;
  let lastSuccessAt = 0;
  const failures: number[] = [];

  for (const row of rows) {
    const occurredAt = parseAuditTime(row.occurred_at);
    if (occurredAt === null || occurredAt < windowStart || !sameDurableBucket(row, bucketHash)) {
      continue;
    }
    if (row.outcome === "succeeded") {
      lastSuccessAt = Math.max(lastSuccessAt, occurredAt);
      continue;
    }
    const reason = row.payload_redacted?.reason;
    if (
      (row.outcome === "denied" || row.outcome === "failed") &&
      (reason === "invalid_credentials" || reason === "misconfigured")
    ) {
      failures.push(occurredAt);
    }
  }

  const countedFailures = failures.filter((occurredAt) => occurredAt > lastSuccessAt);
  if (countedFailures.length < LOGIN_FAILURE_WINDOW.limit) {
    return { allowed: true };
  }
  const oldestCountedFailure = Math.min(...countedFailures);
  return {
    allowed: false,
    retryAfterSeconds: Math.max(
      oldestCountedFailure + LOGIN_FAILURE_WINDOW.windowSeconds - nowSeconds,
      1
    )
  };
}

export const sanitizeLocalPath = createLoginPathSanitizer({ decode: true, fallback: "/debug/geocode" });

async function fetchLoginAuditRows(env: Env): Promise<AuditRow[] | null> {
  const internalBase = env[INTERNAL_BASE_ENV]?.trim() || "http://localhost:12501";
  const headers = new Headers({
    "x-ktg-actor": AUTH_AUDIT_ACTOR,
    "x-ktg-roles": AUTH_AUDIT_ROLES
  });
  const proxySecret = env[ADMIN_PROXY_SECRET_ENV]?.trim();
  if (proxySecret) {
    headers.set("x-ktg-admin-proxy-secret", proxySecret);
  }
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 750);
  try {
    const target = new URL("/v1/admin/ops/audit-events", internalBase);
    target.searchParams.set("action", "admin_auth.login");
    target.searchParams.set("limit", "500");
    const response = await fetch(target, {
      cache: "no-store",
      headers,
      signal: controller.signal
    });
    if (!response.ok) {
      return null;
    }
    const rows = await response.json();
    return Array.isArray(rows) ? (rows as AuditRow[]) : null;
  } catch {
    return null;
  } finally {
    clearTimeout(timeout);
  }
}

function sameDurableBucket(row: AuditRow, bucketHash: string | null): boolean {
  return bucketHash === null ? !row.client_ip_hash : row.client_ip_hash === bucketHash;
}

function parseAuditTime(value: string | undefined): number | null {
  if (!value) {
    return null;
  }
  const millis = Date.parse(value);
  return Number.isFinite(millis) ? Math.floor(millis / 1000) : null;
}

async function sha256Hex(value: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return [...new Uint8Array(digest)]
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}
