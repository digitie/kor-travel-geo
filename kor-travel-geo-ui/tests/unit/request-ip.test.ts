import { describe, expect, it } from "vitest";
import { trustedProxyHops } from "@/lib/request-ip";

const hops = (value?: string) => trustedProxyHops({ KTG_UI_TRUSTED_PROXY_HOPS: value });

describe("앞단 프록시 단 수", () => {
  it("음이 아닌 정수만 받는다", () => {
    expect([hops(), hops("-1"), hops("x"), hops("17")]).toEqual([0, 0, 0, 0]);
    expect([hops("1"), hops(" 2 ")]).toEqual([1, 2]);
  });

  // 공용 해석은 참 값을 1로 읽는다. 그대로 쓰면 직접 노출한 UI가 위조한 전달 헤더를 믿게 된다.
  it("참처럼 보이는 값은 0이다", () => {
    for (const value of ["true", "on", "yes", "1.0", " 1 x"]) expect(hops(value)).toBe(0);
  });
});
