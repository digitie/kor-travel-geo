export const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "/api/proxy";

// 공개 API 키는 발급 직후 현재 탭의 디버그 요청에만 적용한다. localStorage에 남기면
// 동일 origin의 XSS가 키를 읽을 수 있으므로, 새로고침/새 탭에는 의도적으로 유지하지 않는다.
let activePublicApiKey = "";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }

  /** message(=raw 응답 본문)가 JSON이면 파싱해 반환하고, 아니면 null. */
  get body(): unknown {
    try {
      return JSON.parse(this.message) as unknown;
    } catch {
      return null;
    }
  }

  /** 백엔드 관례인 `{"detail": ...}` 본문에서 detail만 추출한다 (없으면 null). */
  get detail(): unknown {
    const body = this.body;
    if (body && typeof body === "object" && "detail" in body) {
      return (body as { detail: unknown }).detail;
    }
    return null;
  }
}

/** 백엔드 오류 envelope에서 뽑은 공통 필드. */
export type ApiErrorFields = {
  code?: string;
  message: string;
  hint?: string;
  field?: string;
};

// 도메인 오류 코드(docs/api-reference/library/error-codes.md)와 VWorld 호환 코드의 한국어 설명.
const API_ERROR_LABELS: Record<string, string> = {
  E0100: "잘못된 입력",
  E0101: "잘못된 주소",
  E0102: "잘못된 좌표",
  E0200: "요청 한도 초과",
  E0401: "API 키 인증 실패",
  E0403: "접근 제한",
  E0404: "찾을 수 없음",
  E0409: "동시 실행 충돌",
  E0500: "DB 오류",
  E0501: "외부 API 오류",
  E0502: "적재 오류",
  E0503: "설정 오류",
  E0504: "DB 쿼리 시간 초과",
  INVALID_KEY: "API 키 인증 실패",
  INVALID_RANGE: "허용 범위를 벗어난 값",
  INVALID_TYPE: "잘못된 요청 형식",
  PARAM_REQUIRED: "필수 파라미터 누락",
  OVER_REQUEST_LIMIT: "요청 한도 초과",
  SYSTEM_ERROR: "시스템 오류",
  UNKNOWN_ERROR: "알 수 없는 오류"
};

function asRecord(value: unknown): Record<string, unknown> | null {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function optionalString(value: unknown): string | undefined {
  return typeof value === "string" && value ? value : undefined;
}

/**
 * 백엔드 오류 envelope를 공통 필드로 정규화한다(해당 모양이 아니면 null).
 * - v2(ADR-060): `{status:"ERROR", query_id, error:{code, message, hint?, field?}}`
 * - v1 비 VWorld·admin·GeoIP gate: `{response:{status:"ERROR", errorCode, errorMessage, hint?}}`
 * - v1 VWorld 호환: `{response:{status:"ERROR", error:{level, code, text}}}`
 */
export function parseApiErrorEnvelope(body: unknown): ApiErrorFields | null {
  const record = asRecord(body);
  if (!record) return null;
  const v2 = asRecord(record.error);
  if (record.status === "ERROR" && v2 && typeof v2.message === "string") {
    return {
      code: optionalString(v2.code),
      message: v2.message,
      hint: optionalString(v2.hint),
      field: optionalString(v2.field)
    };
  }
  const response = asRecord(record.response);
  if (!response || response.status !== "ERROR") return null;
  if (typeof response.errorMessage === "string") {
    return {
      code: optionalString(response.errorCode),
      message: response.errorMessage,
      hint: optionalString(response.hint)
    };
  }
  const vworld = asRecord(response.error);
  if (vworld && typeof vworld.text === "string") {
    return { code: optionalString(vworld.code), message: vworld.text };
  }
  return null;
}

/** 구조화 오류를 `라벨 [코드]: 메시지 (필드: …) — 힌트: …` 한 줄로 만든다. */
export function formatApiError(fields: ApiErrorFields): string {
  const label = (fields.code && API_ERROR_LABELS[fields.code]) || "API 오류";
  let text = `${fields.code ? `${label} [${fields.code}]` : label}: ${fields.message}`;
  if (fields.field) text += ` (필드: ${fields.field})`;
  if (fields.hint) text += ` — 힌트: ${fields.hint}`;
  return text;
}

/**
 * 오류를 사용자에게 보여줄 한 줄 문자열로 정리한다. ApiError는 raw JSON 본문 대신
 * v1/v2 오류 envelope의 코드·메시지·힌트를 우선 노출하고, 그 밖에는 detail/error/message
 * 필드를 노출한다.
 */
export function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const body = error.body;
    const envelope = parseApiErrorEnvelope(body);
    if (envelope) return formatApiError(envelope);
    if (body && typeof body === "object") {
      const record = body as Record<string, unknown>;
      const candidate = record.detail ?? record.error ?? record.message;
      if (typeof candidate === "string" && candidate) return candidate;
      if (candidate != null) return JSON.stringify(candidate);
    }
    return error.message;
  }
  if (error instanceof Error) return error.message;
  return String(error);
}

/**
 * 디버그 화면 응답 패널용 오류 결과. 읽기 쉬운 한 줄 요약(`error`)과 함께 HTTP status와
 * 원본 응답 본문을 남겨 envelope 전체를 그대로 확인할 수 있게 한다.
 */
export function apiErrorResult(error: unknown): {
  error: string;
  status?: number;
  response?: unknown;
} {
  if (error instanceof ApiError) {
    return {
      error: getErrorMessage(error),
      status: error.status,
      response: error.body ?? error.message
    };
  }
  return { error: getErrorMessage(error) };
}

/** 디버그 결과 객체의 `error` 요약 문자열(없으면 null). */
export function resultErrorMessage(result: unknown): string | null {
  const error = asRecord(result)?.error;
  return typeof error === "string" && error ? error : null;
}

export function backendPath(path: string): string {
  const trimmed = path.startsWith("/") ? path : `/${path}`;
  return trimmed.startsWith("/v1") || trimmed.startsWith("/v2") ? trimmed : `/v1${trimmed}`;
}

export async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${backendPath(path)}`, {
    ...init,
    headers: {
      "content-type": "application/json",
      ...(init?.headers ?? {})
    }
  });
  if (!response.ok) {
    // An expired/revoked session surfaces as 401 {"error":"AUTH_REQUIRED"} from the BFF proxy.
    // For an already-loaded SPA page, send the user to /login (preserving the return path)
    // instead of rendering the raw error string; guard against a redirect loop on /login itself.
    if (
      response.status === 401 &&
      typeof window !== "undefined" &&
      window.location.pathname !== "/login"
    ) {
      const next = encodeURIComponent(window.location.pathname + window.location.search);
      // 인증 컨텍스트와 클라이언트 캐시를 폐기하려 전체 문서를 새로 연다.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign(`/login?next=${next}`);
    }
    const text = await response.text();
    throw new ApiError(response.status, text || `${response.status} ${response.statusText}`);
  }
  return (await response.json()) as T;
}

export async function postJson<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  return requestJson<T>(path, {
    method: "POST",
    body: JSON.stringify(body),
    signal
  });
}

export async function postPublicJson<T>(
  path: string,
  body: unknown,
  fallbackApiKey = "",
  signal?: AbortSignal
): Promise<T> {
  return postJson<T>(pathWithPublicApiKey(path, fallbackApiKey), body, signal);
}

export async function patchJson<T>(path: string, body: unknown): Promise<T> {
  return requestJson<T>(path, {
    method: "PATCH",
    body: JSON.stringify(body)
  });
}

export async function deleteJson<T>(path: string): Promise<T> {
  return requestJson<T>(path, { method: "DELETE" });
}

export function savePublicApiKeyForRequests(apiKey: string): void {
  activePublicApiKey = apiKey.trim();
}

export function clearPublicApiKeyForRequestsByHint(keyHint: string): void {
  if (activePublicApiKey.endsWith(keyHint)) {
    activePublicApiKey = "";
  }
}

function pathWithPublicApiKey(path: string, fallbackApiKey: string): string {
  const apiKey = publicApiKeyForRequests() || fallbackApiKey.trim();
  if (!apiKey) {
    return path;
  }
  const [pathname, search = ""] = path.split("?", 2);
  const params = new URLSearchParams(search);
  params.set("key", apiKey);
  const query = params.toString();
  return query ? `${pathname}?${query}` : pathname;
}

function publicApiKeyForRequests(): string {
  return activePublicApiKey;
}

export type LoadJobStatus = {
  job_id: string;
  kind: string;
  state: "queued" | "running" | "done" | "failed" | "cancelled";
  load_batch_id?: string | null;
  parent_job_id?: string | null;
  progress: number;
  current_stage?: string | null;
  source_yyyymm?: string | null;
  source_set?: Record<string, unknown> | null;
  started_at?: string | null;
  finished_at?: string | null;
  heartbeat_at?: string | null;
  error_message?: string | null;
  log_tail?: string[];
  payload_summary?: Record<string, unknown> | null;
};

export type SourceKind =
  | "juso"
  | "parcel_link"
  | "locsum"
  | "navi"
  | "shp"
  | "roadaddr_entrance"
  | "sppn_makarea"
  | "pobox"
  | "bulk";

export type UploadStorageKind = "local" | "rustfs";

// SourceCandidate / SourceSetDiscovery / SourceSetPlan types were removed in
// T-201 along with the legacy auto-detection upload-SET surface. Explicit
// category selection lives in the T-209 /admin/source-files UI.

export type UploadFileStatus = {
  upload_set_id: string;
  file_id: string;
  filename: string;
  relative_path?: string | null;
  path: string;
  state: "pending" | "uploading" | "uploaded" | "cancelled" | "failed";
  storage_kind: UploadStorageKind;
  storage_uri?: string | null;
  object_key?: string | null;
  object_etag?: string | null;
  size_bytes: number;
  uploaded_bytes: number;
  sha256?: string | null;
  inferred_yyyymm?: string | null;
  source_kind?: SourceKind | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
};

export type UploadSetStatus = {
  upload_set_id: string;
  purpose: string;
  state: "created" | "uploading" | "uploaded" | "cancelled" | "failed";
  root_path: string;
  storage_kind: UploadStorageKind;
  storage_uri?: string | null;
  storage_prefix?: string | null;
  materialized_path?: string | null;
  files: UploadFileStatus[];
  total_bytes: number;
  uploaded_bytes: number;
  created_at: string;
  updated_at: string;
  error_message?: string | null;
};

/** 외부 주소 서비스 API 키 하나의 상태. 값은 오지 않는다. */
export type ProviderKeySetting = {
  key: string;
  label: string;
  env_var: string;
  source: "db" | "env" | "none";
  status: { configured: boolean; hint?: string | null; error?: SecretStatusError | null };
  updated_at?: string | null;
  updated_by?: string | null;
};

export type ProviderKeySettings = {
  writable: boolean;
  provider_keys: ProviderKeySetting[];
};

export type ProviderKeySettingsUpdate = {
  provider_keys?: Record<string, string>;
  clear_provider_keys?: string[];
};

type SecretStatusError = "SECRET_KEY_MISSING" | "SECRET_DECRYPT_FAILED";

export type RustfsSecretStatus = {
  configured: boolean;
  hint?: string | null;
  error?: SecretStatusError | null;
};

export type RustfsStorageConfig = {
  enabled: boolean;
  endpoint_url: string;
  bucket: string;
  prefix: string;
  region: string;
  force_path_style: boolean;
  retention_days: number;
  access_key: RustfsSecretStatus;
  secret_key: RustfsSecretStatus;
};

export type RustfsStorageConfigPatch = Partial<{
  enabled: boolean;
  endpoint_url: string;
  bucket: string;
  prefix: string;
  region: string;
  force_path_style: boolean;
  retention_days: number;
  access_key: string;
  secret_key: string;
}>;

export type RustfsConnectionCheck = {
  ok: boolean;
  endpoint_url: string;
  bucket: string;
  prefix: string;
  message?: string | null;
};

export type PublicApiKeySummary = {
  public_api_key_id: string;
  label?: string | null;
  key_hint: string;
  state: "active" | "revoked";
  created_at: string;
  created_by?: string | null;
  revoked_at?: string | null;
  revoked_by?: string | null;
};

export type PublicApiKeyCreateResponse = {
  key: string;
  item: PublicApiKeySummary;
};

export type RustfsSyncLocalResult = {
  upload_set: UploadSetStatus;
  uploaded_files: number;
  uploaded_bytes: number;
  skipped_files: number;
};

export type TableStat = {
  table_name: string;
  row_count: number;
  /**
   * No vacuum/analyze has been observed for this relation, so `row_count` is a post-reset live
   * counter or the planner's `reltuples`, whichever is larger. False does not mean exact — an
   * anchored live count is also extrapolated from a sample and drifts between analyses.
   */
  row_count_estimated?: boolean;
  size_bytes?: number | null;
  updated_at?: string | null;
};

export type CacheMetrics = {
  enabled: boolean;
  entries: number;
  hits: number;
  expired: number;
  /**
   * T-310: false(기본)면 geo_cache를 scan하지 않은 통계 기반 추정치 — `hits`는 마지막 통계
   * 초기화 이후 geo_cache UPDATE 누적 수다. true는 `?exact=true`로 요청한 전수 집계다.
   */
  exact?: boolean;
};

export type ConsistencyCase = {
  code: string;
  name: string;
  severity: "OK" | "INFO" | "WARN" | "ERROR";
  count: number;
  ratio?: number | null;
  threshold?: string | null;
  metric?: Record<string, number> | null;
  sample?: Record<string, unknown>[];
  note?: string | null;
};

export type ConsistencyReportSummary = {
  report_id: string;
  scope: string;
  severity_max: "OK" | "INFO" | "WARN" | "ERROR";
  source_set: Record<string, unknown>;
  started_at: string;
  finished_at?: string | null;
  generated_by: "cli" | "api" | "cron";
};

export type ConsistencyReport = ConsistencyReportSummary & {
  cases: ConsistencyCase[];
};

export type ConsistencyDecisionState = "unreviewed" | "approved" | "rejected" | "deferred";

export type ConsistencyCaseDefinition = {
  code: string;
  name: string;
  compares: string;
  abnormal_criteria: string;
  evidence: string[];
  likely_causes: string[];
  decision_guide: string;
  // T-226: align hand-rolled type with the backend contract (api.gen ConsistencyCaseDefinition).
  default_severity?: "OK" | "INFO" | "WARN" | "ERROR" | null;
  sample_schema?: Record<string, unknown> | null;
  threshold?: string | null;
};

export type ConsistencySamplePoint = {
  x: number;
  y: number;
};

export type ConsistencyCaseSample = {
  sample_id: string;
  report_id: string;
  case_code: string;
  severity: "OK" | "INFO" | "WARN" | "ERROR";
  sample_rank: number;
  bd_mgt_sn?: string | null;
  rncode_full?: string | null;
  sig_cd?: string | null;
  bjd_cd?: string | null;
  distance_m?: number | null;
  source_yyyymm?: string | null;
  source_kind?: string | null;
  case_metric: Record<string, unknown>;
  source_snapshot: Record<string, unknown>;
  point?: ConsistencySamplePoint | null;
  bbox_4326: Record<string, unknown>;
  has_polygon: boolean;
  has_line: boolean;
  decision_state: ConsistencyDecisionState;
  reason_code?: string | null;
  note?: string | null;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  created_at: string;
};

export type ConsistencySamplePage = {
  report_id: string;
  case_code: string;
  total: number;
  page: number;
  page_size: number;
  items: ConsistencyCaseSample[];
};

export type ConsistencyCaseSummary = {
  report_id: string;
  case_code: string;
  total: number;
  by_severity: Record<string, number>;
  by_decision: Record<string, number>;
  by_sig_cd: Record<string, number>;
  distance: Record<string, number>;
};

export type ConsistencySampleDecisionRequest = {
  decision_state: Exclude<ConsistencyDecisionState, "unreviewed">;
  reason_code: string;
  note?: string | null;
  reviewer?: string | null;
};

export type ConsistencyBulkDecisionRequest = ConsistencySampleDecisionRequest & {
  sample_ids: string[];
};

export type ConsistencyBulkDecisionResponse = {
  report_id: string;
  case_code: string;
  updated_count: number;
  items: ConsistencyCaseSample[];
};

export type ConsistencySampleRecheckResponse = {
  sample_id: string;
  report_id: string;
  case_code: string;
  exists_in_current_mv: boolean;
  point?: ConsistencySamplePoint | null;
  stale: boolean;
  evidence: Record<string, unknown>;
};

export type AuditEvent = {
  audit_event_id: string;
  occurred_at: string;
  actor_type: "system" | "cli" | "api" | "ui" | "scheduler";
  actor_id?: string | null;
  action: string;
  outcome: "started" | "succeeded" | "failed" | "cancelled" | "denied";
  resource_type?: string | null;
  resource_id?: string | null;
  job_id?: string | null;
  error_code?: string | null;
  payload_redacted?: Record<string, unknown>;
  client_ip_hash?: string | null;
  user_agent_hash?: string | null;
};

export type DatasetSnapshot = {
  dataset_snapshot_id: string;
  state: "building" | "validated" | "rejected" | "released" | "retired";
  source_set: Record<string, unknown>;
  source_set_hash: string;
  row_counts: Record<string, number>;
  consistency_report_id?: string | null;
  created_by_job_id?: string | null;
  created_at: string;
  validated_at?: string | null;
};

export type ServingRelease = {
  serving_release_id: string;
  previous_serving_release_id?: string | null;
  dataset_snapshot_id: string;
  state: "pending" | "active" | "superseded" | "rolled_back" | "failed";
  release_kind: "full_load" | "daily_delta" | "restore" | "manual_rebuild" | "rollback";
  mv_name: string;
  activated_by_job_id?: string | null;
  activated_at?: string | null;
  created_at: string;
  // T-291d additive fields — the same public projection POST /v2/dataset/version exposes
  // externally, surfaced here read-only for admin observation (ADR-067).
  version_token?: string | null;
  data_token?: string | null;
  notes?: string | null;
  change_type?: "full" | "delta" | null;
  reference_months?: Record<string, string> | null;
  reference_months_mixed?: boolean | null;
  source_set?: Record<string, unknown> | null;
};

export type OpsArtifact = {
  artifact_id: string;
  artifact_type: string;
  state: "creating" | "available" | "failed" | "deleted" | "expired";
  storage_kind: "local_file" | "s3" | "gcs" | "none";
  storage_uri?: string | null;
  display_name?: string | null;
  media_type?: string | null;
  compression?: string | null;
  size_bytes?: number | null;
  sha256?: string | null;
  retention_class?: string | null;
  expires_at?: string | null;
  job_id?: string | null;
  dataset_snapshot_id?: string | null;
  serving_release_id?: string | null;
  manifest?: Record<string, unknown>;
  callback_url?: string | null;
  callback_state?: string | null;
  created_at: string;
  finished_at?: string | null;
};

export type BackupArtifact = OpsArtifact & {
  artifact_type: "db_backup";
  download_url?: string | null;
  // T-240 manifest-derived catalog summary (null for legacy/skipped manifests).
  source_set_yyyymm?: Record<string, string | null> | null;
  source_set_mixed?: boolean | null;
  source_inventory_ok?: boolean | null;
  // T-291e: derived from serving_release_id — same token /v2/dataset/version would report
  // for the release active when this backup was taken.
  version_token?: string | null;
};

export type BackupAllowedDirs = {
  dirs: string[];
  default_dir?: string | null;
};

/** T-312 `GET /v1/admin/db-capabilities` — DB 수명주기 기능(hot-swap·복원·restore drill·scratch) 지원 여부. */
export type DbLifecycleCapabilities = {
  mode: "auto" | "enabled" | "disabled";
  supported: boolean;
  features?: ("hot_swap" | "restore_drill" | "scratch_full_load" | "db_restore")[];
  reason?: string | null;
  role?: string | null;
  is_superuser?: boolean | null;
  can_create_database?: boolean | null;
  can_connect_maintenance_database?: boolean | null;
  maintenance_database?: string;
  checked_at: string;
};

export type RestoreDryRunResult = {
  can_restore: boolean;
  mode: "new_database" | "replace_current";
  target_database?: string | null;
  blockers?: string[];
  warnings?: string[];
  archive_sha256_ok?: boolean | null;
  internal_checksums_ok?: boolean | null;
  manifest_ok?: boolean | null;
  backup_postgres_version?: string | null;
  backup_postgis_version?: string | null;
  target_postgres_version?: string | null;
  target_postgis_version?: string | null;
  row_counts?: Record<string, number> | null;
};

export type RestoreHotSwapPlan = {
  current_database: string;
  restore_database: string;
  previous_alias: string;
  maintenance_database: string;
  typed_confirmation: string;
  rollback_confirmation: string;
  previous_alias_retention_days: number;
  can_execute: boolean;
  blockers?: string[];
  steps?: string[];
  sql?: string[];
};

export type RestoreHotSwapResult = {
  swapped: boolean;
  current_database: string;
  restore_database: string;
  previous_alias: string;
  rolled_back?: boolean;
  smoke_ok?: boolean | null;
  serving_release_id?: string | null;
  previous_release_id?: string | null;
  rollback_confirmation?: string | null;
  message?: string | null;
};

export type RestoreHotSwapRollbackResult = {
  rolled_back: boolean;
  current_database: string;
  restore_database: string;
  previous_alias: string;
  smoke_ok?: boolean | null;
  serving_release_id?: string | null;
  previous_release_id?: string | null;
  blockers?: string[];
  message?: string | null;
};

export type RestoreRowCountDiff = {
  object: string;
  expected?: number | null;
  actual: number;
  match: boolean;
};

export type RestoreReconcileResult = {
  ok: boolean;
  target_database?: string | null;
  row_count_diffs?: RestoreRowCountDiff[];
  mv_geocode_target_rows?: number | null;
  mv_geocode_text_search_rows?: number | null;
  mv_nonempty_ok?: boolean | null;
  sppn_rows?: number | null;
  pt_source_distribution?: Record<string, number> | null;
  source_set_yyyymm?: Record<string, string | null> | null;
  warnings?: string[];
};

export type RestoreSourceVerificationResult = {
  entrypoint: "pg_restore" | "rename_hot_swap";
  run_quick_reconcile: boolean;
  legacy_estimate_only?: boolean;
  active_source_match_set_id?: string | null;
  reconcile_run_id?: string | null;
  mismatch_count: number;
  reconstruct_unavailable: boolean;
  message?: string | null;
};

export type MaintenanceWindow = {
  maintenance_window_id: string;
  kind: "full_load" | "restore" | "schema_migration" | "mv_refresh" | "read_only" | "exclusive";
  state: "scheduled" | "active" | "ending" | "ended" | "cancelled" | "failed";
  starts_at?: string | null;
  ends_at?: string | null;
  actual_started_at?: string | null;
  actual_ended_at?: string | null;
  reason: string;
  requested_by?: string | null;
  approved_by?: string | null;
  blocks?: Record<string, unknown>;
  created_at: string;
};

export type TableStatsSnapshot = {
  table_stats_snapshot_id: string;
  dataset_snapshot_id?: string | null;
  captured_at: string;
  schema_name: string;
  object_name: string;
  object_kind: "table" | "materialized_view" | "index" | "toast" | "other";
  estimated_rows?: number | null;
  exact_rows?: number | null;
  total_bytes?: number | null;
};

export type PgStatStatementSnapshot = {
  pg_stat_snapshot_id: string;
  captured_at: string;
  rank: number;
  queryid?: string | null;
  query_fingerprint: string;
  operation: string;
  calls: number;
  total_exec_time_ms: number;
  mean_exec_time_ms: number;
  max_exec_time_ms: number;
  rows_returned: number;
  shared_blks_hit: number;
  shared_blks_read: number;
  temp_blks_read: number;
  temp_blks_written: number;
  query_preview: string;
  stats?: Record<string, unknown>;
};
