import { NextRequest } from "next/server";
import { adminUsernameFromEnv, requestHasValidSession } from "@/lib/auth";
import { uiMetrics } from "@/lib/metrics";
import {
  buildProxyRequestInit,
  buildProxyTarget,
  filteredResponseHeaders,
  forwardedProxyHeaders,
  shouldForwardOrigin
} from "@/lib/proxy";
import { AdminSessionRolesError, resolveAdminSessionRoles, type SessionRole } from "@/lib/roles";
import { sourceArchiveDispatcherFor } from "@/lib/source-archive-dispatcher";

const INTERNAL_BASE = process.env.KTG_API_INTERNAL_URL ?? "http://localhost:12501";

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const startedAt = performance.now();
  let statusCode = 500;
  const params = await context.params;
  const target = buildProxyTarget(params.path, request.nextUrl.search, INTERNAL_BASE);
  try {
    if (target === null) {
      statusCode = 403;
      return new Response("Forbidden", { status: statusCode });
    }
    if (!(await requestHasValidSession(request))) {
      statusCode = 401;
      return Response.json({ error: "AUTH_REQUIRED" }, { status: statusCode });
    }
    // 세션 역할은 KTG_ADMIN_SESSION_ROLES가 정한다(기본은 destructive_admin 없음). 잘못된 값이면
    // 권한을 추측하지 않고 요청을 막는다(fail-closed).
    let roles: SessionRole[];
    try {
      roles = resolveAdminSessionRoles();
    } catch (error) {
      if (!(error instanceof AdminSessionRolesError)) throw error;
      statusCode = 500;
      return Response.json(
        { error: "ADMIN_SESSION_ROLES_INVALID", message: error.message },
        { status: statusCode }
      );
    }
    const upstreamStartedAt = performance.now();
    // 라벨 정규화(UUID·ULID·숫자·긴 토큰 → :id, timeline 접기)는 지표 기록 때 lib/metrics가 한다.
    const backendRoute = `/${params.path.join("/")}`;
    let upstreamStatusCode = 500;
    try {
      const dispatcher = sourceArchiveDispatcherFor(request.method, params.path);
      const response = await fetch(target, {
        ...buildProxyRequestInit(
          request.method,
          forwardedProxyHeaders(
            request.headers,
            process.env,
            { actor: adminUsernameFromEnv(), roles },
            { forwardOrigin: shouldForwardOrigin(request.method, target) }
          ),
          request.body,
          request.signal
        ),
        ...(dispatcher ? { dispatcher } : {})
      });
      upstreamStatusCode = response.status;
      statusCode = response.status;
      return new Response(response.body, {
        status: response.status,
        headers: filteredResponseHeaders(response.headers)
      });
    } catch (error) {
      // Client aborted (navigation / react-query cancel): request.signal aborts
      // the upstream fetch above, freeing the connection. Surface 499 (client
      // closed request) instead of letting it look like a 500 backend failure.
      if (request.signal.aborted) {
        upstreamStatusCode = 499;
        statusCode = 499;
        return new Response(null, { status: 499 });
      }
      throw error;
    } finally {
      uiMetrics.recordProxyUpstream({
        method: request.method,
        backendRoute,
        statusCode: upstreamStatusCode,
        elapsedSeconds: (performance.now() - upstreamStartedAt) / 1000
      });
    }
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
