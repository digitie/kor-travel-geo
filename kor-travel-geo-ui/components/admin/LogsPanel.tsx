"use client";

import { withRequestId } from "@kor-travel/ui/request-id";
import { ErrorText } from "@kor-travel/ui/request-id-note";
import { useState } from "react";
import { withOccurrenceKeys } from "@kor-travel/ui/admin-lists";
import { prepareOpsStaticLog, useOpsQuery } from "@kor-travel/ui/ops";
import { RefreshButton } from "@kor-travel/ui/refresh-button";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { NativeSelect } from "@/components/ui/native-select";
import { Panel } from "@/components/ui/Panel";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api";
import { opsErrorMessage } from "@/lib/ops/api";
import { useGeoOpsRequest } from "@/lib/ops/use-geo-ops-signal";

const LIMIT_OPTIONS = [50, 200, 500] as const;

export function LogsPanel() {
  const request = useGeoOpsRequest();
  const [limit, setLimit] = useState<number>(200);
  const query = useOpsQuery(["load-logs", limit], (signal) =>
    request<string[]>("/admin/logs?limit=" + limit, undefined, signal)
  );
  const lines = query.data;
  // 실패 본문과 오류 코드는 로그 원문을 포함할 수 있어 상태만 표시한다.
  const failure = query.error instanceof ApiError ? query.error : null;
  const error = query.failed ? withRequestId(opsErrorMessage(failure?.status ?? 0, null), failure?.requestId) : null;

  return (
    <Panel
      title="최근 로그"
      actions={
        <>
          <span className="w-24 shrink-0">
            <NativeSelect
              aria-label="표시 줄 수"
              value={String(limit)}
              onChange={(event) => setLimit(Number(event.target.value))}
            >
              {LIMIT_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}줄
                </option>
              ))}
            </NativeSelect>
          </span>
          <RefreshButton busy={query.loading} onClick={query.retry} />
        </>
      }
    >
      {error ? (
        <Alert role="alert" variant="destructive">
          <AlertDescription><ErrorText>{error}</ErrorText></AlertDescription>
        </Alert>
      ) : null}
      {lines === undefined ? (
        error ? null : <Skeleton className="h-48 w-full" />
      ) : (
        <pre className="json-box">{lines.length === 0 ? "NO LOGS" : renderLogLines(lines)}</pre>
      )}
    </Panel>
  );
}

/** 로그 레벨별 강조 — ERROR 계열은 붉게, WARN 계열은 노랗게 (어두운 json-box 배경 기준). */
function logLineClass(line: string): string | undefined {
  if (/\b(ERROR|CRITICAL|FATAL)\b/.test(line)) return "font-semibold text-red-300";
  if (/\bWARN(ING)?\b/.test(line)) return "text-amber-300";
  return undefined;
}

function renderLogLines(lines: string[]) {
  return withOccurrenceKeys(prepareOpsStaticLog(lines).shown, (line) => line).map(({ key, value }) => (
    <span className={logLineClass(value)} key={key}>
      {value}
      {"\n"}
    </span>
  ));
}
