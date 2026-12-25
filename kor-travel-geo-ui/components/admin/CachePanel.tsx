"use client";

import { ErrorText } from "@kor-travel/ui/request-id-note";
import { useCallback, useEffect, useState } from "react";
import { RefreshButton } from "@kor-travel/ui/refresh-button";
import { StatStrip } from "@/components/admin/shared/StatStrip";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { Panel } from "@/components/ui/Panel";
import { CacheMetrics, getErrorMessage, requestJson } from "@/lib/api";

// T-310: 기본 조회는 geo_cache를 scan하지 않는 통계 기반 추정치다. 전수 집계는 공용 DB에
// 부담이 커서 "정확히 세기"를 눌렀을 때만 요청한다(API statement_timeout이 상한).
const ESTIMATE_PATH = "/admin/cache/metrics";
const EXACT_PATH = "/admin/cache/metrics?exact=true";

export function CachePanel() {
  const [metrics, setMetrics] = useState<CacheMetrics | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (path: string) => {
    setBusy(path);
    try {
      setMetrics(await requestJson<CacheMetrics>(path));
      setError(null);
    } catch (loadError) {
      setError(getErrorMessage(loadError));
    } finally {
      setBusy(null);
    }
  }, []);

  useEffect(() => {
    void load(ESTIMATE_PATH);
  }, [load]);

  const loading = metrics === null && error === null;

  return (
    <Panel
      title="캐시 지표"
      badges={<CacheMetricBadges metrics={metrics} />}
      actions={
        <>
          <AdminButton
            type="button"
            variant="outline"
            size="sm"
            disabled={busy === ESTIMATE_PATH}
            loading={busy === EXACT_PATH}
            onClick={() => void load(EXACT_PATH)}
          >
            정확히 세기
          </AdminButton>
          <RefreshButton
            busy={busy === ESTIMATE_PATH}
            disabled={busy === EXACT_PATH}
            onClick={() => void load(ESTIMATE_PATH)}
          />
        </>
      }
    >
      {error ? (
        <Alert role="alert" variant="destructive">
          <AlertDescription><ErrorText>{error}</ErrorText></AlertDescription>
        </Alert>
      ) : null}
      <CacheMetricTiles metrics={metrics} loading={loading} />
    </Panel>
  );
}

function CacheMetricBadges({ metrics }: { metrics: CacheMetrics | null }) {
  if (!metrics) return null;
  const exact = metrics.exact === true;
  return (
    <>
      <Badge tone={metrics.enabled ? "ok" : "neutral"}>
        {metrics.enabled ? "캐시 사용 중" : "캐시 비활성"}
      </Badge>
      <Badge tone={exact ? "info" : "neutral"}>{exact ? "정확 집계" : "추정치"}</Badge>
    </>
  );
}

function CacheMetricTiles({
  metrics,
  loading
}: {
  metrics: CacheMetrics | null;
  loading: boolean;
}) {
  const exact = metrics?.exact === true;
  return (
    <StatStrip
      ariaLabel="캐시 수치"
      isLoading={loading}
      items={[
        {
          label: "저장된 항목",
          value: metrics?.entries,
          caption: exact ? "캐시에 저장된 항목 수" : "캐시 항목 수 (DB 통계 추정)"
        },
        {
          label: "적중",
          value: metrics?.hits,
          caption: exact ? "현재 항목의 적중 합계" : "통계 초기화 이후 적중 누적 (추정)"
        },
        {
          label: "만료된 항목",
          value: metrics?.expired,
          caption: "만료됐지만 아직 남아 있는 항목 수"
        }
      ]}
    />
  );
}
