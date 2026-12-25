import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { BackupsPanel } from "@/components/admin/BackupsPanel";
import { renderAs } from "./helpers/render-as";

const apiMocks = vi.hoisted(() => ({
  postJson: vi.fn(),
  requestJson: vi.fn()
}));

vi.mock("@/lib/api", () => ({
  API_BASE: "/api/proxy",
  backendPath: (path: string) =>
    path.startsWith("/v1") || path.startsWith("/v2") ? path : `/v1${path}`,
  getErrorMessage: (error: unknown) =>
    error instanceof Error ? error.message : String(error),
  postJson: apiMocks.postJson,
  requestJson: apiMocks.requestJson
}));

const ARTIFACT = {
  artifact_id: "art-1",
  artifact_type: "db_backup",
  state: "available",
  display_name: "backup-202606.tar.zst",
  size_bytes: 1024,
  sha256: "abc123",
  manifest: { backup: { profile: "serving-ready" } }
};

function mockApiByPath() {
  apiMocks.requestJson.mockImplementation(async (path: string) => {
    if (path.startsWith("/admin/backups/allowed-dirs")) {
      return { dirs: [], default_dir: null };
    }
    if (path.startsWith("/admin/backups")) {
      return [ARTIFACT];
    }
    if (path.startsWith("/admin/jobs")) {
      return [];
    }
    return [];
  });
}

// radix Tabs 트리거는 mousedown으로 활성화된다 (AdminTabs).
function selectTab(name: string) {
  fireEvent.mouseDown(screen.getByRole("tab", { name }));
}

describe("BackupsPanel tab shell (T-248)", () => {
  beforeEach(() => {
    apiMocks.requestJson.mockReset();
    apiMocks.postJson.mockReset();
    mockApiByPath();
  });

  it("renders the five workflow tabs and the overview next-action guide", async () => {
    renderAs("admin", <BackupsPanel />);
    const tablist = await screen.findByRole("tablist", { name: "백업/복원 관리 탭" });
    expect(tablist).toBeTruthy();
    expect(tablist).toHaveClass("case-tab-list");
    for (const label of ["개요", "백업", "복원", "DB 교체", "작업"]) {
      expect(screen.getByRole("tab", { name: label })).toBeTruthy();
    }
    // overview is the default tab → the workflow guide is shown
    expect(screen.getByText("백업/복원 다음 액션")).toBeTruthy();
    await waitFor(() =>
      expect(screen.getByText(/사용 가능한 백업 1개/)).toBeTruthy()
    );
    // CLI-only steps carry a badge and keep the command behind a collapsible
    expect(screen.getAllByText("CLI 전용").length).toBe(2);
  });

  it("운영자에게는 복원 화면과 백업본 내려받기·삭제가 없다", async () => {
    renderAs("operator", <BackupsPanel initialTab="restore" />);
    expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual(["개요", "백업", "작업"]);
    expect(screen.getByText("백업/복원 다음 액션")).toBeTruthy();
    selectTab("백업");
    expect((await screen.findAllByRole("button", { name: "manifest 보기" })).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "삭제" })).toBeNull();
    expect(screen.queryByRole("link", { name: "다운로드" })).toBeNull();
  });

  it("switches to the backup tab and shows the create form + artifacts list", async () => {
    renderAs("admin", <BackupsPanel />);
    await screen.findByRole("tablist", { name: "백업/복원 관리 탭" });
    selectTab("백업");
    expect(screen.getByText("DB 백업")).toBeTruthy();
    expect(screen.getByText("백업본")).toBeTruthy();
    // profile 설명이 폼 안에 노출된다 (backupProfileDescriptions)
    expect(screen.getByText(/복원 후 바로 운영 가능/)).toBeTruthy();
    // the artifacts list is the shared VirtualTable (rows are windowed, so assert the
    // table mounted with the loaded data via its search box + count "1 / 1")
    expect(screen.getByLabelText("목록 검색")).toBeTruthy();
    await waitFor(() => expect(screen.getByText("1 / 1")).toBeTruthy());
    // T-291e: 백업 시점 토큰 컬럼. VirtualTable's row body needs jsdom height mocking to
    // render (not set up in this file — see virtual-table.test.tsx), but its header renders
    // unconditionally from getHeaderGroups(), independent of the row virtualizer — so the
    // column's existence is verifiable here without adding that broader mocking.
    expect(screen.getByRole("columnheader", { name: "백업 시점 토큰" })).toBeTruthy();
  });

  it("작업은 종류별로 최신순으로 받고, 받은 만큼만 정렬하는 단추는 두지 않는다", async () => {
    const job = (job_id: string, kind: string) => ({ job_id, kind, state: "done", progress: 1 });
    apiMocks.requestJson.mockImplementation(async (path: string) => {
      if (path === "/admin/jobs?kind=db_backup&limit=50") return [job("b-new", "db_backup"), job("b-old", "db_backup")];
      if (path === "/admin/jobs?kind=db_restore&limit=50") return [{ ...job("r-new", "db_restore"), state: "running" }];
      if (path.startsWith("/admin/backups/allowed-dirs")) return { dirs: [], default_dir: null };
      return path.startsWith("/admin/backups") ? [ARTIFACT] : [];
    });
    renderAs("admin", <BackupsPanel />);
    selectTab("작업");
    const table = await screen.findByRole("table", { name: "백업/복원 작업 목록" });
    await within(table).findByText("b-new");
    expect(within(table).getAllByText(/^[br]-(new|old)$/).map((cell) => cell.textContent)).toEqual(["r-new", "b-new", "b-old"]);
    expect(screen.getByText(/각각 최근 50건씩 최신순으로/)).toBeInTheDocument();
    expect(document.querySelector("[aria-sort]")).toBeNull();
    selectTab("백업");
    expect(screen.getByText(/최근 50건을 최신순으로 보여 줍니다\. 검색도/)).toBeInTheDocument();
    expect(document.querySelector("[aria-sort]")).toBeNull();
  });

  it("shows the hot-swap plan UI (T-250)", async () => {
    renderAs("admin", <BackupsPanel />);
    await screen.findByRole("tablist", { name: "백업/복원 관리 탭" });
    selectTab("DB 교체");
    expect(screen.getByText("1 · DB 교체 계획")).toBeTruthy();
    expect(screen.getByRole("button", { name: "계획 만들기" })).toBeTruthy();
    // capability unknown (endpoint returned a non-capabilities body) → nothing is blocked
    expect(screen.queryByText(/공용 DB instance에서는 지원하지 않음/)).toBeNull();
  });

  it("T-312: reads /admin/db-capabilities and gates drill/restore/hot-swap on a shared instance", async () => {
    apiMocks.requestJson.mockImplementation(async (path: string) => {
      if (path === "/admin/db-capabilities") {
        return {
          mode: "auto",
          supported: false,
          reason: "role kor_travel_geo_app: CREATEDB 권한 없음",
          checked_at: "2026-09-29T00:00:00Z"
        };
      }
      if (path.startsWith("/admin/backups/allowed-dirs")) return { dirs: [], default_dir: null };
      if (path.startsWith("/admin/backups")) return [ARTIFACT];
      return [];
    });

    renderAs("admin", <BackupsPanel />);
    await screen.findByRole("tablist", { name: "백업/복원 관리 탭" });
    expect(apiMocks.requestJson).toHaveBeenCalledWith("/admin/db-capabilities");
    // overview: restore drill (3) and restore/hot-swap (4) steps carry the note
    await waitFor(() =>
      expect(
        screen.getAllByText("공용 DB instance에서는 지원하지 않음 — 운영자가 manager ktdctl로 수행")
          .length
      ).toBe(2)
    );

    selectTab("복원");
    expect(screen.getByText(/DB 복원: 공용 DB instance에서는 지원하지 않음/)).toBeTruthy();

    selectTab("DB 교체");
    expect(screen.getByText(/DB 교체: 공용 DB instance에서는 지원하지 않음/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("복원된 DB 이름"), {
      target: { value: "kor_travel_geo_restore" }
    });
    expect(
      (screen.getByRole("button", { name: "계획 만들기" }) as HTMLButtonElement).disabled
    ).toBe(true);
  });
});
