"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { OpsDashboard, OpsOverview, redactText, type OpsMeta, type OpsOverviewData, type OpsOverviewLinks } from "@kor-travel/ui/ops";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { opsErrorText, opsGet } from "@/lib/ops/api";
import { geoOpsStatusRegistry } from "@/lib/ops/registry";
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
      {query.data && !query.error ? (
        <GeoOverview data={query.data.data} meta={query.data.meta} />
      ) : (
        <OpsOverview data={null} loading={query.isPending} error={opsErrorText(query.error)} onRetry={retry} />
      )}
    </OpsScreenFrame>
  );
}

// 활성 실행에는 시작 전·취소 중도 포함된다. 서버가 보낸 최대 5건만으로 전체 건수를 추정하지 않는다.
function GeoOverview({ data, meta }: { data: OpsOverviewData; meta: OpsMeta }) {
  const [search, setSearch] = useState("");
  const active = data.running_runs;
  const complete = active && active.count === active.items.length;
  const runs = active?.items.filter(run => run.job_key.includes(search) || run.run_id.includes(search));
  const failures = data.open_signatures;
  const late = data.sla_exceeded_datasets;
  const extra = data.provided.filter(key => key !== "running_runs" && key !== "open_signatures");
  return (
    <div className="grid min-w-0 grid-cols-1 gap-5">
      <OpsDashboard
        meta={meta}
        sources={{ runs: ["dagster"], running: ["dagster"], queued: ["dagster"], failures: [], stale: [], notices: [] }}
        search={{ label: "표시된 활성 실행에서 job · run ID 검색", submit: setSearch }}
        summary={{
          running: {
            value: complete ? active.items.filter(run => run.status === "STARTED").length : null,
            note: active ? "활성 실행 " + active.count + "건 · 대기 포함" : "확인 불가",
            href: OPS_PATHS.dagster
          },
          queued: {
            value: complete ? active.items.filter(run => run.status === "QUEUED").length : null,
            note: complete ? "대기 상태만 집계" : "전체 목록 미제공"
          },
          stale: {
            value: late && late.items.length === late.count ? late.items.filter(item => item.state === "stale").length : null,
            note: "갱신 실패와 구분",
            href: OPS_PATHS.datasets
          }
        }}
        notices={late?.items.map(item => item.label + (item.state === "failing" ? " · 갱신 실패" : " · 신선도 위반"))}
        runLabel="활성 실행"
        refreshLabel="최대 5건 · 대기 및 취소 중 포함"
        runs={runs?.map(run => ({
          id: run.run_id, job: run.job_key, at: run.started_at, elapsedMs: run.elapsed_ms,
          href: opsRunHref(run.run_id), status: geoOpsStatusRegistry.get("run", run.status)
        })) ?? null}
        failureLabel={failures ? "열린 실패 서명 " + failures.count + "건 · 최근 5건" : "열린 실패 서명"}
        failuresHref={OPS_PATHS.failures}
        failures={failures?.items.map(item => ({
          id: item.signature, job: [...item.job_keys, redactText(item.signature)].join(" · "), at: item.last_seen_at,
          reason: item.signature, repeats: item.count_24h + "회 / 24시간",
          href: opsSignatureHref(item.signature), status: geoOpsStatusRegistry.get("alert", item.state)
        })) ?? null}
      />
      {extra.length > 0 && (
        <OpsOverview data={{ ...data, provided: extra }} links={LINKS} meta={meta} />
      )}
    </div>
  );
}
