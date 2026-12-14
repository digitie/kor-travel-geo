import type { Metadata } from "next";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { JobDetailScreen } from "@/components/admin/ops/JobDetailScreen";
import { decodeRouteParam } from "@/lib/ops/route-params";

export const metadata: Metadata = { title: "job 상세" };

export default async function OpsJobPage({ params }: { params: Promise<{ jobKey: string }> }) {
  const { jobKey } = await params;
  return (
    <GeoOpsSession access="read">
      <JobDetailScreen jobKey={decodeRouteParam(jobKey)} />
    </GeoOpsSession>
  );
}
