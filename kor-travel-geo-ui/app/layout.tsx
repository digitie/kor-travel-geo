import type { Metadata } from "next";
import { connection } from "next/server";
import { AdminSessionRolesError, canReadLogsAndMetrics, resolveAdminSessionRoles } from "@/lib/roles";
import "./globals.css";
import { AppShell } from "@/components/layout/AppShell";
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

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  await connection();
  return (
    <html lang="ko">
      <body>
        <Providers>
          <WebVitalsReporter />
          <AppShell logsAndMetrics={showLogsAndMetrics()}>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
