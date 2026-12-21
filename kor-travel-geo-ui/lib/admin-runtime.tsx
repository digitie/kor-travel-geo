"use client";

import { createContext, use, useMemo, type ReactNode } from "react";
import type { AdminRolesStatus } from "@kor-travel/ui/admin-identity";
import { AdminRolesNotice, useAdminRoles } from "@kor-travel/ui/admin-roles-notice";
import { reportAdminRolesIssue } from "@/lib/admin-roles-issue-report";
import { KNOWN_ADMIN_ROLES } from "@/lib/roles";

/**
 * 관리 화면이 서버 환경에서 받는 실행 값. `/admin/*` 레이아웃(서버 컴포넌트)이 요청마다 정해 내려 준다.
 * - `sessionRoles`: 이 UI 세션이 API에 싣는 역할(`KTG_ADMIN_SESSION_ROLES`). 화면 안내용이며 권한 판정은 API가 한다.
 * - `sessionRolesError`: 환경변수가 잘못돼 BFF가 요청을 막고 있을 때의 문구.
 * - `opsLiveUrl`: 실시간 운영 채널 WebSocket URL(`KTG_PUBLIC_API_URL`에서 파생). 빈 값이면 polling만 쓴다.
 */
export type AdminRuntime = {
  sessionRoles: readonly string[] | null;
  sessionRolesError: string | null;
  opsLiveUrl: string;
};

/**
 * 화면이 읽는 실행 값. `sessionRoles`는 서버 값을 client에서 공용 parser(`useAdminRoles`, AC-17)로 다시 읽은
 * 결과다 — 형식이 틀리면(배열이 아님·문자열 아닌 값·모르는 역할뿐) `null`(최소 권한)이고 `rolesStatus`가
 * `malformed`다. 레이아웃 밖 렌더(시험)는 역할을 모른다(`null`, `pending`).
 */
export type AdminRuntimeState = AdminRuntime & { rolesStatus: AdminRolesStatus | "pending" };

const EMPTY_RUNTIME: AdminRuntimeState = {
  sessionRoles: null,
  sessionRolesError: null,
  opsLiveUrl: "",
  rolesStatus: "pending"
};

const AdminRuntimeContext = createContext<AdminRuntimeState>(EMPTY_RUNTIME);

/** Geo 고유 역할(기준 역할 `viewer`·`operator`·`admin` 밖). 이 목록 밖의 문자열은 권한으로 받지 않는다. */
const GEO_APP_ROLES: readonly string[] = KNOWN_ADMIN_ROLES;

function reloadIdentity() {
  // 세션 역할은 서버 환경에서 요청마다 다시 읽는다. 문서를 다시 받아 레이아웃이 새로 정하게 한다.
  window.location.reload();
}

export function AdminRuntimeProvider({ value, children }: { value: AdminRuntime; children: ReactNode }) {
  const body = useMemo(() => ({ roles: value.sessionRoles }), [value.sessionRoles]);
  // 형식 오류 종류만 UI 지표(`ktg_ui_admin_roles_issues_total{issue}`)로 보낸다. 서버가 환경변수를 거절한
  // 경우(`null`)는 공용 안내와 같은 이유로 세지 않는다 — 그 원인은 `sessionRolesError`와 필요 역할 안내가 알린다.
  const parsed = useAdminRoles(body, {
    appRoles: GEO_APP_ROLES,
    pending: false,
    onIssue: reportAdminRolesIssue,
    reportEnabled: value.sessionRoles !== null
  });
  const state = useMemo<AdminRuntimeState>(
    () => ({
      ...value,
      sessionRoles: parsed.status === "malformed" ? null : parsed.roles,
      rolesStatus: parsed.status
    }),
    [value, parsed]
  );
  return (
    <AdminRuntimeContext value={state}>
      {/* 역할이 없다(`null`)는 것은 서버가 `KTG_ADMIN_SESSION_ROLES`를 거절했다는 뜻이다 — 다시 받아도 고쳐지지
          않으므로 공용 "다시 시도" 안내 대신 화면별 안내(운영 화면 오류 판·필요 역할 안내)가 환경변수를 알린다.
          서버 값을 받았는데 client parser가 거절한 경우만 공용 안내를 띄운다. */}
      {value.sessionRoles !== null ? (
        <AdminRolesNotice status={parsed.status} onRetry={reloadIdentity} testId="geo-admin-roles-notice" />
      ) : null}
      {children}
    </AdminRuntimeContext>
  );
}

export function useAdminRuntime(): AdminRuntimeState {
  return use(AdminRuntimeContext);
}
