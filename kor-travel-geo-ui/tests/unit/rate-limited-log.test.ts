// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { createRateLimitedLog } from "@/lib/rate-limited-log";

describe("createRateLimitedLog", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-18T00:00:00Z"));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  function make(maxKeysPerWindow = 3) {
    const lines: string[] = [];
    const log = createRateLimitedLog({
      log: (line) => lines.push(line),
      summary: (n, windowMs) => `suppressed ${n} in ${windowMs}`,
      windowMs: 60_000,
      maxKeysPerWindow
    });
    return { lines, log };
  }

  it("첫 발생은 바로 남기고 반복은 창 끝에 요약 한 줄로 남긴다", () => {
    const { lines, log } = make();
    for (let i = 0; i < 1_000; i += 1) log("a", `line a ${i}`);
    expect(lines).toEqual(["line a 0"]);
    vi.advanceTimersByTime(59_999);
    expect(lines).toEqual(["line a 0"]);
    vi.advanceTimersByTime(1);
    expect(lines).toEqual(["line a 0", "suppressed 999 in 60000"]);
    // 다음 창의 첫 발생은 다시 보인다.
    log("a", "line a again");
    expect(lines.at(-1)).toBe("line a again");
  });

  it("창마다 서로 다른 키는 상한까지만 바로 남기고 나머지는 요약에 센다", () => {
    const { lines, log } = make(2);
    log("a", "A");
    log("b", "B");
    log("c", "C");
    log("a", "A2");
    expect(lines).toEqual(["A", "B"]);
    vi.advanceTimersByTime(60_000);
    expect(lines).toEqual(["A", "B", "suppressed 2 in 60000"]);
  });

  it("생략이 없으면 요약 줄도 없고, 창이 바뀌면 남은 요약을 먼저 남긴다", () => {
    const { lines, log } = make(1);
    log("a", "A");
    vi.advanceTimersByTime(120_000);
    expect(lines).toEqual(["A"]);
    log("a", "A1");
    log("a", "A2");
    // 타이머보다 먼저 다음 창 호출이 오면 그 자리에서 요약을 비운다.
    vi.setSystemTime(Date.now() + 60_000);
    log("b", "B");
    expect(lines).toEqual(["A", "A1", "suppressed 1 in 60000", "B"]);
    vi.runOnlyPendingTimers();
    expect(lines).toHaveLength(4);
  });

  it("오래 계속돼도 창마다 줄 수는 키 상한 + 1을 넘지 않는다", () => {
    const { lines, log } = make(3);
    for (let minute = 0; minute < 10; minute += 1) {
      for (let i = 0; i < 500; i += 1) log(`k${i % 7}`, `line ${i % 7}`);
      vi.advanceTimersByTime(60_000);
    }
    expect(lines.length).toBeLessThanOrEqual(10 * 4);
    expect(lines.filter((line) => line.startsWith("suppressed"))).toHaveLength(10);
  });

  it("log가 던져도 호출자에게 번지지 않는다", () => {
    const log = createRateLimitedLog({
      log: () => {
        throw new Error("stdout closed");
      },
      summary: () => "s"
    });
    expect(() => log("a", "A")).not.toThrow();
  });
});

describe("감사 기록 확인 실패 경고 상한(lib/auth-audit)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-18T00:00:00Z"));
    vi.resetModules();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("감사 API가 계속 503이어도 첫 경고는 보이고 나머지는 분당 요약으로 묶인다", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 503 })));
    const { recordAuthAuditEvent } = await import("@/lib/auth-audit");
    const request = new NextRequest("http://ui.test/api/auth/login", {
      method: "POST",
      headers: { "user-agent": "probe-agent" }
    });
    for (let i = 0; i < 200; i += 1) {
      await recordAuthAuditEvent(request, {
        eventType: "login",
        outcome: "failed",
        attemptedUsername: "secret-user",
        reason: "invalid_credentials"
      });
    }
    expect(warn.mock.calls).toEqual([["[geo-ui] auth audit write unconfirmed: login/failed (HTTP 503)"]]);
    vi.advanceTimersByTime(60_000);
    expect(warn).toHaveBeenCalledTimes(2);
    expect(warn.mock.calls[1]).toEqual(["[geo-ui] auth audit write unconfirmed: 199 more suppressed in the last 60s"]);
    const logged = warn.mock.calls.flat().join("\n");
    expect(logged).not.toMatch(/secret-user|probe-agent|invalid_credentials/);
  });
});
