import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { NextRequest } from "next/server";

// The route gates on a valid admin session (lib/auth) before proxying. Mock it as authenticated
// so these tests exercise the abort/499/500 seam rather than the 401 auth gate.
vi.mock("@/lib/auth", () => ({
  requestHasValidSession: vi.fn().mockResolvedValue(true),
  adminUsernameFromEnv: vi.fn().mockReturnValue("e2e-admin")
}));

// Mock the metrics sink but keep backendRouteForMetrics real (the handler uses it to label
// the upstream histogram). recordProxyUpstream/recordUiRequest become spies we can assert on.
vi.mock("@/lib/metrics", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/metrics")>();
  return {
    ...actual,
    recordProxyUpstream: vi.fn(),
    recordUiRequest: vi.fn()
  };
});

import { recordProxyUpstream, recordUiRequest } from "@/lib/metrics";
import { GET, POST } from "@/app/api/proxy/[...path]/route";
import { requestHasValidSession } from "@/lib/auth";

const fetchMock = vi.fn();

function makeRequest(signal: AbortSignal): NextRequest {
  return {
    method: "GET",
    headers: new Headers({ accept: "application/json" }),
    body: null,
    signal,
    nextUrl: { search: "" }
  } as unknown as NextRequest;
}

const context = { params: Promise.resolve({ path: ["v1", "admin", "tables"] }) };

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
  vi.mocked(recordProxyUpstream).mockClear();
  vi.mocked(recordUiRequest).mockClear();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("BFF proxy route handler", () => {
  it.each([
    "v1/admin/source-files/upload-sessions/session/preview-validate",
    "v1/admin/source-files/upload-sessions/session/register",
    "v1/admin/source-files/groups/group/revalidate",
    "v1/admin/source-match-sets/set/run-validation"
  ])("장시간 원천 작업 %s는 전용 dispatcher와 client signal을 사용한다", async (path) => {
    fetchMock.mockResolvedValue(Response.json({ ok: true }));
    const controller = new AbortController();
    const request = { ...makeRequest(controller.signal), method: "POST" } as NextRequest;
    await POST(request, { params: Promise.resolve({ path: path.split("/") }) });
    expect(fetchMock.mock.calls[0][1].dispatcher).toBeDefined();
    expect(fetchMock.mock.calls[0][1].signal).toBe(controller.signal);
  });

  it.each([
    ["GET", "v1/admin/source-files/upload-sessions/session/preview-validate"],
    ["POST", "v1/admin/source-files/upload-sessions/session/files/archive/multipart/initiate"],
    ["POST", "v1/admin/tables"]
  ])("일반 요청 %s %s는 기본 dispatcher를 유지한다", async (method, path) => {
    fetchMock.mockResolvedValue(Response.json({ ok: true }));
    const request = { ...makeRequest(new AbortController().signal), method } as NextRequest;
    await POST(request, { params: Promise.resolve({ path: path.split("/") }) });
    expect(fetchMock.mock.calls[0][1].dispatcher).toBeUndefined();
  });

  it("장시간 원천 작업도 유효 세션이 없으면 401이고 upstream을 호출하지 않는다", async () => {
    vi.mocked(requestHasValidSession).mockResolvedValueOnce(false);
    const request = { ...makeRequest(new AbortController().signal), method: "POST" } as NextRequest;
    const response = await POST(request, { params: Promise.resolve({ path: ["v1", "admin", "source-files", "upload-sessions", "session", "preview-validate"] }) });
    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("정상 응답은 status를 그대로 전달하고 client signal을 upstream fetch로 넘긴다", async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify([{ table_name: "t" }]), {
        status: 200,
        headers: { "content-type": "application/json" }
      })
    );
    const controller = new AbortController();

    const res = await GET(makeRequest(controller.signal), context);

    expect(res.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledWith(
      expect.anything(),
      expect.objectContaining({ signal: controller.signal, cache: "no-store" })
    );
    expect(recordProxyUpstream).toHaveBeenCalledWith(
      expect.objectContaining({ statusCode: 200 })
    );
  });

  it("upstream의 cache-control/retry-after는 relay하고 content-encoding은 버린다 (T-294)", async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: {
          "content-type": "application/json",
          "cache-control": "no-store",
          "retry-after": "3",
          "content-encoding": "gzip",
          "set-cookie": "backend-internal=leak"
        }
      })
    );
    const controller = new AbortController();

    const res = await GET(makeRequest(controller.signal), context);

    expect(res.headers.get("cache-control")).toBe("no-store");
    expect(res.headers.get("retry-after")).toBe("3");
    expect(res.headers.has("content-encoding")).toBe(false);
    expect(res.headers.has("set-cookie")).toBe(false);
  });

  it("클라이언트 abort면 499로 매핑하고 upstream 메트릭에 499를 기록한다", async () => {
    const controller = new AbortController();
    controller.abort();
    // The forwarded signal aborts the upstream fetch, which rejects with AbortError.
    fetchMock.mockRejectedValue(new DOMException("The operation was aborted.", "AbortError"));

    const res = await GET(makeRequest(controller.signal), context);

    expect(res.status).toBe(499);
    expect(recordProxyUpstream).toHaveBeenCalledWith(
      expect.objectContaining({ statusCode: 499 })
    );
    expect(recordUiRequest).toHaveBeenCalledWith(
      expect.objectContaining({ statusCode: 499 })
    );
  });

  it("abort가 아닌 upstream 오류는 전파하고 메트릭에 500을 기록한다", async () => {
    const controller = new AbortController(); // never aborted
    fetchMock.mockRejectedValue(new Error("ECONNREFUSED"));

    await expect(GET(makeRequest(controller.signal), context)).rejects.toThrow("ECONNREFUSED");

    expect(recordProxyUpstream).toHaveBeenCalledWith(
      expect.objectContaining({ statusCode: 500 })
    );
    expect(recordUiRequest).toHaveBeenCalledWith(
      expect.objectContaining({ statusCode: 500 })
    );
  });

  it("운영 콘솔 동작의 Idempotency-Key를 upstream에 넘긴다", async () => {
    fetchMock.mockResolvedValue(Response.json({ data: { result: "accepted" } }));
    const request = {
      ...makeRequest(new AbortController().signal),
      method: "POST",
      headers: new Headers({
        "content-type": "application/json",
        "idempotency-key": "6f9619ff-8b86-4d01-b42d-00cf4fc964ff",
        origin: "https://geo-admin.example.com",
        cookie: "ktg_ui_session=secret"
      })
    } as unknown as NextRequest;
    await POST(request, { params: Promise.resolve({ path: ["v1", "ops", "actions"] }) });
    const headers = fetchMock.mock.calls[0][1].headers as Headers;
    expect(headers.get("idempotency-key")).toBe("6f9619ff-8b86-4d01-b42d-00cf4fc964ff");
    // Origin은 ticket 발급에만 넘긴다. 쿠키는 어디에도 넘기지 않는다.
    expect(headers.has("origin")).toBe(false);
    expect(headers.has("cookie")).toBe(false);
  });

  it("브라우저 Origin은 POST /v1/ops/live/ticket에만 넘긴다", async () => {
    const origin = "https://geo-admin.example.com";
    const send = async (method: string, path: string) => {
      fetchMock.mockResolvedValueOnce(Response.json({ data: {} }));
      const request = {
        ...makeRequest(new AbortController().signal),
        method,
        headers: new Headers({ accept: "application/json", origin })
      } as unknown as NextRequest;
      await (method === "POST" ? POST : GET)(request, { params: Promise.resolve({ path: path.split("/") }) });
      return fetchMock.mock.calls.at(-1)![1].headers as Headers;
    };
    expect((await send("POST", "v1/ops/live/ticket")).get("origin")).toBe(origin);
    expect((await send("GET", "v1/ops/live/ticket")).has("origin")).toBe(false);
    expect((await send("POST", "v1/ops/live/ticket/x")).has("origin")).toBe(false);
    expect((await send("GET", "v1/ops/live/events")).has("origin")).toBe(false);
    expect((await send("POST", "v1/ops/actions")).has("origin")).toBe(false);
    expect((await send("POST", "v1/admin/tables")).has("origin")).toBe(false);
  });

  it("Idempotency-Replayed·X-Request-ID 응답 헤더를 relay한다", async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ data: { result: "accepted" } }), {
        status: 202,
        headers: {
          "content-type": "application/json",
          "idempotency-replayed": "true",
          "x-request-id": "req-123",
          "x-internal-debug": "leak"
        }
      })
    );
    const request = { ...makeRequest(new AbortController().signal), method: "POST" } as NextRequest;
    const res = await POST(request, { params: Promise.resolve({ path: ["v1", "ops", "actions"] }) });
    expect(res.status).toBe(202);
    expect(res.headers.get("idempotency-replayed")).toBe("true");
    expect(res.headers.get("x-request-id")).toBe("req-123");
    expect(res.headers.has("x-internal-debug")).toBe(false);
  });

  describe("세션 역할(KTG_ADMIN_SESSION_ROLES)", () => {
    afterEach(() => {
      vi.unstubAllEnvs();
    });

    it.each(["logs", "calls/outbound", "calls/inbound", "timeline/01JQFWTZFP2T9K7F5DVPF4Y1CR"])(
      "운영 로그 %s는 세션이 필요하고 브라우저의 역할을 무시하며 API의 403을 유지한다",
      async (path) => {
        const ctx = { params: Promise.resolve({ path: ["v1", "ops", ...path.split("/")] }) };
        const request = makeRequest(new AbortController().signal);
        request.headers.set("x-ktg-roles", "destructive_admin");
        vi.stubEnv("KTG_ADMIN_SESSION_ROLES", "source_file_viewer");
        vi.mocked(requestHasValidSession).mockResolvedValueOnce(false);
        expect((await GET(request, ctx)).status).toBe(401);
        expect(fetchMock).not.toHaveBeenCalled();

        fetchMock.mockResolvedValueOnce(Response.json({ code: "SCOPE_DENIED" }, { status: 403 }));
        const response = await GET(request, ctx);
        expect(response.status).toBe(403);
        await expect(response.json()).resolves.toEqual({ code: "SCOPE_DENIED" });
        const [target, init] = fetchMock.mock.calls[0];
        expect(target.pathname).toBe(`/v1/ops/${path}`);
        expect(init.headers.get("x-ktg-roles")).toBe("source_file_viewer");
        expect(recordProxyUpstream).toHaveBeenCalledWith(expect.objectContaining({
          backendRoute: path.startsWith("timeline/") ? "/v1/ops/timeline/:id" : `/v1/ops/${path}`
        }));
      }
    );

    async function forwardedRoles(): Promise<string | null> {
      fetchMock.mockResolvedValueOnce(Response.json({ ok: true }));
      await GET(makeRequest(new AbortController().signal), context);
      return (fetchMock.mock.calls.at(-1)![1].headers as Headers).get("x-ktg-roles");
    }

    it("기본은 destructive_admin 없이 조회·관리·재구성 역할만 싣는다", async () => {
      vi.stubEnv("KTG_ADMIN_SESSION_ROLES", "");
      expect(await forwardedRoles()).toBe("source_file_viewer,source_file_manager,rebuild_operator");
    });

    it("운영자가 명시한 역할만 싣는다(destructive_admin opt-in)", async () => {
      vi.stubEnv("KTG_ADMIN_SESSION_ROLES", "source_file_viewer,destructive_admin");
      expect(await forwardedRoles()).toBe("source_file_viewer,destructive_admin");
    });

    it.each(["source_file_viewer,scheduler", "rebuild_operater"])(
      "잘못된 값(%s)이면 upstream을 부르지 않고 500으로 막는다",
      async (value) => {
        vi.stubEnv("KTG_ADMIN_SESSION_ROLES", value);
        const res = await GET(makeRequest(new AbortController().signal), context);
        expect(res.status).toBe(500);
        await expect(res.json()).resolves.toMatchObject({ error: "ADMIN_SESSION_ROLES_INVALID" });
        expect(fetchMock).not.toHaveBeenCalled();
      }
    );
  });
});
