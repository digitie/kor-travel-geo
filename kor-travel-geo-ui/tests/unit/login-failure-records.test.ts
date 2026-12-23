// @vitest-environment node
import { NextRequest } from "next/server";
import { afterEach, expect, it, vi } from "vitest";
import { POST } from "@/app/api/auth/login/route";
import { hashAdminPasswordForEnv } from "@/lib/auth";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

it("같은 주소에서 다섯 번 틀리면 막고, 막힌 시도까지 모두 기록한다", async () => {
  vi.stubEnv("KTG_UI_SESSION_SECRET", "0123456789abcdef0123456789abcdef");
  vi.stubEnv("KTG_UI_ADMIN_PASSWORD_HASH", await hashAdminPasswordForEnv("correct-password", new Uint8Array(16), 1_000));
  vi.stubEnv("KTG_UI_TRUSTED_PROXY_HOPS", "1");
  const recorded: { outcome: string; reason: string; client_ip: string }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (_url: unknown, init?: RequestInit) => {
    if (init?.method !== "POST") return Response.json([]);
    recorded.push(JSON.parse(String(init.body)));
    return Response.json({});
  }));
  const statuses: number[] = [];
  for (let attempt = 0; attempt < 7; attempt += 1) {
    const response = await POST(new NextRequest("http://ui.test/api/auth/login", {
      method: "POST",
      headers: { "x-forwarded-for": "198.51.100.77" },
      body: JSON.stringify({ username: "admin", password: "wrong" })
    }));
    statuses.push(response.status);
  }
  expect(statuses).toEqual([401, 401, 401, 401, 401, 429, 429]);
  // DB 기준 제한은 이 다섯 줄을 센다. 재시작해도 막히려면 하나도 빠지면 안 된다. 공용 기록기의 기본값은 막힌
  // 시도를 1분에 한 줄만 남기므로, 두 줄이 다 있으면 줄이기가 꺼진 것이다.
  expect(recorded.filter((row) => row.reason === "invalid_credentials")).toHaveLength(5);
  expect(recorded).toHaveLength(7);
  expect(recorded.at(-1)).toMatchObject({ outcome: "denied", reason: "rate_limited", client_ip: "198.51.100.77" });
});
