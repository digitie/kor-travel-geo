"use client";

import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  OPS_DEFAULT_PAGE_SIZE,
  OpsSection,
  RunDetail,
  codeLabel,
  formatBytes,
  formatCount,
  type RunDetailLinks,
  type RunEventLog
} from "@kor-travel/ui/ops";
import { DagsterOpenLink, OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { Button } from "@/components/ui/button";
import { backupDownloadHref } from "@/lib/backup-workflow";
import { createOpsActionHandlers, opsErrorText, opsGet } from "@/lib/ops/api";
import { opsJobHref, opsRunHref, opsSignatureHref } from "@/lib/ops/links";
import type { GeoOpsBackupArtifact, GeoOpsRunDetail, GeoOpsRunEventList } from "@/lib/ops/types";
import { useOpsScreenLive } from "@/lib/ops/use-ops-live";

const LINKS: RunDetailLinks = {
  run: opsRunHref,
  job: opsJobHref,
  signature: opsSignatureHref
};

/** 실행 이벤트 한 쪽 기본 크기(서버 상한 200). */
const EVENT_PAGE_SIZE = Math.max(OPS_DEFAULT_PAGE_SIZE, 200);
const RUN_LEVEL_GROUP = "(run)";

/**
 * 실행 상세(`GET /v1/ops/dagster/runs/{run_id}`)와 이벤트 로그(`.../events`, cursor·오류만·step 필터).
 * geo 추가 필드: 백업 artifact 내려받기, "Dagster에서 열기"(`dagster_run_url`), 이 쪽의 step별 이벤트 수(`step_counts`).
 */
export function RunDetailScreen({ runId }: { runId: string }) {
  const [cursor, setCursor] = useState<string | null>(null);
  const [errorsOnly, setErrorsOnly] = useState(false);
  const [stepKey, setStepKey] = useState<string | null>(null);
  const [pageSize, setPageSize] = useState<number>(EVENT_PAGE_SIZE);
  const path = `/dagster/runs/${encodeURIComponent(runId)}`;
  const run = useQuery({
    queryKey: ["ops", "run", runId],
    queryFn: ({ signal }) => opsGet<GeoOpsRunDetail>(path, undefined, signal),
    staleTime: 0
  });
  const status = run.data?.data.run.status;
  const active = status === "QUEUED" || status === "STARTING" || status === "STARTED" || status === "CANCELING";
  const events = useQuery({
    queryKey: ["ops", "run-events", runId, cursor, errorsOnly, stepKey, pageSize],
    queryFn: ({ signal }) =>
      opsGet<GeoOpsRunEventList>(
        `${path}/events`,
        { cursor, errors_only: errorsOnly || null, step_key: stepKey, page_size: pageSize },
        signal
      ),
    placeholderData: keepPreviousData,
    staleTime: 0,
    refetchInterval: active && cursor === null ? 15_000 : false
  });
  const refetchRun = run.refetch;
  const refetchEvents = events.refetch;
  const live = useOpsScreenLive({
    topics: [
      { name: "run", topic: "dagster.run", filter: { run_id: runId } },
      { name: "run-steps", topic: "dagster.step", filter: { run_id: runId } }
    ],
    meta: run.data?.meta,
    refetch: async () => {
      const [next] = await Promise.all([refetchRun(), refetchEvents()]);
      return next.data?.meta;
    }
  });
  const actions = useMemo(
    () =>
      createOpsActionHandlers(() => {
        void refetchRun();
        void refetchEvents();
      }),
    [refetchRun, refetchEvents]
  );
  const resetPage = () => setCursor(null);
  const eventLog: RunEventLog = {
    items: events.data?.data.items ?? [],
    nextCursor: events.isPlaceholderData ? undefined : events.data?.meta.page?.next_cursor,
    hasPrev: cursor !== null,
    onFirst: resetPage,
    onNext: setCursor,
    errorsOnly,
    onErrorsOnlyChange: (next) => {
      setErrorsOnly(next);
      resetPage();
    },
    pageSize,
    onPageSize: (size) => {
      setPageSize(size);
      resetPage();
    },
    loading: events.isFetching && !events.data,
    error: opsErrorText(events.error),
    onRetry: () => void refetchEvents()
  };
  const detail = run.data?.data;
  return (
    <OpsScreenFrame
      title="실행 상세"
      description={runId}
      live={live}
      actions={<DagsterOpenLink href={detail?.dagster_run_url} />}
    >
      {detail?.backup_artifact ? <BackupArtifactNote artifact={detail.backup_artifact} /> : null}
      <StepFilter
        counts={events.data?.data.step_counts}
        errors={events.data?.data.error_counts}
        selected={stepKey}
        onSelect={(next) => {
          setStepKey(next);
          resetPage();
        }}
      />
      <RunDetail
        data={detail ?? null}
        meta={run.data?.meta}
        events={eventLog}
        links={LINKS}
        actions={actions}
        loading={run.isPending}
        error={opsErrorText(run.error)}
        onRetry={() => void refetchRun()}
      />
    </OpsScreenFrame>
  );
}

/** 백업 artifact 상태 문구(geo `ops.artifacts.state`). 모르는 값은 일반 문구 + 코드. */
const BACKUP_ARTIFACT_STATE_LABELS: Readonly<Record<string, string>> = {
  creating: "만드는 중",
  available: "사용 가능",
  failed: "실패",
  deleted: "삭제됨",
  expired: "만료됨"
};

/** geo 추가: 이 실행이 만든 백업 artifact(복원·보관용 내려받기). 내려받기는 BFF를 거친다. */
function BackupArtifactNote({ artifact }: { artifact: GeoOpsBackupArtifact }) {
  const href = backupDownloadHref(artifact.download_url);
  return (
    <OpsSection title="백업 artifact" slot="ops-run-backup-artifact" className="mb-4">
      <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
        <span className="font-mono text-xs">{artifact.display_name || artifact.artifact_id}</span>
        <span className="text-xs text-muted-foreground">{codeLabel(BACKUP_ARTIFACT_STATE_LABELS, artifact.state, "상태")}</span>
        <span className="text-xs text-muted-foreground tabular-nums">{formatBytes(artifact.size_bytes)}</span>
        {href ? (
          <a href={href} className="text-xs underline-offset-2 hover:underline" data-slot="ops-run-backup-download">
            내려받기
          </a>
        ) : (
          <span className="text-xs text-muted-foreground">내려받을 수 있는 상태가 아닙니다.</span>
        )}
      </p>
    </OpsSection>
  );
}

/**
 * geo 추가: 이벤트 로그를 step으로 거른다(`step_key`). 목록은 이 쪽의 `step_counts`(오류 수 포함)로 만들고,
 * 고른 step은 다른 쪽으로 넘어가도 유지한다. 공용 이벤트 로그의 "step별로 묶기"는 이 쪽 안의 묶음이다.
 */
function StepFilter({
  counts,
  errors,
  selected,
  onSelect
}: {
  counts: Record<string, number> | undefined;
  errors: Record<string, number> | undefined;
  selected: string | null;
  onSelect: (stepKey: string | null) => void;
}) {
  const steps = Object.entries(counts ?? {}).filter(([key]) => key !== RUN_LEVEL_GROUP);
  if (!steps.length && selected === null) return null;
  return (
    <div role="group" aria-label="이벤트 step 필터" data-slot="ops-run-step-filter" className="mb-4 flex flex-wrap items-center gap-2">
      <span className="text-xs text-muted-foreground">step으로 거르기</span>
      <Button size="sm" variant={selected === null ? "default" : "outline"} aria-pressed={selected === null} onClick={() => onSelect(null)}>
        전체
      </Button>
      {selected !== null && !steps.some(([key]) => key === selected) ? (
        <Button size="sm" variant="default" aria-pressed onClick={() => onSelect(selected)}>
          <code className="text-xs">{selected}</code>
        </Button>
      ) : null}
      {steps.map(([key, count]) => (
        <Button
          key={key}
          size="sm"
          variant={selected === key ? "default" : "outline"}
          aria-pressed={selected === key}
          onClick={() => onSelect(key)}
        >
          <code className="text-xs">{key}</code>
          <span className="tabular-nums">{formatCount(count)}건</span>
          {errors?.[key] ? <span className="text-destructive tabular-nums">오류 {formatCount(errors[key])}</span> : null}
        </Button>
      ))}
    </div>
  );
}
