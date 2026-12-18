import { Agent, Dispatcher1Wrapper } from "undici";

// 원천 묶음은 응답 헤더를 만들기 전에 수 GB를 내려받아 검사·해시한다.
// BFF 시간 상한(응답 헤더까지)을 이 경로만 30분으로 늘린다. 전용 Agent의 headersTimeout은 그보다
// 조금 길게 두어 상한은 BFF가 먼저 판정한다(504 ADMIN_PROXY_UPSTREAM_TIMEOUT).
export const SOURCE_ARCHIVE_TIMEOUT_MS = 30 * 60_000;

// Node 기본 fetch의 Dispatcher v1 계약으로 Undici 8 Agent를 연결한다. redirect interceptor를 붙이지 않은
// 기본 Agent라 리디렉션을 스스로 따라가지 않는다 — 행위자·내부 비밀 헤더가 다른 곳으로 따라가지 않게
// 리디렉션 판단은 BFF(`redirect: "manual"`)가 한다.
const sourceArchiveDispatcher = new Dispatcher1Wrapper(
  new Agent({ headersTimeout: SOURCE_ARCHIVE_TIMEOUT_MS + 60_000 })
);
const SOURCE_ARCHIVE_OPERATION = /^\/v1\/admin\/(?:source-files\/(?:upload-sessions\/[^/]+\/(?:preview-validate|register)|groups\/[^/]+\/revalidate)|source-match-sets\/[^/]+\/run-validation)$/;

/** 장시간 원천 작업 경로인가. `pathname`은 검증을 마친 내부 API 경로(`/v1/...`)다. */
export function isSourceArchiveOperation(method: string, pathname: string): boolean {
  return method.toUpperCase() === "POST" && SOURCE_ARCHIVE_OPERATION.test(pathname);
}

export function sourceArchiveDispatcherFor(method: string, pathname: string) {
  return isSourceArchiveOperation(method, pathname) ? sourceArchiveDispatcher : undefined;
}
