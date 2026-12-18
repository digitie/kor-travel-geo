/**
 * 서버 전용. 같은 종류의 경고 줄이 끝없이 쌓이지 않게 창(기본 60초)마다 줄 수를 묶는다.
 *
 * - 창 안에서 처음 보는 키는 바로 남긴다(창마다 키 `maxKeysPerWindow`개까지) — 첫 발생은 항상 보인다.
 * - 같은 키의 반복과 상한을 넘은 키는 세기만 하고, 창이 끝나면 "N건 생략" 요약 한 줄을 남긴다.
 * - 그래서 창 하나에 남는 줄은 많아야 `maxKeysPerWindow + 1`이다. 요약 타이머는 프로세스 종료를 막지 않는다(`unref`).
 *
 * 키와 줄은 호출자가 만든다. 키 수가 묶여 있어 원인 문자열이 열린 집합이어도 메모리가 늘지 않는다.
 */
export type RateLimitedLogOptions = {
  log: (line: string) => void;
  summary: (suppressed: number, windowMs: number) => string;
  windowMs?: number;
  maxKeysPerWindow?: number;
};

export function createRateLimitedLog({
  log,
  summary,
  windowMs = 60_000,
  maxKeysPerWindow = 3
}: RateLimitedLogOptions): (key: string, line: string) => void {
  let windowStart = Number.NEGATIVE_INFINITY;
  let seen = new Set<string>();
  let suppressed = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;

  function emit(line: string) {
    try {
      log(line);
    } catch {
      // 로그 실패가 호출자(로그인 응답)를 바꾸지 않는다.
    }
  }

  function flush() {
    if (timer !== undefined) {
      clearTimeout(timer);
      timer = undefined;
    }
    if (suppressed > 0) emit(summary(suppressed, windowMs));
    suppressed = 0;
  }

  return function rateLimitedLog(key: string, line: string) {
    const now = Date.now();
    if (now - windowStart >= windowMs || now < windowStart) {
      flush();
      windowStart = now;
      seen = new Set();
    }
    if (!seen.has(key) && seen.size < maxKeysPerWindow) {
      seen.add(key);
      emit(line);
      return;
    }
    suppressed += 1;
    if (timer === undefined) {
      timer = setTimeout(flush, Math.max(0, windowStart + windowMs - now));
      (timer as { unref?: () => void }).unref?.();
    }
  };
}
