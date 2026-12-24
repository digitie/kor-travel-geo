"use client";

import { createContext, use, useMemo, type ReactNode } from "react";
import type { AdminRolesStatus } from "@kor-travel/ui/admin-identity";
import { AdminRolesNotice, useAdminRoles } from "@kor-travel/ui/admin-roles-notice";
import { reportAdminRolesIssue } from "@/lib/admin-roles-issue-report";
import { isAdminSession, KNOWN_ADMIN_ROLES } from "@/lib/roles";

/**
 * 관리 화면이 서버에서 받는 실행 값. `/admin/*` 레이아웃(서버 컴포넌트)이 요청마다 정해 내려 준다.
 * - `sessionRoles`: 로그인한 계정의 역할(`accountSessionRoles`). 화면 안내용이며 권한 판정은 API가 한다.
 * - `opsLiveUrl`: 실시간 운영 채널 WebSocket URL(`KTG_PUBLIC_API_URL`에서 파생). 빈 값이면 polling만 쓴다.
 */
export type AdminRuntime = {
  sessionRoles: readonly string[];
  opsLiveUrl: string;
};

/**
 * 화면이 읽는 실행 값. `sessionRoles`는 서버 값을 client에서 공용 parser(`useAdminRoles`, AC-17)로 다시 읽은
 * 결과다 — 형식이 틀리면(배열이 아님·문자열 아닌 값·모르는 역할뿐) `null`(최소 권한)이고 `rolesStatus`가
 * `malformed`다. 레이아웃 밖 렌더(시험)는 역할을 모른다(`null`, `pending`).
 */
export type AdminRuntimeState = Omit<AdminRuntime, "sessionRoles"> & {
  sessionRoles: readonly string[] | null;
  rolesStatus: AdminRolesStatus | "pending";
};

const EMPTY_RUNTIME: AdminRuntimeState = { sessionRoles: null, opsLiveUrl: "", rolesStatus: "pending" };

const AdminRuntimeContext = createContext<AdminRuntimeState>(EMPTY_RUNTIME);

/** Geo 고유 역할(기준 역할 `viewer`·`operator`·`admin` 밖). 이 목록 밖의 문자열은 권한으로 받지 않는다. */
const GEO_APP_ROLES: readonly string[] = KNOWN_ADMIN_ROLES;

function reloadIdentity() {
  // 계정의 역할은 서버가 요청마다 다시 읽는다. 문서를 다시 받아 레이아웃이 새로 정하게 한다.
  window.location.reload();
}

export function AdminRuntimeProvider({ value, children }: { value: AdminRuntime; children: ReactNode }) {
  const body = useMemo(() => ({ roles: value.sessionRoles }), [value.sessionRoles]);
  // 형식 오류 종류만 UI 지표(`ktg_ui_admin_roles_issues_total{issue}`)로 보낸다.
  const parsed = useAdminRoles(body, {
    appRoles: GEO_APP_ROLES,
    pending: false,
    onIssue: reportAdminRolesIssue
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
      <AdminRolesNotice status={parsed.status} onRetry={reloadIdentity} testId="geo-admin-roles-notice" />
      {children}
    </AdminRuntimeContext>
  );
}

export function useAdminRuntime(): AdminRuntimeState {
  return use(AdminRuntimeContext);
}

/** 관리자만 하는 일(삭제, 설정, 키, 복원, 작업 기록)을 보여도 되는가. 역할을 모르면 아니다. */
export function useIsAdmin(): boolean {
  return isAdminSession(useAdminRuntime().sessionRoles);
}
