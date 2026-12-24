import { screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { SecurityPanel } from "@/components/admin/SecurityPanel";
import { accountSessionRoles } from "@/lib/roles";
import { renderAs } from "./helpers/render-as";

afterEach(() => vi.unstubAllGlobals());

function serve(role: "admin" | "operator") {
  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/auth/session") {
      return Response.json({ actor: "second", roles: accountSessionRoles([role]), revision: "1" });
    }
    if (url === "/api/auth/password") return Response.json({ version: 1 });
    if (url === "/api/auth/accounts") {
      return Response.json({
        state: "ready", roles: ["admin", "operator"], events: [],
        accounts: [{
          username: "second", roles: [role], state: "active", first: false, self: true,
          last_login_at: null, failures_24h: 0, temporary_expires_at: null
        }]
      });
    }
    throw new Error(`unexpected ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  return () => fetchMock.mock.calls.map(([url]) => url);
}

it("관리자에게는 계정 목록과 추가 버튼을 보인다", async () => {
  serve("admin");
  renderAs("admin", <SecurityPanel section="credentials" />);
  expect(await screen.findByRole("button", { name: "계정 추가" })).toBeEnabled();
  expect(screen.getByRole("list", { name: "관리자 계정 목록" })).toHaveTextContent("관리자");
  expect(screen.getByRole("heading", { name: "내 비밀번호" })).toBeInTheDocument();
});

it("운영자에게는 자기 비밀번호만 보이고 계정 목록을 부르지 않는다", async () => {
  const called = serve("operator");
  renderAs("operator", <SecurityPanel section="credentials" />);
  expect(await screen.findByRole("heading", { name: "내 비밀번호" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "계정 추가" })).toBeNull();
  expect(called()).not.toContain("/api/auth/accounts");
});

it("운영자는 작업 기록을 볼 수 없다", async () => {
  serve("operator");
  renderAs("operator", <SecurityPanel section="audit" />);
  expect(await screen.findByText("작업 기록은 관리자만 볼 수 있습니다.")).toBeInTheDocument();
});
