import { readBoundedText } from "@kor-travel/ui/admin-request";
import { NextRequest, NextResponse } from "next/server";
import { recordAuthAuditEvent } from "@/lib/auth-audit";
import {
  SESSION_COOKIE_NAME,
  createSessionCookieValue,
  loginBucket,
  loginGuard,
  requestHasSameOrigin,
  revokeSessionCookieValue,
  sanitizeLocalPath,
  sessionCookieOptions,
  verifyAdminLogin
} from "@/lib/auth";

export async function POST(request: NextRequest) {
  if (!requestHasSameOrigin(request)) {
    await recordAuthAuditEvent(request, {
      eventType: "login",
      outcome: "denied",
      reason: "invalid_origin"
    });
    return NextResponse.json({ error: "INVALID_ORIGIN" }, { status: 403 });
  }
  let payload: { username?: unknown; password?: unknown; next?: unknown };
  try {
    // 기존 비객체 입력의 로그인 실패 집계는 유지한다. null은 속성을 읽기 전에 거절한다.
    const body = await readBoundedText(request, 1_048_576);
    if (body === null) throw new Error("invalid body");
    payload = JSON.parse(body);
    if (payload === null) throw new Error("invalid payload");
  } catch {
    await recordAuthAuditEvent(request, {
      eventType: "login",
      outcome: "denied",
      reason: "invalid_json"
    });
    return NextResponse.json({ error: "INVALID_JSON" }, { status: 400 });
  }

  const username = typeof payload.username === "string" ? payload.username : "";
  const password = typeof payload.password === "string" ? payload.password : "";
  const nextPath = sanitizeLocalPath(typeof payload.next === "string" ? payload.next : null);
  // 확인(메모리 + 감사 행 durable) → 검증 → 실패 기록/성공 시 초기화를 공용 가드가 한 번에 한다.
  const attempt = await loginGuard.attempt(loginBucket(request), () =>
    verifyAdminLogin({ username, password })
  );
  if (attempt.outcome === "limited") {
    await recordAuthAuditEvent(request, {
      attemptedUsername: username,
      eventType: "login",
      nextPath,
      outcome: "denied",
      reason: "rate_limited"
    });
    return NextResponse.json(
      { error: "RATE_LIMITED" },
      {
        status: 429,
        headers: { "Retry-After": String(attempt.retryAfterSeconds) }
      }
    );
  }
  if (attempt.outcome === "misconfigured" || attempt.outcome === "unavailable") {
    await recordAuthAuditEvent(request, {
      attemptedUsername: username,
      eventType: "login",
      nextPath,
      outcome: "failed",
      reason: attempt.outcome
    });
    return NextResponse.json({ error: "AUTH_MISCONFIGURED" }, { status: 503 });
  }
  if (attempt.outcome !== "ok") {
    await recordAuthAuditEvent(request, {
      attemptedUsername: username,
      eventType: "login",
      nextPath,
      outcome: "denied",
      reason: "invalid_credentials"
    });
    return NextResponse.json({ error: "INVALID_CREDENTIALS" }, { status: 401 });
  }

  await revokeSessionCookieValue(request.cookies.get(SESSION_COOKIE_NAME)?.value, request);
  await recordAuthAuditEvent(request, {
    attemptedUsername: username,
    eventType: "login",
    nextPath,
    outcome: "succeeded",
    reason: "authenticated"
  });
  const response = NextResponse.json({
    ok: true,
    next: nextPath
  });
  response.cookies.set(
    SESSION_COOKIE_NAME,
    await createSessionCookieValue(request),
    sessionCookieOptions(request)
  );
  return response;
}
