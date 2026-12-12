import type { Metadata } from "next";
import { DagsterCatalogScreen } from "@/components/admin/ops/DagsterCatalogScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsDagster.title,
  description: ADMIN_PAGES.opsDagster.description
};

export default function OpsDagsterPage() {
  return <DagsterCatalogScreen />;
}
