"use client";

import { createOpsLogAdapter, OpsLogConsole, type OpsConsoleLogs, type OpsConsoleTimeline } from "@kor-travel/ui/ops";
import { readGeoOps, REQUEST_SAMPLE_NOTE } from "@/lib/ops/log-read";
import { GeoOpsSession } from "./GeoOpsSession";

const readers = createOpsLogAdapter({
  loadLogs: (query, signal) => readGeoOps<OpsConsoleLogs>(signal, "/logs", query),
  loadTimeline: (id, signal) => readGeoOps<OpsConsoleTimeline>(signal, `/timeline/${encodeURIComponent(id)}`)
}, { requireFirstCursor: true });

export function OpsLogsScreen({ initialRequestId }: { initialRequestId?: string }) {
  return (
    <GeoOpsSession>
      <OpsLogConsole
        {...readers}
        initialRequestId={initialRequestId}
        requestNote={REQUEST_SAMPLE_NOTE}
        searchLimitNote="조회 범위가 1만 건을 넘었습니다. 기간을 줄이거나 원천·최소 수준을 선택해 다시 검색하세요."
      />
    </GeoOpsSession>
  );
}
