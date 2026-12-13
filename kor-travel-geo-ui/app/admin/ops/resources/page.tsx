import type { Metadata } from "next";
import { ResourceScreen } from "@/components/admin/ops/ResourceScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsResources.title,
  description: ADMIN_PAGES.opsResources.description
};

export default function OpsResourcesPage() {
  return <ResourceScreen />;
}
