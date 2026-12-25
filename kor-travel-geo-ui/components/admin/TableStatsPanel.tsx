"use client";

import { ErrorText } from "@kor-travel/ui/request-id-note";
import { useQuery } from "@tanstack/react-query";
import { RefreshButton } from "@kor-travel/ui/refresh-button";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Panel } from "@/components/ui/Panel";
import { Skeleton } from "@/components/ui/skeleton";
import { type VirtualColumn, VirtualTable } from "@/components/ui/VirtualTable";
import { getErrorMessage, requestJson, type TableStat } from "@/lib/api";
import { formatBytes } from "@kor-travel/ui/ops";
import { tableDescription } from "@/lib/table-descriptions";

const columns: VirtualColumn<TableStat>[] = [
  {
    key: "table_name",
    header: "테이블",
    sortValue: (r) => r.table_name,
    cell: (r) => r.table_name
  },
  {
    key: "description",
    header: "설명",
    cellClassName: "table-description",
    cell: (r) => tableDescription(r.table_name)
  },
  {
    key: "row_count",
    header: "추정 행 수",
    align: "right",
    sortValue: (r) => r.row_count,
    // 분석 이력이 있어도 n_live_tup은 추정치다. API 플래그는 통계 기준 유무만 구분한다.
    cell: (r) => (
      <span title={r.row_count_estimated
        ? "vacuum/analyze 기록이 없어 오차가 클 수 있는 추정치입니다. 정확한 행 수는 별도 검증이 필요합니다."
        : "통계 기반 추정치입니다. 분석 이력이 있어도 실제 건수와 다를 수 있습니다."}>
        <span aria-hidden="true">≈ </span>
        <span className="sr-only">약 </span>
        {r.row_count.toLocaleString()}
        <span className="sr-only">, 추정치</span>
      </span>
    )
  },
  {
    key: "size_bytes",
    header: "크기",
    align: "right",
    sortValue: (r) => r.size_bytes ?? null,
    cell: (r) => formatBytes(r.size_bytes)
  },
  {
    key: "updated_at",
    header: "통계 갱신",
    sortValue: (r) => r.updated_at ?? null,
    cell: (r) => r.updated_at ?? "-"
  }
];

export function TableStatsPanel() {
  const { data, error, isError, isFetching, isPending, refetch } = useQuery({
    queryKey: ["admin-tables"],
    queryFn: () => requestJson<TableStat[]>("/admin/tables")
  });

  return (
    <Panel
      title="PostgreSQL 테이블"
      actions={<RefreshButton busy={isFetching} onClick={() => void refetch()} />}
    >
      {isPending ? (
        <div aria-hidden="true" className="grid gap-2">
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
        </div>
      ) : isError ? (
        <Alert role="alert" variant="destructive">
          <AlertTitle>테이블 통계를 불러오지 못했습니다</AlertTitle>
          <AlertDescription>
            <p><ErrorText>{getErrorMessage(error)}</ErrorText></p>
            <Button onClick={() => void refetch()} size="sm" type="button" variant="outline">
              다시 시도
            </Button>
          </AlertDescription>
        </Alert>
      ) : (
        <>
          <VirtualTable
            as="table"
            caption="PostgreSQL 테이블 통계"
            columns={columns}
            emptyHint="테이블 통계가 없습니다."
            getSearchText={(r) => `${r.table_name} ${tableDescription(r.table_name)}`}
            rowKey={(r) => r.table_name}
            rows={data ?? []}
            searchPlaceholder="테이블 검색"
          />
          {(data ?? []).length > 0 ? (
            <p className="table-stats-legend">
              표시된 행 수는 통계 기반 추정치입니다. 통계 갱신 시각은 적재 완료 시각이 아닙니다.
              정확한 건수는 <code>count(*)</code> 등 별도 검증으로 확인합니다.
            </p>
          ) : null}
        </>
      )}
    </Panel>
  );
}
