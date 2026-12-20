"use client";

import { useOpsQuery } from "@kor-travel/ui/ops";
import { AdminPasswordSettings, ApiCheckList, SettingsSection, SettingsWorkspace } from "@kor-travel/ui/settings";
import { LoginHistorySection } from "@/components/admin/SettingsPanel";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { requestJson, type AuditEvent } from "@/lib/api";
import { canReadLogsAndMetrics } from "@/lib/roles";

function Actions({ sessionKey }: { sessionKey: string }) {
  const { data, failed, retry } = useOpsQuery(["admin-audit", sessionKey], signal =>
    requestJson<AuditEvent[]>("/admin/ops/audit-events?limit=50", { signal })
  );
  const rows = data?.filter(event => !event.action.startsWith("admin_auth."));
  return (
    <SettingsSection title="관리자 행위" description="최근 감사 이벤트 50건 중 로그인·로그아웃을 제외한 기록입니다.">
      {failed ? <button type="button" onClick={retry}>다시 조회</button> : null}
      {!failed && !rows ? <p role="status">기록을 불러오는 중</p> : null}
      {rows?.length === 0 ? <p>관리자 행위 기록이 없습니다.</p> : null}
      {rows?.map(row => (
        <div className="flex flex-wrap items-center gap-3 border-b py-3 text-sm" key={row.audit_event_id}>
          <time dateTime={row.occurred_at}>{new Date(row.occurred_at).toLocaleString("ko-KR", { timeZone: "Asia/Seoul" })}</time>
          <strong className="min-w-0 flex-1 break-all">{row.action}</strong>
          <span>{({ started: "시작", succeeded: "성공", failed: "실패", cancelled: "취소", denied: "거부" })[row.outcome]}</span>
        </div>
      ))}
    </SettingsSection>
  );
}

export function SecurityPanel({ section }: { section: "apiCheck" | "audit" | "credentials" }) {
  const { sessionRoles } = useAdminRuntime();
  const sessionKey = JSON.stringify(sessionRoles);
  if (section === "apiCheck") return (
    <SettingsSection title="연결 점검">
      <ApiCheckList sessionKey={sessionKey} checks={[{ id: "database", label: "주소 데이터베이스" }]}
        run={(id, signal) => requestJson("/admin/api-checks/" + id, { method: "POST", signal })} />
    </SettingsSection>
  );
  if (section === "credentials") return (
    <SettingsSection title="관리자 비밀번호" description="새 비밀번호는 12자 이상으로 입력하세요. 현재 로그인 세션은 유지됩니다.">
      <AdminPasswordSettings sessionKey={sessionKey} />
    </SettingsSection>
  );
  if (!canReadLogsAndMetrics(sessionRoles)) return <p role="status">감사 기록 조회 권한이 필요합니다.</p>;
  return (
    <SettingsWorkspace key={sessionKey}>
      <LoginHistorySection />
      <Actions sessionKey={sessionKey} />
    </SettingsWorkspace>
  );
}
