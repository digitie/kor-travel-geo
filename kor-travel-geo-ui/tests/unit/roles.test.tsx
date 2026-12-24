import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RoleRequirementNote } from "@/components/admin/RoleRequirementNote";
import { AdminRuntimeProvider, useAdminRuntime } from "@/lib/admin-runtime";
import { accountSessionRoles, isAdminSession, sessionHasAnyRole } from "@/lib/roles";
import { sessionIdentityRoles } from "@/lib/admin-identity";

describe("계정 권한과 Geo 역할", () => {
  it("세션 역할 포함 여부", () => {
    expect(sessionHasAnyRole(["rebuild_operator"], ["rebuild_operator", "destructive_admin"])).toBe(true);
    expect(sessionHasAnyRole(["rebuild_operator"], ["destructive_admin"])).toBe(false);
  });

  it("역할 값 형식이 틀리면 권한 없음이다(공용 hasAdminRole, AC-17)", () => {
    expect(sessionHasAnyRole(null, ["source_file_viewer"])).toBe(false);
    expect(sessionHasAnyRole(undefined, ["source_file_viewer"])).toBe(false);
    expect(sessionHasAnyRole("source_file_viewer" as unknown as string[], ["source_file_viewer"])).toBe(false);
    expect(sessionHasAnyRole([1, "source_file_viewer"] as unknown as string[], ["source_file_viewer"])).toBe(false);
    // 응답 본문 모양의 객체는 parser 결과가 아니므로 권한을 주지 않는다.
    expect(sessionHasAnyRole({ roles: ["source_file_viewer"] }, ["source_file_viewer"])).toBe(false);
  });
});

describe("RoleRequirementNote", () => {
  const note = (sessionRoles: string[], admin?: boolean) => (
    <AdminRuntimeProvider value={{ sessionRoles, opsLiveUrl: "" }}>
      <RoleRequirementNote admin={admin} />
    </AdminRuntimeProvider>
  );

  it("관리자만 하는 일을 운영자에게 알린다", () => {
    render(note(accountSessionRoles(["operator"]), true));
    expect(screen.getByText(/필요한 권한: 관리자/)).toHaveTextContent("지금 계정에는 이 권한이 없습니다");
  });

  it("권한이 있거나 화면 밖에서 그려 권한을 모르면 필요한 권한만 보인다", () => {
    const { container, rerender } = render(note(accountSessionRoles(["operator"])));
    const missing = () => container.querySelector('[data-slot="role-note-missing"]');
    expect(missing()).toBeNull();
    rerender(note(accountSessionRoles(["admin"]), true));
    expect(missing()).toBeNull();
    rerender(<RoleRequirementNote admin />);
    expect(missing()).toBeNull();
  });
});

describe("공통 기준 역할(kor-travel-common ADR-024)", () => {
  it("계정 권한을 API와 같은 Geo 역할로 펼치고 모르는 이름은 버린다", () => {
    expect(accountSessionRoles(["admin", "operator"])).toEqual([
      "admin", "source_file_viewer", "source_file_manager", "rebuild_operator", "destructive_admin", "operator"
    ]);
    expect(accountSessionRoles(["operator"])).toEqual([
      "operator", "source_file_viewer", "source_file_manager", "rebuild_operator"
    ]);
    expect(accountSessionRoles(["scheduler", "destructive_admin"])).toEqual([]);
  });

  it("관리자만 하는 일은 관리자 계정에만 보인다", () => {
    expect(isAdminSession(accountSessionRoles(["admin"]))).toBe(true);
    expect(isAdminSession(accountSessionRoles(["operator"]))).toBe(false);
    expect(isAdminSession(null)).toBe(false);
  });

  it("AdminIdentity에는 가장 높은 권한 하나만 보인다", () => {
    expect(sessionIdentityRoles(["admin", "operator"])).toEqual([{ key: "admin", label: "관리자" }]);
    expect(sessionIdentityRoles(["operator"])).toEqual([{ key: "operator", label: "운영자" }]);
    expect(sessionIdentityRoles([])).toEqual([]);
  });
});

function RuntimeProbe() {
  const { sessionRoles, rolesStatus } = useAdminRuntime();
  return <output data-testid="runtime-probe">{`${rolesStatus}:${sessionRoles === null ? "null" : sessionRoles.join(",")}`}</output>;
}

describe("AdminRuntimeProvider 역할 해석(useAdminRoles, AC-17)", () => {
  it("정상 세션 역할은 그대로 쓰고 안내를 띄우지 않는다", () => {
    render(
      <AdminRuntimeProvider value={{ sessionRoles: ["rebuild_operator", "source_file_viewer"], opsLiveUrl: "" }}>
        <RuntimeProbe />
      </AdminRuntimeProvider>
    );
    expect(screen.getByTestId("runtime-probe")).toHaveTextContent("ok:rebuild_operator,source_file_viewer");
    expect(screen.queryByTestId("geo-admin-roles-notice")).toBeNull();
  });

  it("서버 값의 형식이 틀리면 최소 권한과 공용 다시 시도 안내를 보인다", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    render(
      <AdminRuntimeProvider
        value={{ sessionRoles: ["source_file_viewer", 1] as unknown as string[], opsLiveUrl: "" }}
      >
        <RuntimeProbe />
      </AdminRuntimeProvider>
    );
    expect(screen.getByTestId("runtime-probe")).toHaveTextContent("malformed:null");
    expect(screen.getByTestId("geo-admin-roles-notice")).toHaveAttribute("role", "alert");
    expect(screen.getByRole("button", { name: "다시 시도" })).toBeInTheDocument();
    warn.mockRestore();
  });

  it("모르는 역할 문자열은 권한으로 받지 않는다", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    render(
      <AdminRuntimeProvider value={{ sessionRoles: ["source_file_viewer", "superuser"], opsLiveUrl: "" }}>
        <RuntimeProbe />
      </AdminRuntimeProvider>
    );
    expect(screen.getByTestId("runtime-probe")).toHaveTextContent("partial:source_file_viewer");
    expect(screen.queryByTestId("geo-admin-roles-notice")).toBeNull();
    warn.mockRestore();
  });

  it("레이아웃 밖에서는 역할을 모른다(pending, null)", () => {
    render(<RuntimeProbe />);
    expect(screen.getByTestId("runtime-probe")).toHaveTextContent("pending:null");
  });
});
