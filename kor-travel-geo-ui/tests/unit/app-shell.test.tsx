// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AdminHome } from "@/components/admin/AdminHome";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import { AppShell } from "@/components/layout/AppShell";
import { PageHeader } from "@/components/ui/PageHeader";
import { formatAdminTitle } from "@kor-travel/ui/admin-shell";
import { ADMIN_NAV_GROUPS, ADMIN_PAGES, DEBUG_PAGES, GEO_ADMIN_AREA, adminPageHeading } from "@/lib/admin-pages";

const pathname = { current: "/admin" };
vi.mock("next/navigation", () => ({
  usePathname: () => pathname.current
}));

const SIDEBAR_COLLAPSED_KEY = "kor-travel-geo:sidebar-collapsed";

function renderShell(path = "/admin") {
  pathname.current = path;
  return render(
    <AppShell sessionRoles={["destructive_admin"]}>
      <p>본문</p>
    </AppShell>
  );
}

describe("AppShell — Common AdminShell 연결", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.stubGlobal(
      "matchMedia",
      vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        addEventListener: () => {},
        removeEventListener: () => {},
        dispatchEvent: () => false,
        onchange: null
      }))
    );
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("조회 전용이면 자원 메뉴를 숨기고 확장 페이지는 가장 긴 경로로 구분한다", () => {
    pathname.current = "/admin/ops/x/history";
    render(<AppShell sessionRoles={["source_file_viewer"]}><PageHeader title="운영 이력" /></AppShell>);
    expect(screen.queryByRole("link", { name: "자원·실시간 지표" })).toBeNull();
    expect(screen.queryByRole("link", { name: "API 호출" })).toBeNull();
    expect(screen.queryByRole("link", { name: "로그·요청 타임라인" })).toBeNull();
    expect(screen.getByRole("link", { name: "테이블 통계" })).toHaveAttribute("href", "/admin/tables");
    expect(screen.getAllByText("원천·적재 도구")).toHaveLength(2);
  });

  it.each([
    ["source_file_viewer", false],
    ["source_file_manager", true],
    ["rebuild_operator", true],
    ["destructive_admin", true]
  ] as const)("홈 화면의 모니터링 그룹과 로그·지표 권한 — %s", (role, allowed) => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json([])));
    render(
      <QueryClientProvider client={new QueryClient()}>
        <AdminRuntimeProvider value={{ sessionRoles: [role], opsLiveUrl: "" }}>
          <AdminHome />
        </AdminRuntimeProvider>
      </QueryClientProvider>
    );
    const group = screen.getByRole("heading", { name: "모니터링" }).closest("section")!;
    const paths = within(group).getAllByRole("link").map(link => link.getAttribute("href"));
    expect(paths).toEqual(allowed ? ["/admin/ops/calls", "/admin/ops/logs", "/admin/tables"] : ["/admin/tables"]);
    expect(screen.queryAllByRole("link", { name: /자원·실시간 지표/ })).toHaveLength(allowed ? 1 : 0);
    expect(screen.getByRole("link", { name: /적재 작업 로그/ })).toHaveAttribute("href", "/admin/ops/x/load-logs");
  });

  it("첫 메뉴는 집 모양 홈이고, 모든 메뉴에 아이콘이 있으며 홈 화면의 바로가기와 같은 아이콘을 쓴다", () => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json([])));
    pathname.current = "/admin";
    render(
      <QueryClientProvider client={new QueryClient()}>
        <AdminRuntimeProvider value={{ sessionRoles: ["destructive_admin"], opsLiveUrl: "" }}>
          <AppShell sessionRoles={["destructive_admin"]}><AdminHome /></AppShell>
        </AdminRuntimeProvider>
      </QueryClientProvider>
    );
    const icon = (link: HTMLElement) => link.querySelector("svg")?.getAttribute("class")?.match(/lucide-[a-z0-9-]+/)?.[0];
    const menu = within(screen.getByRole("navigation", { name: "주요 메뉴" })).getAllByRole("link");
    expect(menu[0]).toHaveAccessibleName("홈");
    expect(icon(menu[0])).toBe("lucide-house");
    const icons = new Map(menu.map(link => [link.getAttribute("href"), icon(link)]));
    expect([...icons].filter(([, name]) => !name)).toEqual([]);
    const shortcuts = within(screen.getByRole("main")).getAllByRole("link").filter(link => icons.has(link.getAttribute("href")));
    expect(shortcuts.length).toBeGreaterThan(10);
    for (const link of shortcuts) expect(icon(link)).toBe(icons.get(link.getAttribute("href")));
  });

  it("로그 페이지에서는 운영 개요 대신 로그 메뉴 하나만 선택한다", () => {
    renderShell("/admin/ops/logs");
    const nav = screen.getByRole("navigation", { name: "주요 메뉴" });
    expect(within(nav).getByText("모니터링")).toBeInTheDocument();
    const current = within(nav).getByRole("link", { current: "page" });
    expect(current).toHaveAccessibleName("로그·요청 타임라인");
    expect(current).toHaveAttribute("href", "/admin/ops/logs");
  });

  it("공통 메뉴 순서(홈 → 데이터 관리 → 수집 파이프라인 → 모니터링 → 원천·적재 도구 → 시스템, 조회·진단은 맨 끝)로 렌더한다", () => {
    renderShell();
    const nav = screen.getByRole("navigation", { name: "주요 메뉴" });
    const links = within(nav).getAllByRole("link").map((link) => link.getAttribute("aria-label"));
    const debugLabels = Object.values(DEBUG_PAGES).map((page) => page.navLabel);
    expect(debugLabels).toEqual(["지오코딩 점검", "역지오코딩 점검", "주소 정규화 점검", "실행 계획 점검"]);
    expect(links[0]).toBe(ADMIN_PAGES.home.title);
    expect(links.slice(-6, -2)).toEqual(debugLabels);
    expect([...links.slice(1, -6), ...links.slice(-2)]).toEqual(
      ADMIN_NAV_GROUPS.flatMap((group) => group.keys.map((key) => ADMIN_PAGES[key].navLabel ?? ADMIN_PAGES[key].title))
    );
    expect(ADMIN_NAV_GROUPS.map((group) => group.title)).toEqual([
      "데이터 관리", "수집 파이프라인", "모니터링", "원천·적재 도구", "시스템", "보안·감사"
    ]);
    // 시스템 그룹 표준 항목 이름과 순서(AC-3): 파일 관리 → 백업 → 설정 → (개발·진단 도구).
    expect(links.slice(-10, -6)).toEqual(["파일 관리", "백업", "설정", "API 점검"]);
    for (const title of ADMIN_NAV_GROUPS.map((group) => group.title)) {
      expect(within(nav).getByText(title)).toBeInTheDocument();
    }
    expect(within(nav).queryByText("조회·진단")).toBeNull();
  });

  it("rail은 브랜드 색 어두운 면이고 하단에 계정·권한(역할 라벨)을 로그아웃 위에 둔다", () => {
    pathname.current = "/admin";
    render(
      <AppShell
        sessionRoles={["destructive_admin"]}
        identity={{ name: "ops-admin", roles: [{ key: "operator", label: "운영자" }] }}
      >
        <p>본문</p>
      </AppShell>
    );
    const rail = document.querySelector('[data-slot="admin-shell-rail"]')!;
    expect(rail).toHaveAttribute("data-tone", "brand");
    const identity = within(rail as HTMLElement).getByTestId("geo-admin-identity");
    expect(identity).toHaveTextContent("ops-admin");
    expect(identity).toHaveTextContent("운영자");
    expect(identity).not.toHaveTextContent("operator");
    const logout = within(rail as HTMLElement).getByRole("button", { name: "로그아웃" });
    expect(identity.compareDocumentPosition(logout) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("세션 역할 설정을 읽지 못하면 계정 표시는 권한 확인 불가다(AC-17)", () => {
    pathname.current = "/admin";
    render(
      <AppShell sessionRoles={null} identity={{ name: "ops-admin", roles: [], rolesStatus: "malformed" }}>
        <p>본문</p>
      </AppShell>
    );
    expect(screen.getAllByTestId("geo-admin-identity")[0]).toHaveTextContent("권한 확인 불가");
  });

  it("세션 정보가 없으면 계정 표시는 권한 없음이다", () => {
    renderShell();
    expect(screen.getAllByTestId("geo-admin-identity")[0]).toHaveTextContent("권한 없음");
  });

  it("운영 묶음은 공용 운영 콘솔 화면 뒤에 geo 원천·적재 도구 그룹을 두고 옛 Dagster·로그 메뉴는 없다", () => {
    renderShell();
    const nav = screen.getByRole("navigation", { name: "주요 메뉴" });
    const links = within(nav).getAllByRole("link");
    const labels = links.map((link) => link.getAttribute("aria-label"));
    const start = labels.indexOf("운영 개요");
    expect(labels.slice(start, start + 14)).toEqual([
      "운영 개요",
      "Dagster 카탈로그",
      "실패 알림",
      "스케줄·센서",
      "수집 일정",
      "데이터셋 신선도",
      "자원·실시간 지표",
      "API 호출",
      "로그·요청 타임라인",
      "테이블 통계",
      "원천 파일",
      "운영 이력",
      "적재 작업 로그",
      "캐시 지표"
    ]);
    const hrefs = links.map((link) => link.getAttribute("href"));
    expect(hrefs).toEqual(expect.arrayContaining(["/admin/ops", "/admin/ops/dagster", "/admin/ops/x/history"]));
    expect(hrefs).not.toContain("/admin/dagster");
    expect(hrefs).not.toContain("/admin/logs");
    expect(within(nav).getByText("수집 파이프라인")).toBeInTheDocument();
    expect(within(nav).getByText("원천·적재 도구")).toBeInTheDocument();
  });

  it("가장 긴 경로 일치 항목만 현재 페이지로 표시한다", () => {
    renderShell(`${ADMIN_PAGES.opsDagster.path}/jobs/load-day`);
    const nav = screen.getByRole("navigation", { name: "주요 메뉴" });
    const current = within(nav)
      .getAllByRole("link")
      .filter((link) => link.getAttribute("aria-current") === "page")
      .map((link) => link.getAttribute("aria-label"));
    expect(current).toEqual([ADMIN_PAGES.opsDagster.title]);
  });

  it("rail 접기 상태를 기존 숫자 형식으로 저장하고 다시 읽는다", () => {
    window.localStorage.setItem(SIDEBAR_COLLAPSED_KEY, "0");
    renderShell();
    fireEvent.click(screen.getByRole("button", { name: "좌측 메뉴 접기" }));
    expect(window.localStorage.getItem(SIDEBAR_COLLAPSED_KEY)).toBe("1");
    expect(screen.getByRole("button", { name: "좌측 메뉴 펼치기" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "좌측 메뉴 펼치기" }));
    expect(window.localStorage.getItem(SIDEBAR_COLLAPSED_KEY)).toBe("0");
  });

  it("로그인 화면은 shell 없이 children만 렌더한다", () => {
    renderShell("/login");
    expect(screen.getByText("본문")).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "주요 메뉴" })).not.toBeInTheDocument();
    expect(document.querySelector('[data-slot="admin-shell-rail"]')).toBeNull();
  });

  it("로그아웃 응답 대기 중 중복 요청을 차단하고 실패하면 다시 시도할 수 있다", async () => {
    let finish!: (response: Response) => void;
    const request = vi.fn(() => new Promise<Response>((resolve) => { finish = resolve; }));
    vi.stubGlobal("fetch", request);
    renderShell();
    const button = screen.getByRole("button", { name: "로그아웃" });
    fireEvent.click(button);
    expect(button).toBeEnabled();
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAttribute("aria-busy", "true");
    fireEvent.click(button);
    expect(request).toHaveBeenCalledTimes(1);
    expect(request).toHaveBeenCalledWith("/api/auth/logout", expect.objectContaining({ method: "POST" }));
    await act(async () => finish(new Response(null, { status: 503 })));
    expect(button).toHaveAttribute("aria-disabled", "false");
    expect(button).toHaveAccessibleDescription("로그아웃하지 못했습니다. 다시 시도해 주세요.");
  });

  it("로그아웃 실패를 알리고 화면에 머문다", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 500 })));
    renderShell();
    const [logout] = screen.getAllByRole("button", { name: "로그아웃" });
    await act(async () => {
      fireEvent.click(logout);
    });
    expect(await screen.findByRole("alert")).toHaveTextContent("로그아웃하지 못했습니다");
  });
  it("Common 상단 바 한 곳에 페이지 제목·설명·동작을 등록하고 본문 메타를 유지한다", () => {
    pathname.current = ADMIN_PAGES.opsHistory.path;
    render(
      <AppShell sessionRoles={["destructive_admin"]}>
        <PageHeader title="운영 이력" description="최근 운영 기록" actions={<button>새로 고침</button>} meta="기록 3건" />
        <p>본문</p>
      </AppShell>
    );
    const shell = document.querySelector('[data-slot="admin-shell"]');
    expect(shell).not.toBeNull();
    const main = screen.getByRole("main");
    const heading = screen.getByRole("heading", { level: 1, name: adminPageHeading("운영 이력") });
    const header = heading.closest("header");
    expect(header).not.toBeNull();
    expect(main.contains(header)).toBe(false);
    expect(within(header!).getByText("최근 운영 기록")).toBeInTheDocument();
    expect(within(header!).getByRole("button", { name: "새로 고침" })).toBeInTheDocument();
    expect(within(main).getByText("기록 3건")).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("link", { name: "본문으로 건너뛰기" })).toHaveAttribute("href", "#main-content");
    expect(main).toHaveAttribute("id", "main-content");
  });

  it("모바일 drawer는 같은 메뉴·로그아웃을 제공하고 Escape로 닫힌다", async () => {
    renderShell();
    fireEvent.click(screen.getByRole("button", { name: "메뉴 열기" }));
    const drawer = await screen.findByRole("dialog", { name: "주요 메뉴" });
    const nav = within(drawer).getByRole("navigation", { name: "주요 메뉴" });
    expect(within(nav).getByRole("link", { name: ADMIN_PAGES.sourceFiles.title })).toHaveAttribute(
      "href", ADMIN_PAGES.sourceFiles.path
    );
    expect(within(drawer).getByRole("button", { name: "로그아웃" })).toBeInTheDocument();
    fireEvent.keyDown(drawer, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("경로가 바뀌면 열린 drawer를 닫고 본문으로 포커스를 옮긴다", async () => {
    const view = renderShell();
    fireEvent.click(screen.getByRole("button", { name: "메뉴 열기" }));
    await screen.findByRole("dialog");
    pathname.current = ADMIN_PAGES.sourceFiles.path;
    view.rerender(<AppShell sessionRoles={["destructive_admin"]}><p>다음 본문</p></AppShell>);
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    await waitFor(() => expect(screen.getByRole("main")).toHaveFocus());
    const current = screen.getByRole("navigation", { name: "주요 메뉴" });
    expect(within(current).getByRole("link", { name: ADMIN_PAGES.sourceFiles.title })).toHaveAttribute(
      "aria-current", "page"
    );
  });

  it("기존 저장된 접힘 값을 읽어 축약 브랜드와 접근 가능한 메뉴를 제공한다", () => {
    window.localStorage.setItem(SIDEBAR_COLLAPSED_KEY, "1");
    renderShell();
    expect(screen.getByRole("button", { name: "좌측 메뉴 펼치기" })).toBeInTheDocument();
    const brand = screen.getByRole("link", { name: `GA — ${GEO_ADMIN_AREA} 홈` });
    expect(brand).toHaveTextContent("GA");
    expect(brand).toHaveAttribute("data-slot", "admin-brand-link");
    expect(brand).toHaveAttribute("href", ADMIN_PAGES.home.path);
    expect(brand).toHaveAttribute("title", GEO_ADMIN_AREA);
    expect(brand).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("link", { name: DEBUG_PAGES.geocode.navLabel })).toHaveAttribute("href", "/debug/geocode");
  });

  it("상단 바 한 줄에 \"Geocoder Admin UI - 페이지\" 제목과 작은 페이지 설명만 두고 앱 설명은 없다", () => {
    renderShell(ADMIN_PAGES.backups.path);
    const heading = screen.getByRole("heading", { level: 1 });
    expect(heading).toHaveTextContent(adminPageHeading(ADMIN_PAGES.backups.title));
    expect(heading).toHaveAttribute("title", formatAdminTitle(GEO_ADMIN_AREA, ADMIN_PAGES.backups.title));
    expect(document.querySelector('[data-slot="admin-shell-description"]')).toHaveTextContent(
      ADMIN_PAGES.backups.description ?? ""
    );
    expect(screen.getByRole("link", { name: "Geocoder Admin UI 홈" })).toHaveTextContent(
      "Geocoder Admin UI"
    );
  });

  it("메뉴 밖 경로와 조회·진단 화면도 정본 제목·설명을 서버 첫 렌더에 둔다", () => {
    renderShell(ADMIN_PAGES.load.path);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(adminPageHeading(ADMIN_PAGES.load.title));
  });

  it("조회·진단 화면의 설명도 상단 바에 둔다", () => {
    renderShell(DEBUG_PAGES.reverse.path);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(adminPageHeading(DEBUG_PAGES.reverse.title));
    expect(document.querySelector('[data-slot="admin-shell-description"]')).toHaveTextContent(
      DEBUG_PAGES.reverse.description
    );
  });

  it("브랜드 링크는 현재 페이지 표시(aria-current)를 메뉴와 겹쳐 달지 않는다", () => {
    renderShell(ADMIN_PAGES.home.path);
    expect(screen.getByRole("link", { name: `${GEO_ADMIN_AREA} 홈` })).not.toHaveAttribute("aria-current");
  });
});
