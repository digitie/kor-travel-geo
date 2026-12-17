/**
 * 앱 고유 표기만 둔다 — 바이트는 Common `@kor-travel/ui/ops`의 `formatBytes`(10진)를 쓴다.
 * `formatTimestamp`는 PostgreSQL 텍스트 표기(`+00`)도 받아 시각대 변환 없이 자르므로 Common `formatKst`와 같지 않다.
 */

/** ISO 문자열을 "YYYY-MM-DD HH:MM:SS"로 축약한다 (타임존 변환 없음, 표시 전용). */
export function formatTimestamp(value: string | null | undefined): string {
  if (!value) return "-";
  return value.slice(0, 19).replace("T", " ");
}

export function formatMs(value: number): string {
  return value.toLocaleString(undefined, { maximumFractionDigits: 1 });
}
