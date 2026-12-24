import { hasAdminRole, type AdminRolesInput } from "@kor-travel/ui/admin-identity";

/**
 * 계정의 권한과 Geo 역할.
 *
 * 계정 권한은 관리자(`admin`)와 운영자(`operator`)다. 관리 화면 서버는 그 이름을 그대로 API에 보내고, 화면은 버튼을
 * 가르려고 API와 같은 표(`BASELINE_ROLE_GRANTS`)로 Geo 역할을 펼친다. 권한 판정의 정본은 API다.
 */
export const KNOWN_ADMIN_ROLES = [
  "source_file_viewer",
  "source_file_manager",
  "rebuild_operator",
  "destructive_admin"
] as const;

export type AdminRole = (typeof KNOWN_ADMIN_ROLES)[number];

/** 공통 기준 역할(낮은 권한부터, kor-travel-common ADR-024). */
export const BASELINE_ADMIN_ROLES = ["viewer", "operator", "admin"] as const;
export type BaselineAdminRole = (typeof BASELINE_ADMIN_ROLES)[number];

/** 세션 역할로 쓸 수 있는 이름(Geo 역할 + 기준 역할). */
export type SessionRole = AdminRole | BaselineAdminRole;

/** 기준 역할이 주는 Geo 역할(백엔드 `BASELINE_ROLE_GRANTS`와 같다). */
export const BASELINE_ROLE_GRANTS: Readonly<Record<BaselineAdminRole, readonly AdminRole[]>> = {
  viewer: ["source_file_viewer"],
  operator: ["source_file_viewer", "source_file_manager", "rebuild_operator"],
  admin: ["source_file_viewer", "source_file_manager", "rebuild_operator", "destructive_admin"]
};

/** 계정에 줄 수 있는 권한. id는 서버(`lib/auth.ts`의 계정 저장소)와 같아야 하고, 설명은 API가 나눈 권한을 적는다. */
export const ACCOUNT_ROLES = [
  { id: "admin", label: "관리자", description: "모든 화면. 계정, 설정, 키, 삭제, 복원과 일정 바꾸기" },
  { id: "operator", label: "운영자", description: "조회, 원천 파일 올리기, 적재, 검증, 백업 만들기" }
] as const;

const BASELINE_ROLE_SET = new Set<string>(BASELINE_ADMIN_ROLES);

export function isBaselineRole(role: string): role is BaselineAdminRole {
  return BASELINE_ROLE_SET.has(role);
}

/** 계정의 권한을 화면이 쓰는 역할로 펼친다. 모르는 이름은 버린다. */
export function accountSessionRoles(accountRoles: readonly string[]): SessionRole[] {
  const roles = new Set<SessionRole>();
  for (const role of accountRoles) {
    if (!isBaselineRole(role)) continue;
    roles.add(role);
    for (const granted of BASELINE_ROLE_GRANTS[role]) roles.add(granted);
  }
  return [...roles];
}

/**
 * 세션 역할이 필요한 역할 중 하나라도 갖는가(화면 안내·쓰기 버튼용 — 권한 판정은 API가 한다).
 * 공용 `hasAdminRole`(AC-17)로 판정한다: 역할 값이 배열이 아니거나 형식이 틀리면 권한 없음이고, 기준 역할은
 * 위계(`admin` ⊇ `operator` ⊇ `viewer`)를, Geo 역할은 정확히 일치를 본다.
 */
export function sessionHasAnyRole(sessionRoles: AdminRolesInput, required: readonly string[]): boolean {
  return required.some((role) => hasAdminRole(sessionRoles, role));
}

/** 관리자만 하는 일(삭제, 설정, 키, 복원, 작업 기록 조회)을 할 수 있는가. */
export function isAdminSession(sessionRoles: AdminRolesInput): boolean {
  return sessionHasAnyRole(sessionRoles, ["destructive_admin"]);
}

/** API ops_scopes는 같은 역할 집합에 ops:logs와 ops:metrics를 함께 부여한다. */
export function canReadLogsAndMetrics(roles: readonly string[] | null) {
  return roles !== null && sessionHasAnyRole(roles, ["source_file_manager", "rebuild_operator", "destructive_admin"]);
}
