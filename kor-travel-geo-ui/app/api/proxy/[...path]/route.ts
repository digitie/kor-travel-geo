import { NextRequest } from "next/server";
import { createBffHandler, type BffRoute, type BffUpstreamEvent } from "@kor-travel/ui/admin-bff";
import { isStateChangingMethod } from "@kor-travel/ui/admin-request";
import { adminUsernameFromEnv, requestHasSameOrigin, requestHasValidSession } from "@/lib/auth";
import { uiMetrics } from "@/lib/metrics";
import {
  ALLOWED_FORWARD_HEADERS,
  ALLOWED_RESPONSE_HEADERS,
  PROXY_ALLOW_PREFIXES,
  proxyIdentityHeaders,
  shouldForwardOrigin
} from "@/lib/proxy";
import { AdminSessionRolesError, resolveAdminSessionRoles, type SessionRole } from "@/lib/roles";
import {
  SOURCE_ARCHIVE_TIMEOUT_MS,
  isSourceArchiveOperation,
  sourceArchiveDispatcherFor
} from "@/lib/source-archive-dispatcher";

const INTERNAL_BASE = process.env.KTG_API_INTERNAL_URL ?? "http://localhost:12501";
// 브라우저가 이 handler에 닿는 경로. 내부 API의 리디렉션(FastAPI 끝 슬래시 307 등)은 이 접두를 붙인
// same-origin 위치로만 전달한다.
const PUBLIC_PATH_PREFIX = "/api/proxy";
// 일반 경로의 응답 헤더 상한. Node fetch 기본 headersTimeout(300초)보다 조금 짧게 두어 시간 초과를
// 연결 실패(502)가 아니라 504로 돌려준다.
const DEFAULT_TIMEOUT_MS = 295_000;
// 응답을 받지 못한 upstream 호출을 지표에 남길 때 쓰는 상태(handler가 돌려주는 상태와 같다).
const UPSTREAM_FAILURE_STATUS: Record<BffUpstreamEvent["outcome"], number> = {
  response: 500,
  aborted: 499,
  timeout: 504,
  unavailable: 502
};

function internalPathname(request: Request): string {
  const pathname = new URL(request.url).pathname;
  return pathname.startsWith(`${PUBLIC_PATH_PREFIX}/`)
    ? pathname.slice(PUBLIC_PATH_PREFIX.length)
    : pathname;
}

async function authorize(request: Request) {
  // 상태를 바꾸는 요청은 로그인·로그아웃과 같은 기준으로 요청 출처부터 확인한다.
  if (isStateChangingMethod(request.method) && !requestHasSameOrigin(request)) {
    return Response.json({ error: "INVALID_ORIGIN" }, { status: 403 });
  }
  if (!(await requestHasValidSession(request as NextRequest))) {
    return Response.json({ error: "AUTH_REQUIRED" }, { status: 401 });
  }
  // 세션 역할은 KTG_ADMIN_SESSION_ROLES가 정한다(기본은 destructive_admin 없음). 잘못된 값이면
  // 권한을 추측하지 않고 요청을 막는다(fail-closed).
  let roles: SessionRole[];
  try {
    roles = resolveAdminSessionRoles();
  } catch (error) {
    if (!(error instanceof AdminSessionRolesError)) throw error;
    return Response.json(
      { error: "ADMIN_SESSION_ROLES_INVALID", message: error.message },
      { status: 500 }
    );
  }
  return {
    headers: proxyIdentityHeaders(
      request.headers,
      process.env,
      { actor: adminUsernameFromEnv(), roles },
      { forwardOrigin: shouldForwardOrigin(request.method, internalPathname(request)) }
    )
  };
}

const handle = createBffHandler({
  internalBase: INTERNAL_BASE,
  allowPrefixes: PROXY_ALLOW_PREFIXES,
  // 허용 밖 경로는 권한 거부로 표현한다(기존 Geo BFF 의미).
  targetRejectedStatus: 403,
  authorize,
  requestHeaders: ALLOWED_FORWARD_HEADERS,
  responseHeaders: ALLOWED_RESPONSE_HEADERS,
  allowRedirects: true,
  publicPathPrefix: PUBLIC_PATH_PREFIX,
  // 장시간 원천 작업만 30분, 나머지는 기본 상한.
  timeoutMs: ({ method, pathname }: BffRoute) =>
    isSourceArchiveOperation(method, pathname) ? SOURCE_ARCHIVE_TIMEOUT_MS : DEFAULT_TIMEOUT_MS,
  dispatchInit: ({ method, pathname }: BffRoute) => {
    const dispatcher = sourceArchiveDispatcherFor(method, pathname);
    return dispatcher ? { dispatcher } : undefined;
  },
  // 라벨 정규화(UUID·ULID·숫자·긴 토큰 → :id, timeline 접기)는 지표 기록 때 lib/metrics가 한다.
  onUpstream: (event) => {
    uiMetrics.recordProxyUpstream({
      method: event.method,
      backendRoute: event.pathname,
      statusCode: event.status ?? UPSTREAM_FAILURE_STATUS[event.outcome],
      elapsedSeconds: event.durationMs / 1000
    });
  }
});

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const startedAt = performance.now();
  let statusCode = 500;
  try {
    const { path } = await context.params;
    const response = await handle(request, path);
    statusCode = response.status;
    if (response.body !== null && !response.headers.has("content-type")) {
      // 기존 Geo BFF 의미: 내부 API가 content-type을 주지 않으면 JSON으로 본다.
      response.headers.set("content-type", "application/json");
    }
    return response;
  } finally {
    uiMetrics.recordRequest({
      method: request.method,
      route: "/api/proxy/[...path]",
      statusCode,
      elapsedSeconds: (performance.now() - startedAt) / 1000
    });
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
