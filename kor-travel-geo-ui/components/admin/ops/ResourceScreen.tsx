"use client";

import { useQuery } from "@tanstack/react-query";
import { ResourceBoard, type OpsResources } from "@kor-travel/ui/ops";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { OpsRequestError, opsErrorText, opsGet } from "@/lib/ops/api";

export function ResourceScreen() {
  const query = useQuery({
    queryKey: ["ops", "resources"],
    queryFn: ({ signal }) => opsGet<OpsResources>("/resources", undefined, signal),
    refetchInterval: ({ state }) =>
      state.error instanceof OpsRequestError && [401, 403].includes(state.error.status) ? false : 30_000,
    retry: false
  });
  return (
    <OpsScreenFrame title={ADMIN_PAGES.opsResources.title} description={ADMIN_PAGES.opsResources.description}>
      <ResourceBoard
        data={query.data?.data}
        meta={query.data?.meta}
        loading={query.isPending}
        error={opsErrorText(query.error)}
        onRetry={() => void query.refetch()}
      />
    </OpsScreenFrame>
  );
}
