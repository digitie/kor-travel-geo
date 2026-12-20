// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useState, type ReactNode } from "react";
import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { isOpsAccessDenied, OpsScreenFallback, OpsSessionBoundary, useOpsRoleSession } from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { opsErrorMessage } from "@/lib/ops/api";
import { invalidateGeoOpsSession, subscribeGeoLogout } from "@/lib/ops/session-events";
import { canReadLogsAndMetrics, KNOWN_ADMIN_ROLES, sessionHasAnyRole } from "@/lib/roles";

// 세션 재확인 전의 쿼리와 재시도는 새 세션에서 이어 쓰지 않는다.
function SessionQueries({ children }: { children: ReactNode }) {
  const [client] = useState(() => new QueryClient({
    queryCache: new QueryCache({
      onError: error => { if (isOpsAccessDenied(error)) invalidateGeoOpsSession(); }
    }),
    defaultOptions: {
      queries: {
        gcTime: 0,
        refetchOnWindowFocus: false,
        retry: (count, error) => !isOpsAccessDenied(error) && count < 2
      }
    }
  }));
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

export function GeoOpsSession({ children, clearOnFocus = false, access = "logs" }: {
  clearOnFocus?: boolean;
  children: ReactNode;
  access?: "read" | "logs" | "metrics";
}) {
  const { sessionRoles, sessionRolesError } = useAdminRuntime();
  const allowed = access === "read"
    ? sessionHasAnyRole(sessionRoles ?? [], KNOWN_ADMIN_ROLES)
    : canReadLogsAndMetrics(sessionRoles);
  const { scopeKey, verify } = useOpsRoleSession(
    sessionRoles, !sessionRolesError && allowed
  );

  if (!scopeKey) {
    const deniedCode = access === "read" ? "FORBIDDEN" : access === "metrics" ? "METRICS_DENIED" : "SCOPE_DENIED";
    const error = sessionRolesError
      ? opsErrorMessage(500, "ADMIN_SESSION_ROLES_INVALID")
      : opsErrorMessage(403, deniedCode);
    return <OpsScreenFallback slot="geo-ops-session" error={error} />;
  }

  return (
    <OpsSessionBoundary clearOnFocus={clearOnFocus} scopeKey={scopeKey} verify={verify} subscribe={subscribeGeoLogout}>
      {access === "read" ? <SessionQueries>{children}</SessionQueries> : children}
    </OpsSessionBoundary>
  );
}
