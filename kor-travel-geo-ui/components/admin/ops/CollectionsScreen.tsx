// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { OpsCollectionsScreen, type OpsCollectionsView } from "@kor-travel/ui/ops-collections";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { OpsScreenFrame } from "@/components/admin/ops/OpsScreenFrame";
import { ADMIN_PAGES } from "@/lib/admin-pages";
import { OPS_COLLECTION_LINKS } from "@/lib/ops/links";
import { readGeoOps } from "@/lib/ops/log-read";

/** 정기 작업의 일정과 부하. Geo의 일정은 모두 운영 작업이라 보기만 한다(`actions` 없음). */
export function CollectionsScreen({ view }: { view: OpsCollectionsView }) {
  return (
    <OpsScreenFrame title={ADMIN_PAGES.opsCollections.title} description={ADMIN_PAGES.opsCollections.description}>
      <GeoOpsSession access="read">
        <OpsCollectionsScreen read={readGeoOps} view={view} links={OPS_COLLECTION_LINKS} />
      </GeoOpsSession>
    </OpsScreenFrame>
  );
}
