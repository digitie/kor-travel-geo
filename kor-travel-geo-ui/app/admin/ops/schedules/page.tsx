import type { Metadata } from "next";
import { ScheduleBoardScreen } from "@/components/admin/ops/ScheduleBoardScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsSchedules.title,
  description: ADMIN_PAGES.opsSchedules.description
};

export default function OpsSchedulesPage() {
  return <ScheduleBoardScreen />;
}
