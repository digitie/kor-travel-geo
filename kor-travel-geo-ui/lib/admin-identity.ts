import { adminIdentityRoles, type AdminIdentityRole } from "@kor-travel/ui/admin-identity";
import { BASELINE_ADMIN_ROLES } from "@/lib/roles";

/** rail 하단 AdminIdentity의 권한 표시. 가진 권한 가운데 가장 높은 것 하나만 보인다. */
export function sessionIdentityRoles(accountRoles: readonly string[]): AdminIdentityRole[] {
  const held = new Set(accountRoles);
  const highest = [...BASELINE_ADMIN_ROLES].reverse().find((role) => held.has(role));
  return adminIdentityRoles(highest ? [highest] : []);
}
