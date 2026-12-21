import { hiddenSelectionDirection } from "@kor-travel/ui/selection-direction";

/** 선택 탭의 절반 이상이 보이면 안내하지 않는다. 끝의 반올림 오차는 2px까지 무시한다. */
export function tabDirection(
  width: number,
  scrollWidth: number,
  scrollLeft: number,
  selectedCenter: number
): "left" | "right" | null {
  const direction = hiddenSelectionDirection({
    viewportWidth: width, contentWidth: scrollWidth, offset: scrollLeft,
    centers: [scrollLeft + selectedCenter], edgeTolerance: 2
  });
  return direction === "both" ? null : direction;
}
