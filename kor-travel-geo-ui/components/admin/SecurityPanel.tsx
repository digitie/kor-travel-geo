"use client";

import { AdminPasswordSection, ApiCheckSection, SettingsBoundary, SettingsSection, SettingsWorkspace, useSettingsQuery } from "@kor-travel/ui/settings";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { LoginHistorySection } from "@/components/admin/SettingsPanel";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { requestJson, type AuditEvent } from "@/lib/api";
import { canReadLogsAndMetrics } from "@/lib/roles";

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
        retryLabel="다시 조회" loadingMessage="기록을 불러오는 중" errorMessage="기록을 불러오지 못했습니다.">
      {rows?.length === 0 ? <p>관리자 행위 기록이 없습니다.</p> : null}
      {rows?.map(row => (
        <div className="flex flex-wrap items-center gap-3 border-b py-3 text-sm" key={row.audit_event_id}>
          <time dateTime={row.occurred_at}>{new Date(row.occurred_at).toLocaleString("ko-KR", { timeZone: "Asia/Seoul" })}</time>
          <strong className="min-w-0 flex-1 break-all">{row.action}</strong>
          <span>{({ started: "시작", succeeded: "성공", failed: "실패", cancelled: "취소", denied: "거부" })[row.outcome]}</span>
        </div>
      ))}
      </SettingsBoundary>
    </SettingsSection>
  );
}

export function SecurityPanel({ section }: { section: "apiCheck" | "audit" | "credentials" }) {
  return (
    <GeoOpsSession clearOnFocus access={section === "audit" ? "logs" : "read"}>
      <SecurityContent section={section} />
    </GeoOpsSession>
  );
}

function SecurityContent({ section }: { section: "apiCheck" | "audit" | "credentials" }) {
  const { sessionRoles } = useAdminRuntime();
  if (!sessionRoles?.length) return <p role="status">관리 권한을 확인해 주세요.</p>;
  const sessionKey = JSON.stringify(sessionRoles);
  if (section === "audit" && !canReadLogsAndMetrics(sessionRoles)) {
    return <p role="status">감사 기록 조회 권한이 필요합니다.</p>;
  }
  return (
    <SettingsWorkspace key={sessionKey} sections={{
      credentials: section === "credentials" && <AdminPasswordSection sessionKey={sessionKey}
        description="현재 비밀번호와 다른 12자 이상의 새 비밀번호를 입력하세요. 현재 로그인 세션은 유지됩니다." />,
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
