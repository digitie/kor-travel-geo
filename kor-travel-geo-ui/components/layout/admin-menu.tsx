// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 관리자 메뉴의 단일 정본. 레일·서랍(AppShell)과 홈 화면의 바로가기가 함께 쓴다.

import {
  BarChart3,
  Braces,
  Database,
  FolderUp,
  ListChecks,
  MapPinned,
  ScrollText,
  Search,
  TerminalSquare
} from "lucide-react";
import type { ReactNode } from "react";
import { adminHomeItem, buildAdminMenu, type AdminSystemMenuItem } from "@kor-travel/ui/admin-menu";
import type { AppMenuGroup, AppMenuLinkItem } from "@kor-travel/ui/app-menu";
import {
  ADMIN_NAV_GROUPS,
  ADMIN_PAGES,
  ADMIN_SYSTEM_KEYS,
  DEBUG_PAGES,
  OPS_MENU_GROUPS,
  type AdminPageKey
} from "@/lib/admin-pages";

/** Geo에만 있는 화면의 아이콘. 이름이 정해진 공용 항목은 넘기지 않고 공용 기본 아이콘을 쓴다(AC-5). */
const appIcons: Partial<Record<AdminPageKey, typeof Search>> = {
  sourceFiles: FolderUp,
  consistency: ListChecks,
  opsHistory: ScrollText,
  opsLoadLogs: ScrollText,
  tables: Database,
  cache: BarChart3
};

const debugIcons: Record<keyof typeof DEBUG_PAGES, typeof Search> = {
  geocode: Search,
  reverse: MapPinned,
  normalize: Braces,
  explain: TerminalSquare
};

const opsIcons = new Map(OPS_MENU_GROUPS.flatMap((group) => group.items.map((item) => [item.href, item.icon] as const)));

function menuItem(href: string, label: string, Icon?: typeof Search): AppMenuLinkItem {
  return {
    id: href,
    href,
    label,
    icon: Icon ? <Icon aria-hidden="true" className="size-4" /> : opsIcons.get(href)
  };
}

function pageItem(key: AdminPageKey): AppMenuLinkItem {
  const page = ADMIN_PAGES[key];
  return menuItem(page.path, page.navLabel ?? page.title, appIcons[key]);
}

/** 표준 항목의 이름과 아이콘은 공용 메뉴가 채운다(AC-3·AC-5). */
function standardItem(key: AdminPageKey): AdminSystemMenuItem {
  const { path } = ADMIN_PAGES[key];
  return { id: path, href: path };
}

/**
 * 공통 순서(kor-travel-common AC-1)는 `buildAdminMenu`가 강제한다:
 * 홈 → 데이터 관리 → 수집 파이프라인 → 모니터링 → 원천·적재 도구 → 시스템(파일 관리·백업·설정, 끝에 조회·진단).
 */
export const ADMIN_MENU_GROUPS: AppMenuGroup[] = buildAdminMenu({
  home: [adminHomeItem(standardItem("home"))],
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
  security: { audit: standardItem("audit"), credentials: standardItem("credentials") },
  system: {
    files: standardItem(ADMIN_SYSTEM_KEYS.files),
    backup: standardItem(ADMIN_SYSTEM_KEYS.backup),
    settings: standardItem(ADMIN_SYSTEM_KEYS.settings),
    apiCheck: standardItem(ADMIN_SYSTEM_KEYS.apiCheck),
    extra: (Object.keys(DEBUG_PAGES) as Array<keyof typeof DEBUG_PAGES>).map((key) =>
      menuItem(DEBUG_PAGES[key].path, DEBUG_PAGES[key].navLabel, debugIcons[key])
    )
  }
});

const iconByHref = new Map(ADMIN_MENU_GROUPS.flatMap((group) => group.items.map((item) => [item.href, item.icon] as const)));

/** 메뉴에 보이는 것과 같은 아이콘. */
export function adminPageIcon(key: AdminPageKey): ReactNode {
  return iconByHref.get(ADMIN_PAGES[key].path);
}
