"use client";

import Link from "next/link";
import { formatCount as formatCountText } from "@kor-travel/ui/ops";
import { createStatStrip } from "@kor-travel/ui/stat-strip";

import { HelpTip } from "@/components/admin/shared/HelpTip";

/** Common 숫자 요약 띠. 값이 없거나 로딩 중이면 가짜 0 대신 `—`를 보인다. */
export const StatStrip = createStatStrip({
  Link,
  HelpTip,
  formatCount: (value) => formatCountText(value)
});
export type { StatStripItem, StatStripProps } from "@kor-travel/ui/stat-strip";
