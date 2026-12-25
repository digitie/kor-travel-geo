"use client";

import { withRequestId } from "@kor-travel/ui/request-id";
import { ErrorText } from "@kor-travel/ui/request-id-note";
import { providerKeyField, SecretSettingsForm, SettingsSection } from "@kor-travel/ui/settings";
import { useCallback, useEffect, useState } from "react";
import { RoleRequirementNote } from "@/components/admin/RoleRequirementNote";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useIsAdmin } from "@/lib/admin-runtime";
import {
  ApiError,
  getErrorMessage,
  parseApiErrorEnvelope,
  patchJson,
  requestJson,
  type ProviderKeySettings
} from "@/lib/api";

const PATH = "/admin/settings";
const REJECTION_CODES = ["INVALID_PROVIDER_KEY", "SECRET_KEY_MISSING", "PROVIDER_KEYS_BUSY"];

/** 서버가 저장을 거절한 이유. 모르는 오류는 서버 원문 대신 고정 문구와 요청 번호만 보인다. 입력한 값은 들어 있지 않다. */
function rejectionReason(error: unknown): string | null {
  const fields = error instanceof ApiError ? parseApiErrorEnvelope(error.body) : null;
  if (fields?.code && REJECTION_CODES.includes(fields.code)) return fields.message;
  const requestId = error instanceof ApiError ? error.requestId : null;
  return requestId ? withRequestId("서버가 요청을 처리하지 못했습니다. 다시 시도해 주세요.", requestId) : null;
}

/**
 * 외부 주소 서비스(VWorld·juso·우체국) API 키. 저장한 값은 다시 받지 않고 설정 여부·끝 4자·출처만 보인다.
 * 여기서 바꾼 VWorld 키는 서버의 주소 조회에만 쓴다. 지도 키와 공개 API 기본 키는 환경 변수 그대로다.
 */
export function ProviderKeysSection() {
  // 권한을 모르면 쓰기를 잠근다(AC-17). 권한 판정은 API가 한다.
  const allowed = useIsAdmin();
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

  /** 값이 null이면 저장한 키를 지운다. */
  async function update(provider_keys: Record<string, string | null>) {
    setSettings(await patchJson<ProviderKeySettings>(PATH, { provider_keys }));
  }

  if (!settings) {
    return (
      <SettingsSection title="외부 주소 서비스 API 키">
        {error ? (
          <Alert role="alert" variant="destructive">
            <AlertDescription className="flex flex-wrap items-center gap-2">
              <ErrorText>{error}</ErrorText>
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
    <SecretSettingsForm
      title="외부 주소 서비스 API 키"
      description={
        <>
          <span>
            로컬에 없는 주소를 찾거나 우체국 파일을 내려받을 때 서버가 쓰는 키입니다. 암호화해 저장하고 다시 보여 주지
            않습니다. 비워 둔 항목은 그대로 두며, 바꾼 키는 30초 안에 적용됩니다. 저장한 키를 읽지 못하면 환경 변수로
            대신하지 않습니다. 지도와 공개 API 기본 키는 여기서 바꿔도 달라지지 않습니다.
          </span>
          <RoleRequirementNote admin note="키 저장·삭제" />
        </>
      }
      fields={settings.provider_keys.map(providerKeyField)}
      canEdit={allowed && settings.writable}
      readOnlyNotice={
        allowed
          ? "서버에 암호화 키(KTG_CREDENTIAL_ENCRYPTION_KEY)가 없어 저장할 수 없습니다."
          : "관리자만 바꿀 수 있습니다."
      }
      errorMessage={rejectionReason}
      onSave={update}
      onClear={allowed ? (key) => update({ [key]: null }) : undefined}
    />
  );
}
