import type { AdminRolesIssue } from "@kor-travel/ui/admin-identity";
import { CounterMetric } from "@kor-travel/ui/admin-metrics";

/**
 * 서버 전용. 관리 화면이 세션 역할 형식 오류(공용 `useAdminRoles`의 `onIssue`, AC-17)를 알리면 Prometheus 카운터로 센다.
 *
 * 라벨은 오류 종류(`issue`) 하나뿐이고 값은 공용 `AdminRolesIssue`의 닫힌 목록이다 — 응답 본문·역할 값·사용자·토큰은
 * 받지도 남기지도 않는다. 백엔드나 환경이 깨져 모든 화면이 알려도 넘치지 않게 프로세스 전체에서 창(기본 60초)마다
 * 받아들이는 보고 수에 상한을 두고, 넘친 보고는 라벨 없는 카운터로만 센다(응답은 똑같이 204라 브라우저는 모른다).
 */
export const ADMIN_ROLES_ISSUE_KINDS: readonly AdminRolesIssue[] = [
  "missing",
  "not-array",
  "invalid-entry",
  "unknown-role",
  "too-many"
];

const ISSUE_KIND_SET: ReadonlySet<string> = new Set(ADMIN_ROLES_ISSUE_KINDS);
/** `{"issues":["unknown-role"]}` 꼴이면 100바이트도 안 된다. 넘으면 읽지 않고 거절한다. */
const MAX_REPORT_BYTES = 512;
const DEFAULT_WINDOW_MS = 60_000;
const DEFAULT_MAX_REPORTS_PER_WINDOW = 30;

type Options = {
  prefix: string;
  windowMs?: number;
  maxReportsPerWindow?: number;
  now?: () => number;
};

/** 보고 본문을 검사한다. `issues`가 닫힌 목록의 값 1~5개(중복은 하나로)가 아니면 null이다. 다른 키는 무시한다. */
export function parseAdminRolesIssueReport(payload: unknown): AdminRolesIssue[] | null {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) return null;
  const issues = (payload as { issues?: unknown }).issues;
  if (!Array.isArray(issues) || issues.length === 0 || issues.length > ADMIN_ROLES_ISSUE_KINDS.length) return null;
  if (!issues.every((issue): issue is AdminRolesIssue => typeof issue === "string" && ISSUE_KIND_SET.has(issue))) {
    return null;
  }
  return Array.from(new Set(issues));
}

async function readBoundedText(request: Request, maxBytes: number): Promise<string> {
  const declared = Number(request.headers.get("content-length") ?? 0);
  if (declared > maxBytes) throw new Error("too large");
  const reader = request.body?.getReader();
  if (!reader) return "";
  const decoder = new TextDecoder();
  let total = 0;
  let text = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > maxBytes) {
      await reader.cancel().catch(() => undefined);
      throw new Error("too large");
    }
    text += decoder.decode(value, { stream: true });
  }
  return text + decoder.decode();
}

export function createAdminRolesIssueMetrics({
  prefix,
  windowMs = DEFAULT_WINDOW_MS,
  maxReportsPerWindow = DEFAULT_MAX_REPORTS_PER_WINDOW,
  now = Date.now
}: Options) {
  const issues = new CounterMetric({
    name: `${prefix}_admin_roles_issues_total`,
    help: "Admin session role format issues reported by admin UI pages, by issue kind (rate-limited per process).",
    labelNames: ["issue"],
    maxSeries: ADMIN_ROLES_ISSUE_KINDS.length
  });
  const dropped = new CounterMetric({
    name: `${prefix}_admin_roles_issue_reports_dropped_total`,
    help: "Admin role issue reports dropped by the per-process rate limit.",
    labelNames: []
  });
  // 0부터 내보내야 rate()·increase()가 첫 보고를 놓치지 않는다. 시계열은 이 다섯 개와 dropped 하나로 고정이다.
  for (const issue of ADMIN_ROLES_ISSUE_KINDS) issues.inc({ issue }, 0);
  dropped.inc({}, 0);

  let windowStart = Number.NEGATIVE_INFINITY;
  let accepted = 0;

  /** 창 상한 안이면 받아들인다. 상한을 넘은 보고는 dropped로만 센다. */
  function admit(): boolean {
    const current = now();
    if (current - windowStart >= windowMs || current < windowStart) {
      windowStart = current;
      accepted = 0;
    }
    if (accepted >= maxReportsPerWindow) {
      dropped.inc({});
      return false;
    }
    accepted += 1;
    return true;
  }

  /** 검사를 통과한 보고를 센다. 상한에 걸리면 false(지표는 dropped만 오른다). */
  function record(kinds: readonly AdminRolesIssue[]): boolean {
    if (!admit()) return false;
    for (const issue of kinds) issues.inc({ issue });
    return true;
  }

  /** `POST` 처리기. 형식이 맞으면 상한에 걸려도 204, 형식 오류·크기 초과는 400이다. */
  async function handleReport(request: Request): Promise<Response> {
    let status = 204;
    try {
      const kinds = parseAdminRolesIssueReport(JSON.parse(await readBoundedText(request, MAX_REPORT_BYTES)));
      if (kinds) record(kinds);
      else status = 400;
    } catch {
      status = 400;
    }
    return new Response(null, { status, headers: { "cache-control": "no-store" } });
  }

  return { record, handleReport, metrics: [issues, dropped] as const };
}
