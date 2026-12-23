// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  SESSION_TTL_SECONDS,
  createSessionCookieValue,
  durableLoginDecision,
  requestHasSameOrigin,
  revokeSessionCookieValue,
  sanitizeLocalPath,
  verifySessionCookieValue
} from "@/lib/auth";

const SESSION_SECRET = "0123456789abcdef0123456789abcdef";

describe("admin auth", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("세션 쿠키는 서명, 만료, user-agent fingerprint, 폐기를 검증한다", async () => {
    const env = makeEnv();
    const now = 1_800_000_000_000;
    const source = new Headers({ "user-agent": "unit-test-a" });
    const otherSource = new Headers({ "user-agent": "unit-test-b" });
    const value = await createSessionCookieValue(source, env, now);

    await expect(verifySessionCookieValue(value, env, now, source)).resolves.toBe(true);
    await expect(verifySessionCookieValue(value, env, now, otherSource)).resolves.toBe(false);
    await expect(
      verifySessionCookieValue(value, env, now + (SESSION_TTL_SECONDS + 61) * 1000, source)
    ).resolves.toBe(false);

    const revocable = await createSessionCookieValue(source, env, now);
    await revokeSessionCookieValue(revocable, source, env, now);
    await expect(verifySessionCookieValue(revocable, env, now, source)).resolves.toBe(false);
  });

  it("공용 1.9.0으로 발급한 쿠키가 그대로 유효하다", async () => {
    const issued =
      "eyJhdWQiOiJrb3ItdHJhdmVsLWdlby11aSIsImV4cCI6MTgwMDAyODgwMCwiZnAiOiJ3emdTSV9MS2I2dG5wcmFrNGR1aHViMUtIRGE0MVdQVEVzaUNG" +
      "WWEyLUprIiwiaWF0IjoxODAwMDAwMDAwLCJzaWQiOiJ1OFp3RWFSVm1VeG8yMmZYeFdlWWQzbkF4b2lkUURWNDhOcHlUeXdITFdrIiwic3ViIjoiYWRt" +
      "aW4iLCJ2IjoxfQ.uy6XLafIdxqU2k20iIWsRSg8R3H4FZu0DRge2eBEFpc";
    const source = new Headers({ "user-agent": "unit-test-a" });
    await expect(verifySessionCookieValue(issued, makeEnv(), 1_800_000_060_000, source)).resolves.toBe(true);
  });

  it("Next 16 ReadonlyHeaders(자체 get + 내부 headers 속성)를 source로 줘도 fingerprint를 정상 계산한다", async () => {
    const env = makeEnv();
    const now = 1_800_000_000_000;
    // Next 16's `headers()` returns a ReadonlyHeaders whose own `.get()` works but which also
    // exposes an internal `headers` property that is NOT a HeaderReader. The old
    // `"headers" in source` heuristic drilled into that and threw `?.get is not a function`
    // during login-page SSR. headersFrom must key off the callable `get`, not `"headers" in`.
    const readonlyHeadersLike = {
      get: (name: string) => (name.toLowerCase() === "user-agent" ? "unit-test-a" : null),
      headers: {}
    } as unknown as Headers;
    const bareSameUa = new Headers({ "user-agent": "unit-test-a" });
    const bareOtherUa = new Headers({ "user-agent": "unit-test-b" });

    // Must not throw, and the fingerprint must match a bare Headers with the same user-agent.
    const value = await createSessionCookieValue(readonlyHeadersLike, env, now);
    await expect(verifySessionCookieValue(value, env, now, bareSameUa)).resolves.toBe(true);
    await expect(verifySessionCookieValue(value, env, now, bareOtherUa)).resolves.toBe(false);
    // Symmetric: a bare-Headers cookie verifies against the ReadonlyHeaders-like source.
    const value2 = await createSessionCookieValue(bareSameUa, env, now);
    await expect(
      verifySessionCookieValue(value2, env, now, readonlyHeadersLike)
    ).resolves.toBe(true);
  });

  it("audit 로그 기반 durable 로그인 제한을 적용한다", async () => {
    const now = 1_800_000_000_000;
    const clientIp = "203.0.113.42";
    const clientIpHash = await sha256Hex(clientIp);
    const rows = Array.from({ length: 5 }, (_, index) => ({
      client_ip_hash: clientIpHash,
      occurred_at: new Date(now - index * 1_000).toISOString(),
      outcome: "denied",
      payload_redacted: { reason: "invalid_credentials" }
    }));
    const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(async () => {
      return new Response(JSON.stringify(rows), {
        headers: { "content-type": "application/json" },
        status: 200
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    const result = await durableLoginDecision(
      clientIp,
      { KTG_ADMIN_PROXY_SECRET: "proxy-secret", KTG_API_INTERNAL_URL: "http://backend.internal" },
      now
    );

    expect(result?.allowed).toBe(false);
    expect(fetchMock).toHaveBeenCalledOnce();
    const [url, init] = fetchMock.mock.calls[0] as [RequestInfo | URL, RequestInit];
    expect(String(url)).toContain("/v1/admin/ops/audit-events");
    expect((init?.headers as Headers).get("x-ktg-admin-proxy-secret")).toBe("proxy-secret");
  });

  it("공개 origin allowlist로 TLS 프록시 proto 누락 로그인 origin을 허용한다", () => {
    const env = {
      KTG_UI_PUBLIC_ORIGINS: "https://geo.example.org, https://www.geo.example.org"
    };

    expect(requestHasSameOrigin(originRequest(null), env)).toBe(true);
    expect(requestHasSameOrigin(originRequest("http://internal:12505"), env)).toBe(true);
    expect(requestHasSameOrigin(originRequest("https://geo.example.org"), env)).toBe(true);
    expect(requestHasSameOrigin(originRequest("https://evil.example"), env)).toBe(false);
    expect(requestHasSameOrigin(originRequest("https://geo.example.org"), {})).toBe(false);
  });

  it("next 경로는 로컬 경로만 허용한다", () => {
    expect(sanitizeLocalPath("/admin/settings")).toBe("/admin/settings");
    expect(sanitizeLocalPath("/%09/evil.example")).toBe("/debug/geocode");
    expect(sanitizeLocalPath("/\t/evil.example")).toBe("/debug/geocode");
    expect(sanitizeLocalPath("/%2509/evil.example")).toBe("/debug/geocode");
    expect(sanitizeLocalPath("https://example.com/admin")).toBe("/debug/geocode");
    expect(sanitizeLocalPath("//example.com/admin")).toBe("/debug/geocode");
    expect(sanitizeLocalPath("/admin\\settings")).toBe("/debug/geocode");
  });
});

function makeEnv(): Record<string, string> {
  return { KTG_UI_ADMIN_USERNAME: "admin", KTG_UI_SESSION_SECRET: SESSION_SECRET };
}

function originRequest(origin: string | null): {
  headers: Headers;
  url: string;
  nextUrl: { host: string; protocol: string };
} {
  const headers = new Headers({ host: "internal:12505" });
  if (origin !== null) {
    headers.set("origin", origin);
  }
  return {
    headers,
    url: "http://internal:12505/api/auth/login",
    nextUrl: { host: "internal:12505", protocol: "http:" }
  };
}

async function sha256Hex(value: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return [...new Uint8Array(digest)]
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}
