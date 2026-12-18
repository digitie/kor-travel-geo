"use client";

import { createWebVitalsBeacon } from "@kor-travel/ui/web-vitals-beacon";
import { useReportWebVitals } from "next/web-vitals";

// 모듈 최상위에서 한 번 만든다 — useReportWebVitals는 콜백이 바뀌면 다시 구독하고 이전 구독을 풀지 않는다.
// 기본 제외 경로 /login(세션 없는 화면의 401 소음, issue #515)과 보고 시점 location.pathname 읽기는 공용 콜백이 한다.
const reportWebVital = createWebVitalsBeacon();

export function WebVitalsReporter() {
  useReportWebVitals(reportWebVital);
  return null;
}
