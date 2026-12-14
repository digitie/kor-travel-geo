import { describe, expect, it, vi } from "vitest";
import {
  errorRecovery,
  errorRecoveryMessage,
  errorReloadStorageKey,
  isLikelyRecoverableNextRuntimeError
} from "@/lib/error-recovery";

describe("error recovery helpers", () => {
  it("Next chunk/RSC 계열 런타임 오류를 자동 reload 후보로 분류한다", () => {
    expect(isLikelyRecoverableNextRuntimeError(new Error("ChunkLoadError: Loading chunk 351 failed"))).toBe(
      true
    );
    expect(isLikelyRecoverableNextRuntimeError(new Error("Importing a module script failed."))).toBe(
      true
    );
    expect(isLikelyRecoverableNextRuntimeError(new Error("Failed to fetch RSC payload"))).toBe(true);
  });

  it("일반 화면 코드 오류는 자동 reload 후보로 보지 않는다", () => {
    expect(isLikelyRecoverableNextRuntimeError(new Error("Cannot read properties of undefined"))).toBe(
      false
    );
  });

  it("Geo는 기존 경로별 시각에서 10초가 지난 뒤에만 다시 자동 복구한다", () => {
    const now = vi.spyOn(Date, "now").mockReturnValue(20_000);
    const storage = { getItem: vi.fn(() => "10001"), setItem: vi.fn(), removeItem: vi.fn() };
    try {
      expect(errorRecovery.claimErrorReloadAttempt("/admin", storage)).toBe(false);
      now.mockReturnValue(20_001);
      expect(errorRecovery.claimErrorReloadAttempt("/admin", storage)).toBe(true);
      expect(storage.setItem).toHaveBeenCalledWith("kortravelgeo.ui.error-reload:/admin", "20001");
    } finally {
      now.mockRestore();
    }
  });

  it("digest와 pathname을 복구 UI에 필요한 형태로 보존한다", () => {
    const error = Object.assign(new Error("boom"), { digest: "abc123" });
    expect(errorRecoveryMessage(error)).toContain("abc123");
    expect(errorReloadStorageKey("/admin/ops")).toBe("kortravelgeo.ui.error-reload:/admin/ops");
  });
});
