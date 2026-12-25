"use client";

import { SettingsLoadError } from "@/components/admin/shared/SettingsLoadError";
import { ErrorText } from "@kor-travel/ui/request-id-note";
import { createFormFields } from "@kor-travel/ui/shared-fields";
import {
  AuthEventSection,
  SettingsBoundary,
  useSettingsQuery,
  SecretField,
  SettingsSection,
  SettingsWorkspace,
  type AuthEventRow,
  type SettingsNotice
} from "@kor-travel/ui/settings";
import { Eye, EyeOff, RotateCcw, Save } from "lucide-react";
import { FormEvent, Fragment, useEffect, useState } from "react";
import { ExternalKeysSection } from "@/components/admin/ExternalKeysSection";
import { ProviderKeysSection } from "@/components/admin/ProviderKeysSection";
import { HelpTip } from "@/components/admin/shared/HelpTip";
import { RetentionDaysField } from "@kor-travel/ui/storage";
import { RefreshButton } from "@kor-travel/ui/refresh-button";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  AuditEvent,
  RustfsConnectionCheck,
  RustfsStorageConfig,
  RustfsStorageConfigPatch,
  getErrorMessage,
  patchJson,
  postJson,
  requestJson
} from "@/lib/api";
import { useIsAdmin } from "@/lib/admin-runtime";
import { httpUrlSchema, s3BucketSchema } from "@/lib/schemas";
import { toast } from "@/lib/toast";
import { useVWorldApiKey } from "@/lib/vworld-key";

const sourceLabels = {
  browser: "현재 탭 입력값",
  empty: "미설정",
  env: ".env 기본값",
  loading: "확인 중"
};

const RUSTFS_FORM_ID = "rustfs-config-form";

/**
 * 관리 화면 "설정". 로그인 기록·RustFS 비밀값은 공용 설정 구역(`@kor-travel/ui/settings`)을 쓰고,
 * 저장·전송은 이 파일의 어댑터가 맡는다. VWorld 지도 키는 서버에 저장하지 않는 현재 탭 전용 값이라
 * Geo 고유 폼을 `SettingsSection` 안에 둔다.
 */
export function SettingsPanel() {
  const { apiKey, envApiKey, loading, resetApiKey, saveApiKey, source } = useVWorldApiKey();
  const [rustfsConfig, setRustfsConfig] = useState<RustfsStorageConfig | null>(null);
  const [rustfsDraft, setRustfsDraft] = useState<RustfsDraft | null>(null);
  const [rustfsBusy, setRustfsBusy] = useState<"save" | "check" | null>(null);
  const [rustfsLoadError, setRustfsLoadError] = useState<string | null>(null);
  const [rustfsNotice, setRustfsNotice] = useState<SettingsNotice | null>(null);
  const isAdmin = useIsAdmin();
  const effectiveRustfsDraft = rustfsDraft ?? rustfsConfigToDraft(rustfsConfig);

  useEffect(() => {
    async function loadRustfsConfig() {
      try {
        const config = await requestJson<RustfsStorageConfig>("/admin/storage/rustfs/config");
        setRustfsConfig(config);
        setRustfsDraft(rustfsConfigToDraft(config));
      } catch (error) {
        setRustfsLoadError(getErrorMessage(error));
      }
    }
    void loadRustfsConfig();
  }, []);

  async function saveRustfsConfig() {
    if (!effectiveRustfsDraft) return;
    setRustfsBusy("save");
    setRustfsNotice(null);
    try {
      const patch: RustfsStorageConfigPatch = {
        enabled: effectiveRustfsDraft.enabled,
        endpoint_url: effectiveRustfsDraft.endpointUrl,
        bucket: effectiveRustfsDraft.bucket,
        prefix: effectiveRustfsDraft.prefix,
        region: effectiveRustfsDraft.region,
        force_path_style: true,
        retention_days: effectiveRustfsDraft.retentionDays ?? 0
      };
      if (effectiveRustfsDraft.accessKey.trim()) {
        patch.access_key = effectiveRustfsDraft.accessKey.trim();
      }
      if (effectiveRustfsDraft.secretKey.trim()) {
        patch.secret_key = effectiveRustfsDraft.secretKey.trim();
      }
      const config = await patchJson<RustfsStorageConfig>("/admin/storage/rustfs/config", patch);
      setRustfsConfig(config);
      setRustfsDraft(rustfsConfigToDraft(config));
      setRustfsNotice({ tone: "success", message: "RustFS 설정을 저장했습니다." });
    } catch (error) {
      const message = getErrorMessage(error);
      setRustfsNotice({ tone: "error", message: <ErrorText>{message}</ErrorText> });
      toast.error("RustFS 설정 저장 실패", message);
    } finally {
      setRustfsBusy(null);
    }
  }

  async function checkRustfsConfig() {
    setRustfsBusy("check");
    setRustfsNotice(null);
    try {
      const result = await postJson<RustfsConnectionCheck>("/admin/storage/rustfs/check", {});
      setRustfsNotice({
        tone: result.ok ? "success" : "error",
        message: result.ok ? result.message ?? "연결되었습니다." : result.message ?? "연결 실패"
      });
    } catch (error) {
      setRustfsNotice({ tone: "error", message: <ErrorText>{getErrorMessage(error)}</ErrorText> });
    } finally {
      setRustfsBusy(null);
    }
  }

  return (
    <SettingsWorkspace sections={{
      providers: (
        <>
          <ProviderKeysSection />
          <SettingsSection
            title="VWorld 인증키"
            description="지도 타일에 쓰는 키입니다. 여기서 저장한 값은 서버에 보내지 않고 현재 탭에서만 우선 적용됩니다."
          >
            {loading ? (
              <div aria-busy="true" className="form-grid">
                <Skeleton className="h-11 w-full" />
                <Skeleton className="h-11 w-44" />
              </div>
            ) : (
              <VWorldKeyForm
                apiKey={apiKey}
                resetApiKey={resetApiKey}
                saveApiKey={saveApiKey}
              />
            )}
          </SettingsSection>
          <SettingsSection title="현재 적용 상태">
            <div className="settings-status">
              <div>
                <span>적용 출처</span>
                <strong>{sourceLabels[source]}</strong>
              </div>
              <div>
                <span>.env 기본값</span>
                <strong>{envApiKey ? "설정됨" : "없음"}</strong>
              </div>
              <div>
                <span>지도 렌더링</span>
                <strong>{apiKey ? "VWorld WMTS 사용" : "좌표 프리뷰 fallback"}</strong>
              </div>
            </div>
          </SettingsSection>
        </>
      ),
      storage: (
        <SettingsSection
          title="RustFS 저장소"
          description="원천 파일 업로드 저장소입니다. 비밀 키는 저장된 값을 보여 주지 않으며, 비워 두면 기존 값을 유지합니다."
          save={
            effectiveRustfsDraft && isAdmin
              ? {
                  onSave: () => undefined,
                  formId: RUSTFS_FORM_ID,
                  pending: rustfsBusy === "save",
                  disabled: rustfsBusy === "check",
                  notice: rustfsNotice
                }
              : undefined
          }
        >
          {effectiveRustfsDraft ? (
            <RustfsConfigForm
              busy={rustfsBusy}
              config={rustfsConfig}
              draft={effectiveRustfsDraft}
              onCheck={checkRustfsConfig}
              onDraftChange={setRustfsDraft}
              onSubmit={saveRustfsConfig}
              readOnly={!isAdmin}
            />
          ) : rustfsLoadError ? (
            <Alert role="alert" variant="destructive">
              <AlertDescription><ErrorText>{rustfsLoadError}</ErrorText></AlertDescription>
            </Alert>
          ) : (
            <div aria-busy="true" className="form-grid">
              <Skeleton className="h-11 w-full" />
              <Skeleton className="h-11 w-full" />
              <Skeleton className="h-11 w-44" />
            </div>
          )}
        </SettingsSection>
      ),
      credentials: <ExternalKeysSection />
    }} />
  );
}

type RustfsDraft = {
  enabled: boolean;
  endpointUrl: string;
  bucket: string;
  prefix: string;
  region: string;
  retentionDays: number | null;
  accessKey: string;
  secretKey: string;
};

function loginEventToRow(event: AuditEvent): AuthEventRow {
  const payload = event.payload_redacted ?? {};
  const username = typeof payload.attempted_username === "string" ? payload.attempted_username : null;
  const reason = typeof payload.reason === "string" ? payload.reason : event.error_code ?? null;
  const ip = event.client_ip_hash ? `ip:${event.client_ip_hash.slice(0, 10)}` : "ip:-";
  const ua = event.user_agent_hash ? `ua:${event.user_agent_hash.slice(0, 10)}` : "ua:-";
  return {
    id: event.audit_event_id,
    at: event.occurred_at,
    type: event.action === "admin_auth.logout" ? "logout" : "login",
    // 감사 기록의 거부(denied)·실패(failed)는 공용 표에서 모두 실패다.
    outcome: event.outcome === "succeeded" ? "success" : "failure",
    username,
    reason,
    client: `${ip} · ${ua}`
  };
}

/** 로그인·로그아웃 감사 기록을 함께 읽어 최신 50건을 공용 로그인 기록 표로 보인다. */
export function LoginHistorySection({ sessionKey }: { sessionKey: string }) {
  const history = useSettingsQuery({
    sessionKey,
    queryKey: "login-history",
    read: async signal => {
      const [logins, logouts] = await Promise.all([
        requestJson<AuditEvent[]>("/admin/ops/audit-events?limit=50&action=admin_auth.login", { signal }),
        requestJson<AuditEvent[]>("/admin/ops/audit-events?limit=50&action=admin_auth.logout", { signal })
      ]);
      const rows = [...logins, ...logouts]
        .sort((left, right) => Date.parse(right.occurred_at) - Date.parse(left.occurred_at))
        .slice(0, 50)
        .map(loginEventToRow);
      return { sessionKey, rows };
    }
  });
  return (
    <SettingsBoundary sessionKey={sessionKey} state={history.state} onRetry={history.retry}
      loadingMessage="로그인 기록을 불러오는 중입니다."
      errorFallback={<SettingsLoadError error={history.error} message="로그인 기록을 불러오지 못했습니다." onRetry={history.retry} retryLabel="다시 시도" />}>
      <AuthEventSection
        sessionKey={sessionKey}
        rowsSessionKey={history.data?.sessionKey ?? null}
        title="로그인 기록"
        description="관리 화면 로그인·로그아웃 기록 최근 50건입니다. 접속지는 해시 앞자리만 보입니다."
        actions={<RefreshButton busy={history.loading} onClick={history.refresh} />}
        rows={history.data?.rows}
      />
    </SettingsBoundary>
  );
}

function VWorldKeyForm({
  apiKey,
  resetApiKey,
  saveApiKey
}: {
  apiKey: string;
  resetApiKey: () => void;
  saveApiKey: (value: string) => void;
}) {
  const [draftValue, setDraftValue] = useState<string | null>(null);
  const [revealed, setRevealed] = useState(false);
  const [saved, setSaved] = useState(false);
  const value = draftValue ?? apiKey;

  function submit(event: FormEvent) {
    event.preventDefault();
    const nextValue = draftValue ?? apiKey;
    saveApiKey(nextValue);
    setDraftValue(null);
    setSaved(true);
  }

  return (
    <form className="form-grid" method="post" onSubmit={submit}>
      <Field>
        {/* HelpTip은 label 밖 형제 — label 내부 버튼은 RTL getByLabelText 다중 매치를 만든다. */}
        <span className="flex items-center gap-1">
          <FieldLabel htmlFor="vworld-api-key">VWorld 인증키</FieldLabel>
          <HelpTip label="VWorld 인증키 도움말">
            서버 환경변수 <code>KTG_VWORLD_API_KEY</code>(또는{" "}
            <code>NEXT_PUBLIC_VWORLD_API_KEY</code>) 값이 .env 기본값으로 쓰입니다. 여기서
            저장한 값은 현재 탭에서만 우선 적용됩니다.
          </HelpTip>
        </span>
        <span className="flex items-center gap-2">
          <Input
            autoComplete="off"
            id="vworld-api-key"
            placeholder="VWorld WMTS 인증키"
            type={revealed ? "text" : "password"}
            value={value}
            onChange={(event) => {
              setSaved(false);
              setDraftValue(event.target.value);
            }}
          />
          <Button
            aria-label={revealed ? "키 숨기기" : "키 표시"}
            aria-pressed={revealed}
            size="icon-sm"
            type="button"
            variant="outline"
            onClick={() => setRevealed((current) => !current)}
          >
            {revealed ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
          </Button>
        </span>
      </Field>
      <div className="button-row">
        <Button type="submit">
          <Save aria-hidden="true" />
          저장
        </Button>
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            resetApiKey();
            setDraftValue(null);
            setSaved(true);
          }}
        >
          <RotateCcw aria-hidden="true" />
          기본값
        </Button>
      </div>
      {saved ? (
        <p className="form-note" role="status">
          지도 설정을 저장했습니다.
        </p>
      ) : null}
    </form>
  );
}

type RustfsDraftErrors = Partial<Record<"endpointUrl" | "bucket", string>>;

function validateRustfsDraft(draft: RustfsDraft): RustfsDraftErrors {
  if (!draft.enabled) return {};
  const errors: RustfsDraftErrors = {};
  const endpointResult = httpUrlSchema.safeParse(draft.endpointUrl);
  if (!endpointResult.success) {
    errors.endpointUrl = endpointResult.error.issues[0]?.message;
  }
  const bucketResult = s3BucketSchema.safeParse(draft.bucket);
  if (!bucketResult.success) {
    errors.bucket = bucketResult.error.issues[0]?.message;
  }
  return errors;
}

const { FormField } = createFormFields<number>({ Input, HelpTip, FieldMessage: Fragment });

/** 저장 버튼과 결과 안내는 `SettingsSection` 저장 막대(`form={RUSTFS_FORM_ID}`)가 맡는다. */
function RustfsConfigForm({
  busy,
  config,
  draft,
  onCheck,
  onDraftChange,
  onSubmit,
  readOnly
}: {
  busy: "save" | "check" | null;
  config: RustfsStorageConfig | null;
  draft: RustfsDraft;
  onCheck: () => Promise<void>;
  onDraftChange: (draft: RustfsDraft) => void;
  onSubmit: () => Promise<void>;
  /** 관리자가 아니면 보기만 한다. */
  readOnly: boolean;
}) {
  const [showErrors, setShowErrors] = useState(false);
  const errors = validateRustfsDraft(draft);
  const visibleErrors: RustfsDraftErrors = showErrors ? errors : {};
  const fieldsDisabled = readOnly || !draft.enabled;
  // 기존 설정 화면은 입력만 흐리게 표시하고 라벨의 대비는 유지한다.
  const fieldProps = {
    disabled: fieldsDisabled,
    labelClassName: "group-data-[disabled=true]/field:opacity-100"
  };

  function patch(patchValue: Partial<RustfsDraft>) {
    onDraftChange({ ...draft, ...patchValue });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || readOnly) return;
    if (Object.keys(errors).length > 0) {
      setShowErrors(true);
      return;
    }
    setShowErrors(false);
    void onSubmit();
  }

  return (
    <form className="form-grid" id={RUSTFS_FORM_ID} method="post" onSubmit={submit}>
      <Field orientation="horizontal">
        <Checkbox
          checked={draft.enabled}
          disabled={readOnly}
          id="rustfs-enabled"
          onCheckedChange={(checked) => patch({ enabled: checked === true })}
        />
        <FieldLabel htmlFor="rustfs-enabled">RustFS 업로드 저장소 사용</FieldLabel>
      </Field>
      <div className="form-field-grid two">
        <FormField
          {...fieldProps}
          id="rustfs-endpoint"
          label="접속 주소"
          error={visibleErrors.endpointUrl}
          placeholder="http://127.0.0.1:12101"
          value={draft.endpointUrl}
          onChange={(event) => patch({ endpointUrl: event.target.value })}
        />
        <FormField
          {...fieldProps}
          id="rustfs-bucket"
          label="버킷"
          error={visibleErrors.bucket}
          value={draft.bucket}
          onChange={(event) => patch({ bucket: event.target.value })}
        />
        <FormField
          {...fieldProps}
          id="rustfs-prefix"
          label="저장 경로 앞부분"
          placeholder="예: uploads/"
          value={draft.prefix}
          onChange={(event) => patch({ prefix: event.target.value })}
        />
        <FormField
          {...fieldProps}
          id="rustfs-region"
          label="지역"
          placeholder="기본값: us-east-1"
          value={draft.region}
          onChange={(event) => patch({ region: event.target.value })}
        />
        <SecretField
          disabled={fieldsDisabled}
          id="rustfs-access-key"
          label="접근 키"
          name="access_key"
          status={config?.access_key ?? { configured: false }}
          value={draft.accessKey}
          onChange={(accessKey) => patch({ accessKey })}
        />
        <SecretField
          disabled={fieldsDisabled}
          id="rustfs-secret-key"
          label="비밀 키"
          name="secret_key"
          status={config?.secret_key ?? { configured: false }}
          value={draft.secretKey}
          onChange={(secretKey) => patch({ secretKey })}
        />
        <RetentionDaysField
          disabled={fieldsDisabled}
          id="rustfs-retention-days"
          max={36500}
          value={draft.retentionDays}
          onChange={(retentionDays) => patch({ retentionDays })}
        />
      </div>
      <div className="button-row">
        <AdminButton
          disabled={!draft.enabled || busy === "save"}
          loading={busy === "check"}
          type="button"
          variant="outline"
          onClick={() => void onCheck()}
        >
          연결 테스트
        </AdminButton>
        <HelpTip label="연결 테스트 도움말">
          연결 테스트는 서버에 저장된 설정 기준으로 실행됩니다. 값을 바꿨다면 먼저 저장하세요.
        </HelpTip>
      </div>
    </form>
  );
}

function rustfsConfigToDraft(config: RustfsStorageConfig | null): RustfsDraft | null {
  if (!config) return null;
  return {
    enabled: config.enabled,
    endpointUrl: config.endpoint_url,
    bucket: config.bucket,
    prefix: config.prefix,
    region: config.region,
    retentionDays: config.retention_days,
    accessKey: "",
    secretKey: ""
  };
}
