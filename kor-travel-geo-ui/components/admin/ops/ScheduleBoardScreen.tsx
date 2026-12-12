"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { ScheduleBoard, type OpsScheduleList, type ScheduleBoardLinks } from "@kor-travel/ui/ops";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { createOpsActionHandlers, opsErrorText, opsGet } from "@/lib/ops/api";
import { opsJobHref, opsRunHref } from "@/lib/ops/links";

const LINKS: ScheduleBoardLinks = { job: opsJobHref, run: opsRunHref };

/**
 * 스케줄·센서(`GET /v1/ops/dagster/schedules`). geo는 `dagster.schedule`·`dagster.sensor` topic을 내지 않아
 * 실시간 구독 없이 스냅샷과 동작 뒤 재조회만 쓴다.
 */
export function ScheduleBoardScreen() {
  const query = useQuery({
    queryKey: ["ops", "schedules"],
    queryFn: ({ signal }) => opsGet<OpsScheduleList>("/dagster/schedules", undefined, signal),
    staleTime: 0
  });
  const { refetch } = query;
  const actions = useMemo(() => createOpsActionHandlers(() => void refetch()), [refetch]);
  return (
    <OpsScreenFrame title={ADMIN_PAGES.opsSchedules.title} description={ADMIN_PAGES.opsSchedules.description}>
      <ScheduleBoard
        items={query.data?.data.items ?? null}
        meta={query.data?.meta}
        links={LINKS}
        actions={actions}
        loading={query.isPending}
        error={opsErrorText(query.error)}
        onRetry={() => void refetch()}
      />
    </OpsScreenFrame>
  );
}
