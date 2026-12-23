import type { Metadata } from "next";
import { BackDismissRoot } from "@kor-travel/ui/back-dismiss";
import { connection } from "next/server";
import { AdminSessionRolesError, canReadLogsAndMetrics, resolveAdminSessionRoles } from "@/lib/roles";
import "./globals.css";
import { AppShell, type AppShellIdentity } from "@/components/layout/AppShell";
import { sessionIdentityRoles } from "@/lib/admin-identity";
import { adminUsernameFromEnv } from "@/lib/auth";
import { sessionIsValidInNode } from "@/lib/session-guard";
import { WebVitalsReporter } from "@/components/metrics/WebVitalsReporter";
import { GEO_ADMIN_AREA } from "@/lib/admin-pages";
import { Providers } from "./providers";

export const metadata: Metadata = {
  // 탭 제목은 상단 바 h1과 같은 "Geocoder Admin UI - 페이지" 형식(@kor-travel/ui formatAdminTitle)이다.
  // `template`이 없으면 `/admin/backups`가 맨 "백업/복원"만 보였다(issue #515).
  title: {
    default: GEO_ADMIN_AREA,
    template: `${GEO_ADMIN_AREA} - %s`
  },
  description: "도로명주소 지오코딩 운영 도구"
};

function showLogsAndMetrics() {
  try {
    return canReadLogsAndMetrics(resolveAdminSessionRoles());
  } catch (error) {
    if (!(error instanceof AdminSessionRolesError)) throw error;
    return false;
  }
}

/**
 * rail 하단 AdminIdentity(계정·권한). 유효한 세션에서만 만든다 — 로그인 화면의 RSC payload에 관리자
 * 이름·역할을 싣지 않는다. 세션 역할 설정이 잘못되면 역할 없이 `권한 확인 불가`로 보인다(요청은 프록시가 막는다).
 */
async function sessionIdentity(): Promise<AppShellIdentity | undefined> {
  if (!(await sessionIsValidInNode())) return undefined;
  try {
    return { name: adminUsernameFromEnv(), roles: sessionIdentityRoles(resolveAdminSessionRoles()), rolesStatus: "ok" };
  } catch (error) {
    if (!(error instanceof AdminSessionRolesError)) throw error;
    return { name: adminUsernameFromEnv(), roles: [], rolesStatus: "malformed" };
  }
}

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  await connection();
  const identity = await sessionIdentity();
  return (
    <html lang="ko">
      <body>
        <BackDismissRoot />
        <Providers>
          <WebVitalsReporter />
          <AppShell logsAndMetrics={showLogsAndMetrics()} identity={identity}>
            {children}
          </AppShell>
        </Providers>
      </body>
    </html>
  );
}
