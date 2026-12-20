import type { Metadata } from "next";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { SettingsPanel } from "@/components/admin/SettingsPanel";
import { PageHeader } from "@/components/ui/PageHeader";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.settings.title,
  description: ADMIN_PAGES.settings.description
};

export default function SettingsPage() {
  return (
    <>
      <PageHeader
        title={ADMIN_PAGES.settings.title}
        description={ADMIN_PAGES.settings.description}
      />
      <GeoOpsSession clearOnFocus access="read"><SettingsPanel /></GeoOpsSession>
    </>
  );
}
