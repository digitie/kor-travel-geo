import { hasAdminRole, type AdminRolesInput } from "@kor-travel/ui/admin-identity";

/**
 * T-226: admin role labels + required-role guidance for danger actions.
 *
 * Mirrors the backend `api/security.py` ROLE_* constants. The backend `require_role`
 * dependency is the authoritative gate — these labels are display-only operator guidance
 * shown proactively next to high-risk actions so an operator knows the role they need
 * before attempting (and before hitting a 403).
 *
 * 공통 기준 역할(kor-travel-common ADR-024): `viewer` ⊂ `operator` ⊂ `admin`. Geo 고유 역할은 그대로 두고
 * `KTG_ADMIN_SESSION_ROLES`에 기준 역할을 쓰면 대응하는 Geo 역할로 펼친다(백엔드 `BASELINE_ROLE_GRANTS`와 같다).
 */
export const KNOWN_ADMIN_ROLES = [
  "source_file_viewer",
  "source_file_manager",
  "rebuild_operator",
  "destructive_admin"
] as const;

export type AdminRole = (typeof KNOWN_ADMIN_ROLES)[number];

/** 공통 기준 역할(낮은 권한부터). */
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

export const GEO_ROLE_LABELS: Readonly<Record<AdminRole, string>> = {
  source_file_viewer: "원천 파일 조회",
  source_file_manager: "원천 파일 관리",
  rebuild_operator: "DB 재구성 운영",
  destructive_admin: "파괴적 작업 관리"
};

export function roleLabel(role: string): string {
  const label = (GEO_ROLE_LABELS as Record<string, string>)[role];
  return label ? `${role} (${label})` : role;
}

export function roleLabels(roles: string[]): string {
  return roles.map(roleLabel).join(" + ");
}

/** 관리 UI 세션이 API에 싣는 역할 목록 환경변수(쉼표 구분). */
export const ADMIN_SESSION_ROLES_ENV = "KTG_ADMIN_SESSION_ROLES";

/**
 * `KTG_ADMIN_SESSION_ROLES`가 없을 때의 세션 역할. 파괴적 작업 권한(`destructive_admin` — run 강제 종료·재실행,
 * 스케줄·센서 켜고 끄기, 복원·교체 등)은 운영자가 명시해야만 붙는다. 공통 기준(값이 없으면 `admin`)과 달리
 * Geo는 역할 모델 도입(T-226) 때부터 이 기본값을 써 왔으므로 호환을 위해 유지한다(`operator` 상당).
 */
export const DEFAULT_ADMIN_SESSION_ROLES: readonly AdminRole[] = [
  "source_file_viewer",
  "source_file_manager",
  "rebuild_operator"
];

/** 세션 역할로 절대 허용하지 않는 값. `scheduler`는 Dagster 시스템 경로 전용이다(사람 세션이 쓰지 않는다). */
const FORBIDDEN_SESSION_ROLES = new Set(["scheduler"]);

const BASELINE_ROLE_SET = new Set<string>(BASELINE_ADMIN_ROLES);

export function isBaselineRole(role: string): role is BaselineAdminRole {
  return BASELINE_ROLE_SET.has(role);
}

export class AdminSessionRolesError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "AdminSessionRolesError";
  }
}

/**
 * `KTG_ADMIN_SESSION_ROLES`를 읽어 세션 역할을 정한다. 값이 없거나 공백뿐이면 기본값이다.
 * 기준 역할(`viewer`·`operator`·`admin`)은 그 이름과 함께 대응하는 Geo 역할을 더한다.
 * 알 수 없는 역할·`scheduler`가 하나라도 있으면 오타로 권한이 조용히 넓어지거나 좁아지지 않도록
 * `AdminSessionRolesError`를 던진다(호출자는 fail-closed로 요청을 막는다).
 */
export function resolveAdminSessionRoles(
  env: Record<string, string | undefined> = process.env
): SessionRole[] {
  const raw = env[ADMIN_SESSION_ROLES_ENV]?.trim();
  if (!raw) {
    return [...DEFAULT_ADMIN_SESSION_ROLES];
  }
  const known = new Set<string>(KNOWN_ADMIN_ROLES);
  const roles = new Set<SessionRole>();
  for (const entry of raw.split(",")) {
    const role = entry.trim();
    if (!role) continue;
    if (FORBIDDEN_SESSION_ROLES.has(role)) {
      throw new AdminSessionRolesError(`${ADMIN_SESSION_ROLES_ENV}에 ${role} 역할은 쓸 수 없습니다.`);
    }
    if (isBaselineRole(role)) {
      roles.add(role);
      for (const granted of BASELINE_ROLE_GRANTS[role]) roles.add(granted);
      continue;
    }
    if (!known.has(role)) {
      throw new AdminSessionRolesError(`${ADMIN_SESSION_ROLES_ENV}에 알 수 없는 역할이 있습니다: ${role}`);
    }
    roles.add(role as AdminRole);
  }
  if (roles.size === 0) {
    throw new AdminSessionRolesError(`${ADMIN_SESSION_ROLES_ENV}에 유효한 역할이 없습니다.`);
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

/** API ops_scopes는 같은 역할 집합에 ops:logs와 ops:metrics를 함께 부여한다. */
export function canReadLogsAndMetrics(roles: readonly string[] | null) {
  return roles !== null && sessionHasAnyRole(roles, ["source_file_manager", "rebuild_operator", "destructive_admin"]);
}
