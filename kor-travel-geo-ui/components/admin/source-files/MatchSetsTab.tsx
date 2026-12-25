"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Hammer, type LucideIcon, Play, ShieldCheck, XCircle } from "lucide-react";
import { useId, useRef, useState } from "react";
import { ActionResultPanel } from "@/components/admin/shared/ActionResultPanel";
import { ConfirmActionDialog } from "@/components/admin/shared/ConfirmActionDialog";
import { EmptyState } from "@/components/admin/shared/EmptyState";
import { HelpTip } from "@/components/admin/shared/HelpTip";
import { KeyValueGrid } from "@/components/admin/shared/KeyValueGrid";
import { RefreshButton } from "@kor-travel/ui/refresh-button";
import { TypedConfirmField } from "@kor-travel/ui/typed-confirm-field";
import { RoleRequirementNote } from "@/components/admin/RoleRequirementNote";
import { JobProgress } from "@/components/admin/backups/JobProgress";
import { MatchSetComparePanel } from "@/components/admin/source-files/MatchSetComparePanel";
import { CreateMatchSetPanel } from "@/components/admin/source-files/CreateMatchSetPanel";
import { MatchSetItemsTable } from "@/components/admin/source-files/MatchSetItemsTable";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { Checkbox } from "@/components/ui/checkbox";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Panel } from "@/components/ui/Panel";
import { Skeleton } from "@/components/ui/skeleton";
import {
  type PreflightSeverity,
  summarizeRebuildPreflight
} from "@/lib/rebuild-preflight";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useIsAdmin } from "@/lib/admin-runtime";
import { getErrorMessage, type LoadJobStatus, postJson, requestJson } from "@/lib/api";
import { runValidationFeedback, showFeedback, validateFeedback } from "@/lib/source-action-feedback";
import { terminalJobState } from "@/lib/backup-workflow";
import { toast } from "@/lib/toast";
import {
  matchSetStateLabels,
  rebuildPromoteConfirmation,
  sourceFilesPaths,
  type SourceMatchSet,
  type SourceMatchSetDetail,
  type SourceMatchSetValidateResponse
} from "@/lib/source-files";

const EMPTY_SETS: SourceMatchSet[] = [];

const LIFECYCLE_LABELS: Record<string, string> = {
  validate: "구성 검증",
  activate: "활성화",
  retire: "은퇴",
  "run-validation": "원천 검사",
  "rebuild-db": "DB 재구성"
};

// 은퇴한 세트는 배포(release)를 되돌리는 API로만 다시 활성이 된다. 이 화면에는 그 단추가 없다.
const LIFECYCLE_ACTIONS: {
  kind: string;
  icon: LucideIcon;
  variant: "default" | "outline" | "destructive";
  title: (name: string) => string;
  confirmLabel: string;
  description: string;
}[] = [
  {
    kind: "validate",
    icon: CheckCircle2,
    variant: "outline",
    title: (name) => `‘${name}’ 세트의 구성을 검증할까요?`,
    confirmLabel: "구성 검증",
    description:
      "필요한 원천이 모두 있으면 검증 완료가 되고, 활성 세트는 무결성 경보가 풀립니다. 이 화면에서는 이전 상태로 되돌릴 수 없습니다."
  },
  {
    kind: "activate",
    icon: ShieldCheck,
    variant: "default",
    title: (name) => `‘${name}’ 세트를 활성화할까요?`,
    confirmLabel: "활성화",
    description:
      "지금 활성인 세트는 은퇴하며, 이 화면에서는 다시 활성화할 수 없습니다. 주소 DB는 DB 재구성을 실행해야 바뀝니다."
  },
  {
    kind: "run-validation",
    icon: Play,
    variant: "outline",
    title: (name) => `‘${name}’ 세트의 원천 파일을 검사할까요?`,
    confirmLabel: "원천 검사",
    description:
      "추가 검증에 쓰는 원천 파일만 검사합니다. 파일이 등록할 때와 다르면 그 원천은 격리되고, 같은 원천을 쓰는 모든 세트에 경보가 붙거나 세트가 무효가 됩니다. 원천을 바로잡고 다시 검증해야 풀립니다."
  },
  {
    kind: "retire",
    icon: XCircle,
    variant: "destructive",
    title: (name) => `‘${name}’ 세트를 은퇴시킬까요?`,
    confirmLabel: "은퇴",
    description:
      "이 화면에서는 되돌릴 수 없습니다. 같은 구성이 필요하면 새 세트를 만들어야 합니다. 원천 파일과 주소 DB는 그대로입니다."
  }
];

export function MatchSetsTab() {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<unknown>(null);
  const [lastRebuildJobId, setLastRebuildJobId] = useState<string | null>(null);

  const { data: matchSets = EMPTY_SETS, refetch } = useQuery({
    queryKey: ["source-match-sets"],
    queryFn: () => requestJson<SourceMatchSet[]>(sourceFilesPaths.matchSets())
  });
  const effectiveId = selectedId ?? matchSets[0]?.source_match_set_id ?? null;

  const { data: detail } = useQuery({
    queryKey: ["source-match-set", effectiveId],
    queryFn: () => requestJson<SourceMatchSetDetail>(sourceFilesPaths.matchSet(effectiveId!)),
    enabled: effectiveId !== null
  });

  // 화면이 다시 그려지기 전에 온 두 번째 누르기도 막는다.
  const runningRef = useRef(false);
  const lifecycle = useMutation({
    mutationFn: ({ id, kind, body }: { id: string; kind: string; body?: unknown }) => {
      const path =
        kind === "validate"
          ? sourceFilesPaths.matchSetValidate(id)
          : kind === "activate"
            ? sourceFilesPaths.matchSetActivate(id)
            : kind === "retire"
              ? sourceFilesPaths.matchSetRetire(id)
              : kind === "run-validation"
                ? sourceFilesPaths.matchSetRunValidation(id)
                : sourceFilesPaths.matchSetRebuildDb(id);
      return postJson(path, body ?? {});
    },
    onSuccess: (data, variables) => {
      const label = LIFECYCLE_LABELS[variables.kind] ?? variables.kind;
      // 활성화와 은퇴는 세트의 상태 표시가 바로 바뀌어 따로 알리지 않는다.
      if (variables.kind === "validate") {
        const feedback = validateFeedback(data as SourceMatchSetValidateResponse);
        if (feedback) showFeedback(feedback);
      } else if (variables.kind === "run-validation") {
        showFeedback(runValidationFeedback(data as Parameters<typeof runValidationFeedback>[0]));
      } else if (variables.kind === "rebuild-db") {
        toast.success(`${label} 요청 완료`);
      }
      setLastResult(data);
      setLastRebuildJobId(
        variables.kind === "rebuild-db" ? rebuildJobIdFromResponse(data) : null
      );
      void queryClient.invalidateQueries({ queryKey: ["source-match-sets"] });
      void queryClient.invalidateQueries({ queryKey: ["source-match-set"] });
    },
    onError: (error, variables) => {
      const message = getErrorMessage(error);
      toast.error(`${LIFECYCLE_LABELS[variables.kind] ?? variables.kind} 실패`, message);
      setLastResult({ error: message });
      if (variables.kind === "rebuild-db") {
        setLastRebuildJobId(null);
      }
    }
  });

  return (
    <div className="source-stack">
      <CreateMatchSetPanel onCreated={(created) => { setSelectedId(created.match_set.source_match_set_id); setLastResult(created); }} />
      <div className="source-split">
      <Panel
        title="매칭 세트"
        actions={<RefreshButton iconOnly onClick={() => void refetch()} />}
      >
        <div className="report-list">
          {matchSets.map((set) => (
            <button
              className={set.source_match_set_id === effectiveId ? "report-row active" : "report-row"}
              data-testid={`source-match-set-${set.source_match_set_id}`}
              key={set.source_match_set_id}
              onClick={() => setSelectedId(set.source_match_set_id)}
              type="button"
            >
              <span>{set.name}</span>
              <span className="report-row-meta">
                {set.integrity_alert ? (
                  <StatusBadge tone="error" value="무결성 경보" />
                ) : null}
                <StatusBadge value={matchSetStateLabels[set.state]} />
              </span>
            </button>
          ))}
          {matchSets.length === 0 ? <EmptyState>매칭 세트가 없습니다.</EmptyState> : null}
        </div>
      </Panel>

      <div className="source-stack">
        {detail ? (
          <MatchSetDetail
            detail={detail}
            onAction={(kind, body) => {
              if (runningRef.current) return;
              runningRef.current = true;
              lifecycle.mutate(
                { id: detail.match_set.source_match_set_id, kind, body },
                {
                  onSettled: () => {
                    runningRef.current = false;
                  }
                }
              );
            }}
            blocked={lifecycle.isPending}
            pendingKind={
              lifecycle.isPending && lifecycle.variables.id === detail.match_set.source_match_set_id
                ? lifecycle.variables.kind
                : null
            }
          />
        ) : (
          <Panel title="세부 정보">
            <EmptyState>매칭 세트를 선택하세요.</EmptyState>
          </Panel>
        )}
        <ActionResultPanel result={lastResult} />
        {lastRebuildJobId ? <RebuildJobStatus jobId={lastRebuildJobId} /> : null}
      </div>
      </div>
      <MatchSetComparePanel matchSets={matchSets} />
    </div>
  );
}

function rebuildJobIdFromResponse(data: unknown): string | null {
  if (!data || typeof data !== "object" || !("job_id" in data)) {
    return null;
  }
  const jobId = (data as { job_id?: unknown }).job_id;
  return typeof jobId === "string" && jobId ? jobId : null;
}

function RebuildJobStatus({ jobId }: { jobId: string }) {
  const { data: job, refetch } = useQuery({
    queryKey: ["admin-job", jobId],
    queryFn: () => requestJson<LoadJobStatus>(`/admin/jobs/${jobId}`),
    refetchInterval: (query) => {
      const state = query.state.data?.state;
      return state && terminalJobState(state) ? false : 5_000;
    }
  });

  return (
    <Panel title="rebuild-db 진행 상태">
      {job ? (
        <>
          <JobProgress job={job} onTerminal={() => void refetch()} />
          <KeyValueGrid
            items={[
              {
                label: "작업 ID",
                value: <span data-testid="rebuild-control-job-id">{job.job_id}</span>,
                help: (
                  <>
                    API 필드 <code>job_id</code>
                  </>
                ),
                helpLabel: "작업 ID 도움말"
              },
              { label: "상태", value: job.state },
              ...(job.load_batch_id
                ? [
                    {
                      label: "적재 배치 ID",
                      value: (
                        <span data-testid="rebuild-load-batch-id">{job.load_batch_id}</span>
                      ),
                      help: (
                        <>
                          API 필드 <code>load_batch_id</code> — 하위 full_load_batch 작업
                        </>
                      ),
                      helpLabel: "적재 배치 ID 도움말"
                    }
                  ]
                : []),
              { label: "단계", value: job.current_stage ?? "-" },
              { label: "완료 시각", value: job.finished_at ?? "-" }
            ]}
          />
          {job.load_batch_id && job.load_batch_id !== job.job_id ? (
            <DownstreamBatchStatus batchJobId={job.load_batch_id} />
          ) : null}
          {job.error_message ? <p className="form-note warn">{job.error_message}</p> : null}
        </>
      ) : (
        <div className="grid gap-2">
          <Skeleton className="h-5 w-full" />
          <Skeleton className="h-5 w-2/3" />
        </div>
      )}
    </Panel>
  );
}

function DownstreamBatchStatus({ batchJobId }: { batchJobId: string }) {
  const { data: batchJob, refetch } = useQuery({
    queryKey: ["admin-job", batchJobId],
    queryFn: () => requestJson<LoadJobStatus>(`/admin/jobs/${batchJobId}`),
    refetchInterval: (query) => {
      const state = query.state.data?.state;
      return state && terminalJobState(state) ? false : 5_000;
    }
  });

  return (
    <div className="source-stack" data-testid="rebuild-load-batch-status">
      <h3>full_load_batch 진행 상태</h3>
      {batchJob ? (
        <>
          <JobProgress job={batchJob} onTerminal={() => void refetch()} />
          <KeyValueGrid
            items={[
              { label: "작업 ID", value: batchJob.job_id },
              { label: "상태", value: batchJob.state },
              { label: "단계", value: batchJob.current_stage ?? "-" },
              { label: "완료 시각", value: batchJob.finished_at ?? "-" }
            ]}
          />
          {batchJob.error_message ? <p className="form-note warn">{batchJob.error_message}</p> : null}
        </>
      ) : (
        <div className="grid gap-2">
          <Skeleton className="h-5 w-full" />
          <Skeleton className="h-5 w-2/3" />
        </div>
      )}
    </div>
  );
}

function MatchSetDetail({
  detail,
  onAction,
  blocked,
  pendingKind
}: {
  detail: SourceMatchSetDetail;
  onAction: (kind: string, body?: unknown) => void;
  /** 어느 세트든 동작이 진행 중이라 막는다. */
  blocked: boolean;
  /** 이 세트에서 진행 중인 동작. 없으면 null. */
  pendingKind: string | null;
}) {
  const set = detail.match_set;
  return (
    <Panel
      title={set.name}
      badges={<StatusBadge value={matchSetStateLabels[set.state]} />}
    >
      {set.integrity_alert ? (
        <div className="confirm-box" role="alert">
          <div className="confirm-title flex items-center gap-1">
            무결성 경보
            <HelpTip label="무결성 경보 도움말">
              API 필드 <code>integrity_alert</code> — 활성 세트가 참조하는 원천의 무결성 이상
              신호입니다.
            </HelpTip>
          </div>
          <p className="form-note">
            {set.integrity_alert_at ? `발생: ${set.integrity_alert_at}` : "활성 세트의 원천 무결성에 문제가 감지되었습니다."}
          </p>
          {set.integrity_alert_detail ? (
            <pre className="json-box compact-json">
              {JSON.stringify(set.integrity_alert_detail, null, 2)}
            </pre>
          ) : null}
        </div>
      ) : null}

      <KeyValueGrid
        items={[
          {
            label: "프로파일",
            value: set.profile,
            help: (
              <>
                API 필드 <code>profile</code> — 매칭 세트 구성 프로파일
              </>
            ),
            helpLabel: "프로파일 도움말"
          },
          {
            label: "구성 해시",
            value: set.source_set_hash ? `${set.source_set_hash.slice(0, 12)}…` : "-",
            help: (
              <>
                API 필드 <code>source_set_hash</code>
              </>
            ),
            helpLabel: "구성 해시 도움말"
          },
          { label: "혼합 기준월", value: set.mixed_yyyymm ? "예" : "아니오" },
          { label: "검증 시각", value: set.validated_at ?? "-" }
        ]}
      />

      <MatchSetItemsTable items={detail.items} variant="detail" />

      <div className="button-row">
        {LIFECYCLE_ACTIONS.map(({ kind, icon: Icon, variant, title, confirmLabel, description }) => (
          <ConfirmActionDialog
            key={kind}
            trigger={
              <AdminButton
                disabled={blocked}
                loading={pendingKind === kind}
                type="button"
                variant={variant}
              >
                <Icon aria-hidden="true" />
                {LIFECYCLE_LABELS[kind]}
              </AdminButton>
            }
            title={title(set.name)}
            description={
              kind === "retire" && set.state === "active"
                ? `${description} 활성 세트가 없는 상태가 됩니다.`
                : description
            }
            destructive={variant === "destructive"}
            confirmLabel={confirmLabel}
            onConfirm={() => onAction(kind)}
          />
        ))}
      </div>

      <RebuildDbForm
        detail={detail}
        matchSetId={set.source_match_set_id}
        onRebuild={(body) => onAction("rebuild-db", body)}
        blocked={blocked}
        pending={pendingKind === "rebuild-db"}
      />
    </Panel>
  );
}

const PREFLIGHT_TONE: Record<PreflightSeverity, "ok" | "warn" | "error"> = {
  ok: "ok",
  warn: "warn",
  blocker: "error"
};
const PREFLIGHT_LABEL: Record<PreflightSeverity, string> = {
  ok: "정상",
  warn: "주의",
  blocker: "차단"
};

function RebuildDbForm({
  matchSetId,
  detail,
  onRebuild,
  blocked,
  pending
}: {
  matchSetId: string;
  detail: SourceMatchSetDetail;
  onRebuild: (body: unknown) => void;
  /** 다른 동작이 진행 중이라 막는다. */
  blocked: boolean;
  pending: boolean;
}) {
  const [force, setForce] = useState(false);
  const [reason, setReason] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [resume, setResume] = useState(false);
  const [resumeBatchId, setResumeBatchId] = useState("");
  const requiredPhrase = rebuildPromoteConfirmation(matchSetId);
  const confirmationOk = !force || confirmation === requiredPhrase;
  const preflight = summarizeRebuildPreflight(detail);
  const isAdmin = useIsAdmin();
  const forceId = useId();
  const reasonId = useId();
  const modeId = useId();
  const resumeId = useId();
  const resumeOk = !resume || /^batch_[0-9a-f]{32}$/.test(resumeBatchId.trim());

  return (
    <div className="rebuild-form">
      <h3 className="flex items-center gap-1">
        DB 재구성
        <HelpTip label="DB 재구성 도움말">
          rebuild-db — 이 매칭 세트의 원천으로 serving DB를 다시 구성하는 위험 작업입니다.
        </HelpTip>
      </h3>
      <Field>
        <FieldLabel htmlFor={modeId}>실행 방식</FieldLabel>
        <NativeSelect id={modeId} value={resume ? "consistency" : "full"}
          onChange={(event) => { setResume(event.target.value === "consistency"); setForce(false); }}>
          <option value="full">원천 적재부터 전체 재구축</option>
          <option value="consistency">완료 원천을 재사용해 정합성부터 재개</option>
        </NativeSelect>
      </Field>
      {resume ? (
        <Field>
          <FieldLabel htmlFor={resumeId}>재개할 이전 전체 배치 ID</FieldLabel>
          <Input id={resumeId} value={resumeBatchId} placeholder="batch_…"
            onChange={(event) => setResumeBatchId(event.target.value)} />
          <p className="form-note">모든 원천이 완료된 실패·취소 배치의 ID를 실행 상세에서 복사하세요. 원천이 변경됐거나 다른 적재가 실행 중이면 재개할 수 없습니다. 이전 실패 기록을 보존하고 새 실행에서 정합성·MV·정상 승격을 진행합니다.</p>
        </Field>
      ) : null}
      <RoleRequirementNote
        admin={force}
        note={force ? "정합성 오류를 무시하는 승급" : undefined}
      />
      <div className="preflight">
        <strong className="flex items-center gap-1">
          사전 점검
          <HelpTip label="사전 점검 도움말">
            preflight — 실행 전 자동 점검 결과입니다. 차단 항목이 있으면 백엔드 promotion
            gate에서 거부될 수 있습니다.
          </HelpTip>
        </strong>
        <ul className="preflight-list">
          {preflight.items.map((check) => (
            <li className="preflight-item" key={check.key}>
              <StatusBadge tone={PREFLIGHT_TONE[check.severity]} value={PREFLIGHT_LABEL[check.severity]} />
              <span>
                {check.label}: {check.detail}
              </span>
            </li>
          ))}
        </ul>
        {preflight.blockerCount > 0 ? (
          <p className="form-note warn">
            차단 {preflight.blockerCount}건 — 백엔드 promotion gate에서 막힐 수 있습니다.
            <HelpTip label="차단 도움말">
              force_promotion으로도 무결성·필수 그룹 게이트는 우회할 수 없습니다.
            </HelpTip>
          </p>
        ) : null}
      </div>
      {isAdmin && !resume ? <div className="checkbox-row">
        <Checkbox
          checked={force}
          id={forceId}
          onCheckedChange={(checked) => setForce(checked === true)}
        />
        <label className="m-0 text-sm" htmlFor={forceId}>
          consistency ERROR 강제 승급 (force_promotion)
        </label>
      </div> : null}
      <Field>
        <span className="flex items-center gap-1">
          <FieldLabel htmlFor={reasonId}>사유</FieldLabel>
          <HelpTip label="사유 도움말">
            API 필드 <code>reason</code> — 감사 기록에 남는 선택 입력입니다.
          </HelpTip>
        </span>
        <Input
          id={reasonId}
          onChange={(event) => setReason(event.target.value)}
          placeholder="예: 202605 원천 갱신 재적재"
          value={reason}
        />
      </Field>
      {force ? (
        <TypedConfirmField
          description={`이 작업은 영향 카테고리 ${preflight.affectedCategories.length}개로 serving DB를 재구성하고, force_promotion은 consistency ERROR 게이트만 우회합니다(무결성·필수 그룹 게이트는 우회 안 됨). 완료 시 새 release/snapshot으로 swap되며 이전 release로의 rollback은 별도 작업입니다.`}
          heading="위험작업 미리보기"
          label="rebuild 강제 승급 확인 문구"
          onChange={setConfirmation}
          phrase={requiredPhrase}
          value={confirmation}
        />
      ) : null}
      <AdminButton
        disabled={blocked || !confirmationOk || !resumeOk}
        loading={pending}
        onClick={() =>
          onRebuild({
            force_promotion: force,
            reason: reason || null,
            typed_confirmation: force ? confirmation : null,
            download_concurrency: 3,
            materialize_concurrency: 2,
            ...(resume ? { resume_from_batch_id: resumeBatchId.trim() } : {})
          })
        }
        type="button"
      >
        <Hammer aria-hidden="true" />
        {resume ? "정합성부터 재개" : "rebuild-db 실행"}
      </AdminButton>
    </div>
  );
}
