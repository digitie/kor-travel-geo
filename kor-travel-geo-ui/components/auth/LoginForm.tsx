// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { AdminLoginPage } from "@kor-travel/ui/login-form";
import { GEO_ADMIN_AREA } from "@/lib/admin-pages";

export function LoginForm({ nextPath }: { nextPath: string }) {
  return (
    <AdminLoginPage
      brand={GEO_ADMIN_AREA}
      surfaceClassName="geo-common-surface"
      defaultUsername="admin"
      nextPath={nextPath}
      timeoutMs={25_000}
      testId="geo-common-login"
    />
  );
}
