import { describe, expect, it } from "vitest";
import { tabDirection } from "@/components/admin/shared/tab-direction";

describe("관리 탭의 선택 위치", () => {
  it("넘치지 않거나 끝의 반올림 오차만 있으면 방향을 표시하지 않는다", () => {
    expect(tabDirection(0, 800, 0, 100)).toBeNull();
    expect(tabDirection(400, 402, 0, 401)).toBeNull();
    expect(tabDirection(400, 800, 2, -1)).toBeNull();
    expect(tabDirection(400, 800, 398, 401)).toBeNull();
  });

  it("정확히 절반이 보이는 경계는 포함하고 중심이 벗어날 때만 안내한다", () => {
    expect(tabDirection(400, 800, 200, 0)).toBeNull();
    expect(tabDirection(400, 800, 200, 400)).toBeNull();
    expect(tabDirection(400, 800, 200, -0.5)).toBe("left");
    expect(tabDirection(400, 800, 200, 400.5)).toBe("right");
  });
});
