/**
 * 서버 전용. 같은 종류의 경고 줄이 끝없이 쌓이지 않게 창(기본 60초)마다 줄 수를 묶는다.
 *
 * - 창 안에서 처음 보는 키는 바로 남긴다 — 키마다 첫 발생은 항상 보인다(창마다 키 `maxKeysPerWindow`개까지).
 *   키 수 상한은 메모리·줄 수를 묶는 안전판이고, 호출자의 키 공간(사건 종류 × 원인 분류)은 그보다 작게 잡는다.
 * - 같은 키의 반복은 세기만 하고, 창이 끝나면 키별 생략 건수를 담은 요약 한 줄을 남긴다. 키 상한을 넘은 키는
 *   총계에만 들어간다.
 * - 그래서 창 하나에 남는 줄은 많아야 `maxKeysPerWindow + 1`이다. 요약 타이머는 프로세스 종료를 막지 않는다(`unref`)
 *   — 종료 직전 창의 요약은 남지 않을 수 있다.
 */
export type RateLimitedLogOptions = {
  log: (line: string) => void;
  /** `suppressed`는 창 안 생략 총계, `perKey`는 키별 생략 건수(처음 남긴 키만)다. */
  summary: (suppressed: number, windowMs: number, perKey: ReadonlyMap<string, number>) => string;
  windowMs?: number;
  maxKeysPerWindow?: number;
};

export function createRateLimitedLog({
  log,
  summary,
  windowMs = 60_000,
  maxKeysPerWindow = 16
}: RateLimitedLogOptions): (key: string, line: string) => void {
  let windowStart = Number.NEGATIVE_INFINITY;
  // 이 창에서 처음 남긴 키 → 그 뒤 생략한 건수.
  let seen = new Map<string, number>();
  let suppressed = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;

  function emit(line: string) {
    try {
      log(line);
    } catch {
      // 로그 실패가 호출자(로그인 응답)를 바꾸지 않는다.
    }
  }

  /** 창을 닫는다: 생략이 있었으면 요약을 남기고 상태를 비운다. 다음 호출이 새 창을 연다. */
  function closeWindow() {
    if (timer !== undefined) {
      clearTimeout(timer);
      timer = undefined;
    }
    if (suppressed > 0) {
      const perKey = new Map([...seen].filter(([, count]) => count > 0));
      emit(summary(suppressed, windowMs, perKey));
    }
    suppressed = 0;
    seen = new Map();
    windowStart = Number.NEGATIVE_INFINITY;
  }

  return function rateLimitedLog(key: string, line: string) {
    const now = Date.now();
    if (now - windowStart >= windowMs || now < windowStart) {
      closeWindow();
      windowStart = now;
    }
    const count = seen.get(key);
    if (count === undefined && seen.size < maxKeysPerWindow) {
      seen.set(key, 0);
      emit(line);
      return;
    }
    if (count !== undefined) seen.set(key, count + 1);
    suppressed += 1;
    if (timer === undefined) {
      timer = setTimeout(closeWindow, Math.max(0, windowStart + windowMs - now));
      (timer as { unref?: () => void }).unref?.();
    }
  };
}
