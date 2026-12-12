"use client";

import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  FailureInbox,
  JsonModal,
  KstTime,
  OPS_DEFAULT_PAGE_SIZE,
  OPS_FAILURE_REASON_LABELS,
  OPS_MUTE_DEFAULT_HOURS,
  OpsActionBar,
  OpsFacts,
  OpsLink,
  OpsScreenFallback,
  OpsSection,
  OpsStatusBadge,
  codeLabel,
  formatCount,
  type FailureInboxFilters,
  type FailureInboxLinks,
  type OpsActionHandlers,
  type OpsFailureList
} from "@kor-travel/ui/ops";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { Button } from "@/components/ui/button";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { createOpsActionHandlers, opsErrorText, opsGet } from "@/lib/ops/api";
import { OPS_PATHS, opsJobHref, opsRunHref, opsSignatureHref } from "@/lib/ops/links";
import type { GeoOpsFailureDetail } from "@/lib/ops/types";
import { useOpsScreenLive, type OpsScreenLiveTopic } from "@/lib/ops/use-ops-live";

const LINKS: FailureInboxLinks = {
  signature: opsSignatureHref,
  run: opsRunHref,
  job: opsJobHref
};

const LIVE_TOPICS: readonly OpsScreenLiveTopic[] = [{ name: "failures", topic: "failure.signature" }];

/**
 * 실패 알림(`GET /v1/ops/failures`, cursor). `?signature=`가 있으면 그 서명의 상세(`GET /v1/ops/failures/{signature}` —
 * 최근 발생 실행 목록)를 목록 위에 펼친다. 현재 쪽에 없으면 상세에서 확인·음소거할 수 있다.
 */
export function FailureInboxScreen({ signature }: { signature: string | null }) {
  const [filters, setFilters] = useState<FailureInboxFilters>({});
  const [cursor, setCursor] = useState<string | null>(null);
  const [pageSize, setPageSize] = useState<number>(OPS_DEFAULT_PAGE_SIZE);
  const list = useQuery({
    queryKey: ["ops", "failures", filters.state ?? null, Boolean(filters.include_canceled), cursor, pageSize],
    queryFn: ({ signal }) =>
      opsGet<OpsFailureList>(
        "/failures",
        {
          state: filters.state,
          include_canceled: filters.include_canceled || null,
          cursor,
          page_size: pageSize
        },
        signal
      ),
    placeholderData: keepPreviousData,
    staleTime: 0
  });
  const detail = useQuery({
    queryKey: ["ops", "failure", signature],
    queryFn: ({ signal }) =>
      opsGet<GeoOpsFailureDetail>(`/failures/${encodeURIComponent(signature ?? "")}`, undefined, signal),
    enabled: signature !== null,
    staleTime: 0
  });
  const refetchList = list.refetch;
  const refetchDetail = detail.refetch;
  const live = useOpsScreenLive({
    topics: LIVE_TOPICS,
    meta: list.data?.meta,
    refetch: async () => {
      if (signature !== null) void refetchDetail();
      return (await refetchList()).data?.meta;
    }
  });
  const actions = useMemo(
    () =>
      createOpsActionHandlers(() => {
        void refetchList();
        if (signature !== null) void refetchDetail();
      }),
    [refetchList, refetchDetail, signature]
  );
  const meta = list.data?.meta;
  const visibleMeta = list.isPlaceholderData && meta?.page
    ? { ...meta, page: { ...meta.page, next_cursor: null } }
    : meta;
  return (
    <OpsScreenFrame title={ADMIN_PAGES.opsFailures.title} description={ADMIN_PAGES.opsFailures.description} live={live}>
      {signature !== null ? (
        <SignatureDetail
          signature={signature}
          data={detail.data?.data ?? null}
          actions={list.data?.data.items.some((item) => item.signature === signature) ? undefined : actions}
          loading={detail.isPending}
          error={opsErrorText(detail.error)}
          onRetry={() => void refetchDetail()}
        />
      ) : null}
      <FailureInbox
        items={list.data?.data.items ?? null}
        meta={visibleMeta}
        filters={filters}
        onFiltersChange={(next) => {
          setFilters(next);
          setCursor(null);
        }}
        hasPrev={cursor !== null}
        onFirst={() => setCursor(null)}
        onNext={setCursor}
        pageSize={pageSize}
        onPageSize={(size) => {
          setPageSize(size);
          setCursor(null);
        }}
        links={LINKS}
        actions={actions}
        loading={list.isPending}
        error={opsErrorText(list.error)}
        onRetry={() => void refetchList()}
      />
    </OpsScreenFrame>
  );
}

/** 실패 서명 상세와 최근 발생 실행. */
function SignatureDetail({
  signature,
  data,
  actions,
  loading,
  error,
  onRetry
}: {
  signature: string;
  data: GeoOpsFailureDetail | null;
  actions?: OpsActionHandlers;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}) {
  const [jsonOpen, setJsonOpen] = useState(false);
  return (
    <OpsSection
      title="실패 서명 상세"
      slot="ops-failure-detail"
      className="mb-4"
      actions={
        <span className="flex flex-wrap items-center gap-2">
          {data ? (
            <Button size="sm" variant="outline" onClick={() => setJsonOpen(true)}>
              JSON 보기
            </Button>
          ) : null}
          <OpsLink href={OPS_PATHS.failures} className="text-xs">
            닫기
          </OpsLink>
        </span>
      }
    >
      {data ? (
        <>
          <OpsFacts
            items={[
              ["서명", <code key="sig" className="text-xs break-all">{data.signature.signature}</code>],
              ["상태", <OpsStatusBadge key="state" domain="alert" value={data.signature.state} />],
              ["실패 사유", codeLabel(OPS_FAILURE_REASON_LABELS, data.signature.reason, "실패 사유")],
              ["처음 발생", <KstTime key="first" value={data.signature.first_seen_at} />],
              ["마지막 발생", <KstTime key="last" value={data.signature.last_seen_at} />],
              ["24시간 / 전체", `${formatCount(data.signature.count_24h)} / ${formatCount(data.signature.count_total)}`]
            ]}
          />
          <OpsActionBar
            actions={data.signature.allowed_actions}
            target={{ kind: "failure_signature", id: data.signature.signature }}
            handlers={actions}
            params={(action) => action === "failure.mute" ? { hours: OPS_MUTE_DEFAULT_HOURS } : undefined}
            describe={(action) => action === "failure.mute" ? `이 경보를 ${OPS_MUTE_DEFAULT_HOURS}시간 동안 음소거합니다.` : undefined}
          />
          <h3 className="text-sm font-medium">최근 발생 실행</h3>
          {data.occurrences.length ? (
            <ul data-slot="ops-failure-occurrences" className="grid gap-1 text-xs">
              {data.occurrences.map((item) => (
                <li key={`${item.run_id}:${item.at}`} className="flex flex-wrap items-center gap-2">
                  <KstTime value={item.at} />
                  <OpsLink href={opsRunHref(item.run_id)} className="font-mono">
                    {item.run_id}
                  </OpsLink>
                  <OpsLink href={opsJobHref(item.job_key)} className="text-muted-foreground">
                    {item.job_key}
                  </OpsLink>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-muted-foreground">기록된 발생이 없습니다.</p>
          )}
          {jsonOpen ? (
            <JsonModal value={data} title={`실패 서명 ${signature} JSON`} open onOpenChange={setJsonOpen} />
          ) : null}
        </>
      ) : (
        <OpsScreenFallback slot="ops-failure-detail" loading={loading} error={error} onRetry={onRetry} />
      )}
    </OpsSection>
  );
}
