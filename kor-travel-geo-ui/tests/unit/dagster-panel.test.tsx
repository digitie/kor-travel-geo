import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { DagsterPanel } from "@/components/admin/DagsterPanel";

const apiMocks = vi.hoisted(() => ({
  requestJson: vi.fn()
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    requestJson: apiMocks.requestJson,
    // postJson closes over the module-internal (real) requestJson, so it bypasses the
    // requestJson export mock. Route it through the mock explicitly for mutation tests.
    postJson: (path: string, body: unknown) =>
      apiMocks.requestJson(path, { method: "POST", body: JSON.stringify(body) })
  };
});

const SUMMARY = {
  data: {
    status: "ok",
    checked_at: "2026-07-08T05:00:00Z",
    dagster_url: "http://127.0.0.1:12502",
    graphql_url: "http://127.0.0.1:12502/graphql",
    version: "1.11.0",
    repository_count: 1,
    job_count: 2,
    schedule_count: 1,
    sensor_count: 1,
    asset_count: 3,
    run_counts: { SUCCESS: 1, FAILURE: 1 },
    errors: [],
    repositories: [
      {
        name: "kortravelgeo",
        location_name: "kortravelgeo_dagster.definitions",
        asset_count: 3,
        jobs: [
          { name: "db_backup_job", is_job: true },
          { name: "mv_refresh_job", is_job: true }
        ],
        schedules: [
          {
            name: "scheduled_backup",
            status: "RUNNING",
            cron_schedule: "0 3 * * *",
            execution_timezone: "Asia/Seoul",
            recent_ticks: [
              {
                tick_id: "tick_1",
                status: "SUCCESS",
                timestamp: 1783483200,
                run_ids: ["run_1"],
                run_keys: []
              }
            ]
          }
        ],
        sensors: [
          {
            name: "run_failure_sensor",
            status: "RUNNING",
            recent_ticks: []
          }
        ],
        asset_groups: [{ group_name: "default", asset_count: 3, assets: ["a", "b", "c"] }]
      }
    ],
    recent_runs: [
      {
        run_id: "run_1",
        job_name: "db_backup_job",
        status: "SUCCESS",
        start_time: 1783483200,
        end_time: 1783483260,
        update_time: 1783483260,
        tags: { "kor_travel_geo.job_id": "job-1" }
      },
      {
        run_id: "run_2",
        job_name: "mv_refresh_job",
        status: "FAILURE",
        start_time: 1783483300,
        end_time: 1783483310,
        update_time: 1783483310,
        tags: {}
      }
    ]
  },
  meta: { duration_ms: 8.1 }
};

const RUN_DETAILS = {
  run_1: {
    data: {
      status: "ok",
      checked_at: "2026-07-08T05:00:01Z",
      dagster_url: "http://127.0.0.1:12502",
      graphql_url: "http://127.0.0.1:12502/graphql",
      run: SUMMARY.data.recent_runs[0],
      backup_artifact: {
        artifact_id: "artifact-1",
        state: "available",
        display_name: "backup-r1.tar.zst",
        size_bytes: 12345,
        download_url: "/v1/admin/backups/artifact-1/download?token=x"
      },
      events: [
        {
          event_type: "STEP_SUCCESS",
          dagster_event_type: "STEP_SUCCESS",
          level: "INFO",
          message: "backup completed",
          step_id: "backup",
          timestamp: "1783486860000"
        }
      ],
      event_cursor: "cursor-1",
      event_has_more: false,
      errors: []
    },
    meta: { duration_ms: 4.2 }
  },
  run_2: {
    data: {
      status: "ok",
      checked_at: "2026-07-08T05:00:02Z",
      dagster_url: "http://127.0.0.1:12502",
      graphql_url: "http://127.0.0.1:12502/graphql",
      run: SUMMARY.data.recent_runs[1],
      failure_alert: {
        run_id: "run_2",
        job_id: null,
        job_name: "mv_refresh_job",
        job_kind: "mv_refresh",
        status: "FAILURE",
        error_code: "Failure",
        run_failed_at: "2026-07-08T05:02:00Z",
        recorded_at: "2026-07-08T05:02:01Z",
        acknowledged_at: null
      },
      events: [
        {
          event_type: "RUN_FAILURE",
          dagster_event_type: "RUN_FAILURE",
          level: "ERROR",
          message: "mv refresh failed",
          step_id: null,
          timestamp: "1783486920000"
        }
      ],
      event_cursor: "cursor-2",
      event_has_more: false,
      errors: []
    },
    meta: { duration_ms: 4.3 }
  }
};

const EMPTY_FAILURES = {
  data: { checked_at: "2026-07-08T05:00:00Z", alerts: [] },
  meta: { duration_ms: 1.0 }
};

const RUN_FAILURES = {
  data: {
    checked_at: "2026-07-08T05:00:00Z",
    alerts: [
      {
        run_id: "run_2",
        job_id: null,
        job_name: "mv_refresh_job",
        job_kind: "mv_refresh",
        status: "FAILURE",
        error_code: "Failure",
        run_failed_at: "2026-07-08T05:02:00Z",
        recorded_at: "2026-07-08T05:02:01Z",
        acknowledged_at: null
      }
    ]
  },
  meta: { duration_ms: 2.0 }
};

const ACK_RESPONSE = {
  data: { ...RUN_FAILURES.data.alerts[0], acknowledged_at: "2026-07-08T05:03:00Z" },
  meta: { duration_ms: 1.5 }
};

function renderPanel() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } }
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <DagsterPanel />
    </QueryClientProvider>
  );
}

describe("DagsterPanel", () => {
  beforeEach(() => {
    apiMocks.requestJson.mockReset();
  });

  it("요약, 최근 run을 렌더하고 선택한 run 상세를 조회한다", async () => {
    apiMocks.requestJson.mockImplementation(async (path: string) => {
      if (path === "/ops/legacy-dagster/summary") return SUMMARY;
      if (path === "/ops/legacy-dagster/run-failures") return EMPTY_FAILURES;
      if (path === "/ops/legacy-dagster/runs/run_1") return RUN_DETAILS.run_1;
      if (path === "/ops/legacy-dagster/runs/run_2") return RUN_DETAILS.run_2;
      throw new Error(`unhandled path: ${path}`);
    });

    renderPanel();

    expect((await screen.findAllByText("kortravelgeo_dagster.definitions")).length).toBeGreaterThan(0);

    await act(async () => { await new Promise(resolve => setTimeout(resolve, 10)); });
    expect(apiMocks.requestJson.mock.calls.filter(([path]) => String(path).startsWith("/ops/legacy-dagster/runs/"))).toHaveLength(0);
    expect(screen.getByText("실행을 선택하면 상세를 확인할 수 있습니다.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "실행 상세: db_backup_job, run_1" }));
    await waitFor(() =>
      expect(apiMocks.requestJson).toHaveBeenCalledWith("/ops/legacy-dagster/runs/run_1", expect.objectContaining({ signal: expect.any(AbortSignal) }))
    );
    expect(await screen.findByText("STEP_SUCCESS")).toBeTruthy();
    expect(await screen.findByText("job-1")).toBeTruthy();
    expect(await screen.findByText("backup-r1.tar.zst")).toBeTruthy();
    expect(screen.getByRole("link", { name: "backup artifact 다운로드" })).toHaveAttribute(
      "href",
      "/api/proxy/v1/admin/backups/artifact-1/download?token=x"
    );
    // GraphQL events use millisecond strings; run metadata continues to use seconds.
    expect(await screen.findByText("2026-07-08 04:00:00")).toBeTruthy();
    expect(await screen.findByText("2026-07-08 05:01:00")).toBeTruthy();
    expect(screen.getByText("started (UTC)")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "time (UTC)" })).toBeInTheDocument();
    expect(screen.queryByText("1783486860000")).toBeNull();
    // Op-log grouping surfaces the backup op section (step_id "backup"), emphasized.
    expect(await screen.findByText("backup op")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "실행 상세: mv_refresh_job, run_2" }));
    await waitFor(() =>
      expect(apiMocks.requestJson).toHaveBeenCalledWith("/ops/legacy-dagster/runs/run_2", expect.objectContaining({ signal: expect.any(AbortSignal) }))
    );
    expect(await screen.findByText("RUN_FAILURE")).toBeTruthy();
    expect(await screen.findByText("2026-07-08 05:02:00")).toBeTruthy();
    // A failed run shows the failure banner sourced from the persisted alert.
    expect(await screen.findByText("run 실패: FAILURE")).toBeTruthy();
    expect(screen.getByText("오류 유형: Failure")).toBeTruthy();
  });

  it("Dagster outage 응답은 오류 배너와 빈 run 상태로 표시한다", async () => {
    apiMocks.requestJson.mockResolvedValue({
      data: {
        ...SUMMARY.data,
        status: "unavailable",
        errors: ["Dagster webserver 연결 실패"],
        recent_runs: [],
        repositories: [],
        repository_count: 0,
        job_count: 0,
        schedule_count: 0,
        sensor_count: 0,
        asset_count: 0,
        run_counts: {}
      },
      meta: { duration_ms: 10 }
    });

    renderPanel();

    expect((await screen.findAllByText(/Dagster 상태: unavailable/)).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Dagster webserver 연결 실패/).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "실행 상세: db_backup_job, run_1" })).not.toBeInTheDocument();
    expect(screen.getByText("실행을 선택하면 상세를 확인할 수 있습니다.")).toBeInTheDocument();
    expect(apiMocks.requestJson).toHaveBeenCalledWith("/ops/legacy-dagster/summary", expect.objectContaining({ signal: expect.any(AbortSignal) }));
  });

  it("최근 실패 알림 목록을 표시하고 확인(ack)한다", async () => {
    apiMocks.requestJson.mockImplementation(async (path: string) => {
      if (path === "/ops/legacy-dagster/summary") return SUMMARY;
      if (path === "/ops/legacy-dagster/run-failures") return RUN_FAILURES;
      if (path === "/ops/legacy-dagster/runs/run_2/ack") return ACK_RESPONSE;
      if (path === "/ops/legacy-dagster/runs/run_1") return RUN_DETAILS.run_1;
      if (path === "/ops/legacy-dagster/runs/run_2") return RUN_DETAILS.run_2;
      throw new Error(`unhandled path: ${path}`);
    });

    renderPanel();

    expect(await screen.findByText("최근 실패 알림")).toBeTruthy();
    // 상세는 선택 전 조회하지 않으므로 목록의 확인 버튼만 표시된다.
    const ackButton = await screen.findByRole("button", { name: "확인" });
    fireEvent.click(ackButton);
    await waitFor(() =>
      expect(apiMocks.requestJson).toHaveBeenCalledWith(
        "/ops/legacy-dagster/runs/run_2/ack",
        expect.objectContaining({ method: "POST" })
      )
    );
  });

  it("overdue 스케줄을 경고 배너로 표시한다", async () => {
    const baseRepo = SUMMARY.data.repositories[0];
    const overdueSummary = {
      ...SUMMARY,
      data: {
        ...SUMMARY.data,
        repositories: [
          {
            ...baseRepo,
            schedules: [
              { ...baseRepo.schedules[0], overdue: true, next_tick_at: 1783486860 }
            ]
          }
        ]
      }
    };
    apiMocks.requestJson.mockImplementation(async (path: string) => {
      if (path === "/ops/legacy-dagster/summary") return overdueSummary;
      if (path === "/ops/legacy-dagster/run-failures") return EMPTY_FAILURES;
      if (path.startsWith("/ops/legacy-dagster/runs/")) return RUN_DETAILS.run_1;
      throw new Error(`unhandled path: ${path}`);
    });

    renderPanel();

    expect(await screen.findByText("스케줄 지연(overdue) 1건")).toBeTruthy();
  });
});
