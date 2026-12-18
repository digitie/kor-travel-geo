"use client";

import { ShieldCheck } from "lucide-react";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { ADMIN_SESSION_ROLES_ENV, roleLabels, sessionHasAnyRole } from "@/lib/roles";

/**
 * T-226: proactive "필요 역할" note for a danger/admin action. Display-only — the backend
 * `require_role` dependency enforces access; this just tells the operator which role(s) are
 * required so they aren't surprised by a 403.
 *
 * 이 UI 세션의 역할(`KTG_ADMIN_SESSION_ROLES`)에 필요한 역할이 하나도 없으면 그 사실을 함께 알린다.
 * 세션 역할을 모르면(레이아웃 밖 렌더·시험) 안내만 보인다.
 */
export function RoleRequirementNote({ roles, note }: { roles: string[]; note?: string }) {
  const { sessionRoles, rolesStatus } = useAdminRuntime();
  // 역할을 읽지 못했으면(`malformed` — 환경변수 오류 포함) 쓰기 버튼이 잠기므로 이유도 함께 알린다(AC-17).
  // 레이아웃 밖(`pending`)은 역할을 모르므로 안내만 보인다.
  const unknown = rolesStatus === "malformed";
  const missing = !unknown && sessionRoles !== null && !sessionHasAnyRole(sessionRoles, roles);
  return (
    <p className="role-note">
      <ShieldCheck size={13} /> 필요 역할: {roleLabels(roles)}
      {note ? <span className="role-note-extra"> · {note}</span> : null}
      {unknown ? (
        <span className="role-note-extra" data-slot="role-note-missing">
          {" "}
          · 현재 세션 역할을 확인할 수 없습니다. 운영자가 {ADMIN_SESSION_ROLES_ENV} 설정을 확인해야 실행할 수 있습니다.
        </span>
      ) : null}
      {missing ? (
        <span className="role-note-extra" data-slot="role-note-missing">
          {" "}
          · 현재 세션에는 이 역할이 없습니다. 운영자가 {ADMIN_SESSION_ROLES_ENV}에 추가해야 실행할 수 있습니다.
        </span>
      ) : null}
    </p>
  );
}
