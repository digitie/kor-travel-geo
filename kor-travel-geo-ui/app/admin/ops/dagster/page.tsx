import type { Metadata } from "next";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { DagsterCatalogScreen } from "@/components/admin/ops/DagsterCatalogScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsDagster.title,
  description: ADMIN_PAGES.opsDagster.description
};

export default function OpsDagsterPage() {
  return (
    <GeoOpsSession access="read">
      <DagsterCatalogScreen />
    </GeoOpsSession>
  );
}
