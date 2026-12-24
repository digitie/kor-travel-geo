// @vitest-environment node
import { describe, expect, it } from "vitest";

import {
  SESSION_TTL_SECONDS,
  createGeoSession,
  requestHasSameOrigin,
  sanitizeLocalPath
} from "@/lib/auth";

const SESSION_SECRET = "0123456789abcdef0123456789abcdef";
type Source = { get(name: string): string | null };

const issue = (source: Source, env: Record<string, string>, now: number) => createGeoSession(env, () => now).issue("admin", source);
const valid = async (cookie: string, env: Record<string, string>, now: number, source: Source) =>
  (await createGeoSession(env, () => now).verify(cookie, source)).status === "valid";

describe("admin auth", () => {
  it("세션 쿠키는 서명, 만료, user-agent fingerprint, 폐기를 검증한다", async () => {
    const env = makeEnv();
    const now = 1_800_000_000_000;
    const source = new Headers({ "user-agent": "unit-test-a" });
    const otherSource = new Headers({ "user-agent": "unit-test-b" });
    const value = await issue(source, env, now);

    await expect(valid(value, env, now, source)).resolves.toBe(true);
    await expect(valid(value, env, now, otherSource)).resolves.toBe(false);
    await expect(
      valid(value, env, now + (SESSION_TTL_SECONDS + 61) * 1000, source)
    ).resolves.toBe(false);

    const revocable = await issue(source, env, now);
    await createGeoSession(env, () => now).revoke(revocable, source);
    await expect(valid(revocable, env, now, source)).resolves.toBe(false);
  });

  it("공용 1.9.0으로 발급한 쿠키가 그대로 유효하다", async () => {
    const issued =
      "eyJhdWQiOiJrb3ItdHJhdmVsLWdlby11aSIsImV4cCI6MTgwMDAyODgwMCwiZnAiOiJ3emdTSV9MS2I2dG5wcmFrNGR1aHViMUtIRGE0MVdQVEVzaUNG" +
      "WWEyLUprIiwiaWF0IjoxODAwMDAwMDAwLCJzaWQiOiJ1OFp3RWFSVm1VeG8yMmZYeFdlWWQzbkF4b2lkUURWNDhOcHlUeXdITFdrIiwic3ViIjoiYWRt" +
      "aW4iLCJ2IjoxfQ.uy6XLafIdxqU2k20iIWsRSg8R3H4FZu0DRge2eBEFpc";
    const source = new Headers({ "user-agent": "unit-test-a" });
    await expect(valid(issued, makeEnv(), 1_800_000_060_000, source)).resolves.toBe(true);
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
    const value = await issue(readonlyHeadersLike, env, now);
    await expect(valid(value, env, now, bareSameUa)).resolves.toBe(true);
    await expect(valid(value, env, now, bareOtherUa)).resolves.toBe(false);
    // Symmetric: a bare-Headers cookie verifies against the ReadonlyHeaders-like source.
    const value2 = await issue(bareSameUa, env, now);
    await expect(
      valid(value2, env, now, readonlyHeadersLike)
    ).resolves.toBe(true);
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
