// @vitest-environment node
// 공용 createBffHandler는 서버 전용이라(window가 있으면 던진다) Route Handler 시험은 node 환경에서 돈다.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { NextRequest } from "next/server";

// The route gates on a valid admin session (lib/auth) before proxying. Mock it as authenticated
// so these tests exercise the abort/499/500 seam rather than the 401 auth gate.
// 요청 출처 판정은 실제 구현을 쓴다.
vi.mock("@/lib/auth", async (importOriginal) => {
  const { adminDenied, requestHasSameOrigin } = await importOriginal<typeof import("@/lib/auth")>();
  return {
    adminDenied,
    requestHasSameOrigin,
    requestAdmin: vi.fn().mockResolvedValue({ status: "valid", actor: "e2e-admin", roles: ["admin", "operator"] })
  };
});

// Mock the metrics sink: recordProxyUpstream/recordRequest become spies we can assert on.
vi.mock("@/lib/metrics", () => ({
  uiMetrics: {
    recordProxyUpstream: vi.fn(),
    recordRequest: vi.fn()
  }
}));

import { uiMetrics } from "@/lib/metrics";
import { GET, POST } from "@/app/api/proxy/[...path]/route";
import { requestAdmin } from "@/lib/auth";

const fetchMock = vi.fn();

function makeRequest(signal: AbortSignal, path = "v1/admin/tables"): NextRequest {
  return {
    method: "GET",
    url: `http://ui.test/api/proxy/${path}`,
    headers: new Headers({ accept: "application/json" }),
    body: null,
    signal,
    nextUrl: { search: "" }
  } as unknown as NextRequest;
}

function requestFor(method: string, path: string, headers?: Headers): NextRequest {
  const request = { ...makeRequest(new AbortController().signal, path), method } as NextRequest;
  return headers ? ({ ...request, headers } as NextRequest) : request;
}

const context = { params: Promise.resolve({ path: ["v1", "admin", "tables"] }) };

// 세션 확인·역할 해석 뒤 upstream fetch가 불릴 때까지 microtask를 흘린다(가짜 타이머와 함께 쓴다).
async function untilFetched(): Promise<void> {
  for (let i = 0; i < 50 && fetchMock.mock.calls.length === 0; i += 1) {
    await Promise.resolve();
  }
  expect(fetchMock).toHaveBeenCalled();
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
  vi.mocked(requestAdmin).mockClear();
  vi.mocked(uiMetrics.recordProxyUpstream).mockClear();
  vi.mocked(uiMetrics.recordRequest).mockClear();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("BFF proxy route handler", () => {
  it.each(["POST", "PUT", "PATCH", "DELETE"])(
    "%s 요청은 화면과 같은 출처일 때만 upstream에 보낸다",
    async (method) => {
      fetchMock.mockImplementation(async () => Response.json({ ok: true }));
      const same = await POST(
        requestFor(method, "v1/admin/tables", new Headers({ host: "ui.test", origin: "http://ui.test" })),
        context
      );
      expect(same.status).toBe(200);
      expect(fetchMock).toHaveBeenCalledTimes(1);

      fetchMock.mockClear();
      const rejected: Record<string, string>[] = [
        { origin: "http://other.test" },
        { origin: "http://sub.ui.test", "sec-fetch-site": "same-site" },
        { origin: "null" },
        { "sec-fetch-site": "cross-site" }
      ];
      for (const headers of rejected) {
        const response = await POST(
          requestFor(method, "v1/admin/tables", new Headers({ host: "ui.test", ...headers })),
          context
        );
        expect(response.status).toBe(403);
        await expect(response.json()).resolves.toEqual({ error: "INVALID_ORIGIN" });
      }
      expect(fetchMock).not.toHaveBeenCalled();
    }
  );

  it("앞단 프록시가 알려 준 공개 주소에서 온 상태 변경 요청은 통과한다", async () => {
    fetchMock.mockResolvedValue(Response.json({ ok: true }));
    const response = await POST(
      requestFor(
        "POST",
        "v1/admin/tables",
        new Headers({
          host: "geo.example.test",
          "x-forwarded-proto": "https",
          origin: "https://geo.example.test",
          "sec-fetch-site": "same-origin"
        })
      ),
      context
    );
    expect(response.status).toBe(200);
  });

  it("조회 요청은 출처와 관계없이 세션만 확인한다", async () => {
    fetchMock.mockResolvedValue(Response.json({ ok: true }));
    const response = await GET(
      requestFor("GET", "v1/admin/tables", new Headers({ host: "ui.test", origin: "http://other.test" })),
      context
    );
    expect(response.status).toBe(200);
  });

  it.each([
    "v1/admin/source-files/upload-sessions/session/preview-validate",
    "v1/admin/source-files/upload-sessions/session/register",
    "v1/admin/source-files/groups/group/revalidate",
    "v1/admin/source-match-sets/set/run-validation"
  ])("장시간 원천 작업 %s는 전용 dispatcher와 30분 상한을 쓰고 client 취소를 upstream에 잇는다", async (path) => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    try {
      let upstreamSignal: AbortSignal | undefined;
      fetchMock.mockImplementation((_target: URL, init: RequestInit) => {
        upstreamSignal = init.signal ?? undefined;
        return new Promise<Response>((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
        });
      });
      const controller = new AbortController();
      const request = { ...makeRequest(controller.signal, path), method: "POST" } as NextRequest;
      const pending = POST(request, { params: Promise.resolve({ path: path.split("/") }) });
      await untilFetched();
      expect(fetchMock.mock.calls[0][1].dispatcher).toBeDefined();
      // 일반 경로 상한(295초)은 지나도 끊기지 않는다.
      await vi.advanceTimersByTimeAsync(300_000);
      expect(upstreamSignal?.aborted).toBe(false);
      controller.abort();
      expect(upstreamSignal?.aborted).toBe(true);
      expect((await pending).status).toBe(499);
    } finally {
      vi.useRealTimers();
    }
  });

  it("일반 경로는 295초 상한을 넘으면 504를 돌려주고 지표에 504를 남긴다", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    try {
      fetchMock.mockImplementation((_target: URL, init: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
        })
      );
      const pending = GET(makeRequest(new AbortController().signal), context);
      await untilFetched();
      await vi.advanceTimersByTimeAsync(295_000);
      const res = await pending;
      expect(res.status).toBe(504);
      await expect(res.json()).resolves.toMatchObject({ code: "ADMIN_PROXY_UPSTREAM_TIMEOUT" });
      expect(uiMetrics.recordProxyUpstream).toHaveBeenCalledWith(
        expect.objectContaining({ statusCode: 504 })
      );
    } finally {
      vi.useRealTimers();
    }
  });

  it.each([
    ["GET", "v1/admin/source-files/upload-sessions/session/preview-validate"],
    ["POST", "v1/admin/source-files/upload-sessions/session/files/archive/multipart/initiate"],
    ["POST", "v1/admin/tables"]
  ])("일반 요청 %s %s는 기본 dispatcher를 유지한다", async (method, path) => {
    fetchMock.mockResolvedValue(Response.json({ ok: true }));
    await POST(requestFor(method, path), { params: Promise.resolve({ path: path.split("/") }) });
    expect(fetchMock.mock.calls[0][1].dispatcher).toBeUndefined();
  });

  it("장시간 원천 작업도 유효 세션이 없으면 401이고 upstream을 호출하지 않는다", async () => {
    vi.mocked(requestAdmin).mockResolvedValueOnce({ status: "invalid" });
    const request = { ...makeRequest(new AbortController().signal), method: "POST" } as NextRequest;
    const response = await POST(request, { params: Promise.resolve({ path: ["v1", "admin", "source-files", "upload-sessions", "session", "preview-validate"] }) });
    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("정상 응답은 status를 그대로 전달하고 리디렉션을 따라가지 않는 no-store 요청을 보낸다", async () => {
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
      expect.objectContaining({ cache: "no-store", redirect: "manual" })
    );
    // 브라우저 x-request-id는 버리고 서버가 새로 발급한다.
    expect((fetchMock.mock.calls[0][1].headers as Headers).get("x-request-id")).toMatch(
      /^[0-9a-f-]{36}$/
    );
    expect(uiMetrics.recordProxyUpstream).toHaveBeenCalledWith(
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

  it("이미 취소된 요청은 upstream을 부르지 않고 499로 끝낸다", async () => {
    const controller = new AbortController();
    controller.abort();

    const res = await GET(makeRequest(controller.signal), context);

    expect(res.status).toBe(499);
    expect(fetchMock).not.toHaveBeenCalled();
    expect(uiMetrics.recordProxyUpstream).not.toHaveBeenCalled();
    expect(uiMetrics.recordRequest).toHaveBeenCalledWith(
      expect.objectContaining({ statusCode: 499 })
    );
  });

  it("upstream 도중 클라이언트가 취소하면 499로 매핑하고 upstream 메트릭에 499를 기록한다", async () => {
    const controller = new AbortController();
    fetchMock.mockImplementation(() => {
      controller.abort();
      return Promise.reject(new DOMException("The operation was aborted.", "AbortError"));
    });

    const res = await GET(makeRequest(controller.signal), context);

    expect(res.status).toBe(499);
    expect(uiMetrics.recordProxyUpstream).toHaveBeenCalledWith(
      expect.objectContaining({ statusCode: 499 })
    );
    expect(uiMetrics.recordRequest).toHaveBeenCalledWith(
      expect.objectContaining({ statusCode: 499 })
    );
  });

  it("abort가 아닌 upstream 연결 오류는 502 problem으로 돌려주고 메트릭에 502를 기록한다", async () => {
    fetchMock.mockRejectedValue(new Error("ECONNREFUSED"));

    const res = await GET(makeRequest(new AbortController().signal), context);

    expect(res.status).toBe(502);
    const body = await res.json();
    expect(body).toMatchObject({ code: "ADMIN_PROXY_UPSTREAM_UNAVAILABLE" });
    expect(JSON.stringify(body)).not.toContain("ECONNREFUSED");
    expect(uiMetrics.recordProxyUpstream).toHaveBeenCalledWith(
      expect.objectContaining({ statusCode: 502 })
    );
    expect(uiMetrics.recordRequest).toHaveBeenCalledWith(
      expect.objectContaining({ statusCode: 502 })
    );
  });

  it("허용 밖 경로는 upstream·세션 확인 없이 403으로 거절한다", async () => {
    const res = await GET(makeRequest(new AbortController().signal, "openapi.json"), {
      params: Promise.resolve({ path: ["openapi.json"] })
    });
    expect(res.status).toBe(403);
    await expect(res.json()).resolves.toMatchObject({ code: "ADMIN_PROXY_TARGET_REJECTED" });
    expect(fetchMock).not.toHaveBeenCalled();
    expect(requestAdmin).not.toHaveBeenCalled();
  });

  it("내부 API의 같은 origin 리디렉션은 BFF 경로로 바꿔 전달하고 다른 origin은 502로 막는다", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(null, { status: 307, headers: { location: "/v1/admin/tables" } })
    );
    const res = await GET(makeRequest(new AbortController().signal), context);
    expect(res.status).toBe(307);
    expect(res.headers.get("location")).toBe("/api/proxy/v1/admin/tables");

    fetchMock.mockResolvedValueOnce(
      new Response(null, { status: 307, headers: { location: "https://elsewhere.example/v1/x" } })
    );
    const away = await GET(makeRequest(new AbortController().signal), context);
    expect(away.status).toBe(502);
    expect(away.headers.has("location")).toBe(false);
  });

  it("content-type이 없는 upstream 응답은 application/json으로 둔다", async () => {
    // 바이트 본문은 Response가 content-type을 붙이지 않는다(문자열은 text/plain을 붙인다).
    fetchMock.mockResolvedValue(new Response(new TextEncoder().encode("{}"), { status: 200 }));
    const res = await GET(makeRequest(new AbortController().signal), context);
    expect(res.headers.get("content-type")).toBe("application/json");
  });

  it("운영 콘솔 동작의 Idempotency-Key를 upstream에 넘긴다", async () => {
    fetchMock.mockResolvedValue(Response.json({ data: { result: "accepted" } }));
    const request = requestFor(
      "POST",
      "v1/ops/actions",
      new Headers({
        "content-type": "application/json",
        "idempotency-key": "6f9619ff-8b86-4d01-b42d-00cf4fc964ff",
        host: "geo-admin.example.com",
        "x-forwarded-proto": "https",
        origin: "https://geo-admin.example.com",
        cookie: "ktg_ui_session=secret"
      })
    );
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
      const request = requestFor(
        method,
        path,
        new Headers({
          accept: "application/json",
          host: "geo-admin.example.com",
          "x-forwarded-proto": "https",
          origin
        })
      );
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
    const res = await POST(requestFor("POST", "v1/ops/actions"), { params: Promise.resolve({ path: ["v1", "ops", "actions"] }) });
    expect(res.status).toBe(202);
    expect(res.headers.get("idempotency-replayed")).toBe("true");
    expect(res.headers.get("x-request-id")).toBe("req-123");
    expect(res.headers.has("x-internal-debug")).toBe(false);
  });

  describe("계정의 이름과 권한", () => {
    it.each(["logs", "calls/outbound", "calls/inbound", "timeline/01JQFWTZFP2T9K7F5DVPF4Y1CR"])(
      "운영 로그 %s는 세션이 필요하고 브라우저의 역할을 무시하며 API의 403을 유지한다",
      async (path) => {
        const ctx = { params: Promise.resolve({ path: ["v1", "ops", ...path.split("/")] }) };
        const request = makeRequest(new AbortController().signal, `v1/ops/${path}`);
        request.headers.set("x-ktg-roles", "destructive_admin");
        vi.mocked(requestAdmin).mockResolvedValueOnce({ status: "invalid" });
        expect((await GET(request, ctx)).status).toBe(401);
        expect(fetchMock).not.toHaveBeenCalled();

        fetchMock.mockResolvedValueOnce(Response.json({ code: "SCOPE_DENIED" }, { status: 403 }));
        const response = await GET(request, ctx);
        expect(response.status).toBe(403);
        await expect(response.json()).resolves.toEqual({ code: "SCOPE_DENIED" });
        const [target, init] = fetchMock.mock.calls[0];
        expect(target.pathname).toBe(`/v1/ops/${path}`);
        expect(init.headers.get("x-ktg-roles")).toBe("admin,operator");
        // 라벨 접기(timeline/:id)는 lib/metrics의 backendRoute가 한다(metrics.test.ts).
        expect(uiMetrics.recordProxyUpstream).toHaveBeenCalledWith(expect.objectContaining({
          backendRoute: `/v1/ops/${path}`
        }));
      }
    );

    it("동작 접수는 관리 화면에 표시하는 계정 이름만 전달한다", async () => {
      const path = "v1/ops/actions";
      const ctx = { params: Promise.resolve({ path: path.split("/") }) };
      const headers = new Headers({
        host: "ui.test", origin: "http://ui.test", "x-ktg-actor": "forged", "x-ktg-actor-name": "forged"
      });
      vi.mocked(requestAdmin).mockResolvedValueOnce({ status: "invalid" });
      expect((await POST(requestFor("POST", path, headers), ctx)).status).toBe(401);
      expect(fetchMock).not.toHaveBeenCalled();

      vi.mocked(requestAdmin).mockResolvedValueOnce({ status: "valid", actor: "second", roles: ["operator"] });
      fetchMock.mockResolvedValueOnce(Response.json({ ok: true }));
      expect((await POST(requestFor("POST", path, headers), ctx)).status).toBe(200);
      const sent = fetchMock.mock.calls[0][1].headers as Headers;
      expect(sent.get("x-ktg-actor")).toBe("second");
      expect(sent.get("x-ktg-actor-name")).toBe("second");
    });

    it("로그인한 계정의 이름과 권한을 싣고 브라우저가 보낸 값은 버린다", async () => {
      vi.mocked(requestAdmin).mockResolvedValueOnce({ status: "valid", actor: "second", roles: ["operator"] });
      fetchMock.mockResolvedValueOnce(Response.json({ ok: true }));
      const request = makeRequest(new AbortController().signal);
      request.headers.set("x-ktg-roles", "admin");
      request.headers.set("x-ktg-actor", "someone-else");
      request.headers.set("x-ktg-actor-name", "someone-else");
      await GET(request, context);
      const headers = fetchMock.mock.calls.at(-1)![1].headers as Headers;
      expect(headers.has("x-ktg-actor-name")).toBe(false);
      expect([headers.get("x-ktg-actor"), headers.get("x-ktg-roles")]).toEqual(["second", "operator"]);
    });

    it.each([["password_change", 403, "PASSWORD_CHANGE_REQUIRED"], ["unavailable", 503, "AUTH_UNAVAILABLE"]] as const)(
      "계정이 %s이면 upstream을 부르지 않는다",
      async (status, code, error) => {
        vi.mocked(requestAdmin).mockResolvedValueOnce({ status });
        const response = await GET(makeRequest(new AbortController().signal), context);
        expect(response.status).toBe(code);
        await expect(response.json()).resolves.toEqual({ error });
        expect(fetchMock).not.toHaveBeenCalled();
      }
    );

    it.each(["auth-events", "auth%2Devents", "%61uth-events"])("브라우저가 로그인 기록을 지어내지 못한다(%s)", async (name) => {
      const path = ["v1", "admin", name];
      const headers = new Headers({ host: "ui.test", origin: "http://ui.test" });
      const response = await POST(requestFor("POST", path.join("/"), headers), { params: Promise.resolve({ path }) });
      expect(response.status).toBe(403);
      expect(fetchMock).not.toHaveBeenCalled();
    });
  });
});
