import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, renderHook, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DagsterCatalogScreen } from "@/components/admin/ops/DagsterCatalogScreen";
import { OpsLogsScreen } from "@/components/admin/ops/OpsLogsScreen";
import { OpsOverviewScreen } from "@/components/admin/ops/OpsOverviewScreen";
import { FailureInboxScreen } from "@/components/admin/ops/FailureInboxScreen";
import { ResourceScreen } from "@/components/admin/ops/ResourceScreen";
import { RunDetailScreen } from "@/components/admin/ops/RunDetailScreen";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import { useOpsScreenLive } from "@/lib/ops/use-ops-live";

vi.mock("next/navigation", () => ({ usePathname: () => "/admin/ops/dagster" }));

const fetchMock = vi.fn();

const META = { request_id: "rid", duration_ms: 1, generated_at: "2026-12-12T10:00:00+09:00", live_cursor: "10", ledger_id: "ledger-1" };

function wrapper(opsLiveUrl = "", role = "source_file_viewer", client = new QueryClient({ defaultOptions: { queries: { retry: false } } })) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={client}>
        <AdminRuntimeProvider value={{ sessionRoles: [role], opsLiveUrl }}>
          {children}
        </AdminRuntimeProvider>
      </QueryClientProvider>
    );
  };
}

function routeFetch(routes: Record<string, unknown>) {
  fetchMock.mockImplementation(async (input: string) => {
    const url = String(input);
    for (const [prefix, body] of Object.entries(routes)) {
      if (url.startsWith(prefix)) return body instanceof Response ? body.clone() : Response.json(body);
    }
    return Response.json({ code: "NOT_FOUND", status: 404 }, { status: 404 });
  });
}

function forbidden(code = "FORBIDDEN") {
  return Response.json({ code }, { status: 403 });
}

async function refresh(client: QueryClient, name: string) {
  await act(async () => {
    await client.invalidateQueries({ queryKey: ["ops", name] });
  });
}

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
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
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("Dagster 카탈로그 화면", () => {
  it("iframe 없이 dagster_url로 'Dagster에서 열기' 링크를 새 창으로 둔다", async () => {
    routeFetch({
      "/api/proxy/v1/ops/dagster/catalog": {
        data: { locations: [], dagster_url: "https://geo-dagster.example.com" },
        meta: META
      }
    });
    const { container } = render(<DagsterCatalogScreen />, { wrapper: wrapper() });
    const link = await screen.findByRole("link", { name: /Dagster에서 열기/ });
    expect(link).toHaveAttribute("href", "https://geo-dagster.example.com");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(container.querySelector("iframe")).toBeNull();
  });

  it("dagster_url이 없거나 http(s)가 아니면 링크를 그리지 않는다", async () => {
    routeFetch({
      "/api/proxy/v1/ops/dagster/catalog": { data: { locations: [], dagster_url: "javascript:alert(1)" }, meta: META }
    });
    render(<DagsterCatalogScreen />, { wrapper: wrapper() });
    await screen.findByText(/이 앱의 코드 위치가 없습니다/);
    expect(screen.queryByRole("link", { name: /Dagster에서 열기/ })).toBeNull();
  });
});

const RUN_DETAIL = {
  run: {
    run_id: "run-1",
    job_key: "kor_travel_geo:backup_job",
    status: "CANCELED",
    created_at: null,
    started_at: "2026-12-12T09:00:00+09:00",
    ended_at: "2026-12-12T09:05:00+09:00",
    elapsed_ms: 300000,
    max_runtime_ms: null,
    trigger: { kind: "manual" },
    parent_run_id: null,
    root_run_id: null,
    attempt: 1,
    tags: {},
    process: null
  },
  steps: [],
  stall: null,
  failure: null,
  signature: null,
  same_signature_count_30d: null,
  event_cursor: null,
  allowed_actions: [],
  backup_artifact: {
    artifact_id: "art-1",
    state: "available",
    display_name: "backup-20261212.dump",
    size_bytes: 2_000_000,
    download_url: "/v1/admin/backups/art-1/download?token=t"
  },
  dagster_run_url: "https://geo-dagster.example.com/runs/run-1"
};

describe("실행 상세 화면", () => {
  it("백업 artifact 내려받기는 관리자에게만 보이고 Dagster 링크와 geo CANCELED tone을 보인다", async () => {
    routeFetch({
      "/api/proxy/v1/ops/dagster/runs/run-1/events": {
        data: { items: [], step_counts: {}, error_counts: {} },
        meta: { ...META, page: { page_size: 200, next_cursor: null } }
      },
      "/api/proxy/v1/ops/dagster/runs/run-1": { data: RUN_DETAIL, meta: META }
    });
    const { container } = render(<RunDetailScreen runId="run-1" />, { wrapper: wrapper() });
    expect(await screen.findByText("내려받기는 관리자만 할 수 있습니다.")).toBeVisible();
    expect(screen.queryByRole("link", { name: "내려받기" })).toBeNull();
    expect(screen.getByText("사용 가능")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Dagster에서 열기/ })).toHaveAttribute(
      "href",
      "https://geo-dagster.example.com/runs/run-1"
    );
    const badge = container.querySelector('[data-slot="run-detail"] [data-slot="ops-status-badge"]');
    expect(badge).toHaveTextContent("취소됨");
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("run-1/events"))).toBe(false);
    expect(badge?.getAttribute("data-tone")).toBe("warning");
    expect(container.querySelector('[data-slot="run-detail-events"]')).toBeNull();
    expect(screen.queryByRole("group", { name: "이벤트 step 필터" })).toBeNull();
  });

  it("이벤트 재조회 403은 캐시된 로그와 선택한 step까지 폐기하고 실행 정보는 남긴다", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const path = "/api/proxy/v1/ops/dagster/runs/run-1";
    const protectedDetail = { ...RUN_DETAIL, failure: { reason: "STEP_FAILURE", chain: [
      { level: "exception", class: "ValueError", message: "보호된 예외 메시지" }
    ] } };
    const events = path + "/events";
    routeFetch({
      [events]: {
        data: {
          items: [{ log_id: "e1", at: META.generated_at, level: "ERROR", event: "STEP_FAILURE", step_key: "private_step", message: "비공개 이벤트" }],
          step_counts: { private_step: 3 }, error_counts: { private_step: 1 }
        },
        meta: { ...META, page: { page_size: 200, next_cursor: null } }
      },
      [path]: { data: protectedDetail, meta: META }
    });
    const { container } = render(<RunDetailScreen runId="run-1" />, { wrapper: wrapper("", "destructive_admin", client) });
    const step = await screen.findByRole("button", { name: /private_step/ });
    await screen.findByText("비공개 이벤트");
    await screen.findByText("보호된 예외 메시지");
    routeFetch({ [events]: forbidden("SCOPE_DENIED"), [path]: { data: protectedDetail, meta: META } });
    fireEvent.click(step);
    await waitFor(() => expect(fetchMock.mock.calls.some(([url]) =>
      String(url).startsWith(events) && new URL(String(url), location.origin).searchParams.get("step_key") === "private_step"
    )).toBe(true));
    await waitFor(() => expect(container.querySelector('[data-slot="run-detail-events"]')).toBeNull());
    expect(container).not.toHaveTextContent("보호된 예외 메시지");
    expect(container).not.toHaveTextContent("private_step");
    expect(container).not.toHaveTextContent("비공개 이벤트");
    expect(screen.getByRole("link", { name: "내려받기" }))
      .toHaveAttribute("href", "/api/proxy/v1/admin/backups/art-1/download?token=t");
    await waitFor(() => expect(JSON.stringify(client.getQueriesData({ queryKey: ["ops"] }))).not.toContain("비공개 이벤트"));
  });

  it("실행 상세 재조회 403이면 캐시된 다운로드 링크와 이벤트를 숨긴다", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const path = "/api/proxy/v1/ops/dagster/runs/run-1";
    routeFetch({
      [path + "/events"]: { data: { items: [], step_counts: {}, error_counts: {} }, meta: { ...META, page: { page_size: 200, next_cursor: null } } },
      [path]: { data: RUN_DETAIL, meta: META }
    });
    render(<RunDetailScreen runId="run-1" />, { wrapper: wrapper("", "destructive_admin", client) });
    await screen.findByRole("link", { name: "내려받기" });
    routeFetch({ [path]: forbidden() });
    await refresh(client, "run");
    await screen.findByText("이 화면을 볼 권한이 없습니다.");
    expect(screen.queryByRole("link", { name: "내려받기" })).toBeNull();
    expect(screen.queryByRole("link", { name: /Dagster에서 열기/ })).toBeNull();
  });

  it("step_counts로 step 필터를 만들고 고르면 step_key로 다시 읽는다", async () => {
    routeFetch({
      "/api/proxy/v1/ops/dagster/runs/run-1/events": {
        data: {
          items: [],
          step_counts: { "(run)": 2, dump_db: 5, upload: 1 },
          error_counts: { dump_db: 2 }
        },
        meta: { ...META, page: { page_size: 200, next_cursor: null } }
      },
      "/api/proxy/v1/ops/dagster/runs/run-1": { data: RUN_DETAIL, meta: META }
    });
    render(<RunDetailScreen runId="run-1" />, { wrapper: wrapper("", "destructive_admin") });
    const group = await screen.findByRole("group", { name: "이벤트 step 필터" });
    const dump = within(group).getByRole("button", { name: /dump_db/ });
    expect(dump).toHaveTextContent("5건");
    expect(dump).toHaveTextContent("오류 2");
    const upload = within(group).getByRole("button", { name: /upload/ });
    expect(upload).toHaveTextContent("1건");
    expect(upload).not.toHaveTextContent("오류");
    expect(within(group).queryByRole("button", { name: /\(run\)/ })).toBeNull();
    routeFetch({
      "/api/proxy/v1/ops/dagster/runs/run-1/events": {
        data: { items: [], step_counts: {}, error_counts: {} },
        meta: { ...META, page: { page_size: 200, next_cursor: null } }
      }
    });
    fireEvent.click(dump);
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/events?") && new URL(String(url), location.origin).searchParams.get("step_key") === "dump_db")).toBe(true)
    );
    await waitFor(() => expect(within(group).queryByText("upload")).toBeNull());
    const selected = within(group).getByRole("button", { name: "dump_db" });
    expect(selected).toHaveAttribute("aria-pressed", "true");
    expect(group).not.toHaveTextContent("오류 2");
  });
});

describe("실패 알림 화면", () => {
  const signature = {
    signature: "FAILURE:dump_db:OperationalError",
    state: "open",
    job_keys: ["kor_travel_geo:backup_job"],
    reason: "STEP_FAILURE",
    step_key: "dump_db",
    error_class: "OperationalError",
    sqlstate: null,
    upstream: null,
    first_seen_at: "2026-12-10T09:00:00+09:00",
    last_seen_at: "2026-12-12T09:00:00+09:00",
    count_24h: 1,
    count_total: 3,
    last_run_id: "run-1",
    ack: null,
    mute_until: null,
    delivery: null,
    allowed_actions: []
  };

  it("다음 쪽을 기다리는 동안 이전 커서를 숨기고 필터·쪽 크기를 바꾸면 처음부터 조회한다", async () => {
    const requests: URLSearchParams[] = [];
    const token = "opaque+/=";
    const page = { data: { items: [] }, meta: { ...META, page: { next_cursor: token } } };
    let finish!: (value: Response) => void;
    const pending = new Promise<Response>(resolve => { finish = resolve; });
    fetchMock.mockImplementation(async (input: string) => {
      const params = new URL(input, "https://geo.test").searchParams;
      requests.push(params);
      if (params.has("cursor") && !params.has("state")) return pending;
      return Response.json(page);
    });
    render(<FailureInboxScreen signature={null} />, { wrapper: wrapper() });
    const next = await screen.findByRole("button", { name: "다음" });
    fireEvent.click(next);
    await waitFor(() => expect(requests.at(-1)?.get("cursor")).toBe(token));
    expect(next).toBeDisabled();
    fireEvent.change(screen.getByLabelText("상태"), { target: { value: "open" } });
    await waitFor(() => expect(next).toBeEnabled());
    expect(requests.at(-1)?.get("state")).toBe("open");
    expect(requests.at(-1)?.has("cursor")).toBe(false);
    await act(async () => {
      finish(Response.json({ data: { items: [] }, meta: META }));
      await pending;
    });
    expect(next).toBeEnabled();
    fireEvent.click(next);
    await waitFor(() => expect(requests.at(-1)?.get("cursor")).toBe(token));
    fireEvent.change(screen.getByLabelText("쪽 크기"), { target: { value: "20" } });
    await waitFor(() => expect(requests.at(-1)?.get("page_size")).toBe("20"));
    expect(requests.at(-1)?.get("state")).toBe("open");
    expect(requests.at(-1)?.has("cursor")).toBe(false);
    expect(screen.getByRole("button", { name: "처음" })).toBeDisabled();
  });

  it.each(["failure", "failures"])("%s 재조회가 403이면 목록·상세의 이전 표본을 모두 닫는다", async name => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const path = "/api/proxy/v1/ops/failures";
    const sample = { ...signature, sample_message: "이전 실패 표본" };
    const list = { data: { items: [sample] }, meta: META };
    const detail = { data: { signature: sample, occurrences: [] }, meta: META };
    routeFetch({ [path + "/"]: detail, [path]: list });
    render(<FailureInboxScreen signature={signature.signature} />, { wrapper: wrapper("", "source_file_manager", client) });
    await screen.findByText("최근 발생 실행");
    await waitFor(() => expect(screen.getAllByText("이전 실패 표본")).toHaveLength(2));
    routeFetch({ [path]: forbidden() });
    await refresh(client, name);
    await screen.findByText("이 화면을 볼 권한이 없습니다.");
    expect(screen.queryByText("최근 발생 실행")).toBeNull();
    expect(screen.queryAllByText("이전 실패 표본")).toHaveLength(0);
    expect(screen.queryByRole("button", { name: "JSON 보기" })).toBeNull();
  });

  it("?signature=면 서명 상세(최근 발생 실행)를 목록 위에 펼친다", async () => {
    routeFetch({
      "/api/proxy/v1/ops/failures/FAILURE": {
        data: { signature, occurrences: [{ run_id: "run-1", job_key: "kor_travel_geo:backup_job", at: "2026-12-12T09:00:00+09:00" }] },
        meta: META
      },
      "/api/proxy/v1/ops/failures": { data: { items: [signature] }, meta: { ...META, page: { page_size: 50, next_cursor: null } } }
    });
    render(<FailureInboxScreen signature={signature.signature} />, { wrapper: wrapper() });
    const detail = await waitFor(() => {
      const node = document.querySelector('[data-slot="ops-failure-occurrences"]');
      expect(node).not.toBeNull();
      return node as HTMLElement;
    });
    expect(within(detail).getByRole("link", { name: "run-1" })).toHaveAttribute("href", "/admin/ops/dagster/runs/run-1");
    expect(fetchMock.mock.calls.some(([url]) => String(url) === "/api/proxy/v1/ops/failures/FAILURE%3Adump_db%3AOperationalError")).toBe(true);
  });
});

describe("자원 화면", () => {
  it("조회 전용 역할은 자원 지표를 요청하지 않는다", () => {
    render(<ResourceScreen />, { wrapper: wrapper() });
    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("ops:metrics");
  });

  it("서버에서 역할 변경을 확인하면 자원 조회를 시작하지 않는다", async () => {
    routeFetch({ "/api/auth/session": { roles: ["source_file_viewer"], revision: "changed" } });
    render(<ResourceScreen />, { wrapper: wrapper("", "source_file_manager") });
    expect(await screen.findByRole("alert")).toHaveTextContent("세션");
    expect(fetchMock.mock.calls.map(([path]) => path)).toEqual(["/api/auth/session"]);
  });

  it.each(["METRICS_DENIED", "SCOPE_DENIED"])("403 %s 이후 이전 자원 표본과 재시도를 폐기한다", async code => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const path = "/api/proxy/v1/ops/resources";
    const session = { roles: ["source_file_manager"], revision: "admin-1" };
    const host = { host: "private-node", sampled_at: META.generated_at, disks: [], psi: {},
      cpu_pct: 0, load1: null, mem_total_bytes: null, mem_used_bytes: null };
    const data = { hosts: [host], containers: [], concurrency: null, db: null, run_queue: null, valkey: null };
    routeFetch({ "/api/auth/session": session, [path]: { data, meta: META } });
    render(<ResourceScreen />, { wrapper: wrapper("", "source_file_manager", client) });
    await screen.findByText("private-node");
    routeFetch({ "/api/auth/session": session, [path]: forbidden(code) });
    fireEvent(window, new PageTransitionEvent("pagehide", { persisted: true }));
    expect(screen.queryByText("private-node")).toBeNull();
    fireEvent(window, new PageTransitionEvent("pageshow", { persisted: true }));
    expect(await screen.findByRole("button", { name: "세션 다시 확인" })).toBeVisible();
    expect(screen.queryByText("private-node")).toBeNull();
    await waitFor(() => expect(JSON.stringify(client.getQueriesData({ queryKey: ["ops", "resources"] }))).not.toContain("private-node"));
    expect(screen.queryByRole("button", { name: "다시 시도" })).toBeNull();
    expect(fetchMock.mock.calls.filter(([url]) => url === path)).toHaveLength(2);
  });
});

describe("실시간 채널 연결", () => {
  const topics = [{ name: "runs", topic: "dagster.run" }];

  it("공개 API URL이 없으면 ticket을 받지 않고 BFF polling으로 내려간다", async () => {
    vi.useFakeTimers();
    vi.spyOn(Math, "random").mockReturnValue(0);
    routeFetch({
      "/api/proxy/v1/ops/live/events": {
        data: { events: [], resets: [], delivered_through: {}, ledger_id: "ledger-1" },
        meta: META
      }
    });
    const { result, unmount } = renderHook(
      () => useOpsScreenLive({ topics, meta: META, refetch: async () => META }),
      { wrapper: wrapper("") }
    );
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5_000);
    });
    const urls = fetchMock.mock.calls.map(([url]) => String(url));
    expect(urls.some((url) => url.includes("/live/ticket"))).toBe(false);
    expect(urls.some((url) => url.startsWith("/api/proxy/v1/ops/live/events?subs="))).toBe(true);
    expect(result.current.state).toBe("polling");
    unmount();
  });

  it("공개 API URL이 있으면 BFF ticket으로 API origin에 직접 붙는다", async () => {
    const sockets: Array<{ url: string; protocols: string[] }> = [];
    class FakeSocket {
      onopen = null;
      onmessage = null;
      onclose = null;
      onerror = null;
      constructor(url: string, protocols: string[]) {
        sockets.push({ url, protocols });
      }
      send() {}
      close() {}
    }
    vi.stubGlobal("WebSocket", FakeSocket);
    routeFetch({
      "/api/proxy/v1/ops/live/ticket": {
        data: { ticket: "kt1.payload.sig", protocol: "kt-ops-live.v1", expires_at: "2026-12-12T10:00:30+09:00" },
        meta: META
      }
    });
    const { unmount } = renderHook(
      () => useOpsScreenLive({ topics, meta: META, refetch: async () => META }),
      { wrapper: wrapper("wss://geo-api.example.com/v1/ops/live") }
    );
    await waitFor(() => expect(sockets).toHaveLength(1));
    expect(sockets[0]).toEqual({
      url: "wss://geo-api.example.com/v1/ops/live",
      protocols: ["kt-ops-live.v1", "kt1.payload.sig"]
    });
    const ticketCall = fetchMock.mock.calls.find(([url]) => String(url) === "/api/proxy/v1/ops/live/ticket");
    expect((ticketCall?.[1] as RequestInit).method).toBe("POST");
    unmount();
  });
});

describe("Geo 운영 개요", () => {
  it("단일 앱만 표시하고 대기·진행·열린 서명을 구분한다", async () => {
    const run = { run_id: "r1", job_key: "geo:load", started_at: META.generated_at, elapsed_ms: 1500 };
    routeFetch({
      "/api/proxy/v1/ops/overview": {
        data: {
          provided: ["running_runs", "open_signatures", "sla_exceeded_datasets"],
          running_runs: {
            count: 2,
            items: [{ ...run, status: "STARTED" }, { ...run, run_id: "r2", status: "QUEUED" }]
          },
          open_signatures: { count: 1, items: [{
            signature: "FAILURE:load:Timeout", job_keys: ["geo:load"], count_24h: 2,
            last_seen_at: META.generated_at, state: "open"
          }] },
          sla_exceeded_datasets: { count: 0, items: [] }
        },
        meta: { ...META, sources: [{ name: "dagster", status: "ok", checked_at: META.generated_at }] }
      }
    });
    render(<OpsOverviewScreen />, { wrapper: wrapper() });
    const table = await screen.findByRole("table", { name: "활성 실행" });
    expect(within(table).getAllByRole("row")).toHaveLength(3);
    expect(screen.queryByRole("group", { name: "앱 범위" })).toBeNull();
    expect(screen.getByRole("link", { name: /geo:load · FAILURE:load:Timeout/ })).toBeInTheDocument();
    expect(screen.queryByText("24시간 실패")).toBeNull();
    expect(screen.getByText("실행 중").parentElement).toHaveTextContent("실행 중1");
    expect(screen.getByText("대기열").parentElement).toHaveTextContent("대기열1");
    const input = screen.getByRole("searchbox");
    fireEvent.change(input, { target: { value: "r2" } });
    fireEvent.submit(screen.getByRole("search"));
    expect(within(table).getAllByRole("row")).toHaveLength(2);
    expect(within(table).getByRole("link")).toHaveAttribute("href", "/admin/ops/dagster/runs/r2");
  });
});

describe("Geo 로그와 Common 콘솔 연동", () => {
  it("요청 행의 KST 시각을 표시하고 해당 요청의 타임라인과 공개 로그 상세만 연다", async () => {
    const requestId = "01JQFWTZFP2T9K7F5DVPF4Y1CR";
    const at = "2026-12-12T01:02:03.123Z";
    routeFetch({
      "/api/auth/session": { roles: ["source_file_manager"], revision: "test-revision" },
      "/api/proxy/v1/ops/logs": {
        data: { first_cursor: "anchor", items: [{
          source: "request", level: "INFO", log_id: "request:42", at, request_id: requestId,
          message: "주소 조회 요청", raw: "private", detail: { sql: "private" }
        }] },
        meta: META
      },
      [`/api/proxy/v1/ops/timeline/${requestId}`]: {
        data: { request_id: requestId, items: [{ app: "geo", kind: "request", at, ref: requestId, summary: "조회 완료" }] },
        meta: META
      }
    });
    const { container } = render(
      <AdminRuntimeProvider value={{ sessionRoles: ["source_file_manager"], opsLiveUrl: "" }}>
        <OpsLogsScreen />
      </AdminRuntimeProvider>
    );
    expect(await screen.findByRole("button", { name: /주소 조회 요청/ })).toHaveTextContent("10:02:03.123");
    expect(await screen.findByText("조회 완료")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "로그 상세" }));
    expect(container.querySelector("pre")).toHaveTextContent("request:42");
    expect(container).not.toHaveTextContent("private");
  });
});
