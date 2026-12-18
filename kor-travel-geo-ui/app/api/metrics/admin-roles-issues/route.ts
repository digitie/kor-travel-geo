import type { NextRequest } from "next/server";
import { SESSION_COOKIE_NAME, requestHasSameOrigin } from "@/lib/auth";
import { adminRolesIssueMetrics, uiMetrics } from "@/lib/metrics";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const ROUTE = "/api/metrics/admin-roles-issues";

/**
 * 관리 화면의 세션 역할 형식 오류 보고. 세션 gate(`proxy.ts` — `/api/metrics` 아래 경로는 공개가 아니다) 뒤에 있다.
 * 브라우저 beacon·fetch는 POST에 Origin을 항상 붙이므로 Origin이 없거나 다르면 403이다(다른 사이트의 페이지가 로그인한
 * 브라우저로 지표를 부풀리지 못하게). 세션 쿠키를 가진 비브라우저 client는 헤더를 마음대로 쓸 수 있으므로 그쪽은
 * 세션별·프로세스별 상한(`lib/admin-roles-issue-metrics`)이 묶는다. 본문은 오류 종류 목록뿐이다.
 */
export async function POST(request: NextRequest) {
  const startedAt = performance.now();
  let statusCode = 403;
  try {
    const session = request.cookies.get(SESSION_COOKIE_NAME)?.value ?? "";
    const response = requestHasSameOrigin(request, process.env, { requireOrigin: true })
      ? await adminRolesIssueMetrics.handleReport(request, session)
      : new Response(null, { status: 403, headers: { "cache-control": "no-store" } });
    statusCode = response.status;
    return response;
  } finally {
    uiMetrics.recordRequest({
      method: "POST",
      route: ROUTE,
      statusCode,
      elapsedSeconds: (performance.now() - startedAt) / 1000
    });
  }
}
