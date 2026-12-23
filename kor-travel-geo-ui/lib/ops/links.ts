import { isValidRequestId } from "@kor-travel/ui/ops";

/**
 * 운영 콘솔 경로(common 설계 §3.1 IA를 geo `/admin` 접두에 맞춤). 화면 간 교차 링크는 이 빌더로만 만든다.
 * 식별자는 경로 조각으로 인코딩한다(`job_key`는 `<code_location>:<job_name>`이라 `:`를 포함한다).
 */
export const OPS_PATHS = {
  overview: "/admin/ops",
  dagster: "/admin/ops/dagster",
  failures: "/admin/ops/failures",
  schedules: "/admin/ops/schedules",
  resources: "/admin/ops/resources",
  calls: "/admin/ops/calls",
  logs: "/admin/ops/logs",
  datasets: "/admin/ops/datasets",
  history: "/admin/ops/x/history"
} as const;

/** 상세와 부하 화면의 경로도 함께 넘겨야 해서 `OPS_PATHS`와 따로 둔다. */
export const OPS_COLLECTION_LINKS = {
  list: "/admin/ops/collections",
  load: "/admin/ops/collections/load",
  detail: (schedule: string) => `/admin/ops/collections/${encodeURIComponent(schedule)}`
} as const;

export function opsRequestHref(requestId: string): string | null {
  if (!isValidRequestId(requestId)) return null;
  return `${OPS_PATHS.logs}?request_id=${encodeURIComponent(requestId)}`;
}

export function opsJobHref(jobKey: string): string {
  return `${OPS_PATHS.dagster}/jobs/${encodeURIComponent(jobKey)}`;
}

export function opsRunHref(runId: string): string {
  return `${OPS_PATHS.dagster}/runs/${encodeURIComponent(runId)}`;
}

/** 실패 서명 상세(실패 알림 화면에서 그 서명을 펼친다). */
export function opsSignatureHref(signature: string): string {
  return `${OPS_PATHS.failures}?signature=${encodeURIComponent(signature)}`;
}
