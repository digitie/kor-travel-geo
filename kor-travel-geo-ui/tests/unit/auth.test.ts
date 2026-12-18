// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  SESSION_TTL_SECONDS,
  checkDurableLoginRateLimit,
  createSessionCookieValue,
  hashAdminPasswordForEnv,
  loginBucket,
  loginGuard,
  requestHasSameOrigin,
  revokeSessionCookieValue,
  sanitizeLocalPath,
  verifyAdminLogin,
  verifySessionCookieValue
} from "@/lib/auth";

const SESSION_SECRET = "0123456789abcdef0123456789abcdef";
const TEST_PASSWORD = "unit-test-admin-password";

describe("admin auth", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("깨진 해시가 있어도 검증 예외나 평문 대체 없이 거부한다", async () => {
    const env = await makeEnv(TEST_PASSWORD);
    env.KTG_UI_ADMIN_PASSWORD_HASH = env.KTG_UI_ADMIN_PASSWORD_HASH.replace(/[^$]+$/, "!");
    await expect(verifyAdminLogin({ username: "admin", password: TEST_PASSWORD }, env))
      .resolves.toBe("invalid");
  });

  it("기존 Geo 설정의 반복 횟수가 공용 기본 상한을 넘어도 검증한다", async () => {
    const env = await makeEnv(TEST_PASSWORD);
    env.KTG_UI_ADMIN_PASSWORD_HASH = await hashAdminPasswordForEnv(
      TEST_PASSWORD, new Uint8Array(16).fill(3), 2_000_001
    );
    await expect(verifyAdminLogin({ username: "admin", password: TEST_PASSWORD }, env))
      .resolves.toBe("ok");
  });

  it("PBKDF2 env hash로 관리자 비밀번호를 검증한다", async () => {
    const env = await makeEnv(TEST_PASSWORD);

    await expect(
      verifyAdminLogin({ username: "admin", password: TEST_PASSWORD }, env)
    ).resolves.toBe("ok");
    await expect(
      verifyAdminLogin({ username: "admin", password: "wrong" }, env)
    ).resolves.toBe("invalid");
    await expect(
      verifyAdminLogin({ username: "root", password: TEST_PASSWORD }, env)
    ).resolves.toBe("invalid");
  });

  it("아이디가 틀려도 PBKDF2를 수행해 username timing 차이를 줄인다", async () => {
    const env = await makeEnv(TEST_PASSWORD);
    const deriveBits = vi.spyOn(crypto.subtle, "deriveBits");

    await expect(
      verifyAdminLogin({ username: "root", password: TEST_PASSWORD }, env)
    ).resolves.toBe("invalid");

    expect(deriveBits).toHaveBeenCalled();
  });

  it("세션 secret이 약하면 로그인 설정을 거부한다", async () => {
    const passwordHash = await hashAdminPasswordForEnv(TEST_PASSWORD, new Uint8Array(16).fill(2));

    await expect(
      verifyAdminLogin(
        { username: "admin", password: TEST_PASSWORD },
        {
          KTG_UI_ADMIN_PASSWORD_HASH: passwordHash,
          KTG_UI_SESSION_SECRET: "short"
        }
      )
    ).resolves.toBe("misconfigured");
  });

  it("세션 쿠키는 서명, 만료, user-agent fingerprint, 폐기를 검증한다", async () => {
    const env = await makeEnv(TEST_PASSWORD);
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

  it("Next 16 ReadonlyHeaders(자체 get + 내부 headers 속성)를 source로 줘도 fingerprint를 정상 계산한다", async () => {
    const env = await makeEnv(TEST_PASSWORD);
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

  it("로그인 실패 횟수를 IP 기준으로 제한하고 성공 후 초기화할 수 있다", async () => {
    // durable 저장소(감사 행 조회)는 백엔드 없이 허용으로 떨어진다 — 메모리 제한만 판정한다.
    vi.stubGlobal("fetch", vi.fn(async () => new Response("down", { status: 503 })));
    const env = { KTG_UI_TRUSTED_PROXY_HOPS: "1" };
    const bucket = loginBucket(
      { headers: new Headers({ "x-forwarded-for": `198.51.100.${Date.now() % 255}` }) },
      env
    );
    const invalid = async () => "invalid" as const;

    for (let i = 0; i < 5; i += 1) {
      expect(await loginGuard.attempt(bucket, invalid)).toEqual({ outcome: "invalid" });
    }
    const limited = await loginGuard.attempt(bucket, async () => "ok" as const);
    expect(limited.outcome).toBe("limited");

    // 다른 IP 버킷은 영향을 받지 않고, 성공하면 그 버킷을 초기화한다.
    const other = loginBucket({ headers: new Headers({ "x-forwarded-for": "192.0.2.7" }) }, env);
    expect(await loginGuard.attempt(other, invalid)).toEqual({ outcome: "invalid" });
    expect(await loginGuard.attempt(other, async () => "ok" as const)).toEqual({ outcome: "ok" });
  });

  it("신뢰 proxy 0개(기본)에서는 한 버킷을 나눠 동시 시도만 1초 재시도로 돌리고, 끝나면 바로 다음 시도를 받는다", async () => {
    // 근거: 공용 가드는 버킷마다 검증을 하나씩만 진행한다(한도 직전 버킷에 동시 요청을 몰아 확인을 함께 통과하는
    // 우회 차단). Geo는 직접 노출(0 hop)이면 위조 가능한 XFF를 버리므로 모든 로그인이 `untrusted` 버킷 하나다.
    // 그래서 앞 시도가 검증 중일 때 겹친 시도만 429(Retry-After 1)이고, 앞 시도가 끝나면 다음 시도는 정상이다 —
    // 같은 버킷의 실패 5회 제한(10분)이 이미 더 강한 잠금이라 동시 제한이 새 잠금 수단을 만들지 않는다.
    vi.stubGlobal("fetch", vi.fn(async () => new Response("down", { status: 503 })));
    const bucket = loginBucket({ headers: new Headers({ "x-forwarded-for": "198.51.100.9" }) }, {});
    expect(bucket).toBe("untrusted");
    let release!: () => void;
    const first = loginGuard.attempt(bucket, () => new Promise<"ok">((resolve) => {
      release = () => resolve("ok");
    }));
    await vi.waitFor(() => expect(release).toBeTypeOf("function"));
    expect(await loginGuard.attempt(bucket, async () => "ok" as const)).toEqual({
      outcome: "limited",
      retryAfterSeconds: 1
    });
    release();
    expect(await first).toEqual({ outcome: "ok" });
    expect(await loginGuard.attempt(bucket, async () => "ok" as const)).toEqual({ outcome: "ok" });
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

    const result = await checkDurableLoginRateLimit(
      { headers: new Headers({ "x-forwarded-for": clientIp }) },
      {
        KTG_ADMIN_PROXY_SECRET: "proxy-secret",
        KTG_API_INTERNAL_URL: "http://backend.internal",
        KTG_UI_TRUSTED_PROXY_HOPS: "1"
      },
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

async function makeEnv(password: string): Promise<Record<string, string>> {
  return {
    KTG_UI_ADMIN_PASSWORD_HASH: await hashAdminPasswordForEnv(
      password,
      new Uint8Array(16).fill(1)
    ),
    KTG_UI_ADMIN_USERNAME: "admin",
    KTG_UI_SESSION_SECRET: SESSION_SECRET
  };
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
