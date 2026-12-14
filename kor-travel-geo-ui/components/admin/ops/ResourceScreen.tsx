"use client";

import { OpsResourceScreen, type OpsResources } from "@kor-travel/ui/ops";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { opsErrorMessage, opsErrorText, opsGet, OpsRequestError } from "@/lib/ops/api";

export function ResourceScreen() {
  return (
    <OpsScreenFrame title={ADMIN_PAGES.opsResources.title} description={ADMIN_PAGES.opsResources.description}>
      <GeoOpsSession deniedCode="METRICS_DENIED">
        <OpsResourceScreen
          loadResources={signal => opsGet<OpsResources>("/resources", undefined, signal)}
          errorMessage={error => error instanceof OpsRequestError && error.status === 403
            ? opsErrorMessage(403, "METRICS_DENIED")
            : opsErrorText(error)}
        />
      </GeoOpsSession>
    </OpsScreenFrame>
  );
}
