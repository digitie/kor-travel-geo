// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";
// rail·모바일 drawer·상단 바는 Common AdminShell을 사용한다. Geo 경로·문서 이동·인증은 유지한다.

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { AdminIdentity, type AdminIdentityRole, type AdminRolesStatus } from "@kor-travel/ui/admin-identity";
import { AppMenu, type AppMenuGroup, type AppMenuLinkProps } from "@kor-travel/ui/app-menu";
import { AdminBrandLink, AdminLogoutButton, AdminShell } from "@kor-travel/ui/admin-shell";
import { DocumentNavLink } from "@/components/layout/DocumentNavLink";
import { ADMIN_MENU_GROUPS } from "@/components/layout/admin-menu";
import { ADMIN_PAGES, canOpenPage, GEO_ADMIN_AREA, GEO_RAIL_SERVICE, pageMetaForPath } from "@/lib/admin-pages";
import { notifyGeoLogout } from "@/lib/ops/session-events";

const navHrefs = ADMIN_MENU_GROUPS.flatMap((group) =>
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
  return ADMIN_MENU_GROUPS.map(group => ({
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
          ariaLabel={`${collapsed ? "GA — " : ""}${GEO_ADMIN_AREA} ${ADMIN_PAGES.home.title}`}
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
      railService={GEO_RAIL_SERVICE}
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
