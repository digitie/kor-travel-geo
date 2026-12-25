"use client";

import { AdminPasswordSection, ApiCheckSection, SettingsBoundary, SettingsSection, SettingsWorkspace, useSettingsQuery } from "@kor-travel/ui/settings";
import { AdminAccountsSection } from "@kor-travel/ui/settings-accounts";
import type { ReactNode } from "react";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { SettingsLoadError } from "@/components/admin/shared/SettingsLoadError";
import { LoginHistorySection } from "@/components/admin/SettingsPanel";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { requestJson, type AuditEvent } from "@/lib/api";
import { ACCOUNT_ROLES, isAdminSession } from "@/lib/roles";
import { useGeoSettingsSession } from "@/lib/settings-session";

function Actions({ sessionKey }: { sessionKey: string }) {
  const query = useSettingsQuery({
    sessionKey,
    queryKey: "admin-audit",
    read: signal => requestJson<AuditEvent[]>("/admin/ops/audit-events?limit=50", { signal })
  });
  const rows = query.data?.filter(event => !event.action.startsWith("admin_auth."));
  return (
    <SettingsSection title="관리자 행위" description="최근 감사 이벤트 50건 중 로그인·로그아웃을 제외한 기록입니다.">
      <SettingsBoundary sessionKey={sessionKey} state={query.state} onRetry={query.retry}
        loadingMessage="기록을 불러오는 중"
        errorFallback={<SettingsLoadError error={query.error} message="기록을 불러오지 못했습니다." onRetry={query.retry} retryLabel="다시 조회" />}>
      {rows?.length === 0 ? <p>관리자 행위 기록이 없습니다.</p> : null}
      {rows?.map(row => (
        <div className="flex flex-wrap items-center gap-3 border-b py-3 text-sm" key={row.audit_event_id}>
          <time dateTime={row.occurred_at}>{new Date(row.occurred_at).toLocaleString("ko-KR", { timeZone: "Asia/Seoul" })}</time>
          <strong className="min-w-0 flex-1 break-all">{row.action}</strong>
          {row.actor_id ? <span className="break-all">{row.actor_id}</span> : null}
          <span>{({ started: "시작", succeeded: "성공", failed: "실패", cancelled: "취소", denied: "거부" })[row.outcome]}</span>
        </div>
      ))}
      </SettingsBoundary>
    </SettingsSection>
  );
}

/** 관리자에게는 계정 목록까지, 운영자에게는 자기 비밀번호만 보인다. */
function Credentials() {
  const session = useGeoSettingsSession();
  const { account, retry, state } = session;
  let body: ReactNode;
  if (account?.isAdmin) body = <AdminAccountsSection session={session} roles={ACCOUNT_ROLES} />;
  else if (account) {
    body = <AdminPasswordSection key={account.username} sessionKey={account.username} title="내 비밀번호"
      description="바꾸면 다른 기기에서는 로그아웃됩니다." />;
  } else {
    body = <SettingsBoundary sessionKey={null} state={state} onRetry={retry} retryLabel="다시 확인"
      loadingMessage="계정을 확인하는 중입니다." errorMessage="계정을 확인하지 못했습니다." />;
  }
  return <SettingsWorkspace sections={{ credentials: body }} />;
}

export function SecurityPanel({ section }: { section: "apiCheck" | "audit" | "credentials" }) {
  // 창에 돌아올 때 화면을 비우는 `GeoOpsSession` 안에 두면 한 번만 보이는 임시 비밀번호 창이 사라진다.
  if (section === "credentials") return <Credentials />;
  return (
    <GeoOpsSession clearOnFocus access={section === "audit" ? "logs" : "read"}>
      <SecurityContent section={section} />
    </GeoOpsSession>
  );
}

function SecurityContent({ section }: { section: "apiCheck" | "audit" }) {
  const { sessionRoles } = useAdminRuntime();
  if (!sessionRoles?.length) return <p role="status">관리 권한을 확인해 주세요.</p>;
  const sessionKey = JSON.stringify(sessionRoles);
  if (section === "audit" && !isAdminSession(sessionRoles)) {
    return <p role="status">작업 기록은 관리자만 볼 수 있습니다.</p>;
  }
  return (
    <SettingsWorkspace key={sessionKey} sections={{
      audit: section === "audit" && (
        <>
          <LoginHistorySection sessionKey={sessionKey} />
          <Actions sessionKey={sessionKey} />
        </>
      ),
      checks: section === "apiCheck" && (
        <ApiCheckSection sessionKey={sessionKey} title="연결 검사"
          checks={[{ id: "database", label: "주소 데이터베이스" }]}
          run={(id, signal) => requestJson("/admin/api-checks/" + id, { method: "POST", signal })} />
      )
    }} />
  );
}
