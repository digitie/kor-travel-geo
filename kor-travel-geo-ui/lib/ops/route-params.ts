/**
 * 동적 경로 조각 → 식별자. 링크는 `encodeURIComponent`로 만든다(`job_key`의 `:` 등). 이미 풀린 값이 오면
 * 그대로 쓰고, 잘못된 퍼센트 인코딩이면 원문을 쓴다(식별자에 `%`는 없다).
 */
export function decodeRouteParam(value: string): string {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}
