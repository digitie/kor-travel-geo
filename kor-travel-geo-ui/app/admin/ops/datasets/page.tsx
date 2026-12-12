import type { Metadata } from "next";
import { DatasetFreshnessScreen } from "@/components/admin/ops/DatasetFreshnessScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsDatasets.title,
  description: ADMIN_PAGES.opsDatasets.description
};

export default function OpsDatasetsPage() {
  return <DatasetFreshnessScreen />;
}
