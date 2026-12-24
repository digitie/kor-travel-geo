// 관리 UI 인증 경계. 로그인·로그아웃·비밀번호 변경의 순서와 응답은 @kor-travel/ui/admin-auth, 계정은 admin-accounts, 세션
// 쿠키는 admin-session, Origin 판정은 admin-request가 맡는다. 여기에는 Geo 고유 값만 남는다: 환경 변수 이름·audience·쿠키
// 이름, 로그인 뒤 이동 경로 정리.
import { createAdminAccounts } from "@kor-travel/ui/admin-accounts";
import type { AdminAuthOptions } from "@kor-travel/ui/admin-auth";
import {
  createAdminSession,
  createMemoryRevocationStore,
  type AdminSession,
  type SessionRequest,
  type SessionVerification
} from "@kor-travel/ui/admin-session";
import { createAdminLoginLimit } from "@kor-travel/ui/admin-login-limit";
import { isSameOriginRequest, parseOriginList, type SameOriginOptions } from "@kor-travel/ui/admin-request";
import { createLoginPathSanitizer } from "@kor-travel/ui/navigation";
import { recordAuthEvent } from "@/lib/auth-audit";
import { trustedProxyHops } from "@/lib/request-ip";

export const SESSION_COOKIE_NAME = "ktg_ui_session";
export const SESSION_TTL_SECONDS = 8 * 60 * 60;

const ADMIN_USERNAME_ENV = "KTG_UI_ADMIN_USERNAME";
const ADMIN_PASSWORD_HASH_ENV = "KTG_UI_ADMIN_PASSWORD_HASH";
const PASSWORD_STORE_ENV = "KTG_UI_PASSWORD_DB";
const SESSION_SECRET_ENV = "KTG_UI_SESSION_SECRET";
const PUBLIC_ORIGINS_ENV = "KTG_UI_PUBLIC_ORIGINS";
// 이관 전 발급한 쿠키도 그대로 검증되도록 audience·version·쿠키 이름을 바꾸지 않는다.
const SESSION_AUDIENCE = "kor-travel-geo-ui";
const SESSION_VERSION = 1;

type Env = Record<string, string | undefined>;
type RequestLike = { headers: { get(name: string): string | null }; url?: string };

/** 첫 계정의 이름. 다른 계정은 비밀번호 저장소에만 있다. */
export function adminUsernameFromEnv(env: Env = process.env): string {
  return (env[ADMIN_USERNAME_ENV] ?? "admin").trim() || "admin";
}

/**
 * 관리자 계정. 첫 계정의 비밀번호는 이전 버전이 두던 자리에 그대로 있다. 파일은 부를 때마다 열고 닫는다. 저장소를
 * 설정한 뒤에는 파일이 없거나 손상되어도 초기 해시로 돌아가지 않는다.
 */
export function adminAccounts(env: Env = process.env) {
  return createAdminAccounts({
    path: env[PASSWORD_STORE_ENV],
    username: adminUsernameFromEnv(env),
    bootstrapHash: env[ADMIN_PASSWORD_HASH_ENV]?.trim()
  });
}

/**
 * 세션 하나를 구성한다. 환경과 시계를 호출마다 주입할 수 있게(시험·Node 재검증) 매번 만든다 — 만드는
 * 비용은 객체 하나다. 폐기 저장소는 `createMemoryRevocationStore({ key })`가 `globalThis`의 같은 Map을
 * 쓰므로 번들 층(route·페이지·proxy)과 호출마다 하나를 공유한다(#513). UI는 단일 컨테이너라 공유
 * 저장소를 두지 않는다 — 재시작하면 폐기 기록이 사라지는 한계는 `lib/session-guard.ts`에 적었다.
 */
export function createGeoSession(env: Env = process.env, now: () => number = Date.now): AdminSession {
  const { validFrom, passwordChangeRequired } = adminAccounts(env).session;
  return createAdminSession({
    audience: SESSION_AUDIENCE,
    cookieName: SESSION_COOKIE_NAME,
    secret: env[SESSION_SECRET_ENV],
    ttlSeconds: SESSION_TTL_SECONDS,
    version: SESSION_VERSION,
    // 비밀번호를 바꾸거나 계정을 멈추면 먼저 발급한 세션이 끝난다.
    validFrom,
    passwordChangeRequired,
    // 기존 Geo처럼 앞단 프록시의 x-forwarded-proto를 믿어 Secure를 정한다.
    https: { trustForwardedHeaders: true },
    revocations: createMemoryRevocationStore({ key: SESSION_AUDIENCE, now }),
    now
  });
}

export type AdminDenial = Exclude<SessionVerification["status"], "valid">;
export type AdminRequest =
  | { status: "valid"; actor: string; roles: readonly string[] }
  | { status: AdminDenial };

/** 로그인한 계정의 이름과 권한. 권한은 요청마다 저장소에서 읽는다. */
export async function requestAdmin(request: SessionRequest, env: Env = process.env): Promise<AdminRequest> {
  const session = createGeoSession(env);
  // 쿠키가 없으면 비밀과 저장소를 확인할 것도 없다.
  if (!session.readCookie(request)) return { status: "invalid" };
  const verified = await session.verifyRequest(request);
  if (verified.status !== "valid") return { status: verified.status };
  try {
    const account = adminAccounts(env).current(verified.subject);
    return account ? { status: "valid", actor: account.username, roles: account.roles } : { status: "invalid" };
  } catch {
    return { status: "unavailable" };
  }
}

/** 로그인하지 않았거나 확인하지 못한 요청의 응답. BFF와 API route가 함께 쓴다. */
export function adminDenied(status: AdminDenial): Response {
  const headers = { "cache-control": "no-store" };
  if (status === "invalid") return Response.json({ error: "AUTH_REQUIRED" }, { status: 401, headers });
  if (status === "password_change") {
    return Response.json({ error: "PASSWORD_CHANGE_REQUIRED" }, { status: 403, headers });
  }
  return Response.json({ error: "AUTH_UNAVAILABLE" }, { status: 503, headers: { ...headers, "retry-after": "1" } });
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

/** 로그인, 로그아웃, 비밀번호, 계정 route와 화면 진입 검사(proxy)가 함께 쓰는 설정. */
export const adminAuthOptions: AdminAuthOptions = {
  session: () => createGeoSession(),
  username: (attempted) => adminAccounts().login.username(attempted),
  origin: () => originOptions(),
  // 공용 해석은 옛 참·거짓 값도 읽는다. Geo는 정수만 받으므로 판정한 값을 넘긴다.
  trustedProxyHops: () => String(trustedProxyHops()),
  record: recordAuthEvent,
  // 감사 행과 API 로그를 잇는 서버 발급 ID(브라우저 x-request-id는 믿지 않는다).
  requestId: () => crypto.randomUUID()
};

/** 로그인 실패 제한. 계정별로 센다. 로그인과 계정 관리의 비밀번호 확인이 함께 쓴다. */
export const loginLimit = createAdminLoginLimit({ key: SESSION_AUDIENCE, perAccount: true });

export const sanitizeLocalPath = createLoginPathSanitizer({ decode: true, fallback: "/debug/geocode" });
