"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { isOpsAccessDenied, OpsScreenFallback, ResourceBoard, type OpsResources } from "@kor-travel/ui/ops";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { useAdminRuntime } from "@/lib/admin-runtime";
import { opsErrorMessage, opsErrorText, opsGet } from "@/lib/ops/api";
import { canReadLogsAndMetrics } from "@/lib/roles";

export function ResourceScreen() {
  const { sessionRoles, sessionRolesError } = useAdminRuntime();
  const [denied, setDenied] = useState<string | null>(null);
  const error = sessionRolesError
    ? opsErrorMessage(500, "ADMIN_SESSION_ROLES_INVALID")
    : canReadLogsAndMetrics(sessionRoles) ? denied : opsErrorMessage(403, "METRICS_DENIED");

  return (
    <OpsScreenFrame title={ADMIN_PAGES.opsResources.title} description={ADMIN_PAGES.opsResources.description}>
      {error ? <OpsScreenFallback slot="resource-board" error={error} /> : <Resources onDenied={setDenied} />}
    </OpsScreenFrame>
  );
}

function Resources({ onDenied }: { onDenied: (message: string) => void }) {
  const query = useQuery({
    queryKey: ["ops", "resources"],
    queryFn: ({ signal }) =>
      opsGet<OpsResources>("/resources", undefined, signal).catch(error => {
        if (!signal.aborted && isOpsAccessDenied(error)) {
          onDenied(opsErrorText(error) ?? opsErrorMessage(403, "METRICS_DENIED"));
        }
        throw error;
      }),
    gcTime: 0,
    refetchInterval: 30_000,
    retry: false
  });
  return (
    <ResourceBoard
      data={query.data?.data}
      meta={query.data?.meta}
      loading={query.isPending}
      error={opsErrorText(query.error)}
      onRetry={() => void query.refetch()}
    />
  );
}
