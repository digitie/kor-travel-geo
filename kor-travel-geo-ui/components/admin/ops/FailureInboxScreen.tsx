"use client";

import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  FailureInbox,
  FailureSignatureDetail,
  createOpsActionStateStore,
  isOpsAccessDenied,
  JsonModal,
  KstTime,
  OPS_DEFAULT_PAGE_SIZE,
  OpsLink,
  OpsScreenFallback,
  OpsSection,
  type FailureInboxFilters,
  type FailureInboxLinks,
  type OpsActionHandlers,
  type OpsMeta,
  type OpsFailureList
} from "@kor-travel/ui/ops";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { Button } from "@/components/ui/button";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { useGeoOpsActions } from "@/lib/ops/use-geo-ops-actions";
import { opsErrorMessage, opsErrorText, opsGet } from "@/lib/ops/api";
import { OPS_PATHS, opsJobHref, opsRunHref, opsSignatureHref } from "@/lib/ops/links";
import type { GeoOpsFailureDetail } from "@/lib/ops/types";
import { useOpsScreenLive, type OpsScreenLiveTopic } from "@/lib/ops/use-ops-live";

function failureJobHref(jobKey: string): string {
  // 0035는 이전 실패의 원래 이름을 보존한다. 위치를 알 수 있으면 카탈로그로 잇는다.
  return jobKey.includes(":") ? opsJobHref(jobKey) : "";
}

const LINKS: FailureInboxLinks = {
  signature: opsSignatureHref,
  run: opsRunHref,
  job: failureJobHref
};

const LIVE_TOPICS: readonly OpsScreenLiveTopic[] = [{ name: "failures", topic: "failure.signature" }];

/**
 * 실패 알림(`GET /v1/ops/failures`, cursor). `?signature=`가 있으면 그 서명의 상세(`GET /v1/ops/failures/{signature}` —
 * 최근 발생 실행 목록)를 목록 위에 펼친다. 상세의 동작은 목록과 상태를 공유한다.
 */
export function FailureInboxScreen({ signature }: { signature: string | null }) {
  const [denied, setDenied] = useState(false);
  if (denied) {
    return (
      <OpsScreenFrame title={ADMIN_PAGES.opsFailures.title} description={ADMIN_PAGES.opsFailures.description}>
        <OpsScreenFallback slot="failure-inbox" error={opsErrorMessage(403, "FORBIDDEN")} />
      </OpsScreenFrame>
    );
  }
  return <FailureInboxContent signature={signature} onDenied={() => setDenied(true)} />;
}

function FailureInboxContent({ signature, onDenied }: { signature: string | null; onDenied: () => void }) {
  // 목록과 상세 중 하나라도 거부되면 두 표본과 실시간 구독을 함께 폐기한다.
  const handleError = (error: unknown, signal: AbortSignal): never => {
    if (!signal.aborted && isOpsAccessDenied(error)) onDenied();
    throw error;
  };
  const [actionStore] = useState(createOpsActionStateStore);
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
      ).catch(error => handleError(error, signal)),
    placeholderData: keepPreviousData,
    gcTime: 0,
    retry: (count, error) => !isOpsAccessDenied(error) && count < 3,
    staleTime: 0
  });
  const detail = useQuery({
    queryKey: ["ops", "failure", signature],
    queryFn: ({ signal }) =>
      opsGet<GeoOpsFailureDetail>(`/failures/${encodeURIComponent(signature ?? "")}`, undefined, signal)
        .catch(error => handleError(error, signal)),
    enabled: signature !== null,
    gcTime: 0,
    retry: (count, error) => !isOpsAccessDenied(error) && count < 3,
    staleTime: 0
  });
  const refetchList = list.refetch;
  const refetchDetail = detail.refetch;
  const live = useOpsScreenLive({
    topics: LIVE_TOPICS,
    meta: list.data?.meta,
    refetch: async () => {
      if (signature !== null) void refetchDetail();
      return (await refetchList({ throwOnError: true })).data?.meta;
    }
  });
  const handlers = useGeoOpsActions("failure", () => {
    void refetchList();
    if (signature !== null) void refetchDetail();
  });
  const actions = list.isError || detail.isError ? undefined : handlers;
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
          actions={actions}
          actionStore={actionStore}
          meta={detail.data?.meta}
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
        actionStore={actionStore}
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
  actionStore,
  meta,
  loading,
  error,
  onRetry
}: {
  signature: string;
  data: GeoOpsFailureDetail | null;
  actions: OpsActionHandlers | undefined;
  actionStore: ReturnType<typeof createOpsActionStateStore>;
  meta: OpsMeta | undefined;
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
      <FailureSignatureDetail
        data={data?.signature ?? null}
        meta={meta}
        links={LINKS}
        actions={actions}
        actionStore={actionStore}
        loading={loading}
        error={error}
        onRetry={onRetry}
        headingLevel={3}
      >
        {data ? (
          <>
            <h3 className="text-sm font-medium">최근 발생 실행</h3>
            {data.occurrences.length ? (
              <ul data-slot="ops-failure-occurrences" className="grid gap-1 text-xs">
                {data.occurrences.map((item) => (
                  <li key={`${item.run_id}:${item.at}`} className="flex flex-wrap items-center gap-2">
                    <KstTime value={item.at} />
                    <OpsLink href={opsRunHref(item.run_id)} className="font-mono">
                      {item.run_id}
                    </OpsLink>
                    <OpsLink href={failureJobHref(item.job_key)} className="text-muted-foreground">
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
        ) : null}
      </FailureSignatureDetail>
    </OpsSection>
  );
}
