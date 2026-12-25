"use client";

import { ErrorText } from "@kor-travel/ui/request-id-note";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Upload, XCircle } from "lucide-react";
import { useEffect, useReducer, useRef, useState } from "react";
import { HelpTip } from "@/components/admin/shared/HelpTip";
import { WizardSteps } from "@kor-travel/ui/wizard-steps";
import { YyyymmField } from "@/components/admin/shared/YyyymmField";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { pendingProps, useSingleRun } from "@kor-travel/ui/pending";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle
} from "@/components/ui/dialog";
import { Field, FieldContent, FieldDescription, FieldTitle } from "@/components/ui/field";
import { Progress } from "@/components/ui/progress";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { ApiError, getErrorMessage, postJson } from "@/lib/api";
import { formatBytes } from "@kor-travel/ui/ops";
import { uploadSlotFile, type SlotUploadProgress } from "@/lib/multipart-upload";
import { statusLabel } from "@/lib/status-labels";
import { toast } from "@/lib/toast";
import { cn } from "@/lib/utils";
import {
  isValidYyyymm,
  isResumableSession,
  servingUsageLabels,
  servingUsageNote,
  servingUsageTones,
  sourceFilesPaths,
  sourceRoleLabels,
  suggestYyyymm,
  validationOutcomeLabel,
  validationOutcomeTone,
  type SourceFileCategoryInfo,
  type UploadSessionPreviewValidationResult,
  type UploadSessionStatus
} from "@/lib/source-files";

type WizardStep = 1 | 2 | 3 | 4;

const STEP_LABELS: Record<WizardStep, string> = {
  1: "1. 카테고리 선택",
  2: "2. 기준월 입력",
  3: "3. 파일 업로드 · 사전 점검",
  4: "4. 확인 · 등록"
};

type WizardState = {
  step: WizardStep;
  categoryKey: string | null;
  userYyyymm: string;
  file: File | null;
  progress: SlotUploadProgress | null;
  preview: UploadSessionPreviewValidationResult | null;
  session: UploadSessionStatus | null;
  busy: boolean;
  error: string | null;
  registered: UploadSessionStatus | null;
};

function createInitialState(): WizardState {
  return {
    step: 1,
    categoryKey: null,
    userYyyymm: suggestYyyymm(),
    file: null,
    progress: null,
    preview: null,
    session: null,
    busy: false,
    error: null,
    registered: null
  };
}

function wizardReducer(state: WizardState, patch: Partial<WizardState>): WizardState {
  return { ...state, ...patch };
}

export function UploadWizardDialog({
  categories,
  maxBytesByCategory,
  open,
  onOpenChange,
  onCompleted
}: {
  categories: SourceFileCategoryInfo[];
  maxBytesByCategory: Map<string, number>;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCompleted: () => void;
}) {
  // 닫을 때마다 마법사를 새로 붙인다. 닫기 전에 시작한 일의 잠금이나 늦은 결과가 다음 마법사에 섞이지 않는다.
  const [run, setRun] = useState(0);
  const registeredRun = useRef<number | null>(null);

  function handleOpenChange(next: boolean) {
    if (!next) setRun(run + 1);
    onOpenChange(next);
    if (!next && registeredRun.current === run) onCompleted();
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent aria-label="업로드 마법사" size="lg">
        <DialogHeader>
          <DialogTitle>업로드 마법사</DialogTitle>
          <DialogDescription>
            카테고리 → 기준월 → 파일 업로드(사전 점검) → 확인 순서로 안내합니다.
          </DialogDescription>
        </DialogHeader>
        <UploadWizard
          categories={categories}
          key={run}
          maxBytesByCategory={maxBytesByCategory}
          onClose={() => handleOpenChange(false)}
          onRegistered={() => {
            registeredRun.current = run;
          }}
        />
      </DialogContent>
    </Dialog>
  );
}

function UploadWizard({
  categories,
  maxBytesByCategory,
  onClose,
  onRegistered
}: {
  categories: SourceFileCategoryInfo[];
  maxBytesByCategory: Map<string, number>;
  onClose: () => void;
  onRegistered: () => void;
}) {
  const queryClient = useQueryClient();
  const [state, dispatch] = useReducer(wizardReducer, undefined, createInitialState);
  const {
    step,
    categoryKey,
    userYyyymm,
    file,
    progress,
    preview,
    session,
    busy,
    error,
    registered
  } = state;

  const category = categories.find((item) => item.category === categoryKey) ?? null;
  const yyyymmValid = isValidYyyymm(userYyyymm);
  const maxBytes = categoryKey ? maxBytesByCategory.get(categoryKey) : undefined;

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
    }
  });

  const previewValidate = useMutation({
    mutationFn: (sessionId: string) =>
      postJson<UploadSessionPreviewValidationResult>(
        sourceFilesPaths.previewValidateSession(sessionId),
        {}
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["upload-sessions"] });
    }
  });

  const registerSession = useMutation({
    mutationFn: ({ sessionId, userYyyymm }: { sessionId: string; userYyyymm: string }) =>
      postJson<UploadSessionStatus>(sourceFilesPaths.registerSession(sessionId), {
        confirm_user_yyyymm: userYyyymm
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["upload-sessions"] });
    }
  });

  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  /** 창 안에 실패를 보인다. 그사이 창을 닫았으면 볼 곳이 없으므로 알림으로 띄운다. */
  function fail(title: string, message: string) {
    // 응답만 잃었으면 서버에서는 끝났을 수 있으므로 실제 상태를 다시 읽는다.
    void queryClient.invalidateQueries({ queryKey: ["upload-sessions"] });
    if (mounted.current) dispatch({ busy: false, error: message });
    else toast.error(title, message);
  }

  async function runPreview(sessionId: string, label: string) {
    try {
      const result = await previewValidate.mutateAsync(sessionId);
      if (mounted.current) dispatch({ busy: false, preview: result });
      else if (result.outcome === "failed")
        toast.error(`${label} 사전 점검 실패`, "올린 파일이 점검을 통과하지 못했습니다. 업로드 창을 다시 열어 고친 파일을 올리세요.");
    } catch (err) {
      fail(`${label} 사전 점검 실패`, getErrorMessage(err));
    }
  }

  async function openSession(displayName: string): Promise<UploadSessionStatus> {
    if (session && session.category === categoryKey && session.user_yyyymm === userYyyymm)
      return session;
    try {
      return await createSession.mutateAsync({ category: categoryKey!, userYyyymm, displayName });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        const detail = err.detail ?? err.body;
        const existing =
          detail && typeof detail === "object" && "existing_session" in detail
            ? detail.existing_session
            : null;
        if (existing && typeof existing === "object" && "upload_session_id" in existing) {
          const resumed = existing as UploadSessionStatus;
          if (
            Array.isArray(resumed.file_slots) &&
            resumed.category === categoryKey &&
            resumed.user_yyyymm === userYyyymm &&
            isResumableSession(resumed)
          )
            return resumed;
        }
      }
      throw err;
    }
  }

  async function handleOpenSession() {
    dispatch({ busy: true, error: null });
    try {
      dispatch({ session: await openSession(category!.label), busy: false });
    } catch (err) {
      fail(`${category!.label} 업로드 세션 열기 실패`, getErrorMessage(err));
    }
  }

  async function handleFileSelected(selectedFile: File, slotId?: string) {
    dispatch({ file: selectedFile, error: null, preview: null, progress: null });
    if (!category) return;
    if (maxBytes && selectedFile.size > maxBytes) {
      dispatch({
        error: `파일이 크기 한도 ${formatBytes(maxBytes)}를 초과합니다 — 더 작은 파일을 선택하세요.`
      });
      return;
    }
    dispatch({ busy: true });
    try {
      const newSession = await openSession(selectedFile.name);
      dispatch({ session: newSession });
      const slot = slotId
        ? newSession.file_slots.find((item) => item.slot === slotId)
        : newSession.file_slots[0];
      if (!slot) {
        fail(`${category.label} 업로드 실패: ${selectedFile.name}`, "세션에 업로드 슬롯이 없습니다");
        return;
      }
      // Clear this slot even when the last attempt failed before local state refreshed.
      await postJson(
        `/admin/source-files/upload-sessions/${newSession.upload_session_id}/files/${slot.slot}/replace`,
        {}
      );
      const finished = await uploadSlotFile({
        sessionId: newSession.upload_session_id,
        slotId: slot.slot,
        file: selectedFile,
        partSizeBytes: newSession.part_size_bytes,
        onProgress: (next) => dispatch({ progress: next })
      });
      dispatch({ session: finished });
      if (
        category.group_kind === "multi_part" &&
        !finished.file_slots.every((item) => item.uploaded)
      ) {
        dispatch({ busy: false });
        return;
      }
      await runPreview(newSession.upload_session_id, category.label);
    } catch (err) {
      const message =
        err instanceof ApiError && err.status === 409
          ? "이미 같은 카테고리·기준월의 업로드 세션이 진행 중입니다 — 세션 정보를 확인할 수 없어 재개하지 못했습니다."
          : getErrorMessage(err);
      fail(`${category.label} 업로드 실패: ${selectedFile.name}`, message);
    }
  }

  async function handleRetryPreview() {
    if (!session) return;
    dispatch({ busy: true, error: null });
    await runPreview(session.upload_session_id, category?.label ?? "원천 파일");
  }

  const [handleRegister] = useSingleRun(async () => {
    if (!session) return;
    dispatch({ busy: true, error: null });
    try {
      const result = await registerSession.mutateAsync({
        sessionId: session.upload_session_id,
        userYyyymm: session.user_yyyymm
      });
      dispatch({ busy: false, registered: result });
      onRegistered();
    } catch (err) {
      fail("원천 파일 등록 실패", getErrorMessage(err));
    }
  });

  const controller = {
    categories,
    step,
    categoryKey,
    userYyyymm,
    file,
    progress,
    preview,
    session,
    busy,
    error,
    registered,
    category,
    yyyymmValid,
    maxBytes,
    dispatch,
    previewValidate,
    handleOpenSession,
    handleFileSelected,
    handleRetryPreview,
    handleRegister,
    onClose
  };
  return (
    <>
      <WizardSteps
        current={step - 1}
        steps={[STEP_LABELS[1], STEP_LABELS[2], STEP_LABELS[3], STEP_LABELS[4]]}
      />

      {error ? (
        <Alert role="alert" variant="destructive">
          <XCircle aria-hidden="true" />
          <AlertDescription><ErrorText>{error}</ErrorText></AlertDescription>
        </Alert>
      ) : null}

      {category && step > 1 ? <CategoryImpactSummaryCard category={category} /> : null}

      <UploadWizardStep controller={controller} />
    </>
  );
}

function CategoryPickerStep({
  categories,
  selected,
  onSelect
}: {
  categories: SourceFileCategoryInfo[];
  selected: string | null;
  onSelect: (category: string) => void;
}) {
  return (
    <div className="wizard-category-list" role="listbox" aria-label="업로드할 카테고리 선택">
      {categories.map((item) => (
        <button
          aria-selected={selected === item.category}
          className={cn("wizard-category-option", selected === item.category && "active")}
          key={item.category}
          onClick={() => onSelect(item.category)}
          role="option"
          type="button"
        >
          <FieldContent>
            <FieldTitle>
              {item.label}
              <StatusBadge
                tone={servingUsageTones[item.serving_usage]}
                value={servingUsageLabels[item.serving_usage]}
              />
            </FieldTitle>
            <FieldDescription>
              {sourceRoleLabels[item.role]} · {item.category}
            </FieldDescription>
          </FieldContent>
        </button>
      ))}
    </div>
  );
}

function CategoryImpactSummaryCard({ category }: { category: SourceFileCategoryInfo }) {
  return (
    <div className="wizard-list">
      <div className="wizard-verdict">
        <StatusBadge
          tone={servingUsageTones[category.serving_usage]}
          value={servingUsageLabels[category.serving_usage]}
        />
        <span className="flex items-center gap-1">
          예상 DB 입력 영향
          <HelpTip label={`${category.label} rebuild 영향 도움말`}>
            <p className="m-0">
              구성 역할: {sourceRoleLabels[category.role]} · 그룹 종류: {category.group_kind}
            </p>
          </HelpTip>
        </span>
      </div>
      <p className="wizard-hint m-0">{servingUsageNote(category.category, category.serving_usage)}</p>
      {category.expected_member_kinds.length > 0 ? (
        <p className="form-note m-0">기대 멤버: {category.expected_member_kinds.join(", ")}</p>
      ) : null}
    </div>
  );
}

function SlotFileInputs({ category, session, busy, file, maxBytes, onOpenSession, onFileSelected }: {
  category: SourceFileCategoryInfo;
  session: UploadSessionStatus | null;
  busy: boolean;
  file: File | null;
  maxBytes?: number;
  onOpenSession: () => void;
  onFileSelected: (file: File, slot?: string) => void;
}) {
  if (category.group_kind !== "multi_part") {
    return <FileDropZone disabled={busy} file={file} maxBytes={maxBytes} onFileSelected={onFileSelected} />;
  }
  if (!session) {
    return <AdminButton loading={busy} onClick={onOpenSession} type="button">업로드 세션 열기</AdminButton>;
  }
  return (
    <div className="max-h-[45vh] overflow-y-auto space-y-3">
      <p>{session.uploaded_file_count}/{session.expected_file_count} 파일 업로드 완료</p>
      {session.file_slots.map((slot) => (
        <div key={slot.slot}>
          <p>{slot.part_label ?? slot.slot} · {slot.uploaded ? `완료 (${formatBytes(slot.received_bytes)})` : "업로드 대기"}</p>
          <FileDropZone label={`${slot.part_label ?? slot.slot} 파일 선택`} disabled={busy}
            file={null} maxBytes={maxBytes} onFileSelected={(selected) => onFileSelected(selected, slot.slot)} />
        </div>
      ))}
    </div>
  );
}

function FileDropZone({
  label = "업로드할 파일 선택",
  file,
  maxBytes,
  disabled,
  onFileSelected
}: {
  label?: string;
  file: File | null;
  maxBytes?: number;
  disabled: boolean;
  onFileSelected: (file: File) => void;
}) {
  const [dragOver, setDragOver] = useState(false);
  const oversize = Boolean(file && maxBytes && file.size > maxBytes);

  return (
    <div
      className={cn("upload-dropzone", dragOver && "drag-over", disabled && "disabled")}
      onDragLeave={() => setDragOver(false)}
      onDragOver={(event) => {
        event.preventDefault();
        if (!disabled) setDragOver(true);
      }}
      onDrop={(event) => {
        event.preventDefault();
        setDragOver(false);
        if (disabled) return;
        const dropped = event.dataTransfer.files?.[0];
        if (dropped) onFileSelected(dropped);
      }}
    >
      <label className="upload-dropzone-label">
        <input
          aria-label={label}
          disabled={disabled}
          onChange={(event) => {
            const selected = event.target.files?.[0];
            if (selected) onFileSelected(selected);
          }}
          type="file"
        />
        <Upload aria-hidden="true" />
        {file ? (
          <span>
            {file.name} · {formatBytes(file.size)}
            {maxBytes ? <> (한도 {formatBytes(maxBytes)})</> : null}
          </span>
        ) : (
          <span>파일을 여기로 끌어다 놓거나 클릭해서 선택하세요</span>
        )}
      </label>
      {oversize ? (
        <p className="form-note warn">파일이 크기 한도 {maxBytes ? formatBytes(maxBytes) : ""}를 초과합니다.</p>
      ) : null}
    </div>
  );
}

function UploadProgressBar({ progress }: { progress: SlotUploadProgress }) {
  const pct =
    progress.totalBytes > 0
      ? Math.min(100, Math.round((progress.uploadedBytes / progress.totalBytes) * 100))
      : 0;
  return (
    <div className="progress-line">
      <div className="progress-label">
        <strong>{progress.slot}</strong>
        <span>
          {progress.state === "done"
            ? "업로드 완료 · 사전 점검 준비"
            : progress.state === "error"
              ? "업로드 실패"
              : `${pct}% · 파트 ${progress.partsDone}/${progress.partsTotal}`}
        </span>
      </div>
      <Progress value={progress.state === "done" ? 100 : pct} />
    </div>
  );
}

function ValidationPreviewResult({ preview }: { preview: UploadSessionPreviewValidationResult }) {
  return (
    <div className="wizard-preview">
      <div className="wizard-verdict">
        <StatusBadge tone={validationOutcomeTone(preview.outcome)} value={validationOutcomeLabel(preview.outcome)} />
        <span>구조/멤버/기준월 사전 점검 결과</span>
      </div>
      {preview.parts.map((part) => (
        <div
          className={part.outcome !== "passed" ? "wizard-list warn" : "wizard-list"}
          key={part.part_key}
        >
          <div className="wizard-verdict">
            <strong>{part.part_key}</strong>
            <StatusBadge tone={validationOutcomeTone(part.outcome)} value={validationOutcomeLabel(part.outcome)} />
          </div>
          {part.reasons.length > 0 ? (
            <ul>
              {part.reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          ) : null}
          {part.warnings.length > 0 ? (
            <ul>
              {part.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          ) : null}
        </div>
      ))}
    </div>
  );
}

type UploadWizardController = WizardState & {
  categories: SourceFileCategoryInfo[];
  category: SourceFileCategoryInfo | null;
  yyyymmValid: boolean;
  maxBytes: number | undefined;
  dispatch: (patch: Partial<WizardState>) => void;
  previewValidate: { isPending: boolean };
  handleOpenSession: () => Promise<void>;
  handleFileSelected: (file: File, slotId?: string) => Promise<void>;
  handleRetryPreview: () => Promise<void>;
  handleRegister: () => Promise<void>;
  onClose: () => void;
};

function UploadWizardStep({ controller }: { controller: UploadWizardController }) {
  if (controller.step === 1) return <UploadCategoryStep controller={controller} />;
  if (!controller.category) return null;
  if (controller.step === 2) return <UploadMonthStep controller={controller} />;
  if (controller.step === 3) return <UploadPreviewStep controller={controller} />;
  if (controller.step === 4 && controller.session)
    return <UploadRegisterStep controller={controller} />;
  return null;
}

function UploadCategoryStep({ controller }: { controller: UploadWizardController }) {
  const { categories, categoryKey, dispatch } = controller;
  return (
    <CategoryPickerStep
      categories={categories}
      onSelect={(key) =>
        dispatch({
          categoryKey: key,
          step: 2,
          session: null,
          preview: null,
          file: null,
          progress: null,
          error: null
        })
      }
      selected={categoryKey}
    />
  );
}

function UploadMonthStep({ controller }: { controller: UploadWizardController }) {
  const { userYyyymm, category, yyyymmValid, dispatch } = controller;
  if (!category) return null;
  return (
    <div className="wizard-preview">
      <Field>
        <YyyymmField
          id="upload-wizard-yyyymm"
          onChange={(value) =>
            dispatch({ userYyyymm: value, session: null, preview: null, file: null, progress: null, error: null })
          }
          value={userYyyymm}
          help={
            <>
              API 필드 <code>user_yyyymm</code> — {category.label}의 기준 년월입니다.
            </>
          }
        />
      </Field>
      <div className="button-row">
        <Button onClick={() => dispatch({ step: 1 })} type="button" variant="outline">
          이전
        </Button>
        <Button disabled={!yyyymmValid} onClick={() => dispatch({ step: 3 })} type="button">
          다음
        </Button>
      </div>
    </div>
  );
}

function UploadPreviewStep({ controller }: { controller: UploadWizardController }) {
  const {
    file,
    progress,
    preview,
    session,
    busy,
    error,
    category,
    maxBytes,
    dispatch,
    previewValidate,
    handleOpenSession,
    handleFileSelected,
    handleRetryPreview
  } = controller;
  if (!category) return null;
  return (
    <div className="wizard-preview">
      <SlotFileInputs
        category={category}
        session={session}
        busy={busy}
        file={file}
        maxBytes={maxBytes}
        onOpenSession={() => void handleOpenSession()}
        onFileSelected={(selected, slot) => void handleFileSelected(selected, slot)}
      />
      {progress ? <UploadProgressBar progress={progress} /> : null}
      {previewValidate.isPending ? (
        <p className="form-note">구조/멤버/기준월 사전 점검 중…</p>
      ) : null}
      {preview ? <ValidationPreviewResult preview={preview} /> : null}
      {session &&
      !preview &&
      !busy &&
      (error || session.file_slots.every((slot) => slot.uploaded)) ? (
        <div className="button-row">
          <Button onClick={() => void handleRetryPreview()} type="button" variant="outline">
            사전 점검 다시 시도
          </Button>
        </div>
      ) : null}
      <div className="button-row">
        <Button onClick={() => dispatch({ step: 2 })} type="button" variant="outline">
          이전
        </Button>
        <Button
          disabled={!preview || preview.outcome === "failed"}
          onClick={() => dispatch({ step: 4 })}
          type="button"
          {...pendingProps(busy)}
        >
          다음
        </Button>
      </div>
    </div>
  );
}

function UploadRegisterStep({ controller }: { controller: UploadWizardController }) {
  const {
    busy,
    userYyyymm,
    preview,
    session,
    registered,
    category,
    dispatch,
    handleRegister,
    onClose
  } = controller;
  if (!category || !session) return null;
  return (
    <div className="wizard-confirm">
      {registered ? (
        <div className="wizard-done">
          <p>
            <CheckCircle2 size={16} /> 업로드가 등록됐습니다 — {statusLabel(registered.state)}
          </p>
          <Button onClick={onClose} type="button">
            닫기
          </Button>
        </div>
      ) : (
        <>
          <p className="wizard-hint">
            {category.label} · {userYyyymm} · {session.expected_file_count}개 파일을 등록합니다.
            등록 후에도 활성 매칭 세트에 포함되기 전까지는 서빙에 반영되지 않습니다.
          </p>
          {preview && preview.outcome !== "passed" ? (
            <Alert role="alert" variant="warning">
              <AlertTriangle aria-hidden="true" />
              <AlertDescription>
                사전 점검 결과가 {validationOutcomeLabel(preview.outcome)}입니다 — 그래도 등록을
                진행할 수 있으나, 위 사전 점검 사유를 먼저 확인하세요.
              </AlertDescription>
            </Alert>
          ) : null}
          <div className="button-row">
            <Button onClick={() => dispatch({ step: 3 })} type="button" variant="outline">
              이전
            </Button>
            <AdminButton loading={busy} onClick={() => void handleRegister()} type="button">
              등록
            </AdminButton>
          </div>
        </>
      )}
    </div>
  );
}
