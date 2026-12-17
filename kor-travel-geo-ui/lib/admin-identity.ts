import { adminIdentityRoles, type AdminIdentityRole } from "@kor-travel/ui/admin-identity";
import { BASELINE_ADMIN_ROLES, BASELINE_ROLE_GRANTS, GEO_ROLE_LABELS, isBaselineRole } from "@/lib/roles";

/**
 * rail 하단 AdminIdentity의 권한 표시. Geo 역할이 어떤 기준 역할이 주는 Geo 역할을 모두 가지면 그 기준 역할
 * (가장 높은 것) 하나로 묶고, 묶이지 않은 Geo 역할은 따로 보인다. 역할 키 원문은 보이지 않는다(AC-6).
 * 예: 기본 세션(원천 파일 조회·관리, DB 재구성) → `운영자`, `source_file_viewer,destructive_admin` → `조회자, 파괴적 작업 관리`.
 */
export function sessionIdentityRoles(sessionRoles: readonly string[]): AdminIdentityRole[] {
  const geoRoles = new Set(sessionRoles.filter((role) => !isBaselineRole(role)));
  const tier = [...BASELINE_ADMIN_ROLES]
    .reverse()
    .find((role) => BASELINE_ROLE_GRANTS[role].every((granted) => geoRoles.has(granted)));
  const covered = new Set<string>(tier ? BASELINE_ROLE_GRANTS[tier] : []);
  const keys = [...(tier ? [tier] : []), ...[...geoRoles].filter((role) => !covered.has(role))];
  return adminIdentityRoles(keys, GEO_ROLE_LABELS);
}
