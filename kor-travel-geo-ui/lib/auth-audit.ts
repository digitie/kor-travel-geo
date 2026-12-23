import type { NextRequest } from "next/server";
import {
  createAuthAuditRecorder,
  createHttpAuthAuditSink,
  type AuthAuditSend
} from "@kor-travel/ui/admin-auth-audit";
import { createRateLimitedLog } from "@/lib/rate-limited-log";
import { trustedClientIp } from "@/lib/request-ip";

const INTERNAL_BASE = process.env.KTG_API_INTERNAL_URL ?? "http://localhost:12501";
const ADMIN_PROXY_SECRET_ENV = "KTG_ADMIN_PROXY_SECRET";
const AUTH_AUDIT_ACTOR = "ui-auth";
const AUTH_AUDIT_ROLES = "source_file_viewer";
// API `AdminAuthEventRequest` 상한. 넘으면 422로 감사 행이 남지 않아 DB 기준 로그인 실패 제한이 그 시도를
// 세지 못하므로 보내기 전에 자른다.
const USER_AGENT_MAX_LENGTH = 500;
const ATTEMPTED_USERNAME_MAX_LENGTH = 120;
const NEXT_PATH_MAX_LENGTH = 500;

type AuthAuditEvent = {
  attemptedUsername?: string | null;
  eventType: "login" | "logout";
  nextPath?: string | null;
  outcome: "succeeded" | "failed" | "denied";
  reason?: string | null;
};

/**
 * Geo 내부 API `/v1/admin/auth-events`로 보낸다. Geo `AdminAuthEventRequest`는 모르는 필드를 거절하므로
 * (extra=forbid, 422) 요청 ID는 본문 `request_id`가 아니라 `x-request-id` 헤더로만 싣는다
 * (`requestIdIn: "header"` — API가 그 헤더를 감사 행 `request_id`로 남긴다). 멱등 키는 이 수집 경로가
 * 쓰지 않으므로 붙이지 않는다. 대기 상한·무예외 처리는 공용 기록기가 맡는다.
 */
const sendToGeoApi: AuthAuditSend = createHttpAuthAuditSink({
  url: () => new URL("/v1/admin/auth-events", INTERNAL_BASE),
  headers: () => {
    const headers: Record<string, string> = {
      "x-ktg-actor": AUTH_AUDIT_ACTOR,
      "x-ktg-roles": AUTH_AUDIT_ROLES
    };
    const proxySecret = process.env[ADMIN_PROXY_SECRET_ENV]?.trim();
    if (proxySecret) {
      headers["x-ktg-admin-proxy-secret"] = proxySecret;
    }
    return headers;
  },
  idempotencyKey: false,
  requestIdIn: "header"
});

/**
 * 로그인은 감사 저장소 가용성에 묶이지 않는다: 기록은 예외를 던지지 않고 2초(공용 기본) 뒤에는 반환한다.
 *
 * 2초 상한의 영향(검토 근거): 실패한 로그인의 감사 행은 DB 기준 실패 제한(`lib/auth.ts`)의 원천이다. 감사 쓰기가
 * 2초 넘게 늦으면 그 행을 놓칠 수 있다(본문이 이미 갔으면 API가 끝까지 넣기도 한다). 그래도 (1) 같은 시도는 공용
 * 가드가 프로세스 메모리 제한에 먼저 기록하므로(`recordFailure`) 단일 UI 컨테이너 안의 실패 제한은 그대로이고,
 * (2) API 전체가 느리면 DB 기준 확인(750ms 상한, fail-open)이 이미 빠져 이전에도 메모리 제한만 남았다. 상한은
 * 로그인이 감사 API에 무기한 묶이던 것을 없앤다. 확인하지 못한 기록은 아래 경고로 남긴다(사건 종류·원인 분류만,
 * 사용자명·IP·헤더는 남기지 않는다).
 *
 * 감사 API가 멈춘 채 로그인 시도가 몰려도 경고 줄이 끝없이 쌓이지 않게 60초마다 묶는다: 창 안에서 처음 보는
 * 사건·원인 조합은 바로 남기고(성공 로그인의 감사 누락이 실패 시도에 가려지지 않는다), 같은 조합의 반복은 창이 끝날 때
 * 조합별 생략 건수를 담은 한 줄로 남긴다. 조합 공간은 사건 2 × 결과 3 × 원인 분류 몇 개라 창당 줄 수가 묶인다
 * (안전판: 조합 16개 + 요약 1줄).
 */
const warnAuditUnconfirmed = createRateLimitedLog({
  log: (line) => console.warn(line),
  summary: (suppressed, windowMs, perKey) => {
    const detail = [...perKey].map(([key, count]) => `${key} x${count}`).join(", ");
    return `[geo-ui] auth audit write unconfirmed: ${suppressed} more suppressed in the last ${windowMs / 1000}s${
      detail ? ` (${detail})` : ""
    }`;
  }
});

const recordAudit = createAuthAuditRecorder({
  send: sendToGeoApi,
  // DB 기준 로그인 실패 제한이 이 기록을 센다. 몰릴 때도 줄이지 않고 모두 남긴다.
  failureLimit: false,
  onFailure: (event, cause) => {
    const key = `${event.eventType}/${event.outcome} (${cause})`;
    warnAuditUnconfirmed(key, `[geo-ui] auth audit write unconfirmed: ${key}`);
  }
});

export async function recordAuthAuditEvent(
  request: NextRequest,
  event: AuthAuditEvent
): Promise<void> {
  await recordAudit({
    ...event,
    attemptedUsername: event.attemptedUsername?.trim().slice(0, ATTEMPTED_USERNAME_MAX_LENGTH) ?? null,
    nextPath: event.nextPath?.slice(0, NEXT_PATH_MAX_LENGTH) ?? null,
    // 신뢰 프록시로 확인한 IP만 남긴다. 위조 가능한 X-Forwarded-For는 null로 버린다(lib/request-ip).
    clientIp: trustedClientIp(request),
    // 감사 행과 API 로그를 잇는 서버 발급 ID(브라우저 x-request-id는 믿지 않는다).
    requestId: crypto.randomUUID(),
    userAgent: request.headers.get("user-agent")?.slice(0, USER_AGENT_MAX_LENGTH) ?? null
  });
}
