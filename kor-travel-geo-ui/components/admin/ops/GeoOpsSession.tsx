// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import type { ReactNode } from "react";
import { OpsScreenFallback, OpsSessionBoundary, useOpsRoleSession } from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { opsErrorMessage } from "@/lib/ops/api";
import { subscribeGeoLogout } from "@/lib/ops/session-events";
import { canReadLogsAndMetrics } from "@/lib/roles";

export function GeoOpsSession({ children, deniedCode = "SCOPE_DENIED" }: {
  children: ReactNode;
  deniedCode?: "SCOPE_DENIED" | "METRICS_DENIED";
}) {
  const { sessionRoles, sessionRolesError } = useAdminRuntime();
  const { scopeKey, verify } = useOpsRoleSession(
    sessionRoles, !sessionRolesError && canReadLogsAndMetrics(sessionRoles)
  );

  if (!scopeKey) {
    const error = sessionRolesError
      ? opsErrorMessage(500, "ADMIN_SESSION_ROLES_INVALID")
      : opsErrorMessage(403, deniedCode);
    return <OpsScreenFallback slot="geo-ops-session" error={error} />;
  }

  return (
    <OpsSessionBoundary scopeKey={scopeKey} verify={verify} subscribe={subscribeGeoLogout}>
      {children}
    </OpsSessionBoundary>
  );
}
