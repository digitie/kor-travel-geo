// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { AdminLoginPage } from "@kor-travel/ui/login-form";
import { GEO_ADMIN_AREA, GEO_RAIL_SERVICE } from "@/lib/admin-pages";

export function LoginForm({ nextPath }: { nextPath: string }) {
  return (
    <AdminLoginPage
      brand={GEO_ADMIN_AREA}
      railService={GEO_RAIL_SERVICE}
      surfaceClassName="geo-common-surface"
      defaultUsername="admin"
      nextPath={nextPath}
      timeoutMs={25_000}
      testId="geo-common-login"
    />
  );
}
