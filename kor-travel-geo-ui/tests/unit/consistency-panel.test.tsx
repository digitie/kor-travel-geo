import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ConsistencyPanel } from "@/components/admin/ConsistencyPanel";
import { useConsistencyAnalysisStore } from "@/lib/stores/consistency-analysis-store";

const apiMocks = vi.hoisted(() => ({
  patchJson: vi.fn(),
  postJson: vi.fn(),
  requestJson: vi.fn()
}));

const mapMock = vi.hoisted(() => ({
  LazyCoordinateMap: vi.fn(() => <div data-testid="lazy-coordinate-map" />)
}));

const CASE_CODES = Array.from({ length: 10 }, (_, index) => `C${index + 1}`);
const CASE_DEFINITIONS = CASE_CODES.map((code) => ({
  code,
  name:
    code === "C4"
      ? "출입구 좌표와 건물 polygon 거리 이상치"
      : code === "C5"
        ? "내비 centroid와 건물 polygon centroid 거리 이상치"
        : `${code} 정합성 케이스`,
  compares:
    code === "C4"
      ? "대표 출입구 좌표와 건물 polygon"
      : code === "C5"
        ? "내비 centroid와 건물 polygon centroid"
        : "정합성 기준 원천 비교",
  abnormal_criteria:
    code === "C5"
      ? "두 centroid 거리가 임계값을 초과한다."
      : code === "C4"
        ? "출입구와 nearest polygon 거리가 50m를 초과한다."
        : `${code} 기준을 벗어난 표본이다.`,
  evidence: ["출입구 점", "건물 polygon"],
  likely_causes: ["좌표 원천 이상치"],
  decision_guide: "지도 확인 후 승인 또는 거절",
  threshold: "WARN"
}));


vi.mock("@/lib/api", () => ({
  API_BASE: "/api/proxy",
  backendPath: (path: string) => (path.startsWith("/v1") || path.startsWith("/v2") ? path : `/v1${path}`),
  patchJson: apiMocks.patchJson,
  postJson: apiMocks.postJson,
  requestJson: apiMocks.requestJson
}));

vi.mock("@/components/vworld/LazyCoordinateMap", () => ({
  LazyCoordinateMap: mapMock.LazyCoordinateMap
}));

function renderPanel() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false }
    }
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ConsistencyPanel />
    </QueryClientProvider>
  );
}

function mockConsistencyApi(total = 1) {
  apiMocks.requestJson.mockImplementation(async (path: string) => {
    if (path === "/admin/consistency") {
      return [
        {
          report_id: "consistency_1",
          scope: "full",
          severity_max: "ERROR",
          source_set: {},
          started_at: "2026-05-30T00:00:00Z",
          finished_at: "2026-05-30T00:01:00Z",
          generated_by: "cli"
        }
      ];
    }
    if (path === "/admin/consistency/case-definitions") {
      return CASE_DEFINITIONS;
    }
    if (path === "/admin/consistency/consistency_1") {
      return {
        report_id: "consistency_1",
        scope: "full",
        severity_max: "ERROR",
        source_set: {},
        started_at: "2026-05-30T00:00:00Z",
        finished_at: "2026-05-30T00:01:00Z",
        generated_by: "cli",
        cases: CASE_DEFINITIONS.map((item, index) => ({
          code: item.code,
          name: item.name,
          severity: item.code === "C4" ? "ERROR" : item.code === "C5" ? "WARN" : "OK",
          count: index + 1
        }))
      };
    }
    const summaryMatch = path.match(/\/cases\/(C\d+)\/summary$/);
    if (summaryMatch) {
      return {
        report_id: "consistency_1",
        case_code: summaryMatch[1],
        total: 1,
        by_severity: { ERROR: 1 },
        by_decision: { unreviewed: 1 },
        by_sig_cd: { "41463": 1 },
        distance: { max_m: 100 }
      };
    }
    const samplesMatch = path.match(/\/cases\/(C\d+)\/samples/);
    if (samplesMatch) {
      const caseCode = samplesMatch[1];
      return {
        report_id: "consistency_1",
        case_code: caseCode,
        total,
        page: Number(new URL(path, "http://localhost").searchParams.get("page")),
        page_size: 50,
        items: total === 0 ? [] : [
          {
            sample_id: `sample-${caseCode}`,
            report_id: "consistency_1",
            case_code: caseCode,
            severity: "ERROR",
            sample_rank: 0,
            bd_mgt_sn: "41463114441215800016900000",
            sig_cd: "41463",
            distance_m: 609.42,
            source_kind: "locsum",
            case_metric: {},
            source_snapshot: { distance_m: 609.42 },
            point: { x: 127.163213, y: 37.295898 },
            bbox_4326: {},
            has_polygon: true,
            has_line: false,
            decision_state: "unreviewed",
            created_at: "2026-05-30T00:00:00Z"
          }
        ]
      };
    }
    throw new Error(`unhandled path: ${path}`);
  });
}

beforeEach(() => {
  apiMocks.patchJson.mockReset();
  apiMocks.postJson.mockReset();
  apiMocks.requestJson.mockReset();
  mapMock.LazyCoordinateMap.mockClear();
  useConsistencyAnalysisStore.setState({
    selectedCaseCode: "C4",
    selectedSampleId: null,
    selectedSampleIds: [],
    drawerOpen: false
  });
  mockConsistencyApi();
});

describe("ConsistencyPanel", () => {
  it("표본은 이전·다음만 표시하고 50건씩 마지막 쪽까지 왕복한다", async () => {
    mockConsistencyApi(101);
    renderPanel();
    const pager = await screen.findByRole("navigation", { name: /정합성 표본/ });
    expect(pager).toHaveAttribute("data-slot", "pager");
    expect(pager).toHaveClass("pager", "[&>div]:contents");
    const controls = within(pager);
    await controls.findByText("1 / 3 · 101건");
    const previous = controls.getByRole("button", { name: "이전" });
    const next = controls.getByRole("button", { name: "다음" });
    expect(controls.getAllByRole("button")).toEqual([previous, next]);
    expect(previous).toHaveClass("order-first");
    expect(next).not.toHaveClass("order-first");
    for (const button of [previous, next]) {
      expect(button).toHaveAttribute("data-variant", "outline");
      expect(button).toHaveAttribute("data-size", "sm");
    }
    expect(previous).toBeDisabled();
    for (const page of [2, 3]) {
      fireEvent.click(next);
      await controls.findByText(`${page} / 3 · 101건`);
      expect(apiMocks.requestJson).toHaveBeenCalledWith(expect.stringContaining(`page=${page}&page_size=50`));
    }
    expect(next).toBeDisabled();
    fireEvent.click(previous);
    await controls.findByText("2 / 3 · 101건");
    expect(next).toBeEnabled();
    fireEvent.click(previous);
    await controls.findByText("1 / 3 · 101건");
    expect(previous).toBeDisabled();
  });

  it.each([0, 50])("표본이 %i건이면 한 쪽만 표시하고 양쪽 이동을 막는다", async total => {
    mockConsistencyApi(total);
    renderPanel();
    await screen.findByText("consistency_1");
    await screen.findByText(`1 / 1 · ${total}건`);
    expect(screen.getByRole("button", { name: "이전" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "다음" })).toBeDisabled();
  });


  it("판정 사유에 초점을 두고 닫으면 스크롤 이동 없이 승인 버튼으로 돌아간다", async () => {
    renderPanel();
    fireEvent.click(await screen.findByRole("button", { name: "#1" }));
    const trigger = screen.getByRole("button", { name: "승인" });
    trigger.focus();
    fireEvent.click(trigger);
    const dialog = await screen.findByRole("dialog", { name: "정합성 판정" });
    expect(within(dialog).getByLabelText("판정 사유")).toHaveFocus();
    const focus = vi.spyOn(trigger, "focus");
    fireEvent.click(within(dialog).getByRole("button", { name: "닫기" }));
    await waitFor(() => expect(trigger).toHaveFocus());
    expect(focus).toHaveBeenCalledWith({ preventScroll: true });
  });

  it("샘플을 선택하기 전에는 무거운 지도 컴포넌트를 로드하지 않는다", async () => {
    renderPanel();

    await screen.findByText("consistency_1");
    await screen.findByText("#1");

    expect(screen.getByText("표본 선택 대기")).toBeInTheDocument();
    expect(screen.queryByTestId("lazy-coordinate-map")).not.toBeInTheDocument();
    expect(mapMock.LazyCoordinateMap).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "#1" }));

    await waitFor(() => expect(screen.getByTestId("lazy-coordinate-map")).toBeInTheDocument());
    expect(mapMock.LazyCoordinateMap).toHaveBeenCalledTimes(1);
  });

  it("C1~C10 case를 가로 스크롤 탭으로 렌더한다", async () => {
    renderPanel();

    await screen.findByText("consistency_1");
    await screen.findByRole("tab", { name: /C4/ });

    const tabList = screen.getByRole("tablist", { name: "정합성 케이스" });
    const tabs = within(tabList).getAllByRole("tab");

    expect(tabList).toHaveClass("case-tab-list");
    expect(tabs).toHaveLength(10);
    expect(tabs[0]).toHaveTextContent("C1");
    expect(tabs[3]).toHaveAttribute("aria-selected", "true");
    expect(tabs[9]).toHaveTextContent("C10");
  });

  // C1~C10 case 이동 시 무한 re-render로 탭이 멈추던 회귀를 막는다.
  // `samples`가 매 렌더마다 새 배열이면 useReactTable auto-reset이 매 렌더 setState를
  // 호출해 무한 루프에 빠진다. 루프가 재발하면 이 테스트는 타임아웃으로 실패한다.
  it("case를 전환해도 멈추지 않고 새 case 샘플을 렌더한다", async () => {
    renderPanel();

    await screen.findByText("consistency_1");
    await screen.findByText("#1");

    const otherCase = await screen.findByRole("tab", { name: /C5/ });
    // radix Tabs 트리거는 click이 아니라 mousedown(또는 focus)으로 활성화된다.
    fireEvent.mouseDown(otherCase);

    // 전환된 case(C5)의 판정 기준(기본 접힘 Collapsible)이 갱신되면 메인 스레드가
    // 살아 있는 것이다. (abnormal_criteria 문구는 선택된 case에 따라 바뀐다.)
    fireEvent.click(screen.getByRole("button", { name: "판정 기준 보기" }));
    await waitFor(() =>
      expect(screen.getByText("두 centroid 거리가 임계값을 초과한다.")).toBeInTheDocument()
    );
    await screen.findByText("#1");
  });
  it("표본 선택으로 부모 callback이 바뀌어도 시군구 debounce의 300ms 기한을 유지한다", async () => {
    renderPanel();
    await screen.findByText("#1");
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    try {
      apiMocks.requestJson.mockClear();
      fireEvent.change(screen.getByLabelText("시군구코드 필터"), {
        target: { value: "41465" }
      });
      await act(async () => { await vi.advanceTimersByTimeAsync(200); });
      act(() => useConsistencyAnalysisStore.getState().setSelectedSample("sample-C4"));
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(apiMocks.requestJson.mock.calls.some(([path]) =>
        String(path).includes("/samples?") && new URL(String(path), "http://localhost").searchParams.get("sig_cd") === "41465"
      )).toBe(true);
    } finally {
      vi.useRealTimers();
    }
  });

});
