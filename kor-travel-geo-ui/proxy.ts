// Pre-render request gate (Next 16 `proxy` convention, formerly `middleware`).
//
// Runs in the **Node runtime**, so unlike the old Edge middleware it sees the revocation list
// (`@kor-travel/ui/admin-session` memory store, pinned to `globalThis` — see `lib/auth.ts`). That makes this the authoritative gate for every
// request shape — document, RSC, and client-side navigation alike — which a layout `redirect()`
// cannot be: for an RSC request Next streams a 200 carrying the redirect digest *and* the
// rendered payload, and on client-side navigation Next skips already-matching segments so the
// layout never executes at all (issue #513).
import { createAdminPageGate } from "@kor-travel/ui/admin-auth";
import { NextRequest, NextResponse } from "next/server";
import { adminAuthOptions, sanitizeLocalPath } from "@/lib/auth";
import { PATHNAME_HEADER } from "@/lib/session-headers";

const PUBLIC_PATHS = new Set(["/login", "/api/metrics"]);
const PUBLIC_PATH_PREFIXES = ["/api/auth/", "/_next/", "/favicon.ico"];

const gateOptions = {
  session: adminAuthOptions.session,
  origin: adminAuthOptions.origin,
  sanitizeNext: sanitizeLocalPath
};
const gate = createAdminPageGate(gateOptions);
// 브라우저 전용 보고는 route에 도달하기 전에도 Origin이 없으면 세션을 읽지 않는다.
const rolesReportGate = createAdminPageGate({
  ...gateOptions,
  origin: () => ({ ...gateOptions.origin(), allowMissingOrigin: false })
});

export async function proxy(request: NextRequest) {
  const pathname = request.nextUrl.pathname;
  if (isPublicPath(pathname)) {
    return NextResponse.next();
  }

  const rolesReport = request.method === "POST" && pathname === "/api/metrics/admin-roles-issues";
  const refused = await (rolesReport ? rolesReportGate : gate)(request);
  if (refused) {
    if (!rolesReport) return refused;
    // 공용 보고 처리기와 같은 빈 응답을 돌려주고 장애 시 재시도 정보는 유지한다.
    const headers = new Headers({ "cache-control": "no-store" });
    const retryAfter = refused.headers.get("retry-after");
    if (retryAfter) headers.set("retry-after", retryAfter);
    return new Response(null, { status: refused.status, headers });
  }
  // Pass the requested path down to the Node-side guard (`lib/session-guard.ts`), which
  // re-checks revocation and needs somewhere to send the operator back to. `headers()` has
  // no reliable pathname in the App Router, so the middleware supplies it. A spoofed value
  // is harmless: it is only fed to `sanitizeLocalPath`, which rejects non-local targets.
  const forwarded = new Headers(request.headers);
  forwarded.set(PATHNAME_HEADER, `${pathname}${request.nextUrl.search}`);
  return NextResponse.next({ request: { headers: forwarded } });
}

function isPublicPath(pathname: string): boolean {
  return (
    PUBLIC_PATHS.has(pathname) ||
    PUBLIC_PATH_PREFIXES.some((prefix) => pathname.startsWith(prefix))
  );
}

// 공개 정적 파일은 정해진 경로만 제외한다.
// 이 앱에는 `public/` 파일이 없다. 더하면 여기에도 경로를 적는다.
export const config = {
  matcher: ["/((?!_next/static/|_next/image|favicon\\.ico$).*)"]
};
