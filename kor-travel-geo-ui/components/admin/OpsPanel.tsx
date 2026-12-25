"use client";

import { withRequestId } from "@kor-travel/ui/request-id";
import { ErrorText } from "@kor-travel/ui/request-id-note";
import { FileSearch, Play, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { DatasetVersionDetailDialog } from "@/components/admin/ops/DatasetVersionDetailDialog";
import { PerfValidationSummary } from "@/components/admin/PerfValidationSummary";
import { ActionResultPanel } from "@/components/admin/shared/ActionResultPanel";
import { ConfirmActionDialog } from "@/components/admin/shared/ConfirmActionDialog";
import { HelpTip } from "@/components/admin/shared/HelpTip";
import { RefreshButton } from "@kor-travel/ui/refresh-button";
import { TypedConfirmField } from "@kor-travel/ui/typed-confirm-field";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { Button } from "@/components/ui/button";
import { Field, FieldDescription, FieldError, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Panel } from "@/components/ui/Panel";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { type VirtualColumn, VirtualTable } from "@/components/ui/VirtualTable";
import {
  ApiError,
  AuditEvent,
  DatasetSnapshot,
  MaintenanceWindow,
  OpsArtifact,
  PgStatStatementSnapshot,
  ServingRelease,
  TableStatsSnapshot,
  getErrorMessage
} from "@/lib/api";
import { useIsAdmin } from "@/lib/admin-runtime";
import { useGeoOpsRequest } from "@/lib/ops/use-geo-ops-signal";
import { fingerprintFailureNote, recentFingerprintsMissing, sameDataAsPrevious, validDataToken } from "@/lib/dataset-token";
import { formatBytes } from "@kor-travel/ui/ops";
import { formatMs } from "@/lib/format";
import { shortHash } from "@/lib/source-files";
import { toast } from "@/lib/toast";
import { kindLabel } from "@/lib/status-labels";

const maintenanceKinds = [
  "full_load",
  "restore",
  "schema_migration",
  "mv_refresh",
  "read_only",
  "exclusive"
] as const;

type MaintenanceWindowKind = (typeof maintenanceKinds)[number];

/** kind 원값(서버 계약)에 대한 한국어 라벨·한 줄 설명. 위험 kind는 경고 배지로 구분한다. */
const maintenanceKindMeta: Record<
  MaintenanceWindowKind,
  { label: string; description: string; dangerous?: boolean }
> = {
  full_load: { label: "전체 적재", description: "분기 전체 재적재 작업을 선언합니다." },
  restore: { label: "복원", description: "백업에서 DB 복원 작업을 선언합니다." },
  schema_migration: { label: "스키마 변경", description: "DB 스키마 변경 작업을 선언합니다." },
  mv_refresh: { label: "MV 갱신", description: "materialized view 갱신 작업을 선언합니다." },
  read_only: {
    label: "읽기 전용 잠금",
    description: "쓰기 요청을 차단합니다 (조회만 허용).",
    dangerous: true
  },
  exclusive: {
    label: "모든 접근 차단",
    description: "유지보수 동안 모든 요청이 거부됩니다.",
    dangerous: true
  }
};

const REASON_MIN_LENGTH = 4;

type OpsDataState = {
  artifacts: OpsArtifact[];
  auditEvents: AuditEvent[];
  lastResult: unknown;
  pgStats: PgStatStatementSnapshot[];
  releases: ServingRelease[];
  snapshots: DatasetSnapshot[];
  stats: TableStatsSnapshot[];
  windows: MaintenanceWindow[];
};
type MaintenanceWindowFormState = {
  kind: MaintenanceWindowKind;
  reason: string;
};

const initialOpsDataState: OpsDataState = {
  artifacts: [],
  auditEvents: [],
  // No action has run yet — render the empty hint instead of a fake {"status":"READY"} JSON
  // that looks like a real result (issue #515).
  lastResult: null,
  pgStats: [],
  releases: [],
  snapshots: [],
  stats: [],
  windows: []
};
const initialWindowFormState: MaintenanceWindowFormState = {
  kind: "full_load",
  reason: ""
};

/** T-291d: version_token/change_type/기준월 컬럼 + 상세 다이얼로그 트리거. */
function buildServingReleaseColumns(
  onViewDetail: (release: ServingRelease) => void,
  releases: ServingRelease[]
): VirtualColumn<ServingRelease>[] {
  return [
    { key: "release", header: "릴리스", cell: (r) => r.serving_release_id },
    { key: "state", header: "상태", cell: (r) => <StatusBadge value={r.state} /> },
    { key: "kind", header: "종류", cell: (r) => kindLabel(r.release_kind) },
    { key: "mv", header: "조회용 표", cell: (r) => r.mv_name },
    {
      key: "token",
      header: "버전 토큰",
      cell: (r) => (r.version_token ? <code>{shortHash(r.version_token, 16)}</code> : "-")
    },
    {
      key: "data_token",
      header: "데이터 지문",
      cell: (release) => {
        const token = validDataToken(release.data_token);
        return token ? (
          <span className="inline-flex items-center gap-1">
            <code>{shortHash(token, 16)}</code>
            {sameDataAsPrevious(release, releases) ? <Badge>데이터 동일</Badge> : null}
          </span>
        ) : (
          <span className="inline-flex items-center gap-1">
            <Badge tone="warn">지문 없음</Badge>
            <HelpTip label="데이터 지문 없음 도움말">{fingerprintFailureNote(release)}</HelpTip>
          </span>
        );
      }
    },
    { key: "change_type", header: "변경 방식", cell: (r) => (r.change_type ? kindLabel(r.change_type) : "-") },
    {
      key: "months",
      header: "기준월",
      cell: (r) =>
        r.reference_months ? (
          <span className="inline-flex items-center gap-1">
            {Object.keys(r.reference_months).length}건
            {r.reference_months_mixed ? <Badge tone="warn">혼합</Badge> : null}
          </span>
        ) : (
          "-"
        )
    },
    {
      key: "detail",
      header: "상세",
      cell: (r) => (
        <Button
          aria-label="데이터셋 버전 상세 보기"
          onClick={() => onViewDetail(r)}
          size="icon-sm"
          title="데이터셋 버전 상세"
          type="button"
          variant="outline"
        >
          <FileSearch aria-hidden="true" size={16} />
        </Button>
      )
    }
  ];
}

const datasetSnapshotColumns: VirtualColumn<DatasetSnapshot>[] = [
  { key: "snapshot", header: "스냅샷", cell: (r) => r.dataset_snapshot_id },
  { key: "state", header: "상태", cell: (r) => <StatusBadge value={r.state} /> },
  { key: "rows", header: "표 수", cell: (r) => Object.keys(r.row_counts).length }
];

const maintenanceWindowColumns: VirtualColumn<MaintenanceWindow>[] = [
  { key: "kind", header: "종류", cell: (r) => kindLabel(r.kind) },
  { key: "state", header: "상태", cell: (r) => <StatusBadge value={r.state} /> },
  { key: "reason", header: "사유", cellClassName: "table-description", cell: (r) => r.reason }
];

const tableStatsColumns: VirtualColumn<TableStatsSnapshot>[] = [
  { key: "object", header: "객체", cell: (r) => `${r.schema_name}.${r.object_name}` },
  { key: "kind", header: "종류", cell: (r) => kindLabel(r.object_kind) },
  { key: "rows", header: "행 수", align: "right", cell: (r) => r.estimated_rows?.toLocaleString() ?? "-" },
  { key: "size", header: "크기", align: "right", cell: (r) => formatBytes(r.total_bytes) }
];

const pgStatColumns: VirtualColumn<PgStatStatementSnapshot>[] = [
  { key: "rank", header: "순위", align: "right", cell: (r) => r.rank },
  { key: "op", header: "명령", cell: (r) => r.operation },
  { key: "calls", header: "호출", align: "right", cell: (r) => r.calls.toLocaleString() },
  { key: "total", header: "전체 (ms)", align: "right", cell: (r) => formatMs(r.total_exec_time_ms) },
  { key: "mean", header: "평균 (ms)", align: "right", cell: (r) => formatMs(r.mean_exec_time_ms) },
  { key: "query", header: "쿼리", cellClassName: "path-cell", cell: (r) => <code>{r.query_preview}</code> }
];

const artifactColumns: VirtualColumn<OpsArtifact>[] = [
  { key: "type", header: "종류", cell: (r) => r.artifact_type },
  { key: "state", header: "상태", cell: (r) => <StatusBadge value={r.state} /> },
  { key: "size", header: "크기", align: "right", cell: (r) => formatBytes(r.size_bytes) }
];

const auditEventColumns: VirtualColumn<AuditEvent>[] = [
  { key: "time", header: "시각", cell: (r) => r.occurred_at },
  { key: "action", header: "동작", cell: (r) => r.action },
  { key: "outcome", header: "결과", cell: (r) => <StatusBadge value={r.outcome} /> }
];

export function OpsPanel() {
  const request = useGeoOpsRequest();
  const [opsData, setOpsData] = useState<OpsDataState>(initialOpsDataState);
  const [windowForm, setWindowForm] = useState<MaintenanceWindowFormState>(initialWindowFormState);
  const isAdmin = useIsAdmin();
  const [loadFailures, setLoadFailures] = useState<string[]>([]);
  const [initialLoading, setInitialLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [viewingRelease, setViewingRelease] = useState<ServingRelease | null>(null);
  const [capturing, setCapturing] = useState<"stats" | "pgStats" | null>(null);
  const { artifacts, auditEvents, lastResult, pgStats, releases, snapshots, stats, windows } =
    opsData;
  const servingReleaseColumns = buildServingReleaseColumns(setViewingRelease, releases);
  const { kind, reason } = windowForm;

  function setLastResult(value: unknown) {
    setOpsData((current) => ({ ...current, lastResult: value }));
  }

  const loadAll = useCallback(async () => {
    // Load each ops surface independently (Promise.allSettled, not Promise.all): one
    // unavailable endpoint (e.g. pg-stat-statements → 503 when pg_stat_statements is not
    // installed) must not blank every other table. Each panel keeps its last-good data on
    // failure, and the failed endpoints are surfaced in an alert + "최근 결과".
    setRefreshing(true);
    try {
      const [audit, snapshots, releases, artifacts, windows, stats, pgStats] =
        await Promise.allSettled([
          isAdmin ? request<AuditEvent[]>("/admin/ops/audit-events?limit=20") : [],
          request<DatasetSnapshot[]>("/admin/ops/snapshots?limit=10"),
          request<ServingRelease[]>("/admin/ops/releases?limit=10"),
          request<OpsArtifact[]>("/admin/ops/artifacts?limit=10"),
          request<MaintenanceWindow[]>("/admin/ops/maintenance-windows?limit=10"),
          request<TableStatsSnapshot[]>("/admin/ops/table-stats?limit=10"),
          request<PgStatStatementSnapshot[]>("/admin/ops/pg-stat-statements?limit=10")
        ]);

      const failed: string[] = [];
      const notes: string[] = [];
      const note = (label: string, result: PromiseSettledResult<unknown>) => {
        if (result.status !== "rejected") return;
        failed.push(label);
        notes.push(withRequestId(label, result.reason instanceof ApiError ? result.reason.requestId : null));
      };
      note("audit-events", audit);
      note("snapshots", snapshots);
      note("releases", releases);
      note("artifacts", artifacts);
      note("maintenance-windows", windows);
      note("table-stats", stats);
      note("pg-stat-statements", pgStats);

      setOpsData((current) => ({
        ...current,
        auditEvents: audit.status === "fulfilled" ? audit.value : current.auditEvents,
        snapshots: snapshots.status === "fulfilled" ? snapshots.value : current.snapshots,
        releases: releases.status === "fulfilled" ? releases.value : current.releases,
        artifacts: artifacts.status === "fulfilled" ? artifacts.value : current.artifacts,
        windows: windows.status === "fulfilled" ? windows.value : current.windows,
        stats: stats.status === "fulfilled" ? stats.value : current.stats,
        pgStats: pgStats.status === "fulfilled" ? pgStats.value : current.pgStats,
        lastResult: failed.length
          ? { error: `일부 ops 데이터 로드 실패 (${failed.join(", ")})`, partial_failure: failed }
          : current.lastResult
      }));
      setLoadFailures(notes);
    } finally {
      setRefreshing(false);
      setInitialLoading(false);
    }
  }, [isAdmin, request]);

  async function createWindow(confirmation: string) {
    try {
      const result = await request<MaintenanceWindow>("/admin/ops/maintenance-windows", {
        confirmation,
        kind,
        reason
      });
      setLastResult(result);
      setWindowForm(initialWindowFormState);
      await loadAll();
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      const message = getErrorMessage(error);
      setLastResult({ error: message });
      toast.error("유지보수 윈도우 등록 실패", message);
    }
  }

  async function captureStats() {
    setCapturing("stats");
    try {
      const result = await request<TableStatsSnapshot[]>("/admin/ops/table-stats/capture", {});
      // 표에 캡처 시각이 없고 값이 그대로일 수 있어 따로 알린다.
      toast.success("테이블 통계를 캡처했습니다");
      setLastResult(result.slice(0, 5));
      await loadAll();
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      const message = getErrorMessage(error);
      setLastResult({ error: message });
      toast.error("테이블 통계 캡처 실패", message);
    } finally {
      setCapturing(null);
    }
  }

  async function capturePgStats() {
    setCapturing("pgStats");
    try {
      const result = await request<PgStatStatementSnapshot[]>(
        "/admin/ops/pg-stat-statements/capture?limit=20",
        {}
      );
      toast.success("쿼리 통계를 캡처했습니다");
      setLastResult(result.slice(0, 5));
      await loadAll();
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      const message = getErrorMessage(error);
      setLastResult({ error: message });
      toast.error("쿼리 통계 캡처 실패", message);
    } finally {
      setCapturing(null);
    }
  }

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  return (
    <div className="ops-stack">
      <PerfValidationSummary />
      {loadFailures.length ? (
        <Alert role="alert" variant="destructive">
          <AlertTitle>일부 ops 데이터 로드 실패</AlertTitle>
          <AlertDescription>
            {loadFailures.map((failure) => <ErrorText className="block" key={failure}>{failure}</ErrorText>)}
          </AlertDescription>
        </Alert>
      ) : null}
      {recentFingerprintsMissing(releases) ? (
        <Alert role="alert" variant="destructive">
          <AlertTitle>최근 두 활성 릴리스의 데이터 지문이 없습니다</AlertTitle>
          <AlertDescription>
            표시된 이력의 데이터 동일성은 판정 불가입니다. 지문 계산 실패 사유를 확인하고
            현재 활성 릴리스의 지문을 복구하세요. version_token 변경만으로 데이터 변경을 판단하지 않습니다.
          </AlertDescription>
        </Alert>
      ) : null}
      <div className="grid two">
        <OpsTablePanel
          title="서빙 릴리스"
          caption="서빙 릴리스 목록"
          columns={servingReleaseColumns}
          emptyHint="서빙 릴리스가 없습니다."
          loading={initialLoading}
          rowKey={(r) => r.serving_release_id}
          rows={releases}
          actions={<RefreshButton busy={refreshing} onClick={() => void loadAll()} />}
        />

        <OpsTablePanel
          title="데이터셋 스냅샷"
          caption="데이터셋 스냅샷 목록"
          columns={datasetSnapshotColumns}
          emptyHint="데이터셋 스냅샷이 없습니다."
          loading={initialLoading}
          rowKey={(r) => r.dataset_snapshot_id}
          rows={snapshots}
        />

        <MaintenanceWindowPanel
          kind={kind}
          loading={initialLoading}
          onConfirm={createWindow}
          onKindChange={(nextKind) =>
            setWindowForm((current) => ({ ...current, kind: nextKind }))
          }
          onReasonChange={(nextReason) =>
            setWindowForm((current) => ({ ...current, reason: nextReason }))
          }
          reason={reason}
          windows={windows}
        />

        <OpsTablePanel
          title="테이블 통계 스냅샷"
          caption="테이블 통계 스냅샷 목록"
          columns={tableStatsColumns}
          emptyHint="테이블 통계 스냅샷이 없습니다."
          loading={initialLoading}
          rowKey={(r) => r.table_stats_snapshot_id}
          rows={stats}
          actions={
            <CaptureButton busy={capturing === "stats"} onClick={() => void captureStats()} />
          }
        />

        <OpsTablePanel
          title="쿼리 통계"
          description="pg_stat_statements 상위 쿼리 스냅샷"
          caption="pg_stat_statements 상위 쿼리 목록"
          columns={pgStatColumns}
          emptyHint="pg_stat_statements 스냅샷이 없습니다."
          loading={initialLoading}
          rowKey={(r) => r.pg_stat_snapshot_id}
          rows={pgStats}
          actions={
            <CaptureButton busy={capturing === "pgStats"} onClick={() => void capturePgStats()} />
          }
        />

        <OpsTablePanel
          title="아티팩트"
          caption="아티팩트 목록"
          columns={artifactColumns}
          emptyHint="아티팩트가 없습니다."
          loading={initialLoading}
          rowKey={(r) => r.artifact_id}
          rows={artifacts}
        />

        {isAdmin ? (
          <OpsTablePanel
            title="감사 이벤트"
            caption="감사 이벤트 목록"
            columns={auditEventColumns}
            emptyHint="감사 이벤트가 없습니다."
            loading={initialLoading}
            rowKey={(r) => r.audit_event_id}
            rows={auditEvents}
          />
        ) : null}

        <ActionResultPanel result={lastResult} />
      </div>
      {viewingRelease ? (
        <DatasetVersionDetailDialog
          release={viewingRelease}
          onClose={() => setViewingRelease(null)}
        />
      ) : null}
    </div>
  );
}

function MaintenanceWindowPanel({
  kind,
  loading,
  onConfirm,
  onKindChange,
  onReasonChange,
  reason,
  windows
}: {
  kind: MaintenanceWindowKind;
  loading: boolean;
  onConfirm: (confirmation: string) => void;
  onKindChange: (kind: MaintenanceWindowKind) => void;
  onReasonChange: (reason: string) => void;
  reason: string;
  windows: MaintenanceWindow[];
}) {
  const [confirmText, setConfirmText] = useState("");
  const kindMeta = maintenanceKindMeta[kind];
  const reasonValid = reason.trim().length >= REASON_MIN_LENGTH;
  const reasonInvalid = reason.length > 0 && !reasonValid;

  return (
    <Panel
      title="유지보수 윈도우"
      description="적재·복원 등 운영 작업 전에 선언하는 잠금 윈도우"
    >
      <div className="form-grid">
        <Field>
          <div className="flex items-center gap-1">
            <FieldLabel htmlFor="ops-kind">작업 종류</FieldLabel>
            <HelpTip label="작업 종류 도움말">
              서버 필드 <code>kind</code> — 유지보수 윈도우가 선언하는 작업 종류입니다.
            </HelpTip>
          </div>
          <NativeSelect
            id="ops-kind"
            value={kind}
            onChange={(event) => onKindChange(event.target.value as MaintenanceWindowKind)}
          >
            {maintenanceKinds.map((item) => (
              <option key={item} value={item}>
                {maintenanceKindMeta[item].label}
              </option>
            ))}
          </NativeSelect>
          <FieldDescription className="flex flex-wrap items-center gap-2">
            {kindMeta.dangerous ? <Badge tone="warn">위험</Badge> : null}
            <span>
              <code>{kind}</code> — {kindMeta.description}
            </span>
          </FieldDescription>
        </Field>
        <Field data-invalid={reasonInvalid || undefined}>
          <div className="flex items-center gap-1">
            <FieldLabel htmlFor="ops-reason">사유</FieldLabel>
            <HelpTip label="사유 도움말">
              서버 필드 <code>reason</code> — 감사 이력에 기록되는 필수 항목입니다.
            </HelpTip>
          </div>
          <Input
            id="ops-reason"
            value={reason}
            placeholder="예: 202606 전국 재적재 사전 점검"
            aria-invalid={reasonInvalid || undefined}
            onChange={(event) => onReasonChange(event.target.value)}
          />
          {reasonInvalid ? (
            <FieldError>사유를 {REASON_MIN_LENGTH}자 이상 입력하세요.</FieldError>
          ) : (
            <FieldDescription>필수 입력 ({REASON_MIN_LENGTH}자 이상)</FieldDescription>
          )}
        </Field>
        <ConfirmActionDialog
          trigger={
            <Button className="justify-self-start" disabled={!reasonValid} type="button">
              <ShieldCheck aria-hidden="true" size={16} />
              윈도우 등록
            </Button>
          }
          title="유지보수 윈도우를 등록할까요?"
          description={
            <>
              <code>{kind}</code> ({kindMeta.label}) 윈도우를 엽니다 — {kindMeta.description}
            </>
          }
          confirmLabel="윈도우 등록"
          confirmDisabled={confirmText !== "CONFIRM"}
          onOpenChange={(open) => {
            if (!open) setConfirmText("");
          }}
          onConfirm={() => onConfirm(confirmText)}
        >
          <TypedConfirmField
            phrase="CONFIRM"
            value={confirmText}
            onChange={setConfirmText}
            label="유지보수 윈도우 확인 문구"
          />
        </ConfirmActionDialog>
      </div>
      <TableSection
        caption="유지보수 윈도우 목록"
        columns={maintenanceWindowColumns}
        emptyHint="유지보수 윈도우가 없습니다."
        loading={loading}
        rowKey={(row) => row.maintenance_window_id}
        rows={windows}
      />
    </Panel>
  );
}

/** Panel + semantic VirtualTable 반복(7회)의 공용 셸. 로딩 중엔 Skeleton을 보여준다. */
function OpsTablePanel<T extends object>({
  title,
  description,
  actions,
  ...tableProps
}: {
  title: string;
  description?: React.ReactNode;
  actions?: React.ReactNode;
} & TableSectionProps<T>) {
  return (
    <Panel actions={actions} description={description} title={title}>
      <TableSection {...tableProps} />
    </Panel>
  );
}

type TableSectionProps<T> = {
  caption: string;
  columns: VirtualColumn<T>[];
  emptyHint: string;
  loading: boolean;
  rowKey: (row: T) => string;
  rows: T[];
};

function TableSection<T extends object>({ caption, columns, emptyHint, loading, rowKey, rows }: TableSectionProps<T>) {
  if (loading) {
    return (
      <div className="grid gap-2" aria-busy="true">
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-8 w-full" />
      </div>
    );
  }
  return (
    <VirtualTable
      as="table"
      caption={caption}
      columns={columns}
      emptyHint={emptyHint}
      rowKey={rowKey}
      rows={rows}
    />
  );
}

function CaptureButton({ busy, onClick }: { busy: boolean; onClick: () => void }) {
  return (
    <AdminButton
      loading={busy}
      onClick={onClick}
      size="sm"
      type="button"
      variant="outline"
    >
      <Play aria-hidden="true" size={16} />
      캡처
    </AdminButton>
  );
}
