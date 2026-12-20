/** 선택 탭의 절반 이상이 보이면 안내하지 않는다. 끝의 반올림 오차는 2px까지 무시한다. */
export function tabDirection(
  width: number,
  scrollWidth: number,
  scrollLeft: number,
  selectedCenter: number
): "left" | "right" | null {
  if (width <= 0 || scrollWidth <= width + 2) return null;
  if (selectedCenter < 0 && scrollLeft > 2) return "left";
  if (selectedCenter > width && scrollWidth - width - scrollLeft > 2) return "right";
  return null;
}
