"use client";

import { OpsLogWorkspace } from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { fetchOpsLiveTicket, pollOpsLive } from "@/lib/ops/api";
import { opsRequestHref, opsRunHref } from "@/lib/ops/links";
import { logs, REQUEST_SAMPLE_NOTE } from "@/lib/ops/log-read";
import { invalidateGeoOpsSession } from "@/lib/ops/session-events";
import { GeoOpsSession } from "./GeoOpsSession";

export function OpsLogsScreen({ initialRequestId }: { initialRequestId?: string }) {
  const { opsLiveUrl } = useAdminRuntime();
  return (
    <GeoOpsSession>
      <OpsLogWorkspace
        {...logs}
        links={{ requestHref: opsRequestHref, runHref: opsRunHref }}
        live={{
          url: opsLiveUrl, getTicket: fetchOpsLiveTicket, poll: pollOpsLive,
          requestHref: opsRequestHref, runHref: opsRunHref, accept: row => !row.run_id, onDenied: invalidateGeoOpsSession
        }}
        initialRequestId={initialRequestId}
        requestNote={REQUEST_SAMPLE_NOTE}
        searchLimitNote="조회 범위가 1만 건을 넘었습니다. 기간을 줄이거나 원천·최소 수준을 선택해 다시 검색하세요."
      />
    </GeoOpsSession>
  );
}
