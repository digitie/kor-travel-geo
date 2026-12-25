/**
 * 공용 운영 콘솔(`/v1/ops/*`) BFF 호출 — 스냅샷 조회, 동작(멱등 키), 실시간 ticket·polling.
 *
 * 응답은 common 계약 그대로다(`{data, meta}` envelope, 오류는 problem+json). 브라우저는 항상 BFF
 * `/api/proxy`를 거친다. 실시간 WebSocket만 API 공개 origin에 직접 붙는다(`useOpsScreenLive`).
 */
import { readRequestId, withRequestId } from "@kor-travel/ui/request-id";
import { createOpsActionAdapter, createOpsLiveReaders } from "@kor-travel/ui/ops";
import type {
  OpsActionHandlers,
  OpsEnvelope,
  OpsProblem
} from "@kor-travel/ui/ops";
import { API_BASE } from "@/lib/api";
import { invalidateGeoOpsSession } from "@/lib/ops/session-events";

export const OPS_API_PREFIX = "/v1/ops";

type QueryValue = string | number | boolean | null | undefined;

/** 운영 REST 실패. `code`는 problem+json `code`(없으면 null). */
export class OpsRequestError extends Error {
  readonly status: number;
  readonly code: string | null;
  readonly requestId: string | null;

  constructor(status: number, code: string | null, requestId: string | null) {
    super(opsErrorMessage(status, code));
    this.name = "OpsRequestError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

const ERROR_CODE_MESSAGES: Record<string, string> = {
  FORBIDDEN: "이 화면을 볼 권한이 없습니다.",
  METRICS_DENIED: "자원·실시간 지표를 볼 권한(ops:metrics)이 없습니다.",
  SCOPE_DENIED: "로그를 볼 권한(ops:logs)이 없습니다.",
  SIGNATURE_NOT_FOUND: "실패 서명을 찾을 수 없습니다.",
  RUN_NOT_FOUND: "실행을 찾을 수 없습니다.",
  JOB_NOT_FOUND: "job을 찾을 수 없습니다.",
  DATABASE_TIMEOUT: "DB가 제때 답하지 않았습니다. 잠시 뒤 다시 시도해 주세요.",
  DAGSTER_UNAVAILABLE: "Dagster에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
  DAGSTER_REPOSITORY_UNAVAILABLE: "Dagster 코드 위치를 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
  CURSOR_TAMPERED: "목록 위치가 바뀌었습니다. 처음부터 다시 불러와 주세요.",
  CURSOR_EXPIRED: "목록 위치가 만료됐습니다. 처음부터 다시 불러와 주세요."
};

/** 화면에 보일 오류 문구(사람이 읽는 문장 + 필요하면 코드). */
export function opsErrorMessage(status: number, code: string | null): string {
  if (code && Object.hasOwn(ERROR_CODE_MESSAGES, code)) return ERROR_CODE_MESSAGES[code] as string;
  if (status === 403) return ERROR_CODE_MESSAGES.FORBIDDEN as string;
  if (status === 404) return code ? `찾을 수 없습니다(${code}).` : "찾을 수 없습니다.";
  if (status === 0) return "서버에 연결하지 못했습니다.";
  return code ? `요청에 실패했습니다(HTTP ${status}, ${code}).` : `요청에 실패했습니다(HTTP ${status}).`;
}

/** 오류 객체 → 화면 문구. 요청 번호가 있으면 끝에 붙이고, 공용 화면이 나눠 그린다. */
export function opsErrorText(error: unknown): string | null {
  if (!error) return null;
  if (error instanceof OpsRequestError) return withRequestId(error.message, error.requestId);
  return "서버에 연결하지 못했습니다.";
}

export function opsUrl(path: string, params?: Record<string, QueryValue>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value === null || value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return `${API_BASE}${OPS_API_PREFIX}${path}${query ? `?${query}` : ""}`;
}

function redirectToLogin(): void {
  if (typeof window === "undefined" || window.location.pathname === "/login") return;
  const next = encodeURIComponent(window.location.pathname + window.location.search);
  // 인증 컨텍스트와 클라이언트 캐시를 폐기하려 전체 문서를 새로 연다.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.assign(`/login?next=${next}`);
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return (await response.json()) as unknown;
  } catch {
    return null;
  }
}

function asProblem(body: unknown): Partial<OpsProblem> & { error?: unknown } {
  return body && typeof body === "object" ? (body as Partial<OpsProblem> & { error?: unknown }) : {};
}

function problemCode(body: unknown): string | null {
  const problem = asProblem(body);
  if (typeof problem.code === "string") return problem.code;
  // BFF 자체 오류는 `{error: CODE}` 모양이다.
  return typeof problem.error === "string" ? problem.error : null;
}

async function failure(response: Response): Promise<OpsRequestError> {
  if (response.status === 401) {
    invalidateGeoOpsSession();
    redirectToLogin();
  }
  const body = await readJson(response);
  return new OpsRequestError(response.status, problemCode(body), readRequestId(body, response.headers));
}

/** 운영 스냅샷 조회(`GET {ops}/…`). 실패는 `OpsRequestError`. */
export async function opsGet<T>(
  path: string,
  params?: Record<string, QueryValue>,
  signal?: AbortSignal
): Promise<OpsEnvelope<T>> {
  const response = await fetch(opsUrl(path, params), {
    headers: { accept: "application/json" },
    cache: "no-store",
    signal
  });
  signal?.throwIfAborted();
  if (!response.ok) throw await failure(response);
  return (await response.json()) as OpsEnvelope<T>;
}

// ── 동작(§4.9) ──────────────────────────────────────────────────────────

/** Geo는 BFF 경로·로그인 이동·오류 형식을 맡고 멱등 요청과 결과 조회는 공용 계약을 따른다. */
function geoActionAdapter(getSignal?: () => AbortSignal) {
  return createOpsActionAdapter({
    failureTargetKind: "failure_signature",
    request: async (path, init) => {
      const signal = getSignal?.();
      signal?.throwIfAborted();
      const response = await fetch(opsUrl(path), { ...init, signal });
      signal?.throwIfAborted();
      if (response.status === 403) invalidateGeoOpsSession();
      return response;
    },
    onUnauthorized: () => {
      if (getSignal?.().aborted) return;
      invalidateGeoOpsSession();
      redirectToLogin();
    },
    createError: (status, code, requestId) => new OpsRequestError(status, code, requestId)
  });
}

export const {
  requestBody: actionRequestBody,
  readResponse: actionResponse,
  run: submitOpsAction,
  checkStatus: checkOpsAction
} = geoActionAdapter();

/**
 * 화면에 넘길 동작 처리기. 결과가 `accepted`·`unchanged`면 `refresh`로 스냅샷을 다시 읽는다 — 새 스냅샷
 * (`meta.generated_at`)이 와야 버튼의 "반영 대기"가 풀린다(설계 §13.1-14).
 */
export function createOpsActionHandlers(refresh: () => void, getSignal?: () => AbortSignal): OpsActionHandlers {
  const { run, checkStatus } = geoActionAdapter(getSignal);
  return {
    run,
    checkStatus,
    onResult: (response) => {
      if (getSignal?.().aborted) return;
      if (response.result === "accepted" || response.result === "unchanged") refresh();
    }
  };
}

// ── 실시간 채널(§5) ──────────────────────────────────────────────────────

export const { getTicket: fetchOpsLiveTicket, poll: pollOpsLive } = createOpsLiveReaders(
  opsGet, (path, init) => fetch(opsUrl(path), init), failure
);
