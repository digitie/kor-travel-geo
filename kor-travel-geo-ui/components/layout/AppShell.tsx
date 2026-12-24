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
import { AdminIdentity, type AdminIdentityRole, type AdminRolesStatus } from "@kor-travel/ui/admin-identity";
import { buildAdminMenu, type AdminSystemMenuItem } from "@kor-travel/ui/admin-menu";
import { AppMenu, type AppMenuGroup, type AppMenuLinkItem, type AppMenuLinkProps } from "@kor-travel/ui/app-menu";
import { AdminBrandLink, AdminLogoutButton, AdminShell } from "@kor-travel/ui/admin-shell";
import { DocumentNavLink } from "@/components/layout/DocumentNavLink";
import {
  ADMIN_NAV_GROUPS,
  ADMIN_PAGES,
  ADMIN_SYSTEM_KEYS,
  canOpenPage,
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
  opsCollections: CalendarClock,
  opsDatasets: Hourglass,
  opsResources: Cpu,
  opsCalls: ArrowRightLeft,
  opsLogs: Logs,
  opsHistory: ScrollText,
  opsLoadLogs: ScrollText,
  tables: Database,
  cache: BarChart3,
  settings: Settings,
  apiCheck: Activity,
  audit: ScrollText,
  credentials: Settings,
  load: FolderUp
};

const debugIcons: Record<keyof typeof DEBUG_PAGES, typeof Search> = {
  geocode: Search,
  reverse: MapPinned,
  normalize: Braces,
  explain: TerminalSquare
};

function menuItem(href: string, label: string, Icon: typeof Search): AppMenuLinkItem {
  return { id: href, href, label, exact: href === ADMIN_PAGES.home.path, icon: <Icon aria-hidden="true" className="size-4" /> };
}

function pageItem(key: AdminPageKey): AppMenuLinkItem {
  const page = ADMIN_PAGES[key];
  return menuItem(page.path, page.navLabel ?? page.title, adminIcons[key]);
}

/** 시스템 표준 항목은 라벨을 `buildAdminMenu`가 채운다(AC-3). */
function systemItem(key: AdminPageKey): AdminSystemMenuItem {
  const { id, href, exact, icon } = pageItem(key);
  return { id, href, exact, icon };
}

/**
 * 메뉴 그룹의 단일 정본. 공통 순서(kor-travel-common AC-1)는 `buildAdminMenu`가 강제한다:
 * 홈 → 데이터 관리 → 수집 파이프라인 → 모니터링 → 원천·적재 도구 → 시스템(파일 관리·백업·설정, 끝에 조회·진단).
 */
const COMMON_MENU_GROUPS: AppMenuGroup[] = buildAdminMenu({
  home: [pageItem("home")],
  domains: ADMIN_NAV_GROUPS.filter((group) => group.id !== "system" && group.id !== "admin-security" && !group.id.startsWith("ops-")).map((group) => ({
    id: group.id,
    label: group.title,
    items: group.keys.map(pageItem)
  })),
  ops: ADMIN_NAV_GROUPS.filter((group) => group.id.startsWith("ops-")).map((group) => ({
    id: group.id,
    label: group.title,
    items: group.keys.map(pageItem)
  })),
  security: { audit: systemItem("audit"), credentials: systemItem("credentials") },
  system: {
    files: systemItem(ADMIN_SYSTEM_KEYS.files),
    backup: systemItem(ADMIN_SYSTEM_KEYS.backup),
    settings: systemItem(ADMIN_SYSTEM_KEYS.settings),
    apiCheck: systemItem(ADMIN_SYSTEM_KEYS.apiCheck),
    extra: (Object.keys(DEBUG_PAGES) as Array<keyof typeof DEBUG_PAGES>).map((key) =>
      menuItem(DEBUG_PAGES[key].path, DEBUG_PAGES[key].navLabel, debugIcons[key])
    )
  }
});

const navHrefs = COMMON_MENU_GROUPS.flatMap((group) =>
  group.items.flatMap((item) => (item.href ? [item.href] : []))
);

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

function menuFor(roles: readonly string[] | null): AppMenuGroup[] {
  return COMMON_MENU_GROUPS.map(group => ({
    ...group, items: group.items.filter(item => !item.href || canOpenPage(item.href, roles))
  })).filter(group => group.items.length > 0);
}

/** rail 하단 계정·권한 표시(AC-6). 서버 레이아웃이 세션 사용자 이름과 역할 라벨을 넘긴다. */
export interface AppShellIdentity {
  name: string;
  roles: readonly AdminIdentityRole[];
  /** 세션 역할 설정을 읽지 못했으면 `malformed` — 역할 칸이 "권한 없음" 대신 "권한 확인 불가"다(AC-17). */
  rolesStatus?: AdminRolesStatus;
}

export function AppShell({
  children,
  sessionRoles,
  identity
}: {
  children: ReactNode;
  /** 로그인한 계정의 역할. 볼 수 있는 메뉴를 고른다. */
  sessionRoles: readonly string[] | null;
  identity?: AppShellIdentity;
}) {
  const pathname = usePathname() ?? "/";
  // 가장 긴 경로 일치로 서버 첫 렌더 제목과 현재 메뉴를 함께 정한다.
  const activeHref = navHrefs
    .filter((href) => isActive(pathname, href))
    .reduce<string | undefined>((best, href) => (!best || href.length > best.length ? href : best), undefined);
  // 서버 첫 렌더에도 상단 바가 "Geocoder Admin UI - 페이지"와 페이지 설명을 갖도록 정본(lib/admin-pages.ts)에서 정한다.
  // 메뉴 밖 경로(/admin/load 등)도 포함한다. 각 page의 PageHeader가 같은 값으로 덮어쓴다.
  const pageMeta = pageMetaForPath(pathname);

  // 로그인 화면과 인증 처리에는 셸을 추가하지 않는다.
  if (pathname === "/login" || pathname === "/password") return <>{children}</>;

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
          groups={menuFor(sessionRoles)}
          activeItemId={activeHref ?? null}
          pathname={pathname}
          label="주요 메뉴"
          linkComponent={GeoMenuLink}
          testId="geo-common-menu"
        />
      }
      railTone="brand"
      railService="geo"
      railFooter={({ collapsed }) => (
        <>
          <AdminIdentity
            collapsed={collapsed}
            name={identity?.name}
            roles={identity?.roles ?? []}
            rolesStatus={identity?.rolesStatus}
            testId="geo-admin-identity"
          />
          <AdminLogoutButton collapsed={collapsed} onLogout={logout} />
        </>
      )}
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
