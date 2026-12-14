"use client";

import { createOpsLogAdapter, OpsLogConsole, type OpsConsoleLogs, type OpsConsoleTimeline } from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { opsErrorMessage, opsGet, OpsRequestError } from "@/lib/ops/api";
import { invalidateGeoOpsSession } from "@/lib/ops/session-events";
import { canReadLogsAndMetrics } from "@/lib/roles";
import { GeoOpsSession } from "./GeoOpsSession";

async function read<T>(signal: AbortSignal, path: string, params?: Parameters<typeof opsGet>[1]) {
  try {
    return await opsGet<T>(path, params, signal);
  } catch (error) {
    if (!signal.aborted && error instanceof OpsRequestError && (error.status === 401 || error.status === 403)) {
      invalidateGeoOpsSession();
    }
    throw error;
  }
}

const readers = createOpsLogAdapter({
  loadLogs: (query, signal) => read<OpsConsoleLogs>(signal, "/logs", query),
  loadTimeline: (id, signal) => read<OpsConsoleTimeline>(signal, `/timeline/${encodeURIComponent(id)}`)
}, { requireFirstCursor: true });

export function OpsLogsScreen({ initialRequestId }: { initialRequestId?: string }) {
  const { sessionRoles, sessionRolesError } = useAdminRuntime();
  if (sessionRolesError) return <p role="alert">{opsErrorMessage(500, "ADMIN_SESSION_ROLES_INVALID")}</p>;
  if (!canReadLogsAndMetrics(sessionRoles)) return <p role="alert">{opsErrorMessage(403, "SCOPE_DENIED")}</p>;

  return (
    <GeoOpsSession>
      <OpsLogConsole
        {...readers}
        initialRequestId={initialRequestId}
        requestNote="요청 로그에는 일반 조회의 10%와 오류·1초 이상 걸린 요청·쓰기 요청이 기록됩니다."
        searchLimitNote="조회 범위가 1만 건을 넘었습니다. 기간을 줄이거나 원천·최소 수준을 선택해 다시 검색하세요."
      />
    </GeoOpsSession>
  );
}
