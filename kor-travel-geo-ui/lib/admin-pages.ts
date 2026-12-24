import { ADMIN_HOME_MENU_LABEL } from "@kor-travel/ui/admin-menu";
import { OPS_COLLECTIONS_LABEL, opsMenuGroups, opsNavLabel } from "@kor-travel/ui/ops";
import { OPS_COLLECTION_LINKS, OPS_PATHS } from "@/lib/ops/links";
import { canReadLogsAndMetrics, isAdminSession } from "@/lib/roles";

/**
 * Admin 페이지 계약 상수 — 경로/제목(h1·네비 라벨)/짧은 설명의 단일 소스.
 * AppShell 네비, 각 page.tsx, 홈 화면, Playwright spec이 함께 소비한다.
 * (앱이 정한 아이콘은 여기 두지 않는다 — components/layout/admin-menu.tsx)
 */

export type AdminPageKey =
  | "home"
  | "sourceFiles"
  | "files"
  | "consistency"
  | "backups"
  | "opsOverview"
  | "opsDagster"
  | "opsFailures"
  | "opsSchedules"
  | "opsCollections"
  | "opsResources"
  | "opsDatasets"
  | "opsCalls"
  | "opsLogs"
  | "opsHistory"
  | "opsLoadLogs"
  | "tables"
  | "cache"
  | "apiCheck"
  | "audit"
  | "credentials"
  | "settings"
  | "load";

export interface AdminPageMeta {
  key: AdminPageKey;
  path: string;
  /** h1이자 사이드바 라벨. */
  title: string;
  /** 사이드바·홈 라벨이 제목과 다를 때(예: 운영 묶음의 "캐시 지표"). */
  navLabel?: string;
  /** PageHeader 부제 (간결한 한 줄, 없으면 미표시). */
  description?: string;
}

export const ADMIN_PAGES: Record<AdminPageKey, AdminPageMeta> = {
  home: {
    key: "home",
    path: "/admin",
    title: ADMIN_HOME_MENU_LABEL,
    description: "운영 상태 요약과 관리 기능 안내"
  },
  sourceFiles: {
    key: "sourceFiles",
    path: "/admin/source-files",
    title: "원천 파일",
    description: "주소 원천 파일 업로드부터 DB 반영까지"
  },
  files: {
    key: "files",
    path: "/admin/files",
    title: "파일 관리",
    description: "저장된 모든 파일의 연결·사용 현황 추적"
  },
  consistency: {
    key: "consistency",
    path: "/admin/consistency",
    title: "정합성 검증",
    description: "적재 데이터 검증 결과 확인과 수동 판정"
  },
  backups: {
    key: "backups",
    path: "/admin/backups",
    title: "백업/복원",
    // 공통 메뉴 표준 이름(AC-3 `백업`). 화면 제목은 그대로 둔다.
    navLabel: "백업",
    description: "DB 백업 생성 · 복원 · 운영 교체(Hot-swap)"
  },
  // 공용 운영 콘솔(common ops-console §3.1 IA를 /admin 접두에 맞춤).
  opsOverview: {
    key: "opsOverview",
    path: OPS_PATHS.overview,
    title: opsNavLabel("overview"),
    description: "실패 서명 · 진행 중 실행 · 의존성 상태 요약"
  },
  opsDagster: {
    key: "opsDagster",
    path: OPS_PATHS.dagster,
    title: opsNavLabel("dagster"),
    description: "코드 위치 · job별 최근 실행과 성공률"
  },
  opsFailures: {
    key: "opsFailures",
    path: OPS_PATHS.failures,
    title: opsNavLabel("failures"),
    description: "실패 서명별 묶음 · 확인 · 음소거"
  },
  opsSchedules: {
    key: "opsSchedules",
    path: OPS_PATHS.schedules,
    title: opsNavLabel("schedules"),
    description: "켜기·끄기 · 코드 기본값과 다른 상태 · tick 지연"
  },
  opsCollections: {
    key: "opsCollections",
    path: OPS_COLLECTION_LINKS.list,
    title: OPS_COLLECTIONS_LABEL,
    description: "백업·정리 일정의 다음 실행 · 겹침 · 부하"
  },
  opsResources: {
    key: "opsResources",
    path: OPS_PATHS.resources,
    title: opsNavLabel("resources"),
    description: "호스트 · 컨테이너 · 공유 실행 대기열 · PostgreSQL"
  },
  opsDatasets: {
    key: "opsDatasets",
    path: OPS_PATHS.datasets,
    title: opsNavLabel("datasets"),
    description: "갱신 주기 · SLA · 연속 실패"
  },
  opsCalls: {
    key: "opsCalls",
    path: OPS_PATHS.calls,
    title: opsNavLabel("calls"),
    description: "최근 24시간 외부 API 집계 · 인바운드 요청"
  },
  opsLogs: {
    key: "opsLogs",
    path: OPS_PATHS.logs,
    title: opsNavLabel("logs"),
    description: "시스템 · 실행 · 감사 · 요청 로그와 요청별 처리 흐름"
  },
  // 앱 확장 칸(/ops/x/<section>) — geo 운영 메타데이터.
  opsHistory: {
    key: "opsHistory",
    path: "/admin/ops/x/history",
    title: "운영 이력",
    description: "릴리스 · 스냅샷 · 유지보수 창 · 감사 이력과 성능 요약"
  },
  opsLoadLogs: {
    key: "opsLoadLogs",
    path: "/admin/ops/x/load-logs",
    title: "적재 작업 로그",
    description: "최근 적재 작업 로그 확인"
  },
  tables: {
    key: "tables",
    path: "/admin/tables",
    title: "테이블 통계",
    description: "PostgreSQL 테이블 행 수와 용량"
  },
  cache: {
    key: "cache",
    path: "/admin/cache",
    title: "캐시",
    navLabel: "캐시 지표",
    description: "외부 API 캐시 상태"
  },
  apiCheck: { key: "apiCheck", path: "/admin/api-test", title: "API 점검", description: "데이터베이스 연결 상태 확인" },
  audit: { key: "audit", path: "/admin/audit", title: "로그인·관리자 감사", description: "로그인과 관리자 작업 기록" },
  credentials: { key: "credentials", path: "/admin/credentials", title: "비밀번호·키", description: "계정과 비밀번호" },
  settings: {
    key: "settings",
    path: "/admin/settings",
    title: "설정",
    description: "지도 키 · 공개 API 키 · 저장소 설정"
  },
  // 레거시 스텁 — 네비에는 노출하지 않고 라우트만 유지한다.
  load: {
    key: "load",
    path: "/admin/load",
    title: "적재",
    description: "적재 관련 화면 안내"
  }
};

export interface AdminNavGroup {
  /** `buildAdminMenu` 그룹 id. 공용 운영 그룹은 `ops-*`, 시스템은 `system`이다. */
  id: string;
  title: string;
  keys: AdminPageKey[];
}

const extensions: AdminPageKey[] = ["sourceFiles", "opsHistory", "opsLoadLogs", "cache"];
const byPath = new Map(Object.values(ADMIN_PAGES).map(page => [page.path, page.key]));
// 앱 전용 링크 그룹(id `ops-extensions`) 이름. 원천 파일·운영 이력·적재 로그·캐시를 모은다(ui 1.6.1 `extensionsLabel`).
export const GEO_EXTENSIONS_LABEL = "원천·적재 도구";
/** 공용 운영 메뉴. 표준 항목의 아이콘도 여기서 온다. */
export const OPS_MENU_GROUPS = opsMenuGroups({
  extensionsLabel: GEO_EXTENSIONS_LABEL,
  capabilities: ["overview", "dagster", "failures", "datasets", "resources", "calls", "logs"],
  routes: OPS_PATHS,
  collections: OPS_COLLECTION_LINKS.list,
  extensions: extensions.map(id => {
    const page = ADMIN_PAGES[id];
    return { id, label: page.navLabel ?? page.title, href: page.path };
  })
});

/** 시스템 그룹의 표준 항목(AC-3: 파일 관리 → 백업 → 설정). 조회·진단 화면은 components/layout/admin-menu.tsx가 맨 끝에 붙인다. */
export const ADMIN_SYSTEM_KEYS = { files: "files", backup: "backups", settings: "settings", apiCheck: "apiCheck" } as const satisfies Record<
  string,
  AdminPageKey
>;

/**
 * 공통 메뉴 순서(kor-travel-common AC-1): 홈 → 앱 도메인 → 수집 파이프라인 → 모니터링 → 앱 전용 그룹(원천·적재 도구) → 시스템.
 * 홈 화면·레일·서랍이 함께 사용한다. 홈과 조회·진단(시스템 끝)은 메뉴(components/layout/admin-menu.tsx)가 더한다.
 */
export const ADMIN_NAV_GROUPS: AdminNavGroup[] = [
  { id: "data", title: "데이터 관리", keys: ["consistency"] },
  ...OPS_MENU_GROUPS.map(group => {
    const keys = group.items.map(item => byPath.get(item.href!)!);
    if (group.id === "ops-monitoring") keys.push("tables");
    return { id: group.id, title: group.label!, keys };
  }),
  { id: "system", title: "시스템", keys: Object.values(ADMIN_SYSTEM_KEYS) },
  { id: "admin-security", title: "보안·감사", keys: ["audit", "credentials"] }
];

const LOG_PAGES = new Set<string>([OPS_PATHS.resources, OPS_PATHS.calls, OPS_PATHS.logs]);

/** 이 권한으로 쓸 수 있는 화면인가. 메뉴와 홈 화면이 함께 쓴다. */
export function canOpenPage(href: string, roles: readonly string[] | null): boolean {
  if (href === ADMIN_PAGES.audit.path) return isAdminSession(roles);
  return !LOG_PAGES.has(href) || canReadLogsAndMetrics(roles);
}

/** 관리자 셸 상단 바의 영역 이름. 제목은 "Geocoder Admin UI - 페이지" 한 줄이다(@kor-travel/ui AdminShell). */
export const GEO_ADMIN_AREA = "Geocoder Admin UI";

/** 메뉴·로그인·첫 비밀번호 화면이 함께 쓰는 서비스 색. */
export const GEO_RAIL_SERVICE = "geo";

/**
 * 상단 바 h1과 document.title의 문자열. `@kor-travel/ui`의 `formatAdminTitle(GEO_ADMIN_AREA, title)`과
 * 같은 결과다(tests/unit/admin-pages.test.ts가 대조한다). Playwright 스펙이 React 없이 import할 수 있게
 * 여기서는 순수 함수로 둔다.
 */
export function adminPageHeading(title: string): string {
  return `${GEO_ADMIN_AREA} - ${title}`;
}

export interface DebugPageMeta {
  path: string;
  title: string;
  /** 메뉴 라벨(AC-4 한국어). 화면 제목은 API 이름을 그대로 둔다. */
  navLabel: string;
  description: string;
}

/** 조회·진단 화면의 경로/제목/설명 단일 소스(네비 라벨·상단 바·page.tsx가 함께 쓴다). 메뉴는 시스템 그룹 끝이다(AC-3). */
export const DEBUG_PAGES = {
  geocode: { path: "/debug/geocode", title: "Geocode", navLabel: "지오코딩 점검", description: "주소 좌표와 POI 반경 행정구역 확인" },
  reverse: { path: "/debug/reverse", title: "Reverse", navLabel: "역지오코딩 점검", description: "좌표 주변의 도로명·지번 후보 확인" },
  normalize: { path: "/debug/normalize", title: "Normalize", navLabel: "주소 정규화 점검", description: "주소 문자열의 행정구역·도로명 토큰 확인" },
  explain: { path: "/debug/explain", title: "Explain", navLabel: "실행 계획 점검", description: "운영 엔진과 같은 search_path에서 실행 계획 확인" }
} as const satisfies Record<string, DebugPageMeta>;

/** 현재 경로의 페이지 제목·설명(가장 긴 경로 일치). 서버 렌더 첫 화면의 상단 바 제목에 쓴다. */
export function pageMetaForPath(pathname: string): { title: string; description?: string } | undefined {
  const candidates: Array<{ path: string; title: string; description?: string }> = [
    ...Object.values(ADMIN_PAGES),
    ...Object.values(DEBUG_PAGES)
  ];
  let best: { path: string; title: string; description?: string } | undefined;
  for (const page of candidates) {
    const matches =
      page.path === ADMIN_PAGES.home.path
        ? pathname === page.path
        : pathname === page.path || pathname.startsWith(`${page.path}/`);
    if (matches && (!best || page.path.length > best.path.length)) best = page;
  }
  return best ? { title: best.title, description: best.description } : undefined;
}
