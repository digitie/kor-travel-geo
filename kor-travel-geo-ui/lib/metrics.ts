import {
  PROMETHEUS_CONTENT_TYPE,
  createAdminRolesIssueMetrics,
  createAdminUiMetrics,
  normalizeMetricRoute
} from "@kor-travel/ui/admin-metrics";
import { createHash } from "node:crypto";
import { parseCookieHeader } from "@kor-travel/ui/admin-session";
import { SESSION_COOKIE_NAME, requestHasSameOrigin, verifySessionCookieValueNow } from "@/lib/auth";

// 지표 저장·렌더·beacon 검사는 @kor-travel/ui/admin-metrics(원천: 이 파일)가 맡는다.
// 여기에는 Geo 고유 값만 둔다: 지표 접두어(ktg_ui — 기존 지표 이름 유지)와 Web Vitals 경로 허용 목록.
const WEB_VITAL_STATIC_ROUTES = new Set([
  "/admin",
  "/admin/backups",
  "/admin/cache",
  "/admin/consistency",
  "/admin/files",
  "/admin/load",
  "/admin/ops",
  "/admin/ops/collections",
  "/admin/ops/collections/load",
  "/admin/ops/dagster",
  "/admin/ops/datasets",
  "/admin/ops/resources",
  "/admin/ops/calls",
  "/admin/ops/logs",
  "/admin/ops/failures",
  "/admin/ops/schedules",
  "/admin/ops/x/history",
  "/admin/settings",
  "/admin/source-files",
  "/admin/tables",
  "/debug/explain",
  "/debug/geocode",
  "/debug/normalize",
  "/debug/reverse"
]);

/**
 * 정규화된 브라우저 경로를 Web Vitals 라벨로 접는다. 알려진 화면이 아니면 null(→ `/other`).
 * job key는 `:id`로 접히지 않으므로 동적 경로를 여기서 직접 접는다.
 */
export function webVitalRoute(normalizedPath: string): string | null {
  if (WEB_VITAL_STATIC_ROUTES.has(normalizedPath)) return normalizedPath;
  const parts = normalizedPath.split("/").filter(Boolean);
  if (parts.length === 3 && parts[0] === "admin" && parts[1] === "consistency") {
    return "/admin/consistency/:id";
  }
  if (parts.length === 4 && parts[0] === "admin" && parts[1] === "ops" && parts[2] === "collections") {
    return "/admin/ops/collections/:schedule";
  }
  if (parts.length === 5 && parts[0] === "admin" && parts[1] === "ops" && parts[2] === "dagster") {
    if (parts[3] === "jobs") return "/admin/ops/dagster/jobs/:jobKey";
    if (parts[3] === "runs") return "/admin/ops/dagster/runs/:runId";
  }
  return null;
}

/** BFF upstream 경로 라벨. 공용 정규화(UUID·ULID·숫자·긴 토큰)에 더해 기존 timeline 접기를 유지한다. */
export function backendRoute(path: string): string {
  if (path.startsWith("/v1/ops/timeline/")) return "/v1/ops/timeline/:id";
  // 일정 이름은 주소에 그대로 오므로 접는다. 고정 경로 둘은 남긴다.
  const collection = /^\/v1\/ops\/collections\/(?!(?:timeline|live)$)[^/]+(\/preview)?$/.exec(path);
  if (collection) return `/v1/ops/collections/:schedule${collection[1] ?? ""}`;
  return normalizeMetricRoute(path);
}

export const uiMetrics = createAdminUiMetrics({ prefix: "ktg_ui", webVitalRoute, backendRoute });

export const adminRolesIssueMetrics = createAdminRolesIssueMetrics({
  prefix: "ktg_ui",
  isAllowedOrigin: (request) => requestHasSameOrigin(request, process.env, { requireOrigin: true }),
  async getSessionKey(request) {
    const cookie = parseCookieHeader(request.headers.get("cookie"), SESSION_COOKIE_NAME);
    if (!cookie || !(await verifySessionCookieValueNow(cookie, process.env, request))) return null;
    return createHash("sha256").update(cookie).digest("base64url").slice(0, 22);
  },
  recordRequest: uiMetrics.recordRequest
});

/** `/api/metrics` scrape. 공용 묶음 뒤에 Geo 고유 지표를 붙인다. 자기 요청도 공용 요청 지표로 센다. */
export function metricsResponse(): Response {
  const startedAt = performance.now();
  let statusCode = 500;
  try {
    const body = uiMetrics.render() + adminRolesIssueMetrics.render();
    const response = new Response(body, {
      headers: { "content-type": PROMETHEUS_CONTENT_TYPE, "cache-control": "no-store" }
    });
    statusCode = response.status;
    return response;
  } finally {
    uiMetrics.recordRequest({
      method: "GET",
      route: "/api/metrics",
      statusCode,
      elapsedSeconds: (performance.now() - startedAt) / 1000
    });
  }
}
