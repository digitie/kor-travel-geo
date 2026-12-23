"use client";

import { ExternalKeysScreen, type ExternalKey, type ExternalKeyIssued, type ExternalKeyUsage } from "@kor-travel/ui/public-api-keys";
import { useCallback, useEffect, useState } from "react";
import { RoleRequirementNote } from "@/components/admin/RoleRequirementNote";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { deleteJson, getErrorMessage, patchJson, postJson, requestJson } from "@/lib/api";
import { sessionHasAnyRole } from "@/lib/roles";

const PATH = "/admin/public-api-keys";
/** 키를 발급·변경·폐기하는 API가 받는 역할. */
const MANAGER_ROLES = ["source_file_manager", "destructive_admin"];

/** 외부에 발급한 공개 API 키. 키의 값은 발급한 직후 창에서 한 번만 보이고 이 화면은 보관하지 않는다. */
export function ExternalKeysSection() {
  const { sessionRoles } = useAdminRuntime();
  const [keys, setKeys] = useState<ExternalKey[]>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setKeys(await requestJson<ExternalKey[]>(PATH));
      setError(null);
    } catch (loadError) {
      setError(getErrorMessage(loadError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="grid min-w-0 gap-2">
      <ExternalKeysScreen
        keys={keys}
        loading={loading}
        error={error}
        onRetry={() => void load()}
        // 세션 역할을 모르면 쓰기를 잠근다(AC-17). 권한 판정은 API가 한다.
        canEdit={sessionHasAnyRole(sessionRoles, MANAGER_ROLES)}
        onRefresh={load}
        onIssue={(input) => postJson<ExternalKeyIssued>(PATH, input)}
        onChange={(id, changes) => patchJson(`${PATH}/${id}`, changes)}
        onRevoke={(id) => deleteJson(`${PATH}/${id}`)}
        loadUsage={(id, signal) => requestJson<ExternalKeyUsage[]>(`${PATH}/${id}/usage`, { signal })}
      />
      <p className="text-xs text-kt-text-secondary">
        사용 중인 키가 하나도 없으면 서버 환경 변수 <code>KTG_VWORLD_API_KEY</code>의 값을 기본 키로 받습니다. 첫 키를
        발급하면 기본 키는 바로 막힙니다. 위에서 저장한 VWorld 키는 기본 키로 쓰지 않습니다.
      </p>
      <RoleRequirementNote roles={MANAGER_ROLES} note="키 발급·변경·폐기" />
    </div>
  );
}
