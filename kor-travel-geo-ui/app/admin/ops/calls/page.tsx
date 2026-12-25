// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import type { Metadata } from "next";
import { OpsCallsScreen } from "@/components/admin/ops/OpsCallsScreen";
import { ADMIN_PAGES } from "@/lib/admin-pages";

export const metadata: Metadata = {
  title: ADMIN_PAGES.opsCalls.title,
  description: ADMIN_PAGES.opsCalls.description
};

export default function OpsCallsPage() {
  return <OpsCallsScreen />;
}
