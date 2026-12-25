"use client";

import { ErrorText } from "@kor-travel/ui/request-id-note";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Download, Upload, Wand2 } from "lucide-react";
import { useMemo, useReducer, useRef, useState } from "react";
import { ActionResultPanel } from "@/components/admin/shared/ActionResultPanel";
import { HelpTip } from "@/components/admin/shared/HelpTip";
import { KeyValueGrid } from "@/components/admin/shared/KeyValueGrid";
import { RefreshButton } from "@kor-travel/ui/refresh-button";
import { YyyymmField } from "@/components/admin/shared/YyyymmField";
import { UploadWizardDialog } from "@/components/admin/source-files/UploadWizardDialog";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle
} from "@/components/ui/dialog";
import { Field, FieldError } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Panel } from "@/components/ui/Panel";
import { Progress } from "@/components/ui/progress";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { type VirtualColumn, VirtualTable } from "@/components/ui/VirtualTable";
import { ApiError, getErrorMessage, postJson, requestJson } from "@/lib/api";
import { formatBytes } from "@kor-travel/ui/ops";
import { uploadSlotFile, type SlotUploadProgress } from "@/lib/multipart-upload";
import { toast } from "@/lib/toast";
import { useUploadSessionEvents } from "@/lib/use-upload-session-events";
import {
  activeServingCategorySet,
  isEpostCategory,
  isResumableSession,
  isValidYyyymm,
  selectLiveUploadStreamIds,
  servingUsageLabels,
  servingUsageNote,
  servingUsageTones,
  sourceFilesPaths,
  sourceRoleLabels,
  suggestYyyymm,
  type EpostServerFetchResponse,
  type SourceFileCategoryCatalog,
  type SourceFileCategoryInfo,
  type SourceMatchSet,
  type SourceMatchSetDetail,
  type SourceUploadProgressEvent,
  type UploadSessionStatus
} from "@/lib/source-files";

const EMPTY_CATEGORIES: SourceFileCategoryInfo[] = [];
const EMPTY_SESSIONS: UploadSessionStatus[] = [];

/** Session-list poll cadence while any session is still resumable (see the query below, #512). */
const RESUMABLE_POLL_MS = 10_000;

type DuplicateConflict = {
  category: SourceFileCategoryInfo["category"];
  userYyyymm: string;
  existing: UploadSessionStatus | null;
  message: string;
};

type UploadViewState = {
  activeCategory: string | null;
  progress: Record<string, SlotUploadProgress>;
  conflict: DuplicateConflict | null;
  lastResult: unknown;
  epostError: { category: string; message: string } | null;
};

type UploadViewAction =
  | { type: "patch"; patch: Partial<UploadViewState> }
  | { type: "select-category"; category: string }
  | { type: "slot-progress"; progress: SlotUploadProgress };

const INITIAL_UPLOAD_VIEW_STATE: UploadViewState = {
  activeCategory: null,
  progress: {},
  conflict: null,
  lastResult: null,
  epostError: null
};

function uploadViewReducer(
  state: UploadViewState,
  action: UploadViewAction
): UploadViewState {
  switch (action.type) {
    case "patch":
      return { ...state, ...action.patch };
    case "select-category":
      return {
        ...state,
        activeCategory: state.activeCategory === action.category ? null : action.category
      };
    case "slot-progress":
      return {
        ...state,
        progress: { ...state.progress, [action.progress.slot]: action.progress }
      };
  }
}

const EMPTY_UPLOADING: ReadonlySet<string> = new Set();

export function UploadTab() {
  const queryClient = useQueryClient();
  const [viewState, dispatchView] = useReducer(uploadViewReducer, INITIAL_UPLOAD_VIEW_STATE);
  const { activeCategory, progress, conflict, lastResult, epostError } = viewState;
  const [wizardOpen, setWizardOpen] = useState(false);

  const { data: catalog } = useQuery({
    queryKey: ["source-file-categories"],
    queryFn: () => requestJson<SourceFileCategoryCatalog>(sourceFilesPaths.categories())
  });
  const categories = catalog?.categories ?? EMPTY_CATEGORIES;

  const { data: sessions = EMPTY_SESSIONS, refetch: refetchSessions } = useQuery({
    queryKey: ["upload-sessions", "all"],
    queryFn: () => requestJson<UploadSessionStatus[]>(sourceFilesPaths.uploadSessionsList()),
    // Only a capped number of rows hold a live SSE stream (#512), so the list itself must
    // poll: without this, a session that finishes outside the live set would sit in
    // "재개 가능한 업로드" with a frozen counter until the operator refreshed by hand.
    // Idle (no resumable session) costs nothing — polling stops.
    refetchInterval: (query) =>
      (query.state.data ?? []).some(isResumableSession) ? RESUMABLE_POLL_MS : false
  });
  const resumable = useMemo(() => sessions.filter(isResumableSession), [sessions]);
  // 카테고리별 파일 크기 한도 — catalog에는 없어 세션 이력에서 유도한다 (사전 검증용, 근사치).
  const knownMaxBytes = useMemo(() => {
    const map = new Map<string, number>();
    for (const session of sessions) {
      if (session.max_bytes > 0 && !map.has(session.category)) {
        map.set(session.category, session.max_bytes);
      }
    }
    return map;
  }, [sessions]);

  // Active match set → which categories are actually in serving now (T-224).
  const { data: matchSets = [] } = useQuery({
    queryKey: ["source-match-sets"],
    queryFn: () => requestJson<SourceMatchSet[]>(sourceFilesPaths.matchSets())
  });
  const activeSet = matchSets.find((set) => set.state === "active");
  const { data: activeDetail } = useQuery({
    queryKey: ["source-match-set", activeSet?.source_match_set_id],
    queryFn: () =>
      requestJson<SourceMatchSetDetail>(sourceFilesPaths.matchSet(activeSet!.source_match_set_id)),
    enabled: Boolean(activeSet?.source_match_set_id)
  });
  const activeServing = useMemo(
    () => activeServingCategorySet(activeDetail?.items ?? []),
    [activeDetail]
  );

  // 세션을 만들 때부터 파일을 다 올리고 등록할 때까지 그 카테고리를 진행 중으로 본다.
  const uploadingRef = useRef(new Set<string>());
  const [uploading, setUploading] = useState<ReadonlySet<string>>(EMPTY_UPLOADING);

  async function whileUploading(category: string, upload: () => Promise<void>) {
    if (uploadingRef.current.has(category)) return;
    uploadingRef.current.add(category);
    setUploading(new Set(uploadingRef.current));
    try {
      await upload();
    } finally {
      uploadingRef.current.delete(category);
      setUploading(new Set(uploadingRef.current));
    }
  }

  function onSlotProgress(next: SlotUploadProgress) {
    dispatchView({ type: "slot-progress", progress: next });
  }

  const createSession = useMutation({
    mutationFn: (request: { category: string; userYyyymm: string; displayName: string }) =>
      postJson<UploadSessionStatus>(sourceFilesPaths.uploadSessions(), {
        category: request.category,
        user_yyyymm: request.userYyyymm,
        display_name: request.displayName,
        storage_kind: "rustfs",
        upload_strategy: "multipart"
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["upload-sessions"] });
    },
    onError: (error, variables) => {
      if (error instanceof ApiError && error.status === 409) {
        dispatchView({
          type: "patch",
          patch: {
            conflict: {
              category: variables.category as SourceFileCategoryInfo["category"],
              userYyyymm: variables.userYyyymm,
              existing: conflictSessionFromError(error),
              message: getErrorMessage(error)
            }
          }
        });
      } else {
        const message = getErrorMessage(error);
        toast.error("업로드 세션 생성 실패", message);
        dispatchView({ type: "patch", patch: { lastResult: { error: message } } });
      }
    }
  });

  const epostFetch = useMutation({
    mutationFn: (request: { category: SourceFileCategoryInfo["category"]; userYyyymm: string }) =>
      postJson<EpostServerFetchResponse>(sourceFilesPaths.epostFetch(), {
        category: request.category,
        user_yyyymm: request.userYyyymm,
        enqueue_load: true
      }),
    onSuccess: (result) => {
      toast.success("epost 받기 완료");
      dispatchView({
        type: "patch",
        patch: {
          epostError: null,
          lastResult: {
            category: result.category,
            upload_session_id: result.upload_session.upload_session_id,
            source_file_group_id: result.registration?.source_file_group_id,
            load_job_id: result.load_job_id,
            load_job_kind: result.load_job_kind,
            warnings: result.warnings,
            validation: result.validation
          }
        }
      });
      void queryClient.invalidateQueries({ queryKey: ["upload-sessions"] });
    },
    onError: (error, variables) => {
      const message = getErrorMessage(error);
      toast.error("epost 받기 실패", message);
      dispatchView({
        type: "patch",
        patch: {
          epostError: { category: variables.category, message },
          lastResult: { error: message }
        }
      });
      void queryClient.invalidateQueries({ queryKey: ["upload-sessions"] });
    }
  });

  async function startUpload(
    category: SourceFileCategoryInfo,
    userYyyymm: string,
    file: File
  ) {
    dispatchView({
      type: "patch",
      patch: { conflict: null, lastResult: null, progress: {} }
    });
    let session: UploadSessionStatus;
    try {
      session = await createSession.mutateAsync({
        category: category.category,
        userYyyymm,
        displayName: file.name
      });
    } catch {
      return; // 409 / error handled in onError
    }
    await runUpload(session, file);
  }

  async function runUpload(session: UploadSessionStatus, file: File) {
    const slot = session.file_slots[0];
    if (!slot) {
      dispatchView({
        type: "patch",
        patch: { lastResult: { error: "세션에 업로드 슬롯이 없습니다" } }
      });
      return;
    }
    try {
      const finished = await uploadSlotFile({
        sessionId: session.upload_session_id,
        slotId: slot.slot,
        file,
        partSizeBytes: session.part_size_bytes,
        onProgress: onSlotProgress
      });
      // After upload completes, register the session into the registry.
      const registered = await postJson<UploadSessionStatus>(
        sourceFilesPaths.registerSession(session.upload_session_id),
        { confirm_user_yyyymm: session.user_yyyymm }
      );
      toast.success("업로드 완료", "세션이 등록되었습니다.");
      dispatchView({
        type: "patch",
        patch: {
          lastResult: {
            source_file_group_id: registered.source_file_group_id,
            state: registered.state,
            registration_state: registered.registration_state,
            finished_state: finished.state
          }
        }
      });
      void queryClient.invalidateQueries({ queryKey: ["upload-sessions"] });
    } catch (error) {
      const message = getErrorMessage(error);
      toast.error("업로드 실패", message);
      dispatchView({ type: "patch", patch: { lastResult: { error: message } } });
      void queryClient.invalidateQueries({ queryKey: ["upload-sessions"] });
    }
  }

  return (
    <div className="grid two">
      <Panel
        title="카테고리별 업로드"
        actions={
          <>
            <Button onClick={() => setWizardOpen(true)} type="button" variant="outline">
              <Wand2 aria-hidden="true" />
              업로드 마법사
            </Button>
            <RefreshButton iconOnly onClick={() => void refetchSessions()} />
          </>
        }
      >
        <div className="source-card-grid">
          {categories.map((category) => (
            <CategoryCard
              category={category}
              isActive={activeCategory === category.category}
              hasActiveSet={Boolean(activeSet)}
              isActiveServing={activeServing.has(category.category)}
              key={category.category}
              maxBytes={knownMaxBytes.get(category.category)}
              onSelect={() => dispatchView({ type: "select-category", category: category.category })}
              onEpostFetch={(yyyymm) =>
                void epostFetch.mutate({
                  category: category.category,
                  userYyyymm: yyyymm
                })
              }
              onUpload={(yyyymm, file) =>
                void whileUploading(category.category, () => startUpload(category, yyyymm, file))
              }
              progress={progress}
              fetchingEpost={
                epostFetch.isPending && epostFetch.variables?.category === category.category
              }
              epostError={
                epostError?.category === category.category ? epostError.message : null
              }
              uploading={uploading.has(category.category)}
              uploadBlocked={createSession.isPending}
            />
          ))}
          {categories.length === 0 ? (
            <p className="form-note">카테고리 카탈로그를 불러오는 중…</p>
          ) : null}
        </div>
      </Panel>

      <div className="source-side-column">
        <ResumableSessions
          sessions={resumable}
          onSessionTerminal={() =>
            void queryClient.invalidateQueries({ queryKey: ["upload-sessions"] })
          }
        />
        <ActionResultPanel result={lastResult} />
      </div>

      {conflict ? (
        <DuplicateSessionDialog
          conflict={conflict}
          onClose={() => dispatchView({ type: "patch", patch: { conflict: null } })}
          onResume={(session) => {
            dispatchView({
              type: "patch",
              patch: {
                conflict: null,
                activeCategory: session.category,
                lastResult: {
                  resumed_session: session.upload_session_id,
                  state: session.state,
                  hint: "위 카테고리 카드에서 같은 파일을 다시 선택하면 이어서 업로드합니다."
                }
              }
            });
          }}
        />
      ) : null}

      <UploadWizardDialog
        categories={categories}
        maxBytesByCategory={knownMaxBytes}
        onCompleted={() => setWizardOpen(false)}
        onOpenChange={setWizardOpen}
        open={wizardOpen}
      />
    </div>
  );
}

function CategoryCard({
  category,
  fetchingEpost,
  epostError,
  isActive,
  hasActiveSet,
  isActiveServing,
  maxBytes,
  onEpostFetch,
  onSelect,
  onUpload,
  progress,
  uploading,
  uploadBlocked
}: {
  category: SourceFileCategoryInfo;
  fetchingEpost: boolean;
  epostError: string | null;
  isActive: boolean;
  /** Whether an active serving match set exists (else membership is unknown). */
  hasActiveSet: boolean;
  /** Whether this category is a non-omitted item of the active match set. */
  isActiveServing: boolean;
  /** 세션 이력에서 유도한 카테고리 파일 크기 한도 (없으면 사전 검증 생략). */
  maxBytes?: number;
  onEpostFetch: (userYyyymm: string) => void;
  onSelect: () => void;
  onUpload: (userYyyymm: string, file: File) => void;
  progress: Record<string, SlotUploadProgress>;
  uploading: boolean;
  /** 다른 카테고리의 업로드 세션을 만드는 중이라 막는다. */
  uploadBlocked: boolean;
}) {
  const [userYyyymm, setUserYyyymm] = useState(() => suggestYyyymm());
  const [file, setFile] = useState<File | null>(null);
  const epost = isEpostCategory(category.category);
  const slotProgress = useMemo(() => Object.values(progress), [progress]);
  const yyyymmValid = isValidYyyymm(userYyyymm);
  const oversize = Boolean(file && maxBytes && file.size > maxBytes);

  return (
    <article className={isActive ? "source-card active" : "source-card"}>
      <header className="source-card-head">
        <button className="source-card-title" onClick={onSelect} type="button">
          <strong>{category.label}</strong>
          <span>{category.category}</span>
        </button>
        <CategoryServingBadges
          category={category}
          hasActiveSet={hasActiveSet}
          isActiveServing={isActiveServing}
        />
      </header>
      <dl className="source-card-meta">
        <div>
          <dt>구성 역할</dt>
          <dd>{sourceRoleLabels[category.role]}</dd>
        </div>
        <div>
          <dt>그룹 종류</dt>
          <dd>{category.group_kind}</dd>
        </div>
        <div>
          <dt>선택 여부</dt>
          <dd>{category.optional ? "선택(optional)" : "필수"}</dd>
        </div>
        {category.expected_member_kinds.length > 0 ? (
          <div>
            <dt>기대 멤버</dt>
            <dd>{category.expected_member_kinds.join(", ")}</dd>
          </div>
        ) : null}
      </dl>

      {epost ? (
        <EpostFetchControls
          category={category}
          error={epostError}
          fetching={fetchingEpost}
          onFetch={() => onEpostFetch(userYyyymm)}
          onYyyymmChange={setUserYyyymm}
          userYyyymm={userYyyymm}
          yyyymmValid={yyyymmValid}
        />
      ) : (
        <CategoryUploadControls
          category={category}
          file={file}
          setFile={setFile}
          maxBytes={maxBytes}
          oversize={oversize}
          userYyyymm={userYyyymm}
          setUserYyyymm={setUserYyyymm}
          yyyymmValid={yyyymmValid}
          uploading={uploading}
          uploadBlocked={uploadBlocked}
          onUpload={onUpload}
          slotProgress={slotProgress}
        />
      )}
    </article>
  );
}

function SlotProgressBar({ progress }: { progress: SlotUploadProgress }) {
  const pct =
    progress.totalBytes > 0
      ? Math.min(100, Math.round((progress.uploadedBytes / progress.totalBytes) * 100))
      : 0;
  return (
    <div className="progress-line">
      <div className="progress-label">
        <strong>{progress.slot}</strong>
        <span>
          {progress.state === "done" ? (
            <>
              <CheckCircle2 size={13} /> 완료
            </>
          ) : progress.state === "error" ? (
            <>
              <AlertTriangle size={13} /> 실패
            </>
          ) : (
            `${pct}% · 파트 ${progress.partsDone}/${progress.partsTotal}`
          )}
        </span>
      </div>
      <Progress value={progress.state === "done" ? 100 : pct} />
      {progress.error ? <p className="form-note warn"><ErrorText>{progress.error}</ErrorText></p> : null}
    </div>
  );
}

function EpostFetchControls({
  category,
  error,
  fetching,
  onFetch,
  onYyyymmChange,
  userYyyymm,
  yyyymmValid
}: {
  category: SourceFileCategoryInfo;
  error: string | null;
  fetching: boolean;
  onFetch: () => void;
  onYyyymmChange: (value: string) => void;
  userYyyymm: string;
  yyyymmValid: boolean;
}) {
  return (
    <div className="source-card-upload">
      <YyyymmField
        id={`yyyymm-${category.category}`}
        value={userYyyymm}
        onChange={onYyyymmChange}
        help={
          <>
            API 필드 <code>user_yyyymm</code> — epost 서버에서 받아올 자료의 기준 년월입니다.
          </>
        }
      />
      <AdminButton
        disabled={!yyyymmValid}
        loading={fetching}
        onClick={onFetch}
        type="button"
        variant="outline"
      >
        <Download aria-hidden="true" />
        epost 받기
      </AdminButton>
      {error ? (
        <p className="form-note warn" role="alert">
          <ErrorText>{`epost 서버 fetch 실패: ${error}`}</ErrorText>
        </p>
      ) : null}
    </div>
  );
}

function ResumableSessions({
  sessions,
  onSessionTerminal
}: {
  sessions: UploadSessionStatus[];
  onSessionTerminal: () => void;
}) {
  // Only the most recently updated few sessions hold a live SSE stream: an EventSource
  // pins one of the browser's 6 per-origin connections for its lifetime, so subscribing
  // per row froze the whole console once ~6 sessions were resumable (#512). The rest keep
  // the polled uploaded/expected counter.
  const liveSessionIds = useMemo(() => selectLiveUploadStreamIds(sessions), [sessions]);
  // Count live ROWS, not set size: duplicate ids would collapse in the Set and under-report.
  const liveRowCount = useMemo(
    () => sessions.filter((session) => liveSessionIds.has(session.upload_session_id)).length,
    [sessions, liveSessionIds]
  );
  const columns = useMemo<VirtualColumn<UploadSessionStatus>[]>(
    () => [
      { key: "category", header: "카테고리", cell: (session) => session.category },
      { key: "yyyymm", header: "기준월", cell: (session) => session.user_yyyymm },
      {
        key: "state",
        header: "상태",
        cell: (session) => <StatusBadge value={session.state} />
      },
      {
        key: "progress",
        header: "진행",
        cell: (session) => (
          <SessionProgressCell
            live={liveSessionIds.has(session.upload_session_id)}
            onTerminal={onSessionTerminal}
            session={session}
          />
        )
      }
    ],
    [liveSessionIds, onSessionTerminal]
  );

  return (
    <Panel title="재개 가능한 업로드">
      <VirtualTable
        as="table"
        columns={columns}
        compact
        emptyHint="재개할 수 있는 진행 중 세션이 없습니다."
        rowKey={(session) => session.upload_session_id}
        rows={sessions}
      />
      {liveRowCount < sessions.length ? (
        <p className="form-note">
          브라우저 동시 연결 한도 때문에 최근 갱신된 {liveRowCount}건만 실시간 진행률을 표시합니다.
          나머지는 주기적으로 갱신되는 업로드 수로 표시됩니다.
        </p>
      ) : null}
    </Panel>
  );
}

function SessionProgressCell({
  session,
  onTerminal,
  live: subscribe
}: {
  session: UploadSessionStatus;
  onTerminal: () => void;
  /** Open a live SSE stream for this row. Capped by `selectLiveUploadStreamIds` (#512). */
  live: boolean;
}) {
  const live = useUploadSessionEvents(session.upload_session_id, {
    enabled: subscribe,
    onTerminal
  });
  return <SessionProgress live={live} session={session} />;
}

function SessionProgress({
  session,
  live
}: {
  session: UploadSessionStatus;
  live: SourceUploadProgressEvent | null;
}) {
  if (!live) {
    return <>{`${session.uploaded_file_count}/${session.expected_file_count}`}</>;
  }
  const pct =
    live.progress != null ? Math.min(100, Math.max(0, Math.round(live.progress * 100))) : null;
  return (
    <div className="source-live-progress">
      <span>
        {pct != null ? `${pct}%` : `${session.uploaded_file_count}/${session.expected_file_count}`}
      </span>
      {live.stage ? <span className="form-note">{live.stage}</span> : null}
    </div>
  );
}

function DuplicateSessionDialog({
  conflict,
  onClose,
  onResume
}: {
  conflict: DuplicateConflict;
  onClose: () => void;
  onResume: (session: UploadSessionStatus) => void;
}) {
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      {/* 접근명은 spec 계약 문자열 aria-label로 고정 — radix 기본 aria-labelledby(제목)를 해제한다. */}
      <DialogContent
        aria-label="중복 업로드 세션"
        aria-labelledby={undefined}
        showCloseButton={false}
      >
        <DialogHeader>
          <DialogTitle>이미 진행 중인 업로드 세션이 있습니다</DialogTitle>
          <DialogDescription>
            {conflict.category} · {conflict.userYyyymm} 조합의 업로드가 이미 진행 중입니다. 새로
            만들지 않고 기존 세션을 이어서 사용합니다.
          </DialogDescription>
        </DialogHeader>
        {conflict.existing ? (
          <KeyValueGrid
            items={[
              { label: "세션 ID", value: conflict.existing.upload_session_id },
              { label: "상태", value: conflict.existing.state },
              {
                label: "업로드 슬롯",
                value: `${conflict.existing.uploaded_file_count}/${conflict.existing.expected_file_count}`
              }
            ]}
          />
        ) : (
          <p className="form-note warn"><ErrorText>{conflict.message}</ErrorText></p>
        )}
        <DialogFooter>
          <Button onClick={onClose} type="button" variant="outline">
            닫기
          </Button>
          {conflict.existing ? (
            <Button onClick={() => onResume(conflict.existing!)} type="button">
              기존 세션 재개
            </Button>
          ) : null}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function conflictSessionFromError(error: ApiError): UploadSessionStatus | null {
  const detail = error.detail ?? error.body;
  if (detail && typeof detail === "object" && "upload_session_id" in detail) {
    return detail as UploadSessionStatus;
  }
  if (
    detail &&
    typeof detail === "object" &&
    "session" in detail &&
    (detail as { session?: unknown }).session
  ) {
    return (detail as { session: UploadSessionStatus }).session;
  }
  return null;
}

function CategoryServingBadges({
  category,
  hasActiveSet,
  isActiveServing
}: {
  category: SourceFileCategoryInfo;
  hasActiveSet: boolean;
  isActiveServing: boolean;
}) {
  return (
    <div className="source-card-badges">
      <StatusBadge
        value={servingUsageLabels[category.serving_usage]}
        tone={servingUsageTones[category.serving_usage]}
      />
      {hasActiveSet ? (
        <StatusBadge
          value={isActiveServing ? "현재 서빙 포함" : "현재 서빙 미포함"}
          tone={isActiveServing ? "ok" : "warn"}
        />
      ) : null}
      <HelpTip label={`${category.label} 서빙 반영 도움말`}>
        <p className="m-0">{servingUsageNote(category.category, category.serving_usage)}</p>
        {hasActiveSet && !isActiveServing ? (
          <p className="m-0 mt-1">
            등록해도 활성 매칭 세트에 포함·활성화되기 전에는 서빙에 반영되지 않습니다(등록됨 ≠ 활용
            중).
          </p>
        ) : null}
      </HelpTip>
    </div>
  );
}

function CategoryUploadControls({
  category,
  file,
  setFile,
  maxBytes,
  oversize,
  userYyyymm,
  setUserYyyymm,
  yyyymmValid,
  uploading,
  uploadBlocked,
  onUpload,
  slotProgress
}: {
  category: SourceFileCategoryInfo;
  file: File | null;
  setFile: (file: File | null) => void;
  maxBytes?: number;
  oversize: boolean;
  userYyyymm: string;
  setUserYyyymm: (value: string) => void;
  yyyymmValid: boolean;
  uploading: boolean;
  /** 다른 카테고리의 업로드 세션을 만드는 중이라 막는다. */
  uploadBlocked: boolean;
  onUpload: (userYyyymm: string, file: File) => void;
  slotProgress: SlotUploadProgress[];
}) {
  return (
    <div className="source-card-upload">
      <YyyymmField
        id={`yyyymm-${category.category}`}
        value={userYyyymm}
        onChange={setUserYyyymm}
        help={
          <>
            API 필드 <code>user_yyyymm</code> — 이 원천 자료의 기준 년월입니다.
          </>
        }
      />
      <Field data-invalid={oversize || undefined}>
        <Input
          aria-label={`${category.label} 파일 선택`}
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          type="file"
        />
        {file ? (
          <p className="form-note m-0">
            {file.name} · {formatBytes(file.size)}
            {maxBytes ? <> (한도 {formatBytes(maxBytes)})</> : null}
          </p>
        ) : null}
        {oversize ? (
          <FieldError>파일이 크기 한도 {formatBytes(maxBytes)}를 초과합니다.</FieldError>
        ) : null}
      </Field>
      <AdminButton
        disabled={!file || !yyyymmValid || oversize || uploadBlocked}
        loading={uploading}
        onClick={() => file && onUpload(userYyyymm, file)}
        type="button"
      >
        <Upload aria-hidden="true" />
        업로드
      </AdminButton>
      {slotProgress.length > 0 ? (
        <div className="source-progress-list">
          {slotProgress.map((item) => (
            <SlotProgressBar key={item.slot} progress={item} />
          ))}
        </div>
      ) : null}
    </div>
  );
}
