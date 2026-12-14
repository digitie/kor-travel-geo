// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import type { OpsActionHandlers } from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { createOpsActionHandlers } from "@/lib/ops/api";
import { useGeoOpsSignal } from "@/lib/ops/use-geo-ops-signal";
import { canReadLogsAndMetrics } from "@/lib/roles";

/** Geo의 역할과 서버가 각 행에 제시한 allowed_actions가 모두 허용한 동작만 연결한다. */
export function useGeoOpsActions(kind: "dagster" | "failure", refresh: () => void): OpsActionHandlers | undefined {
  const { sessionRoles, sessionRolesError } = useAdminRuntime();
  const allowed = !sessionRolesError && (kind === "dagster"
    ? sessionRoles?.includes("destructive_admin")
    : canReadLogsAndMetrics(sessionRoles));
  const getSignal = useGeoOpsSignal();
  return allowed ? createOpsActionHandlers(refresh, getSignal) : undefined;
}
