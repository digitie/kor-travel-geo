"use client";

import { ShieldCheck } from "lucide-react";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { sessionHasAnyRole } from "@/lib/roles";

/**
 * 이 동작에 필요한 계정 권한 안내. 보여 주기만 하고, 막는 것은 API다. 관리 화면 밖에서 그려 권한을 모르면 안내만
 * 보인다.
 */
export function RoleRequirementNote({ admin = false, note }: { admin?: boolean; note?: string }) {
  const { rolesStatus, sessionRoles } = useAdminRuntime();
  const missing =
    rolesStatus !== "pending" && !sessionHasAnyRole(sessionRoles, [admin ? "destructive_admin" : "rebuild_operator"]);
  return (
    <p className="role-note">
      <ShieldCheck size={13} /> 필요한 권한: {admin ? "관리자" : "운영자"}
      {note ? <span className="role-note-extra"> · {note}</span> : null}
      {missing ? (
        <span className="role-note-extra" data-slot="role-note-missing">
          {" "}
          · 지금 계정에는 이 권한이 없습니다.
        </span>
      ) : null}
    </p>
  );
}
