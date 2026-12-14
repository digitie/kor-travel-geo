"use client";

import { useCallback, useState } from "react";
import {
  OpsLogConsole,
  isValidRequestId,
  type OpsConsoleLogs,
  type OpsConsoleTimeline,
  type OpsLogQuery
} from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { opsErrorMessage, opsGet, OpsRequestError } from "@/lib/ops/api";
import { canReadLogsAndMetrics } from "@/lib/roles";

async function loadLogs(query: OpsLogQuery, signal: AbortSignal) {
  const { data, meta } = await opsGet<OpsConsoleLogs>("/logs", query, signal);
  // Common은 행 전체를 상세 JSON과 복사에 쓴다. Geo의 공개 열 외에는 전달하지 않는다.
  const items = data.items.map(({ log_id, at, source, level, app, logger, event, message, request_id, run_id }) => ({
    log_id, at, source, level, app, logger, event, message, request_id, run_id
  }));
  return { data: { items, counts: data.counts, first_cursor: data.first_cursor }, meta };
}

async function loadTimeline(requestId: string, signal: AbortSignal) {
  if (!isValidRequestId(requestId)) throw new Error("요청 ID 형식이 올바르지 않습니다.");
  return opsGet<OpsConsoleTimeline>(`/timeline/${encodeURIComponent(requestId)}`, undefined, signal);
}

export function OpsLogsScreen({ initialRequestId }: { initialRequestId?: string }) {
  const { sessionRoles, sessionRolesError } = useAdminRuntime();
  const [limited, setLimited] = useState(false);
  const read = useCallback(async (query: OpsLogQuery, signal: AbortSignal) => {
    setLimited(false);
    try {
      return await loadLogs(query, signal);
    } catch (error) {
      if (!signal.aborted && error instanceof OpsRequestError && error.code === "LOG_SEARCH_LIMIT") {
        setLimited(true);
      }
      throw error;
    }
  }, []);
  if (sessionRolesError) return <p role="alert">{opsErrorMessage(500, "ADMIN_SESSION_ROLES_INVALID")}</p>;
  if (!canReadLogsAndMetrics(sessionRoles)) return <p role="alert">{opsErrorMessage(403, "SCOPE_DENIED")}</p>;

  return (
    <>
      <OpsLogConsole
        key={sessionRoles?.join(",")}
        loadLogs={read}
        loadTimeline={loadTimeline}
        initialRequestId={initialRequestId}
        requestNote="요청 로그에는 일반 조회의 10%와 오류·1초 이상 걸린 요청·쓰기 요청이 기록됩니다."
      />
      {limited && (
        <p role="status" className="sticky bottom-0 mt-3 bg-card py-2 text-sm text-kt-warning">
          조회 범위가 1만 건을 넘었습니다. 기간을 줄이거나 원천·최소 수준을 선택해 다시 검색하세요.
        </p>
      )}
    </>
  );
}
