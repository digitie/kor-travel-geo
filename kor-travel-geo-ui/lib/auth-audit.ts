import {
  createAuthAuditRecorder,
  createHttpAuthAuditSink,
  type AuthAuditRecorder,
  type AuthAuditSend
} from "@kor-travel/ui/admin-auth-audit";
import { createRateLimitedLog } from "@/lib/rate-limited-log";

const INTERNAL_BASE = process.env.KTG_API_INTERNAL_URL ?? "http://localhost:12501";
const ADMIN_PROXY_SECRET_ENV = "KTG_ADMIN_PROXY_SECRET";
const AUTH_AUDIT_ACTOR = "ui-auth";
const AUTH_AUDIT_ROLES = "source_file_viewer";
// API `AdminAuthEventRequest`가 받는 길이에 맞춰 보내기 전에 자른다.
const USER_AGENT_MAX_LENGTH = 500;
const ATTEMPTED_USERNAME_MAX_LENGTH = 120;
const NEXT_PATH_MAX_LENGTH = 500;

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
 * 로그인은 감사 저장소를 기다리다 멈추지 않는다. 기록은 예외를 던지지 않고 정한 시간 안에 반환한다. 확인하지 못한 기록은
 * 경고로 남긴다(사건 종류와 원인 분류만, 사용자명·IP·헤더는 남기지 않는다).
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
  // 로그인 실패 제한이 이 기록을 센다. 줄이지 않고 모두 남긴다.
  failureLimit: false,
  onFailure: (event, cause) => {
    const key = `${event.eventType}/${event.outcome} (${cause})`;
    warnAuditUnconfirmed(key, `[geo-ui] auth audit write unconfirmed: ${key}`);
  }
});

export const recordAuthEvent: AuthAuditRecorder = (event) =>
  recordAudit({
    ...event,
    attemptedUsername: event.attemptedUsername?.slice(0, ATTEMPTED_USERNAME_MAX_LENGTH) ?? null,
    nextPath: event.nextPath?.slice(0, NEXT_PATH_MAX_LENGTH) ?? null,
    userAgent: event.userAgent?.slice(0, USER_AGENT_MAX_LENGTH) ?? null
  });
