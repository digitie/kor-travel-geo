// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
// rail·모바일 drawer·상단 바는 Common AdminShell을 사용한다. Geo 경로·문서 이동·인증은 유지한다.

import {
  Activity,
  Archive,
  ArrowRightLeft,
  BarChart3,
  BellRing,
  Braces,
  CalendarClock,
  Database,
  Files,
  FolderUp,
  Hourglass,
  Cpu,
  LayoutDashboard,
  ListChecks,
  Logs,
  MapPinned,
  ScrollText,
  Search,
  Settings,
  TerminalSquare,
  Workflow
} from "lucide-react";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { AppMenu, type AppMenuLinkProps } from "@kor-travel/ui/app-menu";
import { AdminBrandLink, AdminLogoutButton, AdminShell } from "@kor-travel/ui/admin-shell";
import { DocumentNavLink } from "@/components/layout/DocumentNavLink";
import {
  ADMIN_NAV_GROUPS,
  ADMIN_PAGES,
  isViewerPage,
  DEBUG_PAGES,
  GEO_ADMIN_AREA,
  pageMetaForPath,
  type AdminPageKey
} from "@/lib/admin-pages";
import { notifyGeoLogout } from "@/lib/ops/session-events";

const adminIcons: Record<AdminPageKey, typeof Search> = {
  home: LayoutDashboard,
  sourceFiles: FolderUp,
  files: Files,
  consistency: ListChecks,
  backups: Archive,
  opsOverview: Activity,
  opsDagster: Workflow,
  opsFailures: BellRing,
  opsSchedules: CalendarClock,
  opsDatasets: Hourglass,
  opsResources: Cpu,
  opsCalls: ArrowRightLeft,
  opsLogs: Logs,
  opsHistory: ScrollText,
  opsLoadLogs: ScrollText,
  tables: Database,
  cache: BarChart3,
  settings: Settings,
  load: FolderUp
};

type NavItem = { href: string; label: string; icon: typeof Search };
type NavGroup = { group: string | null; items: NavItem[] };

/** 메뉴 그룹의 단일 정본. map처럼 개요(라벨 없는 root)가 먼저 오고, 기능 그룹이 뒤따른다. */
const NAV_GROUPS: NavGroup[] = [
  {
    group: null,
    items: [{ href: ADMIN_PAGES.home.path, label: ADMIN_PAGES.home.title, icon: LayoutDashboard }]
  },
  ...ADMIN_NAV_GROUPS.map((group) => ({
    group: group.title,
    items: group.keys.map((key) => ({
      href: ADMIN_PAGES[key].path,
      label: ADMIN_PAGES[key].navLabel ?? ADMIN_PAGES[key].title,
      icon: adminIcons[key]
    }))
  })),
  {
    group: "조회·진단",
    items: [
      { href: DEBUG_PAGES.geocode.path, label: DEBUG_PAGES.geocode.title, icon: Search },
      { href: DEBUG_PAGES.reverse.path, label: DEBUG_PAGES.reverse.title, icon: MapPinned },
      { href: DEBUG_PAGES.normalize.path, label: DEBUG_PAGES.normalize.title, icon: Braces },
      { href: DEBUG_PAGES.explain.path, label: DEBUG_PAGES.explain.title, icon: TerminalSquare }
    ]
  }
];

const COMMON_MENU_GROUPS = NAV_GROUPS.map((group) => ({
  id: group.group ?? "root",
  label: group.group ?? undefined,
  items: group.items.map(({ href, label, icon: Icon }) => ({
    id: href,
    href,
    label,
    exact: href === ADMIN_PAGES.home.path,
    icon: <Icon aria-hidden="true" className="size-4" />
  }))
}));

const navHrefs = NAV_GROUPS.flatMap((group) => group.items.map((item) => item.href));

const SIDEBAR_COLLAPSED_KEY = "kor-travel-geo:sidebar-collapsed";
const MAIN_CONTENT_ID = "main-content";

function isActive(pathname: string, href: string) {
  if (href === ADMIN_PAGES.home.path) return pathname === href;
  return pathname === href || pathname.startsWith(`${href}/`);
}

/** 전체 문서 이동(geo는 RSC 소프트 이동 대신 문서 이동을 쓴다 — navigation.spec). */
function GeoMenuLink({ children, className, ...props }: AppMenuLinkProps) {
  return (
    <DocumentNavLink
      {...props}
      ariaLabel={props["aria-label"]}
      markCurrent={false}
      className={className}
      title={props.title ?? props["aria-label"]}
    >
      {children}
    </DocumentNavLink>
  );
}

const VIEWER_MENU = COMMON_MENU_GROUPS.map(group => ({
  ...group, items: group.items.filter(item => isViewerPage(item.href))
})).filter(group => group.items.length > 0);

export function AppShell({ children, logsAndMetrics }: { children: ReactNode; logsAndMetrics: boolean }) {
  const pathname = usePathname() ?? "/";
  // 가장 긴 경로 일치로 서버 첫 렌더 제목과 현재 메뉴를 함께 정한다.
  const activeHref = navHrefs
    .filter((href) => isActive(pathname, href))
    .reduce<string | undefined>((best, href) => (!best || href.length > best.length ? href : best), undefined);
  // 서버 첫 렌더에도 상단 바가 "Geocoder Admin UI - 페이지"와 페이지 설명을 갖도록 정본(lib/admin-pages.ts)에서 정한다.
  // 메뉴 밖 경로(/admin/load 등)도 포함한다. 각 page의 PageHeader가 같은 값으로 덮어쓴다.
  const pageMeta = pageMetaForPath(pathname);

  // 로그인 화면과 인증 처리에는 셸을 추가하지 않는다.
  if (pathname === "/login") return <>{children}</>;

  return (
    <AdminShell
      area={GEO_ADMIN_AREA}
      title={pageMeta?.title}
      description={pageMeta?.description}
      navigationKey={pathname}
      collapsedStorageKey={SIDEBAR_COLLAPSED_KEY}
      mainId={MAIN_CONTENT_ID}
      mainClassName="px-4 pt-4 pb-6 sm:px-6"
      labels={{
        menu: "주요 메뉴",
        collapseRail: "좌측 메뉴 접기",
        expandRail: "좌측 메뉴 펼치기"
      }}
      brand={({ collapsed }) => (
        <AdminBrandLink
          linkComponent={GeoMenuLink}
          href={ADMIN_PAGES.home.path}
          brand={GEO_ADMIN_AREA}
          compact="GA"
          collapsed={collapsed}
          ariaLabel={`${collapsed ? "GA — " : ""}${GEO_ADMIN_AREA} 관리 홈`}
          title={GEO_ADMIN_AREA}
        />
      )}
      menu={
        <AppMenu
          selection="solid"
          groups={logsAndMetrics ? COMMON_MENU_GROUPS : VIEWER_MENU}
          activeItemId={activeHref ?? null}
          pathname={pathname}
          label="주요 메뉴"
          linkComponent={GeoMenuLink}
          testId="geo-common-menu"
        />
      }
      railFooter={({ collapsed }) => <AdminLogoutButton collapsed={collapsed} onLogout={logout} />}
    >
      {children}
    </AdminShell>
  );
}

async function logout() {
  const response = await fetch("/api/auth/logout", {
    method: "POST",
    signal: AbortSignal.timeout(5000)
  });
  if (!response.ok) throw new Error("logout failed");
  notifyGeoLogout();
  // 인증 컨텍스트와 클라이언트 캐시를 폐기하려 전체 문서를 새로 연다.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.assign("/login");
}
