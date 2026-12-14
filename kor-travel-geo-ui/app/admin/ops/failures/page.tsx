import type { Metadata } from "next";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { FailureInboxScreen } from "@/components/admin/ops/FailureInboxScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsFailures.title,
  description: ADMIN_PAGES.opsFailures.description
};

export default async function OpsFailuresPage({
  searchParams
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { signature } = await searchParams;
  const value = typeof signature === "string" && signature ? signature : null;
  // 서명마다 화면 상태(필터·cursor)를 새로 시작한다.
  return (
    <GeoOpsSession access="read">
      <FailureInboxScreen key={value ?? ""} signature={value} />
    </GeoOpsSession>
  );
}
