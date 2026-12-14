// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import OpsCallsPage from "@/app/admin/ops/calls/page";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import { opsRequestHref } from "@/lib/ops/links";
import { readGeoOps } from "@/lib/ops/log-read";

vi.mock("next/navigation", () => ({ usePathname: () => "/admin/ops/calls" }));

const roles = ["rebuild_operator"];
const session = { roles, revision: "test" };
const id = "01JQFWTZFP2T9K7F5DVPF4Y1CR";
const at = "2026-12-14T01:00:00Z";
const meta = { request_id: id, duration_ms: 1, generated_at: at };
const outbound = {
  data: {
    window_from: "2026-12-13T01:00:00Z",
    window_to: at,
    targets: [{ target: "juso", calls: 20, errors: 1, p95_ms: 1500 }]
  },
  meta: { ...meta, sources: [{ name: "geo", status: "stale", checked_at: at }] }
};
const inbound = {
  request_log_id: "r_1", request_id: id, at, method: "GET", route: "/v2/geocode?q=PRIVATE",
  status: 200, duration_ms: 9, url: "https://PRIVATE.invalid/", client: "PRIVATE", payload: "PRIVATE"
};

const fetchMock = vi.fn();

function show(sessionRoles: string[] | null = roles, sessionRolesError: string | null = null) {
  return render(
    <AdminRuntimeProvider value={{ sessionRoles, sessionRolesError, opsLiveUrl: "" }}>
      <OpsCallsPage />
    </AdminRuntimeProvider>
  );
}

function openInbound() {
  const tab = screen.getByRole("tab", { name: "인바운드 요청" });
  fireEvent.mouseDown(tab, { button: 0 });
  fireEvent.click(tab);
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockResolvedValueOnce(Response.json(session));
});

afterEach(() => {
  fetchMock.mockReset();
  vi.unstubAllGlobals();
});

describe("Geo API 호출", () => {
  it.each([["source_file_viewer"], [null]])("직접 이동해도 로그 권한이 없으면 요청하지 않는다 (%s)", role => {
    show(role ? [role] : null);
    expect(screen.getByRole("alert")).toHaveTextContent("ops:logs");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("잘못된 역할 설정은 세션 조회 전에 차단한다", () => {
    show(roles, "PRIVATE");
    expect(screen.getByRole("alert")).toHaveTextContent("역할 설정");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("서버 기본 집계와 표본 안내를 먼저 표시하고 요청 탭에서만 서명 커서를 전달한다", async () => {
    fetchMock.mockResolvedValueOnce(Response.json(outbound))
      .mockResolvedValueOnce(Response.json({
        data: { items: [inbound] }, meta: { ...meta, page: { page_size: 50, next_cursor: "a+/=" } }
      }))
      .mockResolvedValueOnce(Response.json({
        data: { items: [] }, meta: { ...meta, page: { page_size: 50, next_cursor: null } }
      }));
    show();
    expect(await screen.findByText("juso")).toBeVisible();
    expect(screen.getAllByRole("tab").map(tab => tab.textContent)).toEqual(["상위 API별", "인바운드 요청"]);
    expect(screen.getByRole("tab", { name: "상위 API별" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText(/일반 조회의 10%/)).toBeVisible();
    expect(screen.getByText(/일부 원천/)).toBeVisible();
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["/api/auth/session", "/api/proxy/v1/ops/calls/outbound"]);
    openInbound();
    expect(await screen.findByRole("link", { name: id })).toHaveAttribute("href", "/admin/ops/logs?request_id=" + id);
    expect(opsRequestHref("../other")).toBeNull();
    expect(fetchMock).toHaveBeenLastCalledWith("/api/proxy/v1/ops/calls/inbound?page_size=50",
      expect.objectContaining({ signal: expect.any(AbortSignal), cache: "no-store" }));
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    expect(await screen.findByText("기록된 인바운드 요청이 없습니다.")).toBeVisible();
    expect(fetchMock.mock.calls[3][0]).toBe("/api/proxy/v1/ops/calls/inbound?page_size=50&cursor=a%2B%2F%3D");
    expect(screen.getByRole("button", { name: "다음" })).toBeDisabled();
  });

  it("표와 JSON에 원본 URL·검색어·클라이언트 정보가 남지 않는다", async () => {
    fetchMock.mockResolvedValueOnce(Response.json(outbound))
      .mockResolvedValueOnce(Response.json({ data: { items: [inbound] }, meta }));
    show();
    await screen.findByText("juso");
    openInbound();
    expect(await screen.findByText("GET /v2/geocode")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: /JSON 보기/ }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("r_1");
    expect(dialog).not.toHaveTextContent(/PRIVATE|"client"|"url"/);
  });

  it("인바운드 403은 앞서 연 외부 집계도 폐기하고 거부 원문을 숨긴다", async () => {
    fetchMock.mockResolvedValueOnce(Response.json(outbound))
      .mockResolvedValueOnce(Response.json({ code: "SCOPE_DENIED", detail: "PRIVATE" }, { status: 403 }));
    show();
    await screen.findByText("juso");
    openInbound();
    expect(await screen.findByRole("alert")).toHaveTextContent("세션");
    expect(document.body).not.toHaveTextContent(/juso|PRIVATE/);
    expect(screen.queryByRole("tab")).toBeNull();
  });

  it("이전 화면에서 취소한 조회의 늦은 403은 현재 화면을 닫지 않는다", async () => {
    fetchMock.mockResolvedValueOnce(Response.json(outbound))
      .mockResolvedValueOnce(Response.json({}, { status: 403 }));
    show();
    await screen.findByText("juso");
    const controller = new AbortController();
    const old = readGeoOps(controller.signal, "/logs");
    controller.abort();
    await expect(old).rejects.toMatchObject({ name: "AbortError" });
    expect(screen.getByText("juso")).toBeVisible();
  });
});
