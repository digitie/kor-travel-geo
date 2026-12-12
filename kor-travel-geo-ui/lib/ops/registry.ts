import { createOpsStatusRegistry, type OpsStatusRegistry } from "@kor-travel/ui/ops";

/**
 * geo 앱 확장 상태 레지스트리(common 설계 §2.3). geo는 채택 PR이 도메인 의미를 판정할 때까지 run domain의
 * `CANCELED`를 warning으로 둔다(UX-G5 C9 보류 값 — 기존 geo 화면의 `CANCELLED → warn`). 덮어쓰기는 이 표 하나로만 한다.
 */
export const GEO_OPS_STATUS_OVERRIDES = {
  run: { CANCELED: { label: "취소됨", tone: "warning" } }
} as const;

export const geoOpsStatusRegistry: OpsStatusRegistry = createOpsStatusRegistry(GEO_OPS_STATUS_OVERRIDES);
