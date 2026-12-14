"use client";

import { createOpsLogAdapter, OpsLogConsole, type OpsConsoleLogs, type OpsConsoleTimeline } from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { opsErrorMessage, opsGet } from "@/lib/ops/api";
import { canReadLogsAndMetrics } from "@/lib/roles";
import { GeoOpsSession } from "./GeoOpsSession";

const readers = createOpsLogAdapter({
  loadLogs: (query, signal) => opsGet<OpsConsoleLogs>("/logs", query, signal),
  loadTimeline: (id, signal) => opsGet<OpsConsoleTimeline>(`/timeline/${encodeURIComponent(id)}`, undefined, signal)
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
