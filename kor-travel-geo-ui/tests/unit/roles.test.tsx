import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { RoleRequirementNote } from "@/components/admin/RoleRequirementNote";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import {
  AdminSessionRolesError,
  DEFAULT_ADMIN_SESSION_ROLES,
  resolveAdminSessionRoles,
  roleLabel,
  roleLabels,
  sessionHasAnyRole
} from "@/lib/roles";
import { sessionIdentityRoles } from "@/lib/admin-identity";

describe("role labels (T-226)", () => {
  it("labels known roles with the Korean description", () => {
    expect(roleLabel("destructive_admin")).toBe("destructive_admin (파괴적 작업 관리)");
    expect(roleLabel("rebuild_operator")).toBe("rebuild_operator (DB 재구성 운영)");
  });

  it("falls back to the raw role for unknown roles", () => {
    expect(roleLabel("system")).toBe("system");
  });

  it("joins multiple roles with +", () => {
    expect(roleLabels(["rebuild_operator", "destructive_admin"])).toBe(
      "rebuild_operator (DB 재구성 운영) + destructive_admin (파괴적 작업 관리)"
    );
  });
});

describe("KTG_ADMIN_SESSION_ROLES", () => {
  it("값이 없으면 destructive_admin 없는 기본 역할이다", () => {
    expect(resolveAdminSessionRoles({})).toEqual([
      "source_file_viewer",
      "source_file_manager",
      "rebuild_operator"
    ]);
    expect(resolveAdminSessionRoles({ KTG_ADMIN_SESSION_ROLES: "  " })).toEqual([
      ...DEFAULT_ADMIN_SESSION_ROLES
    ]);
    expect(DEFAULT_ADMIN_SESSION_ROLES).not.toContain("destructive_admin");
  });

  it("운영자가 명시하면 그 역할만 쓴다(공백·중복 정리)", () => {
    expect(
      resolveAdminSessionRoles({
        KTG_ADMIN_SESSION_ROLES: " source_file_viewer , destructive_admin,destructive_admin "
      })
    ).toEqual(["source_file_viewer", "destructive_admin"]);
    expect(resolveAdminSessionRoles({ KTG_ADMIN_SESSION_ROLES: "source_file_viewer" })).toEqual([
      "source_file_viewer"
    ]);
  });

  it("scheduler는 절대 허용하지 않는다", () => {
    // scheduler가 알려진 역할 목록에 들어가더라도 세션 역할로는 거부한다(전용 문구로 판별).
    expect(() =>
      resolveAdminSessionRoles({ KTG_ADMIN_SESSION_ROLES: "source_file_viewer,scheduler" })
    ).toThrow(/scheduler 역할은 쓸 수 없습니다/);
  });

  it("알 수 없는 역할(오타)은 조용히 버리지 않고 거부한다", () => {
    expect(() =>
      resolveAdminSessionRoles({ KTG_ADMIN_SESSION_ROLES: "source_file_viewer,destructive_admn" })
    ).toThrow(/destructive_admn/);
    expect(() => resolveAdminSessionRoles({ KTG_ADMIN_SESSION_ROLES: ",," })).toThrow(
      AdminSessionRolesError
    );
  });

  it("세션 역할 포함 여부", () => {
    expect(sessionHasAnyRole(["rebuild_operator"], ["rebuild_operator", "destructive_admin"])).toBe(true);
    expect(sessionHasAnyRole(["rebuild_operator"], ["destructive_admin"])).toBe(false);
  });
});

describe("RoleRequirementNote 세션 역할 안내", () => {
  it("세션에 필요한 역할이 없으면 KTG_ADMIN_SESSION_ROLES 안내를 붙인다", () => {
    render(
      <AdminRuntimeProvider
        value={{ sessionRoles: ["source_file_viewer", "rebuild_operator"], sessionRolesError: null, opsLiveUrl: "" }}
      >
        <RoleRequirementNote roles={["destructive_admin"]} />
      </AdminRuntimeProvider>
    );
    expect(screen.getByText(/현재 세션에는 이 역할이 없습니다/)).toHaveTextContent("KTG_ADMIN_SESSION_ROLES");
  });

  it("세션에 역할이 있거나 세션 역할을 모르면 안내하지 않는다", () => {
    const { container, rerender } = render(
      <AdminRuntimeProvider
        value={{ sessionRoles: ["destructive_admin"], sessionRolesError: null, opsLiveUrl: "" }}
      >
        <RoleRequirementNote roles={["destructive_admin"]} />
      </AdminRuntimeProvider>
    );
    expect(container.querySelector('[data-slot="role-note-missing"]')).toBeNull();
    rerender(<RoleRequirementNote roles={["destructive_admin"]} />);
    expect(container.querySelector('[data-slot="role-note-missing"]')).toBeNull();
  });
});

describe("공통 기준 역할(kor-travel-common ADR-024)", () => {
  it("KTG_ADMIN_SESSION_ROLES의 기준 역할은 대응하는 Geo 역할로 펼친다", () => {
    expect(resolveAdminSessionRoles({ KTG_ADMIN_SESSION_ROLES: "admin" })).toEqual([
      "admin",
      "source_file_viewer",
      "source_file_manager",
      "rebuild_operator",
      "destructive_admin"
    ]);
    expect(resolveAdminSessionRoles({ KTG_ADMIN_SESSION_ROLES: "viewer" })).toEqual(["viewer", "source_file_viewer"]);
    expect(resolveAdminSessionRoles({ KTG_ADMIN_SESSION_ROLES: "operator" })).not.toContain("destructive_admin");
  });

  it("AdminIdentity 권한은 기준 역할로 묶고 묶이지 않은 Geo 역할은 라벨로 따로 보인다(키 원문 없음)", () => {
    expect(sessionIdentityRoles(resolveAdminSessionRoles({}))).toEqual([{ key: "operator", label: "운영자" }]);
    expect(sessionIdentityRoles(resolveAdminSessionRoles({ KTG_ADMIN_SESSION_ROLES: "admin" }))).toEqual([
      { key: "admin", label: "관리자" }
    ]);
    expect(sessionIdentityRoles(["source_file_viewer", "destructive_admin"])).toEqual([
      { key: "viewer", label: "조회자" },
      { key: "destructive_admin", label: "파괴적 작업 관리" }
    ]);
    expect(sessionIdentityRoles(["source_file_manager"])).toEqual([
      { key: "source_file_manager", label: "원천 파일 관리" }
    ]);
    expect(sessionIdentityRoles([])).toEqual([]);
  });
});
