import type { NextRequest } from "next/server";
import { createAuthAuditRecorder, type AuthAuditSend } from "@kor-travel/ui/admin-auth-audit";
import { trustedClientIp } from "@/lib/request-ip";

const INTERNAL_BASE = process.env.KTG_API_INTERNAL_URL ?? "http://localhost:12501";
const ADMIN_PROXY_SECRET_ENV = "KTG_ADMIN_PROXY_SECRET";
const AUTH_AUDIT_ACTOR = "ui-auth";
const AUTH_AUDIT_ROLES = "source_file_viewer";
const USER_AGENT_MAX_LENGTH = 500;

type AuthAuditEvent = {
  attemptedUsername?: string | null;
  eventType: "login" | "logout";
  nextPath?: string | null;
  outcome: "succeeded" | "failed" | "denied";
  reason?: string | null;
};

/**
 * Geo 내부 API `/v1/admin/auth-events`로 보낸다. 공용 `createHttpAuthAuditSink`는 `request_id`를
 * 함께 싣는데 Geo의 `AdminAuthEventRequest`는 모르는 필드를 거절(extra=forbid, 422)하므로 본문은
 * 여기서 Geo 계약대로 만든다. 대기 상한·무예외 처리는 공용 기록기가 맡는다.
 */
const sendToGeoApi: AuthAuditSend = async (event, signal) => {
  const headers = new Headers({
    "content-type": "application/json",
    "x-ktg-actor": AUTH_AUDIT_ACTOR,
    "x-ktg-roles": AUTH_AUDIT_ROLES
  });
  const proxySecret = process.env[ADMIN_PROXY_SECRET_ENV]?.trim();
  if (proxySecret) {
    headers.set("x-ktg-admin-proxy-secret", proxySecret);
  }
  const response = await fetch(new URL("/v1/admin/auth-events", INTERNAL_BASE), {
    method: "POST",
    headers,
    cache: "no-store",
    signal,
    body: JSON.stringify({
      attempted_username: event.attemptedUsername?.trim() || null,
      client_ip: event.clientIp ?? null,
      event_type: event.eventType,
      next_path: event.nextPath ?? null,
      outcome: event.outcome,
      reason: event.reason ?? null,
      user_agent: event.userAgent ?? null
    })
  });
  await response.body?.cancel().catch(() => undefined);
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
};

// 로그인은 감사 저장소 가용성에 묶이지 않는다: 기록은 예외를 던지지 않고 2초 뒤에는 반환한다.
const recordAudit = createAuthAuditRecorder({ send: sendToGeoApi });

export async function recordAuthAuditEvent(
  request: NextRequest,
  event: AuthAuditEvent
): Promise<void> {
  await recordAudit({
    ...event,
    // 신뢰 프록시로 확인한 IP만 남긴다. 위조 가능한 X-Forwarded-For는 null로 버린다(lib/request-ip).
    clientIp: trustedClientIp(request),
    userAgent: request.headers.get("user-agent")?.slice(0, USER_AGENT_MAX_LENGTH) ?? null
  });
}
