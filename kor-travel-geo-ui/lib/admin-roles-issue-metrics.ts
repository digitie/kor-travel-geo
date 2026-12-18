import { createHash } from "node:crypto";
import type { AdminRolesIssue } from "@kor-travel/ui/admin-identity";
import { CounterMetric } from "@kor-travel/ui/admin-metrics";
import { readBoundedJsonObject } from "@kor-travel/ui/admin-request";

/**
 * 서버 전용. 관리 화면이 세션 역할 형식 오류(공용 `useAdminRoles`의 `onIssue`, AC-17)를 알리면 Prometheus 카운터로 센다.
 *
 * 라벨은 오류 종류(`issue`) 하나뿐이고 값은 공용 `AdminRolesIssue`의 닫힌 목록이다 — 응답 본문·역할 값·사용자·토큰은
 * 지표에 남기지 않는다. 브라우저는 문서(페이지 적재) 하나에서 같은 묶음을 한 번만 보내므로 이 카운터는 "그 오류를 본
 * 문서 수"(상한 적용)다. 서버(`resolveAdminSessionRoles`)가 알려진 역할만 내려 주므로 정상 운영에서는 0이어야 하고,
 * 0이 아니면 UI 서버·client 역할 목록이 어긋난 결함이다(경보 예: `increase(ktg_ui_admin_roles_issues_total[1h]) > 0`).
 *
 * 넘침 방지: 창(기본 60초)마다 세션 하나가 받아들여지는 보고 수(기본 5)와 프로세스 전체 보고 수(기본 30)에 상한을
 * 둔다. 넘친 보고는 라벨 없는 dropped 카운터로만 센다(응답은 똑같이 204라 브라우저는 모른다). 세션 키는 쿠키 값의
 * 해시 앞부분만 프로세스 메모리에 창 동안 둔다. 받아들인 보고의 세션만 넣으므로 기본값에서는 프로세스 상한(30)이 먼저
 * 걸리고, 세션 수 상한(기본 256)은 상한을 키울 때를 위한 안전판이다.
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

type Options = {
  prefix: string;
  windowMs?: number;
  maxReportsPerWindow?: number;
  maxReportsPerSessionPerWindow?: number;
  maxSessionsPerWindow?: number;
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

function sessionKey(session: string): string {
  return createHash("sha256").update(session).digest("base64url").slice(0, 22);
}

export function createAdminRolesIssueMetrics({
  prefix,
  windowMs = 60_000,
  maxReportsPerWindow = 30,
  maxReportsPerSessionPerWindow = 5,
  maxSessionsPerWindow = 256,
  now = Date.now
}: Options) {
  const issues = new CounterMetric({
    name: `${prefix}_admin_roles_issues_total`,
    help:
      "Admin UI documents that saw a session role format issue, by issue kind (once per document, rate-limited). " +
      "Should stay 0; non-zero means the UI server and client role lists disagree.",
    labelNames: ["issue"],
    maxSeries: ADMIN_ROLES_ISSUE_KINDS.length
  });
  const dropped = new CounterMetric({
    name: `${prefix}_admin_roles_issue_reports_dropped_total`,
    help: "Admin role issue reports dropped by the per-session or per-process rate limit.",
    labelNames: []
  });
  // 0부터 내보내야 rate()·increase()가 첫 보고를 놓치지 않는다. 시계열은 이 다섯 개와 dropped 하나로 고정이다.
  for (const issue of ADMIN_ROLES_ISSUE_KINDS) issues.inc({ issue }, 0);
  dropped.inc({}, 0);

  let windowStart = Number.NEGATIVE_INFINITY;
  let accepted = 0;
  let perSession = new Map<string, number>();

  /** 창 상한 안이면 받아들인다. 상한을 넘은 보고는 dropped로만 센다. */
  function admit(session: string): boolean {
    const current = now();
    if (current - windowStart >= windowMs || current < windowStart) {
      windowStart = current;
      accepted = 0;
      perSession = new Map();
    }
    const key = sessionKey(session);
    const used = perSession.get(key);
    const sessionFull =
      used === undefined ? perSession.size >= maxSessionsPerWindow : used >= maxReportsPerSessionPerWindow;
    if (sessionFull || accepted >= maxReportsPerWindow) {
      dropped.inc({});
      return false;
    }
    perSession.set(key, (used ?? 0) + 1);
    accepted += 1;
    return true;
  }

  /** 검사를 통과한 보고를 센다. 상한에 걸리면 false(지표는 dropped만 오른다). */
  function record(kinds: readonly AdminRolesIssue[], session: string): boolean {
    if (!admit(session)) return false;
    for (const issue of kinds) issues.inc({ issue });
    return true;
  }

  /**
   * `POST` 처리기. `session`은 세션 쿠키 값(해시로만 쓴다). 형식이 맞으면 상한에 걸려도 204, 형식 오류·크기
   * 초과는 400이다.
   */
  async function handleReport(request: Request, session: string): Promise<Response> {
    let status = 204;
    const body = await readBoundedJsonObject(request, MAX_REPORT_BYTES);
    const kinds = body.ok ? parseAdminRolesIssueReport(body.value) : null;
    if (kinds) record(kinds, session);
    else status = 400;
    return new Response(null, { status, headers: { "cache-control": "no-store" } });
  }

  return { record, handleReport, metrics: [issues, dropped] as const };
}
