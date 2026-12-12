"use client";

import { createContext, use, type ReactNode } from "react";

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

const EMPTY_RUNTIME: AdminRuntime = { sessionRoles: null, sessionRolesError: null, opsLiveUrl: "" };

const AdminRuntimeContext = createContext<AdminRuntime>(EMPTY_RUNTIME);

export function AdminRuntimeProvider({ value, children }: { value: AdminRuntime; children: ReactNode }) {
  return <AdminRuntimeContext value={value}>{children}</AdminRuntimeContext>;
}

export function useAdminRuntime(): AdminRuntime {
  return use(AdminRuntimeContext);
}
