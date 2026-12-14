"use client";

import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  JobDetail,
  OPS_DEFAULT_PAGE_SIZE,
  type JobDetailLinks,
  type JobRunHistory,
  type OpsJobDetail,
  type OpsRunListItem
} from "@kor-travel/ui/ops";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { createOpsActionHandlers, opsErrorText, opsGet } from "@/lib/ops/api";
import { opsRunHref, opsSignatureHref, OPS_PATHS } from "@/lib/ops/links";
import { useOpsScreenLive } from "@/lib/ops/use-ops-live";

const LINKS: JobDetailLinks = {
  run: opsRunHref,
  signature: opsSignatureHref,
  schedule: () => OPS_PATHS.schedules
};

/** job 상세(`GET /v1/ops/dagster/jobs/{job_key}`) + 실행 이력(`GET /v1/ops/dagster/runs?job_key=`, cursor). */
export function JobDetailScreen({ jobKey }: { jobKey: string }) {
  const [cursor, setCursor] = useState<string | null>(null);
  const [pageSize, setPageSize] = useState<number>(OPS_DEFAULT_PAGE_SIZE);
  const job = useQuery({
    queryKey: ["ops", "job", jobKey],
    queryFn: ({ signal }) => opsGet<OpsJobDetail>(`/dagster/jobs/${encodeURIComponent(jobKey)}`, undefined, signal),
    staleTime: 0
  });
  const runs = useQuery({
    queryKey: ["ops", "runs", jobKey, cursor, pageSize],
    queryFn: ({ signal }) =>
      opsGet<{ items: OpsRunListItem[] }>("/dagster/runs", { job_key: jobKey, cursor, page_size: pageSize }, signal),
    placeholderData: keepPreviousData,
    staleTime: 0
  });
  const refetchJob = job.refetch;
  const refetchRuns = runs.refetch;
  const live = useOpsScreenLive({
    topics: [{ name: "job-runs", topic: "dagster.run", filter: { job_key: jobKey } }],
    meta: job.data?.meta,
    refetch: async () => {
      const [next] = await Promise.all([refetchJob(), refetchRuns()]);
      return next.isSuccess ? next.data.meta : null;
    }
  });
  const actions = useMemo(
    () =>
      createOpsActionHandlers(() => {
        void refetchJob();
        void refetchRuns();
      }),
    [refetchJob, refetchRuns]
  );
  const history: JobRunHistory = {
    items: runs.data?.data.items ?? [],
    nextCursor: runs.data?.meta.page?.next_cursor,
    hasPrev: cursor !== null,
    onFirst: () => setCursor(null),
    onNext: setCursor,
    pageSize,
    onPageSize: (size) => {
      setPageSize(size);
      setCursor(null);
    },
    loading: runs.isFetching && !runs.data,
    error: opsErrorText(runs.error),
    onRetry: () => void refetchRuns()
  };
  return (
    <OpsScreenFrame title="job 상세" description={jobKey} live={live}>
      <JobDetail
        data={job.data?.data ?? null}
        meta={job.data?.meta}
        runs={history}
        links={LINKS}
        actions={actions}
        loading={job.isPending}
        error={opsErrorText(job.error)}
        onRetry={() => void refetchJob()}
      />
    </OpsScreenFrame>
  );
}
