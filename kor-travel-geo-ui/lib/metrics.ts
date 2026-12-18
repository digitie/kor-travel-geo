import {
  PROMETHEUS_CONTENT_TYPE,
  createAdminUiMetrics,
  normalizeMetricRoute,
  renderPrometheusText
} from "@kor-travel/ui/admin-metrics";
import { createAdminRolesIssueMetrics } from "@/lib/admin-roles-issue-metrics";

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
  if (parts.length === 5 && parts[0] === "admin" && parts[1] === "ops" && parts[2] === "dagster") {
    if (parts[3] === "jobs") return "/admin/ops/dagster/jobs/:jobKey";
    if (parts[3] === "runs") return "/admin/ops/dagster/runs/:runId";
  }
  return null;
}

/** BFF upstream 경로 라벨. 공용 정규화(UUID·ULID·숫자·긴 토큰)에 더해 기존 timeline 접기를 유지한다. */
export function backendRoute(path: string): string {
  if (path.startsWith("/v1/ops/timeline/")) return "/v1/ops/timeline/:id";
  return normalizeMetricRoute(path);
}

export const uiMetrics = createAdminUiMetrics({ prefix: "ktg_ui", webVitalRoute, backendRoute });

/** 세션 역할 형식 오류 보고(`ktg_ui_admin_roles_issues_total{issue}`). 라벨·상한은 `lib/admin-roles-issue-metrics`. */
export const adminRolesIssueMetrics = createAdminRolesIssueMetrics({ prefix: "ktg_ui" });

/** `/api/metrics` scrape. 공용 묶음 뒤에 Geo 고유 지표를 붙인다. 자기 요청도 공용 요청 지표로 센다. */
export function metricsResponse(): Response {
  const startedAt = performance.now();
  let statusCode = 500;
  try {
    const body = uiMetrics.render() + renderPrometheusText(adminRolesIssueMetrics.metrics);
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
