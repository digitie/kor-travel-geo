// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import Overview from "@/app/admin/ops/page";
import Catalog from "@/app/admin/ops/dagster/page";
import Job from "@/app/admin/ops/dagster/jobs/[jobKey]/page";
import Run from "@/app/admin/ops/dagster/runs/[runId]/page";
import Failures from "@/app/admin/ops/failures/page";
import Datasets from "@/app/admin/ops/datasets/page";
import Collections from "@/app/admin/ops/collections/page";
import Schedules from "@/app/admin/ops/schedules/page";
import History from "@/app/admin/ops/x/history/page";
import LoadLogs from "@/app/admin/ops/x/load-logs/page";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { useGeoOpsActions } from "@/lib/ops/use-geo-ops-actions";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import { checkOpsAction, submitOpsAction } from "@/lib/ops/api";

vi.mock("next/navigation", () => ({ usePathname: () => "/admin/ops" }));

const session = "/api/auth/session";
const viewer = "source_file_viewer";
const admin = "destructive_admin";
const meta = { generated_at: "2026-12-10T10:00:00+09:00", live_cursor: "10", ledger_id: "ledger" };
const fetchMock = vi.fn();
const denied = () => Response.json({ code: "FORBIDDEN", result: "rejected" }, { status: 403 });
const roles = (role: string, revision = "one") => Response.json({ roles: [role], revision });
const board = (name: string) => Response.json({ data: { items: [{
  kind: "schedule", name, job_key: "geo:sample", status: "STOPPED", flags: {}, holds: [],
  allowed_actions: [{ action: "schedule.start", tier: 1 }]
}] }, meta });

function show(page: React.ReactNode, role = viewer, opsLiveUrl = "") {
  return render(
    <AdminRuntimeProvider value={{ sessionRoles: [role], sessionRolesError: null, opsLiveUrl }}>
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        {page}
      </QueryClientProvider>
    </AdminRuntimeProvider>
  );
}

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
});
afterEach(() => { vi.unstubAllGlobals(); });

it.each([
  ["개요", Overview], ["카탈로그", Catalog], ["스케줄", Schedules], ["데이터셋", Datasets], ["수집 일정", Collections],
  ["이력", History], ["적재 로그", LoadLogs],
  ["실패", () => Failures({ searchParams: Promise.resolve({}) })],
  ["job", () => Job({ params: Promise.resolve({ jobKey: "geo:sample" }) })],
  ["실행", () => Run({ params: Promise.resolve({ runId: "sample" }) })]
] as const)("%s 화면은 역할이 달라졌으면 첫 조회도 보내지 않는다", async (_, page) => {
  fetchMock.mockImplementation(async (path: string) => path === session ? roles(viewer) : denied());
  show(await page(), admin);
  await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([session]);
  expect(await screen.findByRole("alert")).toHaveTextContent("세션");
});

it.each([viewer, "rebuild_operator", "source_file_manager", admin])(
  "%s 역할로 스케줄을 읽되 서버의 제어 제안은 파괴적 작업 관리자에게만 보인다", async role => {
    fetchMock.mockImplementation(async (path: string) => path === session ? roles(role) : board("주간 작업"));
    show(<Schedules />, role);
    await screen.findByText("주간 작업");
    expect(Boolean(screen.queryByRole("group", { name: "동작" }))).toBe(role === admin);
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([session, "/api/proxy/v1/ops/dagster/schedules"]);
  }
);

it("다른 탭의 로그아웃과 재로그인 사이에 이전 표본과 확인창을 폐기한다", async () => {
  let resolve!: (response: Response) => void;
  const pending = new Promise<Response>(done => { resolve = done; });
  fetchMock.mockResolvedValueOnce(roles(admin)).mockResolvedValueOnce(board("이전 작업"))
    .mockResolvedValueOnce(roles(admin, "two")).mockReturnValueOnce(pending);
  show(<Schedules />, admin);
  const bar = await screen.findByRole("group", { name: "동작" });
  fireEvent.click(bar.querySelector("button")!);
  await screen.findByRole("alertdialog");
  fireEvent(window, new StorageEvent("storage", { key: "kor-travel-geo:logout" }));
  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(screen.queryByText("이전 작업")).toBeNull();
  fireEvent(window, new Event("focus"));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(4));
  expect(screen.queryByText("이전 작업")).toBeNull();
  resolve(board("새 작업"));
  await screen.findByText("새 작업");
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
});

it.each(["제출", "결과 조회"])("동작 %s 403이면 세션과 이전 스케줄을 폐기한다", async mode => {
  fetchMock.mockImplementation(async (path: string) => path === session ? roles(admin)
    : path.endsWith("/schedules") ? board("이전 작업") : denied());
  show(<Schedules />, admin);
  await screen.findByText("이전 작업");
  await act(async () => {
    const result = mode === "제출" ? await submitOpsAction({
      action: "failure.ack", actionId: "mock-key", target: { kind: "failure_signature", id: "sample" }
    }) : await checkOpsAction("mock-key");
    expect(result.httpStatus).toBe(403);
  });
  if (mode === "제출") {
    const init = fetchMock.mock.calls.at(-1)![1];
    expect(init.headers["Idempotency-Key"]).toBe("mock-key");
    expect(JSON.parse(init.body).target).toEqual({ kind: "failure_signature", id: "sample" });
  }
  expect(screen.queryByText("이전 작업")).toBeNull();
  expect(await screen.findByRole("alert")).toHaveTextContent("세션");
});

it("개요의 폴링 거부 후 세션을 재확인하고 새 위치부터 조회한다", async () => {
  let generation = 0;
  const cursors: string[][] = [];
  fetchMock.mockImplementation(async (path: string) => {
    if (path === session) return roles(viewer, String(++generation));
    if (path.endsWith("/overview")) return Response.json({
      data: { provided: ["running_runs"], running_runs: { count: 0, items: [] } },
      meta: { ...meta, live_cursor: String(generation * 10) }
    });
    const subs = new URL(path, location.origin).searchParams.get("subs")!;
    const list = JSON.parse(Buffer.from(subs, "base64url").toString()) as { since: string }[];
    cursors.push(list.map(item => item.since));
    return generation === 1 ? denied() : Response.json({
      data: { events: [], resets: [], delivered_through: {}, ledger_id: "ledger" }, meta
    });
  });
  show(<Overview />);
  const check = await screen.findByRole("button", { name: "세션 다시 확인" });
  expect(cursors).toEqual([["10", "10"]]);
  expect(screen.queryByRole("searchbox")).toBeNull();
  fireEvent.click(check);
  await screen.findByRole("searchbox");
  await waitFor(() => expect(cursors).toEqual([["10", "10"], ["20", "20"]]));
  expect(generation).toBe(2);
});

it("개요 조회가 거부되면 자동 재시도 대신 세션부터 다시 확인한다", async () => {
  fetchMock.mockResolvedValueOnce(roles(viewer)).mockResolvedValueOnce(denied());
  show(<Overview />);
  expect(await screen.findByRole("button", { name: "세션 다시 확인" })).toBeVisible();
  expect(fetchMock.mock.calls.map(([path]) => path)).toEqual([session, "/api/proxy/v1/ops/overview"]);
});

it.each([viewer, "rebuild_operator"])("%s 역할에 따라 실패 목록과 상세 메모 권한을 함께 적용한다", async role => {
  const item = {
    signature: "test-failure", job_keys: ["geo:job"], state: "open", count_24h: 1, count_total: 1,
    first_seen_at: meta.generated_at, last_seen_at: meta.generated_at,
    allowed_actions: [{ action: "failure.ack", tier: 1 }]
  };
  fetchMock.mockImplementation(async (path: string) => {
    if (path === session) return roles(role);
    if (path.includes("/live/")) return Response.json({
      data: { events: [], resets: [], delivered_through: {}, ledger_id: "ledger" }, meta
    });
    const data = path.endsWith("/test-failure") ? { signature: item, occurrences: [] } : { items: [item] };
    return Response.json({ data, meta });
  });
  show(await Failures({ searchParams: Promise.resolve({ signature: item.signature }) }), role);
  await screen.findByText("최근 발생 실행");
  expect(screen.queryAllByLabelText("확인 메모(선택)")).toHaveLength(role === viewer ? 0 : 2);
});

it.each([History, LoadLogs])("Geo 확장 화면의 거부도 이전 기록을 남기지 않는다 (%#)", async Page => {
  fetchMock.mockImplementation(async (path: string) => path === session ? roles(viewer) : denied());
  show(<Page />);
  expect(await screen.findByRole("button", { name: "세션 다시 확인" })).toBeVisible();
});

it("원천 권한이 없는 운영자는 이력을 읽되 원천 매칭 조회는 보내지 않는다", async () => {
  fetchMock.mockImplementation(async (path: string) => path === session ? roles(admin) : Response.json([]));
  show(<History />, admin);
  await screen.findByText("서빙 릴리스가 없습니다.");
  expect(fetchMock.mock.calls.some(([path]) => path.endsWith("/source-match-sets"))).toBe(false);
  expect(fetchMock.mock.calls.some(([path]) => path.includes("/ops/releases"))).toBe(true);
});

it("성능 요약 조회만 거부되어도 이력 전체의 세션을 재확인한다", async () => {
  fetchMock.mockImplementation(async (path: string) => path === session ? roles(viewer)
    : path.endsWith("/consistency") ? denied() : Response.json([]));
  show(<History />);
  expect(await screen.findByRole("button", { name: "세션 다시 확인" })).toBeVisible();
});

it("BFCache 복귀 뒤 이전 요청에서 도착한 거부가 새 스케줄을 닫지 않는다", async () => {
  let resolve!: (response: Response) => void;
  const pending = new Promise<Response>(done => { resolve = done; });
  fetchMock.mockResolvedValueOnce(roles(viewer)).mockReturnValueOnce(pending)
    .mockResolvedValueOnce(roles(viewer, "two")).mockResolvedValueOnce(board("새 작업"));
  show(<Schedules />);
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  const signal = fetchMock.mock.calls[1][1].signal;
  fireEvent(window, new PageTransitionEvent("pagehide", { persisted: true }));
  expect(signal.aborted).toBe(true);
  fireEvent(window, new PageTransitionEvent("pageshow", { persisted: true }));
  await screen.findByText("새 작업");
  await act(async () => resolve(denied()));
  expect(screen.getByText("새 작업")).toBeVisible();
});

it("세션이 바뀌면 예전 화면에서는 제출·상태 확인·새로 고침을 시작할 수 없다", async () => {
  const refresh = vi.fn();
  fetchMock.mockResolvedValueOnce(roles(admin)).mockResolvedValueOnce(roles(admin, "next"));
  const { result } = renderHook(() => useGeoOpsActions("dagster", refresh), {
    wrapper: ({ children }) => (
      <AdminRuntimeProvider value={{ sessionRoles: [admin], sessionRolesError: null, opsLiveUrl: "" }}>
        <GeoOpsSession access="read">{children}</GeoOpsSession>
      </AdminRuntimeProvider>
    )
  });
  await waitFor(() => expect(result.current).toBeTruthy());
  const old = result.current!;
  fireEvent(window, new StorageEvent("storage", { key: "kor-travel-geo:logout" }));
  fireEvent.click(await screen.findByRole("button", { name: "세션 다시 확인" }));
  await waitFor(() => expect(result.current).not.toBe(old));
  const intent = { actionId: "mock-key", action: "schedule.start", target: { kind: "schedule", id: "test" }, dryRun: false };
  await expect(old.run(intent)).rejects.toMatchObject({ name: "AbortError" });
  await expect(old.checkStatus(intent.actionId)).rejects.toMatchObject({ name: "AbortError" });
  old.onResult?.({ result: "accepted" }, intent);
  expect(refresh).not.toHaveBeenCalled();
  expect(fetchMock.mock.calls.map(([path]) => path)).toEqual([session, session]);
});

it("실시간 티켓이 거부되면 개요를 닫고 소켓을 열지 않는다", async () => {
  const socket = vi.fn();
  vi.stubGlobal("WebSocket", socket);
  fetchMock.mockImplementation(async (path: string) => {
    if (path === session) return roles(viewer);
    if (path.endsWith("/live/ticket")) return denied();
    return Response.json({ data: { provided: [] }, meta });
  });
  show(<Overview />, viewer, "wss://geo.invalid/live");
  expect(await screen.findByRole("button", { name: "세션 다시 확인" })).toBeVisible();
  expect(screen.queryByRole("searchbox")).toBeNull();
  expect(socket).not.toHaveBeenCalled();
  expect(fetchMock.mock.calls.some(([path]) => path.endsWith("/live/ticket"))).toBe(true);
});
