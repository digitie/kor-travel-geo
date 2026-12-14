import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createOpsLogAdapter, OpsLogWorkspace } from "@kor-travel/ui/ops";
import OpsLogsPage from "@/app/admin/ops/logs/page";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";

vi.mock("@kor-travel/ui/ops", async (importOriginal) => ({
  ...await importOriginal<typeof import("@kor-travel/ui/ops")>(),
  OpsSessionBoundary: ({ children }: { children: React.ReactNode }) => children,
  OpsLogWorkspace: vi.fn(() => null)
}));

const requestId = "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77";
const at = "2026-12-13T17:02:03.123Z";
const fetchMock = vi.fn();
const consoleMock = vi.mocked(OpsLogWorkspace);

async function renderPage(id?: string | string[], roles: string[] | null = ["rebuild_operator"]) {
  const page = await OpsLogsPage({ searchParams: Promise.resolve({ request_id: id }) });
  render(
    <AdminRuntimeProvider value={{ sessionRoles: roles, sessionRolesError: null, opsLiveUrl: "" }}>
      {page}
    </AdminRuntimeProvider>
  );
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  consoleMock.mockClear();
  fetchMock.mockReset();
  vi.unstubAllGlobals();
});

describe("Geo 로그·요청 타임라인", () => {
  it.each([["source_file_viewer"], [null]])("직접 이동해도 권한이 없으면 콘솔을 열지 않는다 (%s)", async role => {
    await renderPage(requestId, role ? [role] : null);
    expect(screen.getByRole("alert")).toHaveTextContent("ops:logs");
    expect(consoleMock).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("단일 유효 request_id만 초기 타임라인으로 연다", async () => {
    await renderPage(requestId);
    await renderPage([requestId, requestId]);
    await renderPage("../logs");
    expect(consoleMock.mock.calls.map(([props]) => props.initialRequestId)).toEqual([requestId, undefined, undefined]);
  });

  it("필터와 불투명 cursor를 BFF에 전달하고 원천별 로그 ID·시각·건수·다음 쪽을 보존한다", async () => {
    await renderPage();
    const { loadLogs } = createOpsLogAdapter(consoleMock.mock.calls[0][0], { requireFirstCursor: true });
    const query = { source: "all", minutes: 1440, page_size: 9, q: "주소 & x=1", min_level: "WARNING", cursor: "c+/=" } as const;
    const items = ["request", "audit", "run", "system"].map(source => ({
      source, at, request_id: requestId, log_id: source + ":1", message: "처리 지연", level: "WARNING"
    }));
    const envelope = {
      data: { first_cursor: "anchor", items, counts: { all: 12, request: 3, audit: 2, run: 6, system: 1 } },
      meta: { request_id: requestId, duration_ms: 7, page: { page_size: 9, total: 12, next_cursor: "c2" } }
    };
    fetchMock.mockResolvedValueOnce(Response.json(envelope));
    const { signal } = new AbortController();
    await expect(loadLogs(query, signal)).resolves.toEqual(envelope);
    const [path, init] = fetchMock.mock.calls[0];
    const url = new URL(path, "https://geo.invalid");
    expect(url.pathname).toBe("/api/proxy/v1/ops/logs");
    expect(Object.fromEntries(url.searchParams)).toEqual({ ...query, minutes: "1440", page_size: "9" });
    expect(init.signal).toBe(signal);
    expect(init.cache).toBe("no-store");
  });

  it("상세 JSON과 복사에 Geo가 제공하는 공개 열만 넘긴다", async () => {
    await renderPage();
    const { loadLogs } = createOpsLogAdapter(consoleMock.mock.calls[0][0], { requireFirstCursor: true });
    const safe = {
      at, app: "geo", source: "run", level: "INFO", message: "작업 완료", log_id: "run:1",
      logger: "dagster", event: "SUCCESS", run_id: "run-1", request_id: null
    };
    fetchMock.mockResolvedValueOnce(Response.json({
      data: { first_cursor: "anchor", items: [{ ...safe, actor: "private", detail: { sql: "private" }, raw: "private" }] },
      meta: { request_id: requestId, duration_ms: 1 }
    }));
    const { data } = await loadLogs({ source: "run", minutes: 60, page_size: 9 }, new AbortController().signal);
    expect(data.items).toEqual([safe]);
  });

  it("요청 탭은 source=request로 조회하고 403 응답의 원문을 표시하지 않는다", async () => {
    await renderPage();
    const { loadLogs } = createOpsLogAdapter(consoleMock.mock.calls[0][0], { requireFirstCursor: true });
    fetchMock.mockResolvedValueOnce(Response.json({ code: "SCOPE_DENIED", detail: "private" }, { status: 403 }));
    const result = loadLogs({ source: "request", minutes: 15, page_size: 9 }, new AbortController().signal);
    await expect(result).rejects.toMatchObject({ status: 403, message: "로그를 볼 권한(ops:logs)이 없습니다." });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/proxy/v1/ops/logs?source=request&minutes=15&page_size=9");
  });

  it("타임라인에 HTTP 요약과 원천 상태를 제공하며 요청 취소 신호를 전달한다", async () => {
    await renderPage();
    const { loadTimeline } = createOpsLogAdapter(consoleMock.mock.calls[0][0], { requireFirstCursor: true });
    const envelope = {
      data: {
        request_id: requestId,
        items: [{ kind: "request", at, ref: requestId, app: "geo", summary: "주소 조회" }],
        http: { method: "GET", route: "/v2/geocode", status: 200, duration_ms: 15 }
      },
      meta: { request_id: requestId, duration_ms: 1, sources: [{ name: "geo", status: "ok", checked_at: at }] }
    };
    fetchMock.mockResolvedValueOnce(Response.json(envelope));
    const { signal } = new AbortController();
    await expect(loadTimeline(requestId, signal)).resolves.toEqual(envelope);
    expect(fetchMock.mock.calls[0][0]).toBe(`/api/proxy/v1/ops/timeline/${requestId}`);
    expect(fetchMock.mock.calls[0][1].signal).toBe(signal);
    await expect(loadTimeline("..", signal)).rejects.toThrow();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
