import { createAdminRolesIssueReporter } from "@kor-travel/ui/admin-roles-issue-report";

export const ADMIN_ROLES_ISSUE_ENDPOINT = "/api/metrics/admin-roles-issues";
export const reportAdminRolesIssue = createAdminRolesIssueReporter({ endpoint: ADMIN_ROLES_ISSUE_ENDPOINT });
