import { uiMetrics } from "@/lib/metrics";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export function POST(request: Request) {
  return uiMetrics.handleWebVitalBeacon(request);
}
