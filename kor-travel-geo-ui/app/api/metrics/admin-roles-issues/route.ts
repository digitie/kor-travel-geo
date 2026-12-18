import type { NextRequest } from "next/server";
import { requestHasSameOrigin } from "@/lib/auth";
import { adminRolesIssueMetrics, uiMetrics } from "@/lib/metrics";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const ROUTE = "/api/metrics/admin-roles-issues";

/**
 * 관리 화면의 세션 역할 형식 오류 보고. 세션 gate(`proxy.ts` — `/api/metrics` 아래 경로는 공개가 아니다) 뒤에 있고,
 * 다른 사이트가 지표를 부풀리지 못하게 로그인·로그아웃과 같은 Origin 판정을 거친다. 본문은 오류 종류 목록뿐이다.
 */
export async function POST(request: NextRequest) {
  const startedAt = performance.now();
  let statusCode = 403;
  try {
    const response = requestHasSameOrigin(request)
      ? await adminRolesIssueMetrics.handleReport(request)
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
