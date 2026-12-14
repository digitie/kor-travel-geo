import type { Metadata } from "next";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { RunDetailScreen } from "@/components/admin/ops/RunDetailScreen";
import { decodeRouteParam } from "@/lib/ops/route-params";

export const metadata: Metadata = { title: "실행 상세" };

export default async function OpsRunPage({ params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params;
  return (
    <GeoOpsSession access="read">
      <RunDetailScreen runId={decodeRouteParam(runId)} />
    </GeoOpsSession>
  );
}
