"use client";

import { createFormFields } from "@kor-travel/ui/shared-fields";
import {
  AuthEventSection,
  SettingsBoundary,
  useSettingsQuery,
  PublicApiKeyPanel,
  SecretField,
  SettingsSection,
  SettingsWorkspace,
  type AuthEventRow,
  type PublicApiKeyCreateInput,
  type PublicApiKeyRow,
  type SettingsNotice
} from "@kor-travel/ui/settings";
import { Eye, EyeOff, RotateCcw, Save } from "lucide-react";
import { FormEvent, Fragment, useCallback, useEffect, useRef, useState } from "react";
import { ProviderKeysSection } from "@/components/admin/ProviderKeysSection";
import { RoleRequirementNote } from "@/components/admin/RoleRequirementNote";
import { HelpTip } from "@/components/admin/shared/HelpTip";
import { RetentionDaysField } from "@kor-travel/ui/storage";
import { RefreshButton } from "@kor-travel/ui/refresh-button";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useAdminRuntime } from "@/lib/admin-runtime";
import {
  AuditEvent,
  RustfsConnectionCheck,
  RustfsStorageConfig,
  RustfsStorageConfigPatch,
  PublicApiKeyCreateResponse,
  PublicApiKeySummary,
  clearPublicApiKeyForRequestsByHint,
  deleteJson,
  getErrorMessage,
  patchJson,
  postJson,
  requestJson,
  savePublicApiKeyForRequests
} from "@/lib/api";
import { sessionHasAnyRole } from "@/lib/roles";
import { httpUrlSchema, s3BucketSchema } from "@/lib/schemas";
import { toast } from "@/lib/toast";
import { useVWorldApiKey } from "@/lib/vworld-key";

const sourceLabels = {
  browser: "현재 탭 입력값",
  empty: "미설정",
  env: ".env 기본값",
  loading: "확인 중"
};

/** 공개 API 키 생성·폐기 API(`_PUBLIC_API_KEY_MANAGER`)가 받는 역할. 확인창 대신 구역 설명에 안내한다. */
const PUBLIC_API_KEY_MANAGER_ROLES = ["source_file_manager", "destructive_admin"];
/** 공개 API 키 라벨 최대 길이(백엔드 `PublicApiKeyCreateRequest.label` max_length). */
const PUBLIC_API_KEY_LABEL_MAX_LENGTH = 80;
const RUSTFS_FORM_ID = "rustfs-config-form";

/**
 * 관리 화면 "설정". 공개 API 키·로그인 기록·RustFS 비밀값은 공용 설정 구역(`@kor-travel/ui/settings`)을 쓰고,
 * 저장·전송은 이 파일의 어댑터가 맡는다. VWorld 지도 키는 서버에 저장하지 않는 현재 탭 전용 값이라
 * Geo 고유 폼을 `SettingsSection` 안에 둔다.
 */
export function SettingsPanel() {
  const { apiKey, envApiKey, loading, resetApiKey, saveApiKey, source } = useVWorldApiKey();
  const [rustfsConfig, setRustfsConfig] = useState<RustfsStorageConfig | null>(null);
  const [rustfsDraft, setRustfsDraft] = useState<RustfsDraft | null>(null);
  const [rustfsBusy, setRustfsBusy] = useState(false);
  const [rustfsLoadError, setRustfsLoadError] = useState<string | null>(null);
  const [rustfsNotice, setRustfsNotice] = useState<SettingsNotice | null>(null);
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
    setRustfsBusy(true);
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
      toast.success("RustFS 설정을 저장했습니다.");
    } catch (error) {
      const message = getErrorMessage(error);
      setRustfsNotice({ tone: "error", message });
      toast.error("RustFS 설정 저장 실패", message);
    } finally {
      setRustfsBusy(false);
    }
  }

  async function checkRustfsConfig() {
    setRustfsBusy(true);
    setRustfsNotice(null);
    try {
      const result = await postJson<RustfsConnectionCheck>("/admin/storage/rustfs/check", {});
      setRustfsNotice({
        tone: result.ok ? "success" : "error",
        message: result.ok ? result.message ?? "연결되었습니다." : result.message ?? "연결 실패"
      });
    } catch (error) {
      setRustfsNotice({ tone: "error", message: getErrorMessage(error) });
    } finally {
      setRustfsBusy(false);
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
            effectiveRustfsDraft
              ? {
                  onSave: () => undefined,
                  formId: RUSTFS_FORM_ID,
                  pending: rustfsBusy,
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
            />
          ) : rustfsLoadError ? (
            <Alert role="alert" variant="destructive">
              <AlertDescription>{rustfsLoadError}</AlertDescription>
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
      credentials: <PublicApiKeysSection />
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

function toPublicApiKeyRow(item: PublicApiKeySummary): PublicApiKeyRow {
  return {
    id: item.public_api_key_id,
    label: item.label,
    keyHint: item.key_hint,
    state: item.state,
    createdAt: item.created_at,
    revokedAt: item.revoked_at
  };
}

/**
 * 공개 API 키 어댑터. 발급한 키는 이 브라우저의 API 요청 키로 바로 적용하고, 폐기한 키는 요청 키에서 뺀다.
 * 화면에 원문이 떠 있는 키를 폐기하면(issue #515) 패널을 다시 만들어 원문을 지운다 — 공용 패널은 원문을
 * 외부에서 지울 수단이 없어 폐기 결과 안내는 이 구역이 대신 보인다.
 */
function PublicApiKeysSection() {
  const { sessionRoles } = useAdminRuntime();
  // 세션 역할을 모르거나 형식이 틀리면 쓰기를 잠근다(AC-17 fail-closed). 권한 판정은 API가 한다.
  const canEdit = sessionHasAnyRole(sessionRoles, PUBLIC_API_KEY_MANAGER_ROLES);
  const [keys, setKeys] = useState<PublicApiKeySummary[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [panelGeneration, setPanelGeneration] = useState(0);
  const [revokedShownKey, setRevokedShownKey] = useState(false);
  /** 패널이 지금 원문을 보여 주는 키의 id. 폐기 대상과 id로 정확히 맞춘다. */
  const shownKeyId = useRef<string | null>(null);
  const revokedNoticeRef = useRef<HTMLParagraphElement>(null);

  // 패널을 다시 만들면 폐기 버튼과 확인창이 사라지므로 결과 안내로 포커스를 옮긴다(body로 빠지지 않게).
  // 확인창이 닫히며 포커스를 되돌리는 시점과 겹쳐도 한 번 더 바로잡는다.
  useEffect(() => {
    if (!revokedShownKey) return undefined;
    const focus = () => revokedNoticeRef.current?.focus();
    focus();
    const timer = setTimeout(() => {
      if (!document.activeElement || document.activeElement === document.body) focus();
    }, 300);
    return () => clearTimeout(timer);
  }, [revokedShownKey]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setKeys(await requestJson<PublicApiKeySummary[]>("/admin/public-api-keys"));
    } catch (loadError) {
      setError(getErrorMessage(loadError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function create({ label }: PublicApiKeyCreateInput) {
    const result = await postJson<PublicApiKeyCreateResponse>("/admin/public-api-keys", {
      label: label || null
    });
    savePublicApiKeyForRequests(result.key);
    shownKeyId.current = result.item.public_api_key_id;
    setRevokedShownKey(false);
    setKeys((current) => [result.item, ...(current ?? [])]);
    return { key: result.key };
  }

  async function revoke(publicApiKeyId: string) {
    setRevokedShownKey(false);
    const result = await deleteJson<PublicApiKeySummary>(`/admin/public-api-keys/${publicApiKeyId}`);
    clearPublicApiKeyForRequestsByHint(result.key_hint);
    setKeys((current) =>
      (current ?? []).map((item) =>
        item.public_api_key_id === result.public_api_key_id ? result : item
      )
    );
    if (shownKeyId.current === result.public_api_key_id) {
      shownKeyId.current = null;
      setRevokedShownKey(true);
      setPanelGeneration((generation) => generation + 1);
    }
  }

  return (
    <div className="grid min-w-0 gap-2">
      <PublicApiKeyPanel
        key={panelGeneration}
        canEdit={canEdit}
        description={
          <>
            <span>
              키는 생성 직후 한 번만 표시되며, 새로 만든 키는 이 브라우저의 API 요청 키로 바로 적용됩니다. 폐기한
              키는 즉시 거부되며 되돌릴 수 없습니다. DB에 활성 공개 API 키가 없으면 백엔드 환경변수{" "}
              <code>KTG_VWORLD_API_KEY</code>가 기본 키로 사용됩니다. 위에서
              저장한 VWorld 키는 기본 키로 쓰지 않습니다.
            </span>
            <RoleRequirementNote roles={PUBLIC_API_KEY_MANAGER_ROLES} note="키 생성·폐기" />
          </>
        }
        error={error}
        keys={keys?.map(toPublicApiKeyRow) ?? null}
        labelMaxLength={PUBLIC_API_KEY_LABEL_MAX_LENGTH}
        loading={loading}
        onCreate={create}
        onRetry={() => void load()}
        onRevoke={revoke}
      />
      {revokedShownKey ? (
        <p
          ref={revokedNoticeRef}
          role="status"
          tabIndex={-1}
          data-slot="settings-notice"
          data-tone="success"
          className="text-xs text-kt-success focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kt-focus"
        >
          공개 API 키를 폐기했습니다.
        </p>
      ) : null}
    </div>
  );
}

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
      loadingMessage="로그인 기록을 불러오는 중입니다." errorMessage="로그인 기록을 불러오지 못했습니다.">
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
    <form className="form-grid" onSubmit={submit}>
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
        <Alert role="status" variant="success">
          <AlertDescription>지도 설정을 저장했습니다.</AlertDescription>
        </Alert>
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
  onSubmit
}: {
  busy: boolean;
  config: RustfsStorageConfig | null;
  draft: RustfsDraft;
  onCheck: () => Promise<void>;
  onDraftChange: (draft: RustfsDraft) => void;
  onSubmit: () => Promise<void>;
}) {
  const [showErrors, setShowErrors] = useState(false);
  const errors = validateRustfsDraft(draft);
  const visibleErrors: RustfsDraftErrors = showErrors ? errors : {};
  const fieldsDisabled = !draft.enabled;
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
    if (busy) return;
    if (Object.keys(errors).length > 0) {
      setShowErrors(true);
      return;
    }
    setShowErrors(false);
    void onSubmit();
  }

  return (
    <form className="form-grid" id={RUSTFS_FORM_ID} onSubmit={submit}>
      <Field orientation="horizontal">
        <Checkbox
          checked={draft.enabled}
          id="rustfs-enabled"
          onCheckedChange={(checked) => patch({ enabled: checked === true })}
        />
        <FieldLabel htmlFor="rustfs-enabled">RustFS 업로드 저장소 사용</FieldLabel>
      </Field>
      <div className="form-field-grid two">
        <FormField
          {...fieldProps}
          id="rustfs-endpoint"
          label="Endpoint URL"
          error={visibleErrors.endpointUrl}
          placeholder="http://127.0.0.1:12101"
          value={draft.endpointUrl}
          onChange={(event) => patch({ endpointUrl: event.target.value })}
        />
        <FormField
          {...fieldProps}
          id="rustfs-bucket"
          label="Bucket"
          error={visibleErrors.bucket}
          value={draft.bucket}
          onChange={(event) => patch({ bucket: event.target.value })}
        />
        <FormField
          {...fieldProps}
          id="rustfs-prefix"
          label="Prefix"
          placeholder="예: uploads/"
          value={draft.prefix}
          onChange={(event) => patch({ prefix: event.target.value })}
        />
        <FormField
          {...fieldProps}
          id="rustfs-region"
          label="Region"
          placeholder="기본값: us-east-1"
          value={draft.region}
          onChange={(event) => patch({ region: event.target.value })}
        />
        <SecretField
          disabled={fieldsDisabled}
          id="rustfs-access-key"
          label="Access key"
          name="access_key"
          status={config?.access_key ?? { configured: false }}
          value={draft.accessKey}
          onChange={(accessKey) => patch({ accessKey })}
        />
        <SecretField
          disabled={fieldsDisabled}
          id="rustfs-secret-key"
          label="Secret key"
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
        <Button
          disabled={busy || !draft.enabled}
          type="button"
          variant="outline"
          onClick={() => void onCheck()}
        >
          연결 테스트
        </Button>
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
