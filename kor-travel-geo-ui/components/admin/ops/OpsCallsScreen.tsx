// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import {
  CallExplorer,
  type CallExplorerProps,
  type OpsInboundRequestRecord,
  type OpsOutboundCallsData
} from "@kor-travel/ui/ops";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { opsRequestHref } from "@/lib/ops/links";
import { readGeoOps, REQUEST_SAMPLE_NOTE } from "@/lib/ops/log-read";
import { GeoOpsSession } from "./GeoOpsSession";
import { OpsScreenFrame } from "./OpsScreenFrame";

const fetchOutbound: CallExplorerProps["fetchOutbound"] = async signal => {
  // 집계 시작·종료 시각은 서버의 최근 24시간 기준을 따른다.
  const { data, meta } = await readGeoOps<OpsOutboundCallsData>(signal, "/calls/outbound");
  return { data, sources: meta.sources };
};

// Common의 JSON 보기와 복사에는 공개 열만 전달한다. 원본 URL이나 클라이언트 정보는 제외한다.
function publicRequest(row: OpsInboundRequestRecord): OpsInboundRequestRecord {
  const { request_log_id, request_id, at, method, route, status, duration_ms, error_code } = row;
  const path = route.startsWith("/") && !route.startsWith("//") ? route.split(/[?#]/, 1)[0] : "—";
  return { request_log_id, request_id, at, method, route: path, status, duration_ms, error_code };
}

const fetchInbound: NonNullable<CallExplorerProps["fetchInbound"]> = async ({ pageSize, cursor }, signal) => {
  const { data, meta } = await readGeoOps<{ items: OpsInboundRequestRecord[] }>(
    signal, "/calls/inbound", { page_size: pageSize, cursor }
  );
  return { items: data.items.map(publicRequest), nextCursor: meta.page?.next_cursor, sources: meta.sources };
};

export function OpsCallsScreen() {
  const { title, description } = ADMIN_PAGES.opsCalls;
  return (
    <OpsScreenFrame title={title} description={description} section="">
      <GeoOpsSession>
        <h2 className="mb-4 text-[22px] leading-[1.3] font-extrabold tracking-tight sm:text-[28px]">{title}</h2>
        <p className="mb-3 text-[13px] text-text-secondary">{REQUEST_SAMPLE_NOTE}</p>
        <CallExplorer
          className="min-w-0 grid-cols-1"
          fetchOutbound={fetchOutbound}
          fetchInbound={fetchInbound}
          requestHref={opsRequestHref}
        />
      </GeoOpsSession>
    </OpsScreenFrame>
  );
}
