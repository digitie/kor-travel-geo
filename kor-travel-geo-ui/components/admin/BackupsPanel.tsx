"use client";

import { Archive, AlertTriangle, ChevronDown, Download, FileText, Trash2, XCircle } from "lucide-react";
import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { HotSwapTab } from "@/components/admin/backups/HotSwapTab";
import { JobProgress } from "@/components/admin/backups/JobProgress";
import { nestedRecord } from "@/components/admin/backups/manifest-utils";
import { ManifestViewer } from "@/components/admin/backups/ManifestViewer";
import { RestoreReconcilePanel } from "@/components/admin/backups/RestoreReconcilePanel";
import { RestoreWizard } from "@/components/admin/backups/RestoreWizard";
import { ActionResultPanel } from "@/components/admin/shared/ActionResultPanel";
import { AdminTabs, AdminTabsContent } from "@/components/admin/shared/AdminTabs";
import { ConfirmActionDialog } from "@/components/admin/shared/ConfirmActionDialog";
import { HelpTip } from "@/components/admin/shared/HelpTip";
import { NumberField } from "@/components/admin/shared/NumberField";
import { RefreshButton } from "@kor-travel/ui/refresh-button";
import {
  type BackupExtraColumn,
  type BackupHeaderLabels,
  BackupHistoryTable,
  type BackupStateLabel
} from "@kor-travel/ui/backup-restore";
import type { BackupHistoryRow } from "@kor-travel/ui/backup-restore-model";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger
} from "@/components/ui/collapsible";
import { Field, FieldDescription, FieldError, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Panel } from "@/components/ui/Panel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { type VirtualColumn, VirtualTable } from "@/components/ui/VirtualTable";
import {
  BackupAllowedDirs,
  BackupArtifact,
  type DbLifecycleCapabilities,
  LoadJobStatus,
  type OpsArtifact,
  getErrorMessage,
  postJson,
  requestJson
} from "@/lib/api";
import {
  DB_LIFECYCLE_UNSUPPORTED_TEXT,
  backupDownloadHref,
  backupProfileDescriptions,
  backupProfileLabel,
  dbLifecycleBlocked,
  stagePhase,
  terminalJobState
} from "@/lib/backup-workflow";
import { useIsAdmin } from "@/lib/admin-runtime";
import { selectLiveStreamIds } from "@/lib/live-stream-budget";
import { httpUrlSchema } from "@/lib/schemas";
import { shortHash } from "@/lib/source-files";
import { toast } from "@/lib/toast";
import { kindLabel, statusLabel } from "@/lib/status-labels";

const profiles = ["serving-ready", "lean-serving", "forensic"] as const;

type BackupProfile = (typeof profiles)[number];
type BackupFormState = {
  callbackUrl: string;
  compressionLevel: number | null;
  destinationDir: string;
  jobs: number | null;
  profile: BackupProfile;
};
type BackupsPanelState = {
  allowedDirs: string[];
  allowedDirsError: boolean;
  artifacts: BackupArtifact[];
  jobRows: LoadJobStatus[];
  lastResult: unknown;
  /** T-312 DB 수명주기 capability. null = 아직 모름/조회 실패 → UI는 막지 않는다. */
  lifecycle: DbLifecycleCapabilities | null;
};

const initialBackupFormState: BackupFormState = {
  callbackUrl: "",
  compressionLevel: 3,
  destinationDir: "data/backups",
  jobs: 4,
  profile: "serving-ready"
};
const initialBackupsPanelState: BackupsPanelState = {
  allowedDirs: [],
  allowedDirsError: false,
  artifacts: [],
  jobRows: [],
  lastResult: null,
  lifecycle: null
};

export type BackupsTabId = "overview" | "backup" | "restore" | "hotswap" | "jobs";
type BackupWorkflowStep = {
  title: string;
  hint?: string;
  cli?: string;
  cliHint?: string;
  tab?: BackupsTabId;
  /** T-312: DB 수명주기 capability가 없으면(공용 DB instance) 수행할 수 없는 단계. */
  needsDbLifecycle?: boolean;
};

const BACKUPS_TABS: { id: BackupsTabId; label: string; adminOnly?: boolean }[] = [
  { id: "overview", label: "개요" },
  { id: "backup", label: "백업" },
  { id: "restore", label: "복원", adminOnly: true },
  { id: "hotswap", label: "DB 교체", adminOnly: true },
  { id: "jobs", label: "작업" }
];
const BACKUP_WORKFLOW_STEPS: BackupWorkflowStep[] = [
  {
    title: "1. 백업 생성",
    hint: "[백업] 탭에서 profile·저장 폴더·압축 레벨을 골라 시작합니다.",
    tab: "backup"
  },
  {
    title: "2. 무결성 검증",
    cli: "ktgctl backup verify <id> --deep",
    cliHint: "archive 손상(bit rot)을 복원 전에 확인합니다."
  },
  {
    title: "3. 복원 드릴",
    cli: "ktgctl backup restore-drill --artifact-id <id>",
    cliHint: "throwaway DB에 복원해 PASS/FAIL을 점검합니다.",
    needsDbLifecycle: true
  },
  {
    title: "4. 복원 / DB 교체",
    hint: "[복원] 탭에서 새 DB로 복원하고, 운영 교체는 [DB 교체] 탭에서 진행합니다.",
    tab: "restore",
    needsDbLifecycle: true
  }
];

export function BackupsPanel({ initialTab = "overview" }: { initialTab?: BackupsTabId }) {
  const isAdmin = useIsAdmin();
  const tabs = BACKUPS_TABS.filter((tab) => isAdmin || !tab.adminOnly);
  const [selectedTab, setSelectedTab] = useState<BackupsTabId>(initialTab);
  const activeTab = tabs.some((tab) => tab.id === selectedTab) ? selectedTab : "overview";
  const controller = useBackupsPanelController();
  const {
    allowedDirs,
    allowedDirsError,
    artifacts,
    availableArtifacts,
    backupForm,
    deleteArtifact,
    jobRows,
    lastResult,
    lifecycle,
    loadAll,
    recordResult,
    submitBackup,
    cancelJob,
    submitting,
    updateBackupForm
  } = controller;

  const runningCount = useMemo(
    () => jobRows.filter((job) => !terminalJobState(job.state)).length,
    [jobRows]
  );

  return (
    <AdminTabs
      className="backups-shell"
      items={tabs.map((tab) => ({ value: tab.id, label: tab.label }))}
      label="백업/복원 관리 탭"
      onValueChange={setSelectedTab}
      value={activeTab}
    >
      <AdminTabsContent value="overview">
        <div className="grid two">
          <BackupsWorkflowGuide
            availableCount={availableArtifacts.length}
            lifecycleBlocked={dbLifecycleBlocked(lifecycle)}
            onGoTo={setSelectedTab}
            onRefresh={loadAll}
            runningCount={runningCount}
            totalArtifacts={artifacts.length}
          />
          <ActionResultPanel result={lastResult} />
        </div>
      </AdminTabsContent>
      <AdminTabsContent value="backup">
        <div className="grid two">
          <BackupFormPanel
            allowedDirs={allowedDirs}
            allowedDirsError={allowedDirsError}
            form={backupForm}
            onChange={updateBackupForm}
            onRefresh={loadAll}
            onSubmit={submitBackup}
            submitting={submitting}
          />
          <BackupArtifactsPanel artifacts={artifacts} onDeleteArtifact={deleteArtifact} />
        </div>
      </AdminTabsContent>
      {isAdmin ? (
        <>
          <AdminTabsContent value="restore">
            <RestoreWizard
              lifecycle={lifecycle}
              onSubmitted={(result) => {
                recordResult(result);
                void loadAll();
              }}
            />
            <RestoreReconcilePanel />
          </AdminTabsContent>
          <AdminTabsContent value="hotswap">
            <HotSwapTab lifecycle={lifecycle} />
          </AdminTabsContent>
        </>
      ) : null}
      <AdminTabsContent value="jobs">
        <BackupJobsPanel jobRows={jobRows} onCancelJob={cancelJob} />
      </AdminTabsContent>
    </AdminTabs>
  );
}

function BackupsWorkflowGuide({
  availableCount,
  lifecycleBlocked,
  onGoTo,
  onRefresh,
  runningCount,
  totalArtifacts
}: {
  availableCount: number;
  lifecycleBlocked: boolean;
  onGoTo: (tab: BackupsTabId) => void;
  onRefresh: () => void;
  runningCount: number;
  totalArtifacts: number;
}) {
  const isAdmin = useIsAdmin();
  const adminTabs = BACKUPS_TABS.filter((tab) => tab.adminOnly).map((tab) => tab.id);
  const steps = BACKUP_WORKFLOW_STEPS.filter((step) => isAdmin || !step.tab || !adminTabs.includes(step.tab));
  const nextAction =
    totalArtifacts === 0
      ? "백업본이 없습니다 — [백업] 탭에서 첫 백업을 생성하세요."
      : runningCount > 0
        ? `진행 중인 백업/복원 작업 ${runningCount}개 — [작업] 탭에서 진행률을 확인하세요.`
        : `사용 가능한 백업 ${availableCount}개 — 검증·복원 드릴로 복원 가능성을 정기 점검하세요.`;

  return (
    <Panel actions={<RefreshButton onClick={onRefresh} />} title="백업/복원 다음 액션">
      <p className="backups-next-action">{nextAction}</p>
      <ol className="backups-guide">
        {steps.map((step) => (
          <li key={step.title}>
            <div className="backups-guide-step">
              <strong>{step.title}</strong>
              {step.cli ? <Badge tone="neutral">CLI 전용</Badge> : null}
              {step.tab ? (
                <Button
                  onClick={() => onGoTo(step.tab as BackupsTabId)}
                  size="sm"
                  type="button"
                  variant="outline"
                >
                  열기
                </Button>
              ) : null}
            </div>
            {step.hint ? <p>{step.hint}</p> : null}
            {step.needsDbLifecycle && lifecycleBlocked ? (
              <p className="form-note">{DB_LIFECYCLE_UNSUPPORTED_TEXT}</p>
            ) : null}
            {step.cli ? (
              <Collapsible>
                <CollapsibleTrigger className="inline-flex h-control-sm items-center gap-1 rounded-control px-1.5 text-xs font-medium text-text-secondary hover:text-text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus [&>svg]:-rotate-90 [&>svg]:transition-transform data-[state=open]:[&>svg]:rotate-0">
                  <ChevronDown aria-hidden="true" className="size-3.5" />
                  CLI 명령 보기
                </CollapsibleTrigger>
                <CollapsibleContent>
                  <p className="m-0 text-xs text-muted-foreground">
                    <code>{step.cli}</code> — {step.cliHint}
                  </p>
                </CollapsibleContent>
              </Collapsible>
            ) : null}
          </li>
        ))}
      </ol>
    </Panel>
  );
}

/** 서버는 최신순으로 이만큼만 준다. 일부만 정렬하면 전체 순서로 읽히므로 표에서는 정렬하지 않는다. */
const LIST_LIMIT = 50;

/** 진행 중인 작업이 끝난 작업 50건 아래로 밀리지 않게 한다. 그 안의 순서는 받은 그대로다. */
function runningFirst(jobs: LoadJobStatus[]): LoadJobStatus[] {
  return [...jobs.filter((job) => !terminalJobState(job.state)), ...jobs.filter((job) => terminalJobState(job.state))];
}

function useBackupsPanelController() {
  const [backupForm, setBackupForm] = useState<BackupFormState>(initialBackupFormState);
  const [panelState, setPanelState] = useState<BackupsPanelState>(initialBackupsPanelState);
  const { allowedDirs, allowedDirsError, artifacts, jobRows, lastResult, lifecycle } = panelState;

  const availableArtifacts = useMemo(() => {
    const next: BackupArtifact[] = [];
    for (const artifact of artifacts) {
      if (artifact.state === "available") {
        next.push(artifact);
      }
    }
    return next;
  }, [artifacts]);
  const running = useMemo(
    () => jobRows.some((job) => !terminalJobState(job.state)),
    [jobRows]
  );

  const loadAll = useCallback(async () => {
    try {
      // 작업은 종류별로 받는다. 한 번에 받으면 다른 작업이 많을 때 백업·복원이 50건 밖으로 밀려난다.
      const [nextArtifacts, ...nextJobs] = await Promise.all([
        requestJson<BackupArtifact[]>(`/admin/backups?limit=${LIST_LIMIT}`),
        ...["db_backup", "db_restore"].map(async (kind) =>
          (await requestJson<LoadJobStatus[]>(`/admin/jobs?kind=${kind}&limit=${LIST_LIMIT}`)).filter(
            (job) => job.kind === kind
          )
        )
      ]);
      setPanelState((current) => ({
        ...current,
        artifacts: nextArtifacts,
        jobRows: runningFirst(nextJobs.flat())
      }));
    } catch (error) {
      setPanelState((current) => ({
        ...current,
        lastResult: { error: getErrorMessage(error) }
      }));
    }
  }, []);

  const updateBackupForm = useCallback((patch: Partial<BackupFormState>) => {
    setBackupForm((current) => ({ ...current, ...patch }));
  }, []);
  // M1 (Codex #235): surface child-panel results (e.g. the restore wizard) in the shared
  // Overview "최근 결과" so they survive tab switches.
  const recordResult = useCallback((value: unknown) => {
    setPanelState((current) => ({ ...current, lastResult: value }));
  }, []);

  // 상태가 다시 그려지기 전에 온 두 번째 제출도 막는다.
  const submittingRef = useRef(false);
  const [submitting, setSubmitting] = useState(false);

  async function submitBackup(event: FormEvent) {
    event.preventDefault();
    if (backupForm.jobs == null || backupForm.compressionLevel == null) return;
    if (backupForm.callbackUrl && !httpUrlSchema.safeParse(backupForm.callbackUrl).success) {
      return;
    }
    if (submittingRef.current) return;
    submittingRef.current = true;
    setSubmitting(true);
    try {
      const result = await postJson<LoadJobStatus>("/admin/backups", {
        callback_url: backupForm.callbackUrl || undefined,
        compression_level: backupForm.compressionLevel,
        destination_dir: backupForm.destinationDir || undefined,
        jobs: backupForm.jobs,
        profile: backupForm.profile
      });
      setPanelState((current) => ({ ...current, lastResult: result }));
      toast.success("백업 job이 제출됐습니다");
      await loadAll();
    } catch (error) {
      const message = getErrorMessage(error);
      setPanelState((current) => ({ ...current, lastResult: { error: message } }));
      toast.error("백업 시작 실패", message);
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  async function cancelJob(jobId: string) {
    try {
      const result = await postJson<LoadJobStatus>(`/admin/jobs/${jobId}/cancel`, {});
      setPanelState((current) => ({ ...current, lastResult: result }));
      toast.success("작업 취소를 요청했습니다");
      await loadAll();
    } catch (error) {
      const message = getErrorMessage(error);
      setPanelState((current) => ({ ...current, lastResult: { error: message } }));
      toast.error("작업 취소 실패", message);
    }
  }

  async function deleteArtifact(artifactId: string) {
    try {
      const result = await postJson<BackupArtifact>(`/admin/backups/${artifactId}/delete`, {});
      setPanelState((current) => ({ ...current, lastResult: result }));
      await loadAll();
    } catch (error) {
      const message = getErrorMessage(error);
      setPanelState((current) => ({ ...current, lastResult: { error: message } }));
      toast.error("백업본 삭제 실패", message);
    }
  }

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    async function loadAllowedDirs() {
      try {
        const config = await requestJson<BackupAllowedDirs>("/admin/backups/allowed-dirs");
        setPanelState((current) => ({
          ...current,
          allowedDirs: config.dirs,
          allowedDirsError: false
        }));
        const defaultDir = config.default_dir;
        if (typeof defaultDir === "string" && defaultDir.length > 0) {
          setBackupForm((current) => ({ ...current, destinationDir: defaultDir }));
        }
      } catch {
        setPanelState((current) => ({ ...current, allowedDirs: [], allowedDirsError: true }));
      }
    }
    void loadAllowedDirs();
  }, []);

  // T-312: 공용 DB instance(CREATEDB 없음)면 복원/hot-swap/restore drill을 막고 안내한다.
  useEffect(() => {
    let cancelled = false;
    async function loadLifecycle() {
      try {
        const capabilities = await requestJson<DbLifecycleCapabilities>("/admin/db-capabilities");
        // 모양이 다르면(구 backend 등) 모르는 상태로 둔다 — backend E0410이 최종 방어선.
        if (!cancelled && typeof capabilities?.supported === "boolean") {
          setPanelState((current) => ({ ...current, lifecycle: capabilities }));
        }
      } catch {
        // 조회 실패는 UI를 막지 않는다 (backend가 최종 거절한다).
      }
    }
    void loadLifecycle();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => {
      void loadAll();
    }, 3000);
    return () => window.clearInterval(timer);
  }, [loadAll, running]);

  return {
    allowedDirs,
    allowedDirsError,
    artifacts,
    availableArtifacts,
    backupForm,
    cancelJob,
    deleteArtifact,
    jobRows,
    lastResult,
    lifecycle,
    loadAll,
    recordResult,
    submitBackup,
    submitting,
    updateBackupForm
  };
}

function BackupFormPanel({
  allowedDirs,
  allowedDirsError,
  form,
  onChange,
  onRefresh,
  onSubmit,
  submitting
}: {
  allowedDirs: string[];
  allowedDirsError: boolean;
  form: BackupFormState;
  onChange: (patch: Partial<BackupFormState>) => void;
  onRefresh: () => void;
  onSubmit: (event: FormEvent) => void;
  submitting: boolean;
}) {
  const callbackInvalid =
    form.callbackUrl.length > 0 && !httpUrlSchema.safeParse(form.callbackUrl).success;
  const formValid = form.jobs != null && form.compressionLevel != null && !callbackInvalid;

  return (
    <Panel actions={<RefreshButton onClick={onRefresh} />} title="DB 백업">
      <form className="form-grid" noValidate onSubmit={onSubmit}>
        <Field>
          <span className="flex items-center gap-1">
            <FieldLabel htmlFor="backup-destination">백업본 저장 폴더</FieldLabel>
            <HelpTip label="백업본 저장 폴더 도움말">
              API 필드 <code>destination_dir</code> — 서버가 허용한 디렉터리에만 저장할 수
              있습니다.
            </HelpTip>
          </span>
          {allowedDirs.length > 0 ? (
            <NativeSelect
              id="backup-destination"
              onChange={(event) => onChange({ destinationDir: event.target.value })}
              value={form.destinationDir}
            >
              {allowedDirs.map((dir) => (
                <option key={dir} value={dir}>
                  {dir}
                </option>
              ))}
            </NativeSelect>
          ) : (
            <Input
              id="backup-destination"
              onChange={(event) => onChange({ destinationDir: event.target.value })}
              placeholder="data/backups"
              value={form.destinationDir}
            />
          )}
        </Field>
        {allowedDirsError ? (
          <Alert role="status" variant="warning">
            <AlertTriangle aria-hidden="true" />
            <AlertDescription>
              허용 폴더 목록을 불러오지 못했습니다 — 직접 입력한 경로는 서버가 허용 목록으로 최종
              검증합니다.
            </AlertDescription>
          </Alert>
        ) : null}
        <Field>
          <span className="flex items-center gap-1">
            <FieldLabel htmlFor="backup-profile">백업 프로파일</FieldLabel>
            <HelpTip label="백업 프로파일 도움말">
              API 필드 <code>profile</code> — 백업 범위 사전 구성. 선택지별 설명은 아래에
              표시됩니다.
            </HelpTip>
          </span>
          <NativeSelect
            id="backup-profile"
            onChange={(event) => onChange({ profile: event.target.value as BackupProfile })}
            value={form.profile}
          >
            {profiles.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </NativeSelect>
          <FieldDescription>{backupProfileDescriptions[form.profile]}</FieldDescription>
        </Field>
        <NumberField
          help={
            <>
              API 필드 <code>jobs</code> — pg_dump 병렬 작업 수 (1~64). 서버 CPU 코어 수 이하
              권장, 기본 4.
            </>
          }
          id="backup-jobs"
          label="병렬 작업 수"
          max={64}
          min={1}
          onChange={(value) => onChange({ jobs: value })}
          value={form.jobs}
        />
        <NumberField
          help={
            <>
              API 필드 <code>compression_level</code> — zstd 압축 레벨 (1~19). 높을수록 작고
              느립니다, 기본 3.
            </>
          }
          id="backup-compression"
          label="압축 레벨"
          max={19}
          min={1}
          onChange={(value) => onChange({ compressionLevel: value })}
          value={form.compressionLevel}
        />
        <Field data-invalid={callbackInvalid || undefined}>
          <span className="flex items-center gap-1">
            <FieldLabel htmlFor="backup-callback">완료 알림 URL</FieldLabel>
            <HelpTip label="완료 알림 URL 도움말">
              API 필드 <code>callback_url</code> (선택) — 백업 완료 시 job 상태를 이 URL로
              POST합니다.
            </HelpTip>
          </span>
          <Input
            aria-invalid={callbackInvalid || undefined}
            id="backup-callback"
            onChange={(event) => onChange({ callbackUrl: event.target.value })}
            placeholder="https://example.com/hooks/backup"
            type="url"
            value={form.callbackUrl}
          />
          {callbackInvalid ? (
            <FieldError>http:// 또는 https:// URL 형식이어야 합니다</FieldError>
          ) : null}
        </Field>
        <AdminButton disabled={!formValid} loading={submitting} type="submit">
          <Archive aria-hidden="true" size={16} />
          백업 시작
        </AdminButton>
      </form>
    </Panel>
  );
}

function BackupJobsPanel({
  jobRows,
  onCancelJob
}: {
  jobRows: LoadJobStatus[];
  onCancelJob: (jobId: string) => Promise<void>;
}) {
  const activeJobs = jobRows.filter((job) => !terminalJobState(job.state));
  // Each JobProgress opens an EventSource, and the browser allows only 6 per origin — an
  // unbounded map over active jobs (the jobs query fetches up to 50) starves the rest of the
  // page exactly like issue #512 did on the upload tab. Cap the live ones by recency; the
  // table below still shows every job's polled state.
  const liveJobIds = useMemo(
    () =>
      selectLiveStreamIds(activeJobs, {
        id: (job) => job.job_id,
        activity: (job) => job.heartbeat_at ?? job.started_at
      }),
    [activeJobs]
  );
  const columns: VirtualColumn<LoadJobStatus>[] = [
    {
      key: "job",
      header: "작업",
      cell: (job) => job.job_id
    },
    {
      key: "kind",
      header: "종류",
      cell: (job) => <span title={job.kind}>{kindLabel(job.kind)}</span>
    },
    {
      key: "state",
      header: "상태",
      cell: (job) => <StatusBadge value={job.state} />
    },
    {
      key: "progress",
      header: "진행률",
      align: "right",
      cell: (job) => `${Math.round(job.progress * 100)}%`
    },
    {
      key: "stage",
      header: "단계",
      cell: (job) => stagePhase(job.current_stage)
    },
    {
      key: "action",
      header: "동작",
      cell: (job) =>
        !terminalJobState(job.state) ? (
          <ConfirmActionDialog
            confirmLabel="작업 취소"
            description={
              <>
                진행 중인 {kindLabel(job.kind)} 작업을 멈춥니다. 필요하면 작업을 새로 시작해야 합니다.
              </>
            }
            onConfirm={() => onCancelJob(job.job_id)}
            title="작업을 취소할까요?"
            trigger={
              <Button
                aria-label="취소"
                size="icon-sm"
                title="취소"
                type="button"
                variant="outline"
              >
                <XCircle aria-hidden="true" size={16} />
              </Button>
            }
          />
        ) : null
    }
  ];
  return (
    <Panel title="백업·복원 작업">
      {activeJobs.length > 0 ? (
        <div className="job-progress-list">
          {activeJobs
            .filter((job) => liveJobIds.has(job.job_id))
            .map((job) => (
              <JobProgress job={job} key={job.job_id} />
            ))}
          {activeJobs.length > liveJobIds.size ? (
            <p className="form-note">
              브라우저 동시 연결 한도 때문에 최근 작업 {liveJobIds.size}건만 실시간으로
              표시합니다. 나머지 진행 중 작업은 아래 목록에서 확인하세요.
            </p>
          ) : null}
        </div>
      ) : null}
      <p className="form-note">백업과 복원을 각각 최근 {LIST_LIMIT}건씩 최신순으로 보여 줍니다. 진행 중인 작업이 맨 위입니다.</p>
      <VirtualTable
        as="table"
        caption="백업/복원 작업 목록"
        columns={columns}
        emptyHint="진행 중이거나 완료된 백업/복원 작업이 없습니다."
        rowKey={(job) => job.job_id}
        rows={jobRows}
      />
    </Panel>
  );
}

/** 공용 `BackupHistoryTable` 행. 동작 칸·manifest 보기가 원본 artifact를 받도록 원본을 싣는다. */
type GeoBackupRow = BackupHistoryRow & { raw: BackupArtifact };

/** 표시 순서(consumers.md §13 Geo 행). 동작 열은 `renderActions`가 늘 마지막에 둔다. */
const BACKUP_COLUMNS = ["name", "state", "token", "profile", "size", "retention", "expires_at", "inventory"] as const;
const BACKUP_HEADER_LABELS: BackupHeaderLabels = {
  name: "파일",
  state: "상태",
  profile: "구성",
  size: "크기",
  retention: "보관",
  expires_at: "만료",
  actions: "동작"
};
// tone은 StatusBadge severityClass와 같다 — failed만 error.
const BACKUP_STATE_LABELS_GEO: Readonly<Record<OpsArtifact["state"], BackupStateLabel>> = {
  creating: { label: statusLabel("creating"), tone: "ok" },
  available: { label: statusLabel("available"), tone: "ok" },
  failed: { label: statusLabel("failed"), tone: "error" },
  deleted: { label: statusLabel("deleted"), tone: "ok" },
  expired: { label: statusLabel("expired"), tone: "ok" }
};
const BACKUP_RETENTION_LABELS_GEO = { default: "기본", scheduled: "정기", pinned: "고정" };
const BACKUP_EXTRA_COLUMNS: readonly BackupExtraColumn<GeoBackupRow>[] = [
  {
    id: "token",
    header: "백업 시점 토큰",
    className: "font-mono text-xs",
    cell: (row) => (row.raw.version_token ? <code>{shortHash(row.raw.version_token, 16)}</code> : "-")
  }
];

function backupDate(iso: string): string {
  return iso.slice(0, 10);
}

function backupProfile(artifact: BackupArtifact): string | null {
  const profile = backupProfileLabel(nestedRecord(artifact.manifest, "backup")?.["profile"]);
  return profile === "-" ? null : profile;
}

/** Geo artifact 카탈로그 행을 공용 이력 표 행으로. 역할은 고정값(열은 보이지 않는다). */
function toBackupRow(artifact: BackupArtifact): GeoBackupRow {
  return {
    role: "geo",
    backup_id: artifact.artifact_id,
    display_name: artifact.display_name ?? null,
    state: artifact.state,
    profile: backupProfile(artifact),
    size_bytes: artifact.size_bytes ?? null,
    retention: artifact.retention_class ?? "default",
    expires_at: artifact.expires_at ?? null,
    created_at: artifact.created_at,
    inventory: { ok: artifact.source_inventory_ok ?? null },
    raw: artifact
  };
}

function BackupArtifactsPanel({
  artifacts,
  onDeleteArtifact
}: {
  artifacts: BackupArtifact[];
  onDeleteArtifact: (artifactId: string) => Promise<void>;
}) {
  const [viewing, setViewing] = useState<BackupArtifact | null>(null);
  const [query, setQuery] = useState("");
  const rows = useMemo(() => artifacts.map(toBackupRow), [artifacts]);
  // 파일명 검색과 `n / total`은 공용 표 밖에서 앱이 그린다(consumers.md §13).
  const filtered = useMemo(() => {
    const needle = query.toLowerCase();
    return needle ? rows.filter((row) => (row.display_name || row.backup_id).toLowerCase().includes(needle)) : rows;
  }, [rows, query]);
  return (
    <Panel title="백업본">
      <p className="form-note">최근 {LIST_LIMIT}건을 최신순으로 보여 줍니다. 검색도 이 안에서 찾습니다.</p>
      <div className="vtable-toolbar">
        <Input
          aria-label="목록 검색"
          onChange={(event) => setQuery(event.target.value)}
          placeholder="파일명 검색"
          value={query}
        />
        <div className="vtable-toolbar-end">
          <span className="vtable-count">
            {filtered.length} / {rows.length}
          </span>
        </div>
      </div>
      <BackupHistoryTable<GeoBackupRow>
        caption="백업 artifact 목록"
        columns={BACKUP_COLUMNS}
        emptyText="백업본이 없습니다."
        extraColumns={BACKUP_EXTRA_COLUMNS}
        formatDate={backupDate}
        getRowTestId={(row) => `backup-row-${row.backup_id}`}
        headerLabels={BACKUP_HEADER_LABELS}
        items={filtered}
        placeholder="-"
        renderActions={(row) => (
          <BackupArtifactActions
            artifact={row.raw}
            onDeleteArtifact={onDeleteArtifact}
            onView={setViewing}
          />
        )}
        retentionLabels={BACKUP_RETENTION_LABELS_GEO}
        sizeBase={1000}
        stateLabels={BACKUP_STATE_LABELS_GEO}
      />
      {viewing ? <ManifestViewer artifact={viewing} onClose={() => setViewing(null)} /> : null}
    </Panel>
  );
}

function BackupArtifactActions({
  artifact: a,
  onDeleteArtifact,
  onView
}: {
  artifact: BackupArtifact;
  onDeleteArtifact: (artifactId: string) => Promise<void>;
  onView: (artifact: BackupArtifact) => void;
}) {
  // 내려받기와 삭제는 관리자만 한다.
  const isAdmin = useIsAdmin();
  const href = isAdmin ? backupDownloadHref(a.download_url) : null;
  return (
    <div className="icon-actions" data-row="single">
      <Button
        aria-label="manifest 보기"
        onClick={() => onView(a)}
        size="icon-sm"
        title="manifest 보기"
        type="button"
        variant="outline"
      >
        <FileText aria-hidden="true" size={16} />
      </Button>
      {href && (
        <Button asChild size="icon-sm" variant="outline">
          <a aria-label="다운로드" href={href} title="다운로드">
            <Download aria-hidden="true" size={16} />
          </a>
        </Button>
      )}
      {isAdmin ? (
        <ConfirmActionDialog
          confirmLabel="삭제"
          description={
            <>
              백업본 <strong>{a.display_name ?? a.artifact_id}</strong>을(를) 영구
              삭제합니다. 되돌릴 수 없습니다.
            </>
          }
          onConfirm={() => onDeleteArtifact(a.artifact_id)}
          title="백업본을 삭제할까요?"
          trigger={
            <Button aria-label="삭제" size="icon-sm" title="삭제" type="button" variant="outline">
              <Trash2 aria-hidden="true" size={16} />
            </Button>
          }
        />
      ) : null}
    </div>
  );
}
