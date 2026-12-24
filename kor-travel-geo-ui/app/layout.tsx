import type { Metadata } from "next";
import { BackDismissRoot } from "@kor-travel/ui/back-dismiss";
import { connection } from "next/server";
import { accountSessionRoles } from "@/lib/roles";
import "./globals.css";
import { AppShell, type AppShellIdentity } from "@/components/layout/AppShell";
import { sessionIdentityRoles } from "@/lib/admin-identity";
import { adminInNode } from "@/lib/session-guard";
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

/** 로그인하지 않은 화면의 RSC payload에는 계정 이름과 권한을 싣지 않는다. */
async function signedIn(): Promise<{ sessionRoles: readonly string[] | null; identity?: AppShellIdentity }> {
  const admin = await adminInNode();
  if (admin.status !== "valid") return { sessionRoles: null };
  return {
    sessionRoles: accountSessionRoles(admin.roles),
    identity: { name: admin.actor, roles: sessionIdentityRoles(admin.roles), rolesStatus: "ok" }
  };
}

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  await connection();
  const { sessionRoles, identity } = await signedIn();
  return (
    <html lang="ko">
      <body>
        <BackDismissRoot />
        <Providers>
          <WebVitalsReporter />
          <AppShell sessionRoles={sessionRoles} identity={identity}>
            {children}
          </AppShell>
        </Providers>
      </body>
    </html>
  );
}
