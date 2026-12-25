import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  OpsRequestError,
  actionRequestBody,
  actionResponse,
  checkOpsAction,
  createOpsActionHandlers,
  fetchOpsLiveTicket,
  opsErrorText,
  opsGet,
  pollOpsLive,
  submitOpsAction
} from "@/lib/ops/api";
import { geoOpsStatusRegistry } from "@/lib/ops/registry";
import { opsJobHref, opsRunHref, opsSignatureHref } from "@/lib/ops/links";
import { decodeRouteParam } from "@/lib/ops/route-params";

const fetchMock = vi.fn();

function problem(status: number, body: Record<string, unknown>): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/problem+json" }
  });
}

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const ACTION_ID = "6f9619ff-8b86-4d01-b42d-00cf4fc964ff";

describe("운영 동작 응답 매핑(§4.9)", () => {
  it("200·202 envelope의 result·reason_code·effect를 쓴다", async () => {
    await expect(
      actionResponse(
        Response.json(
          { data: { action: "run.reexecute", action_id: ACTION_ID, result: "accepted", effect: { run_id: "r2" }, target: { kind: "run", id: "r1" } } },
          { status: 202 }
        )
      )
    ).resolves.toEqual({ result: "accepted", httpStatus: 202, reason_code: null, effect: { run_id: "r2" } });
  });

  it.each([
    [409, "blocked", "IDEMPOTENCY_KEY_MISMATCH"],
    [422, "rejected", "REASON_REQUIRED"],
    [403, "rejected", "FORBIDDEN"],
    [404, "rejected", "RUN_NOT_FOUND"]
  ])("%i problem+json(result=%s, code=%s)은 버튼 결과로 바꾼다", async (status, result, code) => {
    await expect(
      actionResponse(problem(status, { status, code, title: "x", request_id: "r", result, action_id: ACTION_ID }))
    ).resolves.toEqual({ result, httpStatus: status, reason_code: code });
  });

  it("서버가 동일 요청을 아직 처리 중이면 같은 키로 결과를 다시 확인한다", async () => {
    await expect(actionResponse(problem(409, {
      status: 409, code: "IDEMPOTENCY_IN_PROGRESS", result: "blocked", action_id: ACTION_ID
    }))).resolves.toEqual({
      result: "unknown", httpStatus: 409, reason_code: "IDEMPOTENCY_IN_PROGRESS"
    });
  });

  it("result 없는 실패(5xx·BFF 오류)는 throw — 버튼이 같은 키로 다시 보낸다", async () => {
    await expect(actionResponse(problem(503, { code: "DAGSTER_UNAVAILABLE", status: 503 }))).rejects.toBeInstanceOf(
      OpsRequestError
    );
    await expect(actionResponse(Response.json({ error: "ADMIN_SESSION_ROLES_INVALID" }, { status: 500 }))).rejects.toMatchObject({
      code: "ADMIN_SESSION_ROLES_INVALID"
    });
    // 성공 상태인데 result가 없으면 확정하지 않는다.
    await expect(actionResponse(Response.json({ data: {} }))).rejects.toBeInstanceOf(OpsRequestError);
  });

  it("본문에는 멱등 키를 넣지 않고 정의된 필드만 싣는다", () => {
    expect(
      actionRequestBody({
        action: "failure.mute",
        actionId: ACTION_ID,
        target: { kind: "failure_signature", id: "sig" },
        reason: "점검 중 음소거",
        params: { hours: 24 }
      })
    ).toEqual({
      action: "failure.mute",
      target: { kind: "failure_signature", id: "sig" },
      reason: "점검 중 음소거",
      params: { hours: 24 }
    });
  });

  it("POST /api/proxy/v1/ops/actions에 Idempotency-Key 헤더로 보낸다", async () => {
    fetchMock.mockResolvedValue(Response.json({ data: { result: "unchanged" } }));
    await submitOpsAction({ action: "schedule.stop", actionId: ACTION_ID, target: { kind: "schedule", id: "daily" } });
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/proxy/v1/ops/actions");
    expect(init.method).toBe("POST");
    expect((init.headers as Record<string, string>)["Idempotency-Key"]).toBe(ACTION_ID);
    expect(JSON.parse(String(init.body))).toEqual({ action: "schedule.stop", target: { kind: "schedule", id: "daily" } });
  });

  it("결과 확인: 저장된 결과가 확정이면 recover를 부르지 않는다", async () => {
    fetchMock.mockResolvedValueOnce(Response.json({ data: { result: "accepted" } }));
    await expect(checkOpsAction(ACTION_ID)).resolves.toMatchObject({ result: "accepted" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe(`/api/proxy/v1/ops/actions/${ACTION_ID}`);
  });

  it("결과 확인: 아직 unknown이어도 조회만 한다", async () => {
    fetchMock.mockResolvedValueOnce(Response.json({ data: { result: "unknown" } }, { status: 202 }));
    await expect(checkOpsAction(ACTION_ID)).resolves.toMatchObject({ result: "unknown" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith(
      `/api/proxy/v1/ops/actions/${ACTION_ID}`,
      expect.objectContaining({ cache: "no-store" })
    );
  });

  it("accepted·unchanged 뒤에만 스냅샷을 다시 읽는다", () => {
    const refresh = vi.fn();
    const handlers = createOpsActionHandlers(refresh);
    const request = { actionId: ACTION_ID, action: "run.reexecute", target: { kind: "run", id: "r" }, dryRun: false };
    handlers.onResult?.({ result: "blocked" }, request);
    handlers.onResult?.({ result: "unknown" }, request);
    expect(refresh).not.toHaveBeenCalled();
    handlers.onResult?.({ result: "accepted" }, request);
    handlers.onResult?.({ result: "unchanged" }, request);
    expect(refresh).toHaveBeenCalledTimes(2);
  });
});

describe("운영 조회·실시간", () => {
  it("조회 실패는 problem code를 사람이 읽는 문구로 바꾼다", async () => {
    fetchMock.mockResolvedValue(problem(403, { code: "SCOPE_DENIED", status: 403, request_id: "rid-1" }));
    const error = await opsGet("/dagster/runs/r/events").catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(OpsRequestError);
    expect((error as OpsRequestError).message).toContain("ops:logs");
    expect((error as OpsRequestError).requestId).toBe("rid-1");
    expect(opsErrorText(error)).toMatch(/ \(요청 번호 rid-1\)$/);
  });

  it("빈 query 값은 보내지 않는다", async () => {
    fetchMock.mockResolvedValue(Response.json({ data: { items: [] }, meta: {} }));
    await opsGet("/failures", { state: undefined, include_canceled: null, cursor: "c1", page_size: 50 });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/proxy/v1/ops/failures?cursor=c1&page_size=50");
  });

  it("ticket은 BFF로 받고 data.ticket만 돌려준다", async () => {
    fetchMock.mockResolvedValue(
      Response.json({ data: { ticket: "kt1.a.b", protocol: "kt-ops-live.v1", expires_at: "2026-12-12T12:00:30+09:00" } })
    );
    await expect(fetchOpsLiveTicket()).resolves.toBe("kt1.a.b");
    expect(fetchMock.mock.calls[0][0]).toBe("/api/proxy/v1/ops/live/ticket");
    expect((fetchMock.mock.calls[0][1] as RequestInit).method).toBe("POST");
  });

  it("polling은 BFF /v1/ops/live/events를 부른다", async () => {
    fetchMock.mockResolvedValue(
      Response.json({ data: { events: [], resets: [], delivered_through: {}, ledger_id: "l" }, meta: {} })
    );
    await expect(pollOpsLive("c3Vicw")).resolves.toMatchObject({ ledger_id: "l" });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/proxy/v1/ops/live/events?subs=c3Vicw&max_events=500");
  });
});

describe("geo 상태 레지스트리·링크", () => {
  it("run CANCELED만 warning으로 덮어쓰고 나머지는 공용 표 그대로다", () => {
    expect(geoOpsStatusRegistry.get("run", "CANCELED")).toEqual({ label: "취소됨", tone: "warning" });
    expect(geoOpsStatusRegistry.get("run", "FAILURE")).toEqual({ label: "실패", tone: "destructive" });
    expect(geoOpsStatusRegistry.get("alert", "open").label).toBe("열림");
  });

  it("job_key의 `:`를 인코딩하고 경로 조각에서 되돌린다", () => {
    const href = opsJobHref("kor_travel_geo:backup_job");
    expect(href).toBe("/admin/ops/dagster/jobs/kor_travel_geo%3Abackup_job");
    expect(decodeRouteParam(href.split("/").at(-1)!)).toBe("kor_travel_geo:backup_job");
    expect(decodeRouteParam("kor_travel_geo:backup_job")).toBe("kor_travel_geo:backup_job");
    expect(decodeRouteParam("%E0%A4%A")).toBe("%E0%A4%A");
    expect(opsRunHref("r 1")).toBe("/admin/ops/dagster/runs/r%201");
    expect(opsSignatureHref("FAILURE:step:x")).toBe("/admin/ops/failures?signature=FAILURE%3Astep%3Ax");
  });
});
