import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CollectionsScreen } from "@/components/admin/ops/CollectionsScreen";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";

vi.mock("next/navigation", () => ({ usePathname: () => "/admin/ops/collections", useRouter: () => ({}) }));

const view = (text: string) => ({ cron: "0 6 * * *", text, period_seconds: 86_400, seasons: [], notes: [] });
const backup = {
  schedule: "backup_retention_janitor_daily", label: "오래된 백업 정리", kind: "internal", kind_label: "운영 작업",
  provides: "보관 기간이 지난 백업을 지운다", current: view("매일 06:00"), default: view("매일 06:00"),
  recommended: { ...view("매일 06:00"), reason: "하루 한 번이면 된다", decided_by_owner: false },
  matches_recommended: true, overlap_pending: false, recent_together_pending: false, seasonal: false, cadence: null, enabled: true, next_run_at: null, next_run_may_skip: false,
  last_run: null, last_load: null, crowded_runs: 0,
  edit: { editable: [], locked_reason: "운영 작업", min_interval_seconds: null, max_interval_seconds: null },
  revision: 0, applied: true, problem: null, allowed_actions: []
};
const fetchMock = vi.fn();
const json = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json" } });

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("수집 일정 화면", () => {
  it("조회 역할로 일정을 보고 주기를 바꾸는 단추는 없다", async () => {
    fetchMock.mockImplementation(async (path: string) => {
      if (path === "/api/auth/session") return json({ roles: ["source_file_viewer"], revision: "one" });
      if (path.endsWith("/collections")) return json({ data: { items: [backup] }, meta: {} });
      return json({ code: "DAGSTER_UNAVAILABLE", status: 503, title: "x", request_id: "r" }, 503);
    });
    render(
      <AdminRuntimeProvider value={{ sessionRoles: ["source_file_viewer"], opsLiveUrl: "" }}>
        <CollectionsScreen view={{ name: "list" }} />
      </AdminRuntimeProvider>
    );
    const links = await screen.findAllByRole("link", { name: "오래된 백업 정리" });
    expect(links[0]).toHaveAttribute("href", "/admin/ops/collections/backup_retention_janitor_daily");
    expect(screen.getAllByText("운영 작업").length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: /바꾸기/ })).toBeNull();
    // 시간표를 읽지 못해도 목록은 남는다.
    await waitFor(() => expect(fetchMock.mock.calls.map(([url]) => url)).toContain("/api/proxy/v1/ops/collections/timeline"));
    expect(screen.getAllByText("매일 06:00").length).toBeGreaterThan(0);
  });
});
