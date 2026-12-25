// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { createOpsReaders } from "@kor-travel/ui/ops";
import { opsGet } from "@/lib/ops/api";
import { invalidateGeoOpsSession } from "@/lib/ops/session-events";

export const REQUEST_SAMPLE_NOTE = "요청 로그에는 일반 조회의 10%와 오류·1초 이상 걸린 요청·쓰기 요청이 기록됩니다.";

export const { read: readGeoOps, logs, calls } = createOpsReaders(opsGet, invalidateGeoOpsSession);
