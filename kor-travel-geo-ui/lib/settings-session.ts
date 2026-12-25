// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useAdminRoles } from "@kor-travel/ui/admin-roles-notice";
import { useOpsQuery } from "@kor-travel/ui/ops";
import { useAdminSettingsSession } from "@kor-travel/ui/settings";
import { subscribeGeoLogout } from "@/lib/ops/session-events";
import { KNOWN_ADMIN_ROLES } from "@/lib/roles";

type SessionBody = { actor?: unknown };

async function readSession(signal: AbortSignal): Promise<SessionBody | null> {
  const response = await fetch("/api/auth/session", { cache: "no-store", credentials: "same-origin", redirect: "error", signal });
  if (response.status === 401 || response.status === 403) return null;
  if (!response.ok) throw new Error("SESSION_CHECK_FAILED");
  return response.json() as Promise<SessionBody | null>;
}

/** 계정 관리 화면이 쓰는 지금 로그인한 계정. 창에 돌아오면 다시 확인한다. */
export function useGeoSettingsSession() {
  const { data, failed, loading, retry } = useOpsQuery("geo-settings-session", readSession);
  const roles = useAdminRoles(data, { appRoles: KNOWN_ADMIN_ROLES });
  return useAdminSettingsSession({
    actor: typeof data?.actor === "string" ? data.actor : null,
    roles,
    loading,
    failed,
    refetch: retry,
    subscribe: subscribeGeoLogout
  });
}
