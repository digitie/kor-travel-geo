"use client";

import { ErrorText } from "@kor-travel/ui/request-id-note";
import { AlertTriangle, CheckCircle2, RotateCcw, XCircle } from "lucide-react";
import { useCallback, useEffect, useId, useReducer, useRef, useState } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Panel } from "@/components/ui/Panel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { HelpTip } from "@/components/admin/shared/HelpTip";
import { IssueList } from "@kor-travel/ui/issue-list";
import { JsonDetails } from "@/components/admin/shared/JsonDetails";
import { KeyValueGrid } from "@/components/admin/shared/KeyValueGrid";
import { TypedConfirmField } from "@kor-travel/ui/typed-confirm-field";
import { DbLifecycleNotice } from "@/components/admin/backups/DbLifecycleNotice";
import { nestedRecord, textValue } from "@/components/admin/backups/manifest-utils";
import {
  type DbLifecycleCapabilities,
  MaintenanceWindow,
  type OpsArtifact,
  RestoreHotSwapPlan,
  RestoreHotSwapResult,
  RestoreHotSwapRollbackResult,
  RestoreSourceVerificationResult,
  getErrorMessage,
  postJson,
  requestJson
} from "@/lib/api";
import { dbLifecycleBlocked } from "@/lib/backup-workflow";
import { toast } from "@/lib/toast";

type HotSwapState = {
  restoreDatabase: string;
  previousAlias: string;
  reason: string;
  plan: RestoreHotSwapPlan | null;
  windowOpened: MaintenanceWindow | null;
  execConfirmation: string;
  rollbackConfirmation: string;
  result: RestoreHotSwapResult | null;
  sourceVerify: RestoreSourceVerificationResult | null;
  rollbackResult: RestoreHotSwapRollbackResult | null;
  busy: string | null;
  error: string | null;
};

const INITIAL_HOTSWAP_STATE: HotSwapState = {
  restoreDatabase: "",
  previousAlias: "",
  reason: "restore hot-swap",
  plan: null,
  windowOpened: null,
  execConfirmation: "",
  rollbackConfirmation: "",
  result: null,
  sourceVerify: null,
  rollbackResult: null,
  busy: null,
  error: null
};

function hotSwapReducer(state: HotSwapState, patch: Partial<HotSwapState>): HotSwapState {
  return { ...state, ...patch };
}

export function HotSwapTab({
  lifecycle
}: {
  /** T-312: 공용 DB instance처럼 ALTER DATABASE RENAME을 못 하면 계획·실행·되돌리기를 막는다. */
  lifecycle?: DbLifecycleCapabilities | null;
}) {
  const [state, dispatchState] = useReducer(hotSwapReducer, INITIAL_HOTSWAP_STATE);
  const {
    restoreDatabase,
    previousAlias,
    reason,
    plan,
    windowOpened,
    execConfirmation,
    rollbackConfirmation
  } = state;
  // 복원 이력(db_restore_log)의 target_database들 — restore_database datalist 자동 완성.
  const [restoreDbOptions, setRestoreDbOptions] = useState<string[]>([]);
  const restoreDbListId = useId();

  useEffect(() => {
    let cancelled = false;
    async function loadRestoreHistory() {
      try {
        const artifacts = await requestJson<OpsArtifact[]>(
          "/admin/ops/artifacts?artifact_type=db_restore_log&limit=20"
        );
        if (cancelled || !Array.isArray(artifacts)) return;
        const names = new Set<string>();
        for (const artifact of artifacts) {
          const direct = textValue(artifact.manifest?.["target_database"]);
          const fromReconcile = textValue(
            nestedRecord(artifact.manifest, "row_count_verification")?.["target_database"]
          );
          if (direct) names.add(direct);
          if (fromReconcile) names.add(fromReconcile);
        }
        setRestoreDbOptions([...names]);
      } catch {
        // datalist는 입력 보조일 뿐 — 실패해도 조용히 자유 입력으로 진행한다.
      }
    }
    void loadRestoreHistory();
    return () => {
      cancelled = true;
    };
  }, []);

  // 되돌리기 어려운 일이라, 화면이 다시 그려지기 전에 온 두 번째 누르기도 막는다.
  const runningRef = useRef(false);
  const run = useCallback(async (label: string, fn: () => Promise<void>) => {
    if (runningRef.current) return;
    runningRef.current = true;
    dispatchState({ busy: label, error: null });
    try {
      await fn();
    } catch (err) {
      const message = getErrorMessage(err);
      dispatchState({ error: message });
      toast.error(`${label} 실패`, message);
    } finally {
      runningRef.current = false;
      dispatchState({ busy: null });
    }
  }, []);

  const buildPlan = () =>
    run("계획 만들기", async () => {
      const next = await postJson<RestoreHotSwapPlan>("/restores/hot-swap-plan", {
        restore_database: restoreDatabase,
        previous_alias: previousAlias || undefined
      });
      dispatchState({ plan: next, windowOpened: null, result: null, rollbackResult: null });
    });

  const openWindow = () =>
    run("유지보수 윈도우 열기", async () => {
      if (!plan) return;
      const win = await postJson<MaintenanceWindow>("/ops/maintenance-windows", {
        kind: "restore",
        reason,
        confirmation: plan.typed_confirmation
      });
      dispatchState({ windowOpened: win });
    });

  const execute = () =>
    run("DB 교체 실행", async () => {
      if (!plan) return;
      const next = await postJson<RestoreHotSwapResult>("/restores/hot-swap", {
        restore_database: plan.restore_database,
        typed_confirmation: execConfirmation,
        previous_alias: plan.previous_alias
      });
      dispatchState({ result: next });
      if (!next.swapped) {
        toast.error(next.rolled_back ? "DB 교체 실패 — 자동으로 되돌림" : "DB 교체 실패");
      }
    });

  const verifySource = () =>
    run("원천 재검증", async () => {
      const next = await postJson<RestoreSourceVerificationResult>(
        "/restores/hot-swap-source-verify",
        {}
      );
      dispatchState({ sourceVerify: next });
    });

  const rollback = () =>
    run("되돌리기 실행", async () => {
      if (!plan) return;
      const next = await postJson<RestoreHotSwapRollbackResult>("/restores/hot-swap-rollback", {
        previous_alias: plan.previous_alias,
        restore_database: plan.restore_database,
        rollback_confirmation: rollbackConfirmation
      });
      dispatchState({ rollbackResult: next });
      if (next.rolled_back) {
        toast.success("되돌리기 완료");
      } else {
        toast.error("되돌리기 실패");
      }
    });

  const blocked = dbLifecycleBlocked(lifecycle);
  const execReady =
    !blocked &&
    Boolean(plan?.can_execute) &&
    Boolean(windowOpened) &&
    plan?.typed_confirmation === execConfirmation;
  const rollbackReady = !blocked && plan?.rollback_confirmation === rollbackConfirmation;

  return (
    <HotSwapLayout
      blocked={blocked}
      execReady={execReady}
      lifecycle={lifecycle}
      onBuildPlan={buildPlan}
      onExecute={execute}
      onOpenWindow={openWindow}
      onRollback={rollback}
      onStateChange={dispatchState}
      onVerifySource={verifySource}
      restoreDbListId={restoreDbListId}
      restoreDbOptions={restoreDbOptions}
      rollbackReady={rollbackReady}
      state={state}
    />
  );
}

type HotSwapLayoutProps = {
  blocked: boolean;
  execReady: boolean;
  lifecycle?: DbLifecycleCapabilities | null;
  onBuildPlan: () => Promise<void>;
  onExecute: () => Promise<void>;
  onOpenWindow: () => Promise<void>;
  onRollback: () => Promise<void>;
  onStateChange: (patch: Partial<HotSwapState>) => void;
  onVerifySource: () => Promise<void>;
  restoreDbListId: string;
  restoreDbOptions: string[];
  rollbackReady: boolean;
  state: HotSwapState;
};

function HotSwapLayout(props: HotSwapLayoutProps) {
  return (
    <div className="grid two">
      <HotSwapPlanPanel {...props} />
      <div className="hotswap-side">
        <HotSwapMaintenancePanel {...props} />
        <HotSwapExecutePanel {...props} />
        <HotSwapRecoveryPanel {...props} />
      </div>
    </div>
  );
}

function HotSwapPlanPanel(props: HotSwapLayoutProps) {
  const { blocked, lifecycle, onBuildPlan, onStateChange, restoreDbListId, restoreDbOptions } =
    props;
  const { restoreDatabase, previousAlias, plan, busy, error } = props.state;
  return (
    <Panel
      title="1 · DB 교체 계획"
      description={
        <>
          지금 서비스하는 DB를 바로 교체하는 위험한 작업입니다.
          <HelpTip label="DB 교체 도움말">
            <code>ALTER DATABASE RENAME</code>으로 지금 서비스하는 DB의 이름을 바꿔 교체합니다. 계획 만들기,
            유지보수 윈도우 열기, 확인 문구 입력을 차례로 마쳐야 실행할 수 있습니다.
          </HelpTip>
        </>
      }
    >
      <DbLifecycleNotice capabilities={lifecycle} feature="DB 교체" />
      {error ? (
        <Alert role="alert" variant="destructive">
          <XCircle aria-hidden="true" />
          <AlertDescription><ErrorText>{error}</ErrorText></AlertDescription>
        </Alert>
      ) : null}
      <div className="form-grid">
        <Field>
          <span className="flex items-center gap-1">
            <FieldLabel htmlFor="hs-restore">복원된 DB 이름</FieldLabel>
            <HelpTip label="복원된 DB 이름 도움말">
              API 필드 <code>restore_database</code> — [복원] 위저드로 만든 DB 이름. 최근 복원
              이력에서 자동 완성됩니다.
            </HelpTip>
          </span>
          <Input
            id="hs-restore"
            list={restoreDbListId}
            onChange={(e) => onStateChange({ restoreDatabase: e.target.value })}
            value={restoreDatabase}
          />
          <datalist id={restoreDbListId}>
            {restoreDbOptions.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </datalist>
        </Field>
        <Field>
          <span className="flex items-center gap-1">
            <FieldLabel htmlFor="hs-prev">이전 DB 별칭</FieldLabel>
            <HelpTip label="이전 DB 별칭 도움말">
              API 필드 <code>previous_alias</code> — 교체 전 운영 DB에 붙일 별칭 (선택).
            </HelpTip>
          </span>
          <Input
            id="hs-prev"
            onChange={(e) => onStateChange({ previousAlias: e.target.value })}
            placeholder="비우면 자동 생성"
            value={previousAlias}
          />
        </Field>
        <div className="button-row">
          <AdminButton
            disabled={blocked || !restoreDatabase || busy !== null}
            loading={busy === "계획 만들기"}
            onClick={onBuildPlan}
            type="button"
          >
            계획 만들기
          </AdminButton>
        </div>
      </div>
      {plan ? (
        <div className="hotswap-plan">
          <KeyValueGrid
            items={[
              { label: "현재 DB", value: plan.current_database },
              { label: "복원 DB", value: plan.restore_database },
              { label: "이전 DB 별칭", value: plan.previous_alias },
              {
                label: "실행 가능",
                value: (
                  <StatusBadge
                    tone={plan.can_execute ? "ok" : "error"}
                    value={plan.can_execute ? "가능" : "불가"}
                  />
                )
              }
            ]}
          />
          {!plan.can_execute && plan.blockers && plan.blockers.length > 0 ? (
            <IssueList items={plan.blockers} title="막는 문제" tone="error" />
          ) : null}
          {plan.steps && plan.steps.length > 0 ? (
            <ol className="hotswap-steps">
              {plan.steps.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ol>
          ) : null}
        </div>
      ) : null}
    </Panel>
  );
}

function HotSwapMaintenancePanel(props: HotSwapLayoutProps) {
  const { blocked, onOpenWindow, onStateChange } = props;
  const { reason, plan, windowOpened, busy } = props.state;
  return (
    <Panel title="2 · 유지보수 윈도우">
      {plan ? (
        <div className="form-grid">
          <Field>
            <span className="flex items-center gap-1">
              <FieldLabel htmlFor="hs-reason">사유</FieldLabel>
              <HelpTip label="사유 도움말">
                API 필드 <code>reason</code> — 유지보수 윈도우의 감사 기록에 남습니다.
              </HelpTip>
            </span>
            <Input
              id="hs-reason"
              onChange={(e) => onStateChange({ reason: e.target.value })}
              value={reason}
            />
          </Field>
          <AdminButton
            disabled={blocked || !plan.can_execute || busy !== null}
            loading={busy === "유지보수 윈도우 열기"}
            onClick={onOpenWindow}
            type="button"
          >
            유지보수 윈도우 열기
          </AdminButton>
          {windowOpened ? (
            <p className="wizard-hint">
              <CheckCircle2 size={14} /> 윈도우 {windowOpened.maintenance_window_id} ·{" "}
              <StatusBadge value={windowOpened.state} />
            </p>
          ) : null}
        </div>
      ) : (
        <p className="wizard-hint">먼저 계획을 만드세요.</p>
      )}
    </Panel>
  );
}

function smokeLabel(ok: boolean | null | undefined): string {
  if (ok == null) return "하지 않음";
  return ok ? "정상" : "실패";
}

function HotSwapExecutePanel(props: HotSwapLayoutProps) {
  const { execReady, onExecute, onStateChange } = props;
  const { plan, windowOpened, execConfirmation, result, busy } = props.state;
  return (
    <Panel title="3 · 실행 (위험)">
      {plan ? (
        <div className="form-grid">
          <TypedConfirmField
            heading="실행 확인"
            label="실행 확인 문구"
            onChange={(value) => onStateChange({ execConfirmation: value })}
            phrase={plan.typed_confirmation}
            value={execConfirmation}
          />
          <AdminButton
            disabled={!execReady || busy !== null}
            loading={busy === "DB 교체 실행"}
            onClick={onExecute}
            type="button"
            variant="destructive"
          >
            <AlertTriangle aria-hidden="true" size={15} /> DB 교체 실행
          </AdminButton>
          {!windowOpened ? (
            <small className="wizard-hint">먼저 유지보수 윈도우를 여세요.</small>
          ) : null}
          {result ? (
            <div className="wizard-done">
              <p>
                {result.swapped ? (
                  <StatusBadge tone="ok" value="교체 완료" />
                ) : result.rolled_back ? (
                  <StatusBadge tone="warn" value="자동으로 되돌림" />
                ) : (
                  <StatusBadge tone="error" value="실패" />
                )}{" "}
                교체 뒤 동작 확인: {smokeLabel(result.smoke_ok)}
              </p>
              <JsonDetails value={result} />
            </div>
          ) : null}
        </div>
      ) : (
        <p className="wizard-hint">먼저 계획을 만들고 유지보수 윈도우를 여세요.</p>
      )}
    </Panel>
  );
}

function HotSwapRecoveryPanel(props: HotSwapLayoutProps) {
  const { onRollback, onStateChange, onVerifySource, rollbackReady } = props;
  const { plan, rollbackConfirmation, sourceVerify, rollbackResult, busy } = props.state;
  return (
    <Panel title="4 · 원천 재검증과 되돌리기">
      <div className="form-grid">
        <AdminButton
          disabled={busy !== null}
          loading={busy === "원천 재검증"}
          onClick={onVerifySource}
          type="button"
          variant="outline"
        >
          원천 재검증
        </AdminButton>
        {sourceVerify ? (
          <p className="wizard-hint">
            {sourceVerify.reconstruct_unavailable ? (
              <StatusBadge tone="error" value="재구성 불가" />
            ) : (
              <StatusBadge tone="ok" value="검증됨" />
            )}{" "}
            불일치 {sourceVerify.mismatch_count}건
          </p>
        ) : null}
        {plan ? (
          <>
            <TypedConfirmField
              heading="되돌리기 확인"
              label="되돌리기 확인 문구"
              onChange={(value) => onStateChange({ rollbackConfirmation: value })}
              phrase={plan.rollback_confirmation}
              value={rollbackConfirmation}
            />
            <AdminButton
              disabled={!rollbackReady || busy !== null}
              loading={busy === "되돌리기 실행"}
              onClick={onRollback}
              type="button"
              variant="outline"
            >
              <RotateCcw aria-hidden="true" size={15} /> 되돌리기 실행
            </AdminButton>
            {rollbackResult ? <JsonDetails value={rollbackResult} /> : null}
          </>
        ) : null}
      </div>
    </Panel>
  );
}
