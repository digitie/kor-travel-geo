import type { Metadata } from "next";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { OpsPanel } from "@/components/admin/OpsPanel";
import { PageHeader } from "@/components/ui/PageHeader";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsHistory.title,
  description: ADMIN_PAGES.opsHistory.description
};

/** 운영 콘솔 앱 확장 칸(`/ops/x/<section>`) — geo 운영 이력·릴리스·스냅샷·유지보수 창. */
export default function OpsHistoryPage() {
  return (
    <GeoOpsSession access="read">
      <PageHeader title={ADMIN_PAGES.opsHistory.title} description={ADMIN_PAGES.opsHistory.description} />
      <OpsPanel />
    </GeoOpsSession>
  );
}
