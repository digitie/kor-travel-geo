// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

import { createOpsSessionEvents } from "@kor-travel/ui/ops";

const events = createOpsSessionEvents("kor-travel-geo:logout");
export const invalidateGeoOpsSession = events.invalidate;
export const notifyGeoLogout = events.logout;
export const subscribeGeoLogout = events.subscribe;
