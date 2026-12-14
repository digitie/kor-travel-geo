"use client";

import { useOpsScreenLive as useCommonLive, type OpsScreenLiveOptions } from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { fetchOpsLiveTicket, pollOpsLive } from "@/lib/ops/api";
import { invalidateGeoOpsSession } from "@/lib/ops/session-events";

export type OpsScreenLiveTopic = OpsScreenLiveOptions["topics"][number];
export type OpsScreenLiveResult = ReturnType<typeof useCommonLive>;

export function useOpsScreenLive(options: OpsScreenLiveOptions): OpsScreenLiveResult {
  const { opsLiveUrl } = useAdminRuntime();
  return useCommonLive({ url: opsLiveUrl, getTicket: fetchOpsLiveTicket, poll: pollOpsLive }, {
    ...options,
    onDenied: () => {
      invalidateGeoOpsSession();
      options.onDenied?.();
    }
  });
}
