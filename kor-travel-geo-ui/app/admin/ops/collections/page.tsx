import type { Metadata } from "next";
import { CollectionsScreen } from "@/components/admin/ops/CollectionsScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsCollections.title,
  description: ADMIN_PAGES.opsCollections.description
};

export default function OpsCollectionsPage() {
  return <CollectionsScreen view={{ name: "list" }} />;
}
