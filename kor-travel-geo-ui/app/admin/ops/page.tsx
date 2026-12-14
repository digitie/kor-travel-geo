import type { Metadata } from "next";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { OpsOverviewScreen } from "@/components/admin/ops/OpsOverviewScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsOverview.title,
  description: ADMIN_PAGES.opsOverview.description
};

export default function OpsOverviewPage() {
  return (
    <GeoOpsSession access="read">
      <OpsOverviewScreen />
    </GeoOpsSession>
  );
}
