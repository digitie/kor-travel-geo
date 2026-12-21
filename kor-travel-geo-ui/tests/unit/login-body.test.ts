// @vitest-environment node
import { NextRequest } from "next/server";
import { expect, it, vi } from "vitest";
import { POST } from "@/app/api/auth/login/route";
import { recordAuthAuditEvent } from "@/lib/auth-audit";

vi.mock("@/lib/auth-audit", () => ({ recordAuthAuditEvent: vi.fn() }));

it.each(["null", "{"])("로그인 본문 %s는 인증 전에 안전하게 거부하고 감사한다", async (body) => {
  const request = new NextRequest("http://ui.test/api/auth/login", { method: "POST", body });
  const response = await POST(request);
  expect(response.status).toBe(400);
  expect(await response.json()).toEqual({ error: "INVALID_JSON" });
  expect(recordAuthAuditEvent).toHaveBeenLastCalledWith(request, {
    eventType: "login", outcome: "denied", reason: "invalid_json"
  });
});

it("한도를 넘는 입력은 인증 전에 거부하며 다른 출처의 본문은 읽지 않는다", async () => {
  const large = new NextRequest("http://ui.test/api/auth/login", {
    method: "POST", body: JSON.stringify({ username: "x".repeat(1_048_576) })
  });
  expect((await POST(large)).status).toBe(400);
  const cross = new NextRequest("http://ui.test/api/auth/login", {
    method: "POST", headers: { origin: "https://other.example" }, body: "null"
  });
  expect((await POST(cross)).status).toBe(403);
  expect(cross.bodyUsed).toBe(false);
});
