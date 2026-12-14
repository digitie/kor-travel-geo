// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { type ReactNode, useCallback } from "react";
import { OpsScreenFallback, OpsSessionBoundary } from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { opsErrorMessage } from "@/lib/ops/api";
import { subscribeGeoLogout } from "@/lib/ops/session-events";
import { canReadLogsAndMetrics } from "@/lib/roles";

function roleKey(roles: readonly string[]) {
  return JSON.stringify([...roles].sort());
}

export function GeoOpsSession({ children }: { children: ReactNode }) {
  const { sessionRoles, sessionRolesError } = useAdminRuntime();
  const scopeKey = !sessionRolesError && sessionRoles && canReadLogsAndMetrics(sessionRoles)
    ? roleKey(sessionRoles) : null;

  const verify = useCallback(async (signal: AbortSignal) => {
    const response = await fetch("/api/auth/session", {
      cache: "no-store",
      credentials: "same-origin",
      redirect: "error",
      signal: AbortSignal.any([signal, AbortSignal.timeout(5000)])
    });
    if (!response.ok) return null;
    const { roles, revision } = await response.json();
    // 레이아웃과 현재 서버 역할이 다르면 이전 화면의 권한으로 다시 열지 않는다.
    if (!Array.isArray(roles) || !canReadLogsAndMetrics(roles) || roleKey(roles) !== scopeKey) return null;
    return typeof revision === "string" && revision.trim() ? revision : null;
  }, [scopeKey]);

  if (!scopeKey) {
    const error = sessionRolesError
      ? opsErrorMessage(500, "ADMIN_SESSION_ROLES_INVALID")
      : opsErrorMessage(403, "SCOPE_DENIED");
    return <OpsScreenFallback slot="geo-ops-session" error={error} />;
  }

  return (
    <OpsSessionBoundary scopeKey={scopeKey} verify={verify} subscribe={subscribeGeoLogout}>
      {children}
    </OpsSessionBoundary>
  );
}
