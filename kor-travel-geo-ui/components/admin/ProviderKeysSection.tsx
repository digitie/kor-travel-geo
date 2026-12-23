"use client";

import {
  SecretSettingsForm,
  SettingsSection,
  type SecretFieldSpec,
  type SettingsNotice
} from "@kor-travel/ui/settings";
import { formatKst } from "@kor-travel/ui/ops";
import { Trash2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { RoleRequirementNote } from "@/components/admin/RoleRequirementNote";
import { ConfirmActionDialog } from "@/components/admin/shared/ConfirmActionDialog";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAdminRuntime } from "@/lib/admin-runtime";
import {
  getErrorMessage,
  patchJson,
  requestJson,
  type ProviderKeySetting,
  type ProviderKeySettings,
  type ProviderKeySettingsUpdate
} from "@/lib/api";
import { sessionHasAnyRole } from "@/lib/roles";

const PATH = "/admin/settings";
/** `PATCH /v1/admin/settings`가 받는 역할. */
const MANAGER_ROLES = ["destructive_admin"];
const SOURCE_LABELS: Record<ProviderKeySetting["source"], string> = {
  db: "관리 화면에서 저장",
  env: "환경 변수",
  none: "미설정"
};

function toFieldSpec(item: ProviderKeySetting): SecretFieldSpec {
  const { configured, hint, error } = item.status;
  return {
    key: item.key,
    label: item.label,
    description: `${SOURCE_LABELS[item.source]} · 환경 변수 ${item.env_var}`,
    status: { configured, hint: hint ?? null, ...(error ? { error } : {}) }
  };
}

/**
 * 외부 주소 서비스(VWorld·juso·우체국) API 키. 저장한 값은 다시 받지 않고 설정 여부·끝 4자·출처만 보인다.
 * 여기서 바꾼 VWorld 키는 서버의 주소 조회에만 쓴다. 지도 키와 공개 API 기본 키는 환경 변수 그대로다.
 */
export function ProviderKeysSection() {
  const { sessionRoles } = useAdminRuntime();
  // 세션 역할을 모르면 쓰기를 잠근다(AC-17). 권한 판정은 API가 한다.
  const allowed = sessionHasAnyRole(sessionRoles, MANAGER_ROLES);
  const [settings, setSettings] = useState<ProviderKeySettings | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setSettings(await requestJson<ProviderKeySettings>(PATH));
    } catch (loadError) {
      setError(getErrorMessage(loadError));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function update(body: ProviderKeySettingsUpdate) {
    setSettings(await patchJson<ProviderKeySettings>(PATH, body));
  }

  if (!settings) {
    return (
      <SettingsSection title="외부 주소 서비스 API 키">
        {error ? (
          <Alert role="alert" variant="destructive">
            <AlertDescription className="flex flex-wrap items-center gap-2">
              {error}
              <Button size="sm" type="button" variant="outline" onClick={() => void load()}>
                다시 시도
              </Button>
            </AlertDescription>
          </Alert>
        ) : (
          <div aria-busy="true" className="form-grid">
            <Skeleton className="h-11 w-full" />
            <Skeleton className="h-11 w-full" />
          </div>
        )}
      </SettingsSection>
    );
  }

  return (
    <>
      <SecretSettingsForm
        title="외부 주소 서비스 API 키"
        description={
          <>
            <span>
              로컬에 없는 주소를 찾거나 우체국 파일을 내려받을 때 서버가 쓰는 키입니다. 암호화해 저장하고 다시
              보여 주지 않습니다. 비워 둔 항목은 그대로 두며, 바꾼 키는 30초 안에 적용됩니다. 지도와 공개 API
              기본 키는 여기서 바꿔도 달라지지 않습니다.
            </span>
            <RoleRequirementNote roles={MANAGER_ROLES} note="키 저장·삭제" />
          </>
        }
        fields={settings.provider_keys.map(toFieldSpec)}
        canEdit={allowed && settings.writable}
        readOnlyNotice={
          allowed
            ? "서버에 암호화 키(KTG_CREDENTIAL_ENCRYPTION_KEY)가 없어 저장할 수 없습니다."
            : "필요한 역할이 없어 변경할 수 없습니다."
        }
        onSave={(changed) => update({ provider_keys: changed })}
      />
      <ProviderKeySources
        items={settings.provider_keys}
        canClear={allowed}
        onClear={(key) => update({ clear_provider_keys: [key] })}
      />
    </>
  );
}

function ProviderKeySources({
  items,
  canClear,
  onClear
}: {
  items: readonly ProviderKeySetting[];
  canClear: boolean;
  onClear: (key: string) => Promise<void>;
}) {
  const [notice, setNotice] = useState<SettingsNotice | null>(null);
  const [clearing, setClearing] = useState(false);
  const noticeRef = useRef<HTMLParagraphElement>(null);

  // 지우면 그 줄의 삭제 단추가 사라지므로 결과 안내로 포커스를 옮긴다.
  useEffect(() => {
    if (!notice) return undefined;
    const timer = setTimeout(() => noticeRef.current?.focus(), 300);
    return () => clearTimeout(timer);
  }, [notice]);

  async function clear(item: ProviderKeySetting) {
    setNotice(null);
    setClearing(true);
    try {
      await onClear(item.key);
      setNotice({ tone: "success", message: `${item.label}에 저장한 키를 삭제했습니다.` });
    } catch (clearError) {
      setNotice({ tone: "error", message: `키를 삭제하지 못했습니다. ${getErrorMessage(clearError)}` });
    } finally {
      setClearing(false);
    }
  }

  return (
    <SettingsSection
      title="키 출처와 마지막 변경"
      description="관리 화면에서 저장한 키가 환경 변수보다 먼저입니다. 저장한 키를 읽지 못하면 환경 변수로 대신하지 않습니다."
    >
      {notice ? (
        <p
          ref={noticeRef}
          role={notice.tone === "error" ? "alert" : "status"}
          tabIndex={-1}
          className={notice.tone === "error" ? "text-sm text-destructive" : "text-sm text-kt-success"}
        >
          {notice.message}
        </p>
      ) : null}
      <ul aria-label="외부 주소 서비스 API 키 출처" className="grid min-w-0 divide-y">
        {items.map((item) => (
          <li
            key={item.key}
            data-source={item.source}
            className="flex min-w-0 flex-wrap items-center justify-between gap-2 py-3"
          >
            <div className="grid min-w-0 gap-1">
              <strong>{item.label}</strong>
              <span className="text-sm">
                {SOURCE_LABELS[item.source]}
                {item.updated_at ? (
                  <>
                    {" · "}
                    <time dateTime={item.updated_at}>{formatKst(item.updated_at)}</time>
                    {item.updated_by ? ` · ${item.updated_by}` : null}
                  </>
                ) : null}
              </span>
            </div>
            {item.source === "db" && canClear ? (
              <ConfirmActionDialog
                trigger={
                  <Button
                    aria-label={`${item.label} 저장한 키 삭제`}
                    disabled={clearing}
                    size="sm"
                    type="button"
                    variant="outline"
                  >
                    <Trash2 aria-hidden="true" />
                    저장한 키 삭제
                  </Button>
                }
                title={`${item.label}에 저장한 키를 삭제할까요?`}
                description={`환경 변수 ${item.env_var}가 있으면 그 값을 쓰고, 없으면 이 서비스를 쓰지 않습니다.`}
                confirmLabel="삭제"
                onConfirm={() => clear(item)}
              />
            ) : null}
          </li>
        ))}
      </ul>
    </SettingsSection>
  );
}
