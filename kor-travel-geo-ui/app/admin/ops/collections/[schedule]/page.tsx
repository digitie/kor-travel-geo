import type { Metadata } from "next";
import { CollectionsScreen } from "@/components/admin/ops/CollectionsScreen";
import { decodeRouteParam } from "@/lib/ops/route-params";

export const metadata: Metadata = { title: "수집 일정 상세" };

export default async function OpsCollectionPage({ params }: { params: Promise<{ schedule: string }> }) {
  const { schedule } = await params;
  return <CollectionsScreen view={{ name: "detail", schedule: decodeRouteParam(schedule) }} />;
}
