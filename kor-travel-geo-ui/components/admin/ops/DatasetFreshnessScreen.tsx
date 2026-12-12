"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { DatasetFreshness, type OpsDatasetList } from "@kor-travel/ui/ops";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { createOpsActionHandlers, opsErrorText, opsGet } from "@/lib/ops/api";

/**
 * 데이터셋 신선도(`GET /v1/ops/datasets`). geo 데이터셋 레지스트리(서빙 release·DB 백업)는 앱 DB에서 읽어
 * 목록 원천(`meta.sources`)이 없다. `dataset.freshness` topic은 아직 내지 않아 실시간 구독이 없다.
 */
export function DatasetFreshnessScreen() {
  const query = useQuery({
    queryKey: ["ops", "datasets"],
    queryFn: ({ signal }) => opsGet<OpsDatasetList>("/datasets", undefined, signal),
    staleTime: 0
  });
  const { refetch } = query;
  const actions = useMemo(() => createOpsActionHandlers(() => void refetch()), [refetch]);
  return (
    <OpsScreenFrame title={ADMIN_PAGES.opsDatasets.title} description={ADMIN_PAGES.opsDatasets.description}>
      <DatasetFreshness
        items={query.data?.data.items ?? null}
        meta={query.data?.meta}
        actions={actions}
        loading={query.isPending}
        error={opsErrorText(query.error)}
        onRetry={() => void refetch()}
      />
    </OpsScreenFrame>
  );
}
