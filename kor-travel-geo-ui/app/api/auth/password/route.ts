import type { NextRequest } from "next/server";
import { isSameOriginRequest } from "@kor-travel/ui/admin-request";
import { adminPasswordRotation, requestHasValidSession } from "@/lib/auth";

export const runtime = "nodejs";

export async function GET(request: NextRequest) {
  return adminPasswordRotation().handle(request, await requestHasValidSession(request), false);
}

export async function POST(request: NextRequest) {
  return adminPasswordRotation().handle(
    request,
    await requestHasValidSession(request),
    isSameOriginRequest(request, { trustForwardedHeaders: true })
  );
}
