"use client";

import { OpsResourceScreen, type OpsResources } from "@kor-travel/ui/ops";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { opsErrorText } from "@/lib/ops/api";
import { readGeoOps } from "@/lib/ops/log-read";

export function ResourceScreen() {
  return (
    <OpsScreenFrame title={ADMIN_PAGES.opsResources.title} description={ADMIN_PAGES.opsResources.description}>
      <GeoOpsSession access="metrics">
        <OpsResourceScreen
          loadResources={signal => readGeoOps<OpsResources>(signal, "/resources")}
          errorMessage={opsErrorText}
        />
      </GeoOpsSession>
    </OpsScreenFrame>
  );
}
