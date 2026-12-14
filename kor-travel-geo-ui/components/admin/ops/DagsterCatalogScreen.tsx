"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { DagsterCatalog, type DagsterCatalogLinks } from "@kor-travel/ui/ops";
import { DagsterOpenLink, OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { createOpsActionHandlers, opsErrorText, opsGet } from "@/lib/ops/api";
import { OPS_PATHS, opsJobHref, opsRunHref } from "@/lib/ops/links";
import type { GeoOpsCatalog } from "@/lib/ops/types";
import { useOpsScreenLive, type OpsScreenLiveTopic } from "@/lib/ops/use-ops-live";

const LINKS: DagsterCatalogLinks = {
  job: opsJobHref,
  run: opsRunHref,
  // 실패 서명 목록은 job으로 거르는 질의가 없어 목록 전체로 보낸다.
  failures: () => OPS_PATHS.failures
};

const LIVE_TOPICS: readonly OpsScreenLiveTopic[] = [{ name: "catalog-runs", topic: "dagster.run" }];

/**
 * Dagster 카탈로그(`GET /v1/ops/dagster/catalog`). 예전 Dagster iframe 대신 상단 바에 "Dagster에서 열기"
 * 링크(`data.dagster_url`, geo 추가 필드)를 둔다.
 */
export function DagsterCatalogScreen() {
  const query = useQuery({
    queryKey: ["ops", "catalog"],
    queryFn: ({ signal }) => opsGet<GeoOpsCatalog>("/dagster/catalog", undefined, signal),
    staleTime: 0
  });
  const { refetch } = query;
  const live = useOpsScreenLive({
    topics: LIVE_TOPICS,
    meta: query.data?.meta,
    refetch: async () => (await refetch({ throwOnError: true })).data?.meta
  });
  const actions = useMemo(() => createOpsActionHandlers(() => void refetch()), [refetch]);
  const retry = useMemo(() => () => void refetch(), [refetch]);
  return (
    <OpsScreenFrame
      title={ADMIN_PAGES.opsDagster.title}
      description={ADMIN_PAGES.opsDagster.description}
      live={live}
      actions={<DagsterOpenLink href={query.data?.data.dagster_url} />}
    >
      <DagsterCatalog
        data={query.data?.data ?? null}
        meta={query.data?.meta}
        links={LINKS}
        actions={actions}
        loading={query.isPending}
        error={opsErrorText(query.error)}
        onRetry={retry}
      />
    </OpsScreenFrame>
  );
}
