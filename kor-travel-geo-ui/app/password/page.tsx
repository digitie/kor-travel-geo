// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { Metadata } from "next";
import { AdminFirstPasswordPage } from "@kor-travel/ui/settings-accounts";
import { GEO_ADMIN_AREA, GEO_RAIL_SERVICE } from "@/lib/admin-pages";

export const metadata: Metadata = { title: "새 비밀번호" };

/** 임시 비밀번호로 로그인한 계정이 먼저 오는 화면. 공개 경로가 아니다. */
export default function PasswordPage() {
  return (
    <AdminFirstPasswordPage
      brand={GEO_ADMIN_AREA}
      railService={GEO_RAIL_SERVICE}
      surfaceClassName="geo-common-surface"
    />
  );
}
