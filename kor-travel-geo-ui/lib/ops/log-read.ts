// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { opsGet, OpsRequestError } from "@/lib/ops/api";
import { invalidateGeoOpsSession } from "@/lib/ops/session-events";

export const REQUEST_SAMPLE_NOTE = "요청 로그에는 일반 조회의 10%와 오류·1초 이상 걸린 요청·쓰기 요청이 기록됩니다.";

// 로그 권한이 취소되면 다른 탭 패널에 남은 조회 결과까지 폐기한다.
export async function readGeoOps<T>(signal: AbortSignal, path: string, params?: Parameters<typeof opsGet>[1]) {
  try {
    return await opsGet<T>(path, params, signal);
  } catch (error) {
    if (!signal.aborted && error instanceof OpsRequestError && (error.status === 401 || error.status === 403)) {
      invalidateGeoOpsSession();
    }
    throw error;
  }
}
