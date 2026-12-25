// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useCallback, useLayoutEffect, useRef } from "react";
import { isOpsAccessDenied } from "@kor-travel/ui/ops";
import { postJson, requestJson } from "@/lib/api";
import { invalidateGeoOpsSession } from "@/lib/ops/session-events";

/** 이전 세션의 응답과 재시도가 새 세션의 화면에 영향을 주지 않게 한다. */
export function useGeoOpsSignal() {
  const active = useRef<AbortController | null>(null);
  useLayoutEffect(() => {
    const controller = new AbortController();
    active.current = controller;
    return () => controller.abort();
  }, []);
  return useCallback(() => active.current?.signal ?? AbortSignal.abort(), []);
}

/** Geo 확장 화면은 공용 운영 API와 달리 기존 /admin 응답을 그대로 읽는다. */
export function useGeoOpsRequest() {
  const getSignal = useGeoOpsSignal();
  return useCallback(async <T>(path: string, body?: unknown, requestSignal?: AbortSignal): Promise<T> => {
    const session = getSignal();
    const signal = requestSignal ? AbortSignal.any([session, requestSignal]) : session;
    signal.throwIfAborted();
    try {
      const result = body === undefined
        ? await requestJson<T>(path, { signal })
        : await postJson<T>(path, body, signal);
      signal.throwIfAborted();
      return result;
    } catch (error) {
      signal.throwIfAborted();
      if (isOpsAccessDenied(error)) invalidateGeoOpsSession();
      throw error;
    }
  }, [getSignal]);
}
