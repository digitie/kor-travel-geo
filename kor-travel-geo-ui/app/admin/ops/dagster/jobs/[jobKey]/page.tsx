import type { Metadata } from "next";
import { JobDetailScreen } from "@/components/admin/ops/JobDetailScreen";
import { decodeRouteParam } from "@/lib/ops/route-params";

export const metadata: Metadata = { title: "job 상세" };

export default async function OpsJobPage({ params }: { params: Promise<{ jobKey: string }> }) {
  const { jobKey } = await params;
  return <JobDetailScreen jobKey={decodeRouteParam(jobKey)} />;
}
