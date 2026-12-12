"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { OpsOverview, type OpsOverviewData, type OpsOverviewLinks } from "@kor-travel/ui/ops";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { opsErrorText, opsGet } from "@/lib/ops/api";
import { OPS_PATHS, opsJobHref, opsRunHref, opsSignatureHref } from "@/lib/ops/links";
import { useOpsScreenLive, type OpsScreenLiveTopic } from "@/lib/ops/use-ops-live";

const LINKS: OpsOverviewLinks = {
  run: opsRunHref,
  job: opsJobHref,
  signature: opsSignatureHref,
  dataset: () => OPS_PATHS.datasets,
  failures: () => OPS_PATHS.failures,
  datasets: () => OPS_PATHS.datasets
};

const LIVE_TOPICS: readonly OpsScreenLiveTopic[] = [
  { name: "overview-runs", topic: "dagster.run" },
  { name: "overview-failures", topic: "failure.signature" }
];

const OPS_OVERVIEW_QUERY_KEY = ["ops", "overview"] as const;

/** 운영 개요(`GET /v1/ops/overview`). */
export function OpsOverviewScreen() {
  const query = useQuery({
    queryKey: OPS_OVERVIEW_QUERY_KEY,
    queryFn: ({ signal }) => opsGet<OpsOverviewData>("/overview", undefined, signal),
    staleTime: 0
  });
  const { refetch } = query;
  const live = useOpsScreenLive({
    topics: LIVE_TOPICS,
    meta: query.data?.meta,
    refetch: async () => (await refetch()).data?.meta
  });
  const retry = useMemo(() => () => void refetch(), [refetch]);
  return (
    <OpsScreenFrame title={ADMIN_PAGES.opsOverview.title} description={ADMIN_PAGES.opsOverview.description} live={live}>
      <OpsOverview
        data={query.data?.data ?? null}
        meta={query.data?.meta}
        links={LINKS}
        loading={query.isPending}
        error={opsErrorText(query.error)}
        onRetry={retry}
      />
    </OpsScreenFrame>
  );
}
