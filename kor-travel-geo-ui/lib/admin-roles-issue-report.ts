import type { AdminRolesIssueEvent } from "@kor-travel/ui/admin-identity";

/** 세션 역할 형식 오류 보고 경로(`app/api/metrics/admin-roles-issues`). 세션 gate 뒤에 있다. */
export const ADMIN_ROLES_ISSUE_ENDPOINT = "/api/metrics/admin-roles-issues";

// 같은 문서(페이지 적재)에서는 같은 오류 묶음을 한 번만 보낸다. 화면 이동·StrictMode 재실행·다시 렌더로 늘지 않는다.
const reported = new Set<string>();

/**
 * 공용 `useAdminRoles`의 `onIssue`. 오류 종류(`issues`)만 보낸다 — 상태·버린 개수·역할 값·응답 본문은 싣지 않는다.
 * 보내기 실패는 화면 동작을 바꾸지 않는다(콘솔 경고는 공용 parser가 이미 한 번 남긴다).
 */
export function reportAdminRolesIssue(event: AdminRolesIssueEvent): void {
  if (typeof window === "undefined" || event.issues.length === 0) return;
  const issues = Array.from(new Set(event.issues)).sort();
  const key = issues.join(",");
  if (reported.has(key)) return;
  reported.add(key);
  const payload = JSON.stringify({ issues });
  try {
    if (
      typeof navigator.sendBeacon === "function" &&
      navigator.sendBeacon(ADMIN_ROLES_ISSUE_ENDPOINT, new Blob([payload], { type: "application/json" }))
    ) {
      return;
    }
  } catch {
    // 일부 브라우저는 안전 목록 밖 Blob 형식의 beacon을 예외로 거절한다. 아래 fetch로 넘어간다.
  }
  try {
    void fetch(ADMIN_ROLES_ISSUE_ENDPOINT, {
      method: "POST",
      body: payload,
      headers: { "content-type": "application/json" },
      keepalive: true,
      credentials: "same-origin"
    }).catch(() => undefined);
  } catch {
    // 관측 실패가 화면을 깨뜨리지 않는다.
  }
}

/** @internal 시험 전용: 이 문서에서 보낸 기록을 비운다. */
export function resetAdminRolesIssueReportsForTest(): void {
  reported.clear();
}
