"use client";

import { useEffect, useRef, useState } from "react";
import { useOpsLive, type OpsLiveSubscription, type OpsLiveState, type OpsMeta } from "@kor-travel/ui/ops";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { fetchOpsLiveTicket, pollOpsLive } from "@/lib/ops/api";

/** 화면이 구독할 topic. 이벤트가 오면 스냅샷을 다시 읽는다(무효화 방식, 설계 §5.9 `apply` 없음). */
export type OpsScreenLiveTopic = {
  name: string;
  topic: string;
  filter?: Readonly<Record<string, string>> | null;
};

export type OpsScreenLiveOptions = {
  topics: readonly OpsScreenLiveTopic[];
  /** 스냅샷 `meta` — `live_cursor`·`ledger_id`로 빈틈 없이 구독한다(§5.6). 없으면 원장 구독은 기다린다. */
  meta: OpsMeta | null | undefined;
  /** 스냅샷을 다시 읽고 새 `meta`를 돌려준다. */
  refetch: () => Promise<OpsMeta | null | undefined>;
  enabled?: boolean;
};

export type OpsScreenLiveResult = {
  state: OpsLiveState;
  lastEventAt: number | null;
  /** 서버가 구독을 거절한 이유(`error:<code>`). 다시 구독하지 않는다. */
  rejected: string | null;
};

/** 이벤트가 몰려도 스냅샷 재조회는 이 간격에 한 번이다. */
export const OPS_LIVE_REFETCH_THROTTLE_MS = 1_000;

/**
 * 운영 화면 실시간 갱신. ticket은 BFF(`POST /api/proxy/v1/ops/live/ticket`)에서 받고 WebSocket은 API 공개
 * origin(`KTG_PUBLIC_API_URL` → `opsLiveUrl`)에 직접 붙는다. 공개 URL이 없으면 ticket을 받지 않고 실패로 알려
 * 클라이언트가 polling(`GET /api/proxy/v1/ops/live/events`)으로 내려가게 한다.
 */
export function useOpsScreenLive({ topics, meta, refetch, enabled = true }: OpsScreenLiveOptions): OpsScreenLiveResult {
  const { opsLiveUrl } = useAdminRuntime();
  const [rejected, setRejected] = useState<string | null>(null);
  const refetchRef = useRef(refetch);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    refetchRef.current = refetch;
  });
  useEffect(
    () => () => {
      if (timerRef.current !== null) clearTimeout(timerRef.current);
    },
    []
  );

  const subs: OpsLiveSubscription[] = topics.map((topic) => ({
    name: topic.name,
    topic: topic.topic,
    filter: topic.filter ?? null,
    since: meta?.live_cursor ?? null,
    ledgerId: meta?.ledger_id ?? null
  }));

  const scheduleRefetch = () => {
    if (timerRef.current !== null) return;
    timerRef.current = setTimeout(() => {
      timerRef.current = null;
      void refetchRef.current();
    }, OPS_LIVE_REFETCH_THROTTLE_MS);
  };

  const { state, lastEventAt } = useOpsLive({
    url: opsLiveUrl,
    getTicket: () =>
      opsLiveUrl ? fetchOpsLiveTicket() : Promise.reject(new Error("KTG_PUBLIC_API_URL 미설정 — polling으로 대체")),
    poll: pollOpsLive,
    subs,
    enabled,
    onEvent: () => scheduleRefetch(),
    onReset: (_name, reason, resume) => {
      if (reason.startsWith("error:")) {
        setRejected(reason);
        return;
      }
      void refetchRef.current().then((next) => {
        if (next?.live_cursor) resume(next.live_cursor, next.ledger_id ?? null);
      });
    }
  });
  return { state, lastEventAt, rejected };
}
