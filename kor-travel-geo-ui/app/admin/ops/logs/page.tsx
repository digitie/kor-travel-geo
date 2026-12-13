import type { Metadata } from "next";
import { isValidRequestId } from "@kor-travel/ui/ops";
import { OpsLogsScreen } from "@/components/admin/ops/OpsLogsScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsLogs.title,
  description: ADMIN_PAGES.opsLogs.description
};

export default async function OpsLogsPage({
  searchParams
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { request_id } = await searchParams;
  const initialRequestId = isValidRequestId(request_id) ? request_id : undefined;
  return <OpsLogsScreen key={initialRequestId} initialRequestId={initialRequestId} />;
}
