/**
 * 공용 운영 콘솔(`/v1/ops/*`) BFF 호출 — 스냅샷 조회, 동작(멱등 키), 실시간 ticket·polling.
 *
 * 응답은 common 계약 그대로다(`{data, meta}` envelope, 오류는 problem+json). 브라우저는 항상 BFF
 * `/api/proxy`를 거친다. 실시간 WebSocket만 API 공개 origin에 직접 붙는다(`useOpsScreenLive`).
 */
import type {
  ActionOutcome,
  ActionRequest,
  LivePollData,
  LiveTicket,
  OpsActionHandlers,
  OpsActionRunResponse,
  OpsEnvelope,
  OpsProblem,
  OpsScreenActionRequest
} from "@kor-travel/ui/ops";
import { API_BASE } from "@/lib/api";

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
  SCOPE_DENIED: "로그를 볼 권한(ops:logs)이 없습니다.",
  SIGNATURE_NOT_FOUND: "실패 서명을 찾을 수 없습니다.",
  RUN_NOT_FOUND: "실행을 찾을 수 없습니다.",
  JOB_NOT_FOUND: "job을 찾을 수 없습니다.",
  DAGSTER_UNAVAILABLE: "Dagster에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
  DAGSTER_REPOSITORY_UNAVAILABLE: "Dagster 코드 위치를 읽지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
  CURSOR_TAMPERED: "목록 위치가 바뀌었습니다. 처음부터 다시 불러와 주세요.",
  CURSOR_EXPIRED: "목록 위치가 만료됐습니다. 처음부터 다시 불러와 주세요.",
  ADMIN_SESSION_ROLES_INVALID: "관리 UI 세션 역할 설정(KTG_ADMIN_SESSION_ROLES)이 잘못돼 요청을 막았습니다."
};

/** 화면에 보일 오류 문구(사람이 읽는 문장 + 필요하면 코드). */
export function opsErrorMessage(status: number, code: string | null): string {
  if (code && Object.hasOwn(ERROR_CODE_MESSAGES, code)) return ERROR_CODE_MESSAGES[code] as string;
  if (status === 403) return ERROR_CODE_MESSAGES.FORBIDDEN as string;
  if (status === 404) return code ? `찾을 수 없습니다(${code}).` : "찾을 수 없습니다.";
  if (status === 0) return "서버에 연결하지 못했습니다.";
  return code ? `요청에 실패했습니다(HTTP ${status}, ${code}).` : `요청에 실패했습니다(HTTP ${status}).`;
}

/** 오류 객체 → 화면 문구. */
export function opsErrorText(error: unknown): string | null {
  if (!error) return null;
  if (error instanceof OpsRequestError) return error.message;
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
  if (response.status === 401) redirectToLogin();
  const body = await readJson(response);
  const requestId = response.headers.get("x-request-id") ?? asProblem(body).request_id ?? null;
  return new OpsRequestError(response.status, problemCode(body), requestId);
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
  if (!response.ok) throw await failure(response);
  return (await response.json()) as OpsEnvelope<T>;
}

// ── 동작(§4.9) ──────────────────────────────────────────────────────────

const ACTION_RESULTS: ReadonlySet<string> = new Set(["accepted", "unchanged", "blocked", "unknown", "rejected"]);

function isResult(value: unknown): value is ActionOutcome["result"] {
  return typeof value === "string" && ACTION_RESULTS.has(value);
}

/**
 * 동작 응답 → 버튼 결과. 성공(200·202)은 `data`(`ActionOutcome`), 409·422·403 problem+json은 확장 멤버
 * `result`와 `code`(이유 코드)를 쓴다. `result`가 없는 실패(5xx·404·BFF 오류)는 throw — 버튼은 같은 멱등 키로
 * 다시 보낼 수 있다.
 */
export async function actionResponse(response: Response): Promise<OpsActionRunResponse> {
  if (response.ok) {
    const body = (await readJson(response)) as { data?: Partial<ActionOutcome> } | null;
    const data = body?.data;
    if (!data || !isResult(data.result)) throw new OpsRequestError(response.status, "BAD_RESPONSE", null);
    return {
      result: data.result,
      httpStatus: response.status,
      reason_code: data.reason_code ?? null,
      effect: data.effect ?? null
    };
  }
  if (response.status === 401) redirectToLogin();
  const body = await readJson(response);
  const problem = asProblem(body);
  if (isResult(problem.result)) {
    return { result: problem.result, httpStatus: response.status, reason_code: problem.code ?? null };
  }
  throw new OpsRequestError(response.status, problemCode(body), problem.request_id ?? null);
}

/** 버튼 요청 → `POST {ops}/actions` 본문. 멱등 키는 헤더로만 보낸다. */
export function actionRequestBody(request: OpsScreenActionRequest): ActionRequest {
  const body: ActionRequest = { action: request.action, target: request.target };
  if (request.params !== undefined) body.params = request.params;
  if (request.reason !== undefined) body.reason = request.reason;
  if (request.confirm_text !== undefined) body.confirm_text = request.confirm_text;
  if (request.dry_run !== undefined) body.dry_run = request.dry_run;
  return body;
}

export async function submitOpsAction(request: OpsScreenActionRequest): Promise<OpsActionRunResponse> {
  const response = await fetch(opsUrl("/actions"), {
    method: "POST",
    headers: {
      accept: "application/json",
      "content-type": "application/json",
      "Idempotency-Key": request.actionId
    },
    body: JSON.stringify(actionRequestBody(request)),
    cache: "no-store"
  });
  return actionResponse(response);
}

/**
 * `unknown` 결과 확인. 저장된 결과(`GET {ops}/actions/{id}`)가 아직 `unknown`이면 `recover`로 상위 상태에
 * 맞춰 확정한다(서버가 그 시점의 역할·tier를 다시 확인하고, 안전하지 않으면 `blocked`).
 */
export async function checkOpsAction(actionId: string): Promise<OpsActionRunResponse> {
  const id = encodeURIComponent(actionId);
  const stored = await actionResponse(
    await fetch(opsUrl(`/actions/${id}`), { headers: { accept: "application/json" }, cache: "no-store" })
  );
  if (stored.result !== "unknown") return stored;
  return actionResponse(
    await fetch(opsUrl(`/actions/${id}/recover`), {
      method: "POST",
      headers: { accept: "application/json" },
      cache: "no-store"
    })
  );
}

/**
 * 화면에 넘길 동작 처리기. 결과가 `accepted`·`unchanged`면 `refresh`로 스냅샷을 다시 읽는다 — 새 스냅샷
 * (`meta.generated_at`)이 와야 버튼의 "반영 대기"가 풀린다(설계 §13.1-14).
 */
export function createOpsActionHandlers(refresh: () => void): OpsActionHandlers {
  return {
    run: submitOpsAction,
    checkStatus: checkOpsAction,
    onResult: (response) => {
      if (response.result === "accepted" || response.result === "unchanged") refresh();
    }
  };
}

// ── 실시간 채널(§5) ──────────────────────────────────────────────────────

/** 1회용 ticket(`POST {ops}/live/ticket`, BFF가 브라우저 Origin을 실어 보낸다). */
export async function fetchOpsLiveTicket(): Promise<string> {
  const response = await fetch(opsUrl("/live/ticket"), {
    method: "POST",
    headers: { accept: "application/json" },
    cache: "no-store"
  });
  if (!response.ok) throw await failure(response);
  const body = (await response.json()) as OpsEnvelope<LiveTicket>;
  if (typeof body.data?.ticket !== "string" || !body.data.ticket) {
    throw new OpsRequestError(response.status, "BAD_RESPONSE", null);
  }
  return body.data.ticket;
}

/** polling 대체(`GET {ops}/live/events?subs=…&max_events=500`). */
export async function pollOpsLive(subsParam: string): Promise<LivePollData> {
  const envelope = await opsGet<LivePollData>("/live/events", { subs: subsParam, max_events: 500 });
  return envelope.data;
}
