"use client";

import { useOpsScreenLive as useCommonLive, type OpsScreenLiveOptions } from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { fetchOpsLiveTicket, pollOpsLive } from "@/lib/ops/api";

export type OpsScreenLiveTopic = OpsScreenLiveOptions["topics"][number];
export type OpsScreenLiveResult = ReturnType<typeof useCommonLive>;

export function useOpsScreenLive(options: OpsScreenLiveOptions): OpsScreenLiveResult {
  const { opsLiveUrl } = useAdminRuntime();
  return useCommonLive({ url: opsLiveUrl, getTicket: fetchOpsLiveTicket, poll: pollOpsLive }, options);
}
