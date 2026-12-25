// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { hash } from "node:crypto";
import { type NextRequest, NextResponse } from "next/server";
import { adminDenied, requestAdmin, SESSION_COOKIE_NAME } from "@/lib/auth";
import { accountSessionRoles } from "@/lib/roles";

const headers = { "cache-control": "no-store" };

export async function GET(request: NextRequest) {
  try {
    // /api/auth/*는 프록시 검사를 건너뛴다. 만료·폐기와 요청 지문까지 서버에서 다시 확인한다.
    const admin = await requestAdmin(request);
    if (admin.status !== "valid") return adminDenied(admin.status);
    // 같은 계정의 재로그인도 구분하되 쿠키와 세션 ID는 내보내지 않는다.
    const cookie = request.cookies.get(SESSION_COOKIE_NAME)?.value ?? "";
    const revision = hash("sha256", `geo-ui-session:${cookie}`, "hex");
    return NextResponse.json({ actor: admin.actor, roles: accountSessionRoles(admin.roles), revision }, { headers });
  } catch {
    return NextResponse.json({ error: "SESSION_CHECK_FAILED" }, { status: 500, headers });
  }
}
