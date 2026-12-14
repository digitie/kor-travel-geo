import type { Metadata } from "next";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { DatasetFreshnessScreen } from "@/components/admin/ops/DatasetFreshnessScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsDatasets.title,
  description: ADMIN_PAGES.opsDatasets.description
};

export default function OpsDatasetsPage() {
  return (
    <GeoOpsSession access="read">
      <DatasetFreshnessScreen />
    </GeoOpsSession>
  );
}
