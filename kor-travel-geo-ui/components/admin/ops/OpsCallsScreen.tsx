// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { CallExplorer } from "@kor-travel/ui/ops";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { opsRequestHref } from "@/lib/ops/links";
import { calls, REQUEST_SAMPLE_NOTE } from "@/lib/ops/log-read";
import { GeoOpsSession } from "./GeoOpsSession";
import { OpsScreenFrame } from "./OpsScreenFrame";

export function OpsCallsScreen() {
  const { title, description } = ADMIN_PAGES.opsCalls;
  return (
    <OpsScreenFrame title={title} description={description} section="">
      <GeoOpsSession>
        <h2 className="mb-4 text-ops-title leading-[1.3] font-extrabold tracking-tight sm:text-ops-title-wide">{title}</h2>
        <p className="mb-3 text-ops-note text-text-secondary">{REQUEST_SAMPLE_NOTE}</p>
        <CallExplorer
          className="min-w-0 grid-cols-1"
          {...calls}
          requestHref={opsRequestHref}
        />
      </GeoOpsSession>
    </OpsScreenFrame>
  );
}
