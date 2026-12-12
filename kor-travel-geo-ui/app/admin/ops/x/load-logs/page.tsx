import type { Metadata } from "next";
import { LogsPanel } from "@/components/admin/LogsPanel";
import { PageHeader } from "@/components/ui/PageHeader";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsLoadLogs.title,
  description: ADMIN_PAGES.opsLoadLogs.description
};

export default function OpsLoadLogsPage() {
  return (
    <>
      <PageHeader
        title={ADMIN_PAGES.opsLoadLogs.title}
        description={ADMIN_PAGES.opsLoadLogs.description}
      />
      <LogsPanel />
    </>
  );
}
