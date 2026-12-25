"use client";

import { Check, Copy } from "lucide-react";
import { useClipboardCopy } from "@kor-travel/ui/copy-button";
import { useRef } from "react";

/**
 * JSON pretty 덤프 (pre.json-box는 e2e CSS 셀렉터 계약이라 유지) + 복사 버튼.
 * clipboard API가 없는 환경(http LAN 등)에서는 pre 내용 전체 선택으로 폴백한다.
 */
export function JsonBlock({ value }: { value: unknown }) {
  return <CopyableTextBlock text={JSON.stringify(value, null, 2)} label="JSON 복사" />;
}

export function CopyableTextBlock({ text, label }: { text: string; label: string }) {
  const preRef = useRef<HTMLPreElement>(null);
  const { copied, copy } = useClipboardCopy(text, {
    duration: 1500,
    requireSecure: false,
    onFailure() {
      // clipboard 불가(비보안 컨텍스트/권한 거부) — 내용을 전체 선택해 수동 복사를 돕는다.
      const node = preRef.current;
      if (node) {
        const range = document.createRange();
        range.selectNodeContents(node);
        const selection = window.getSelection();
        selection?.removeAllRanges();
        selection?.addRange(range);
      }
    },
  });
  return (
    <div className="group relative min-w-0">
      <pre className="json-box" ref={preRef}>
        {text}
      </pre>
      <button
        type="button"
        aria-label={label}
        onClick={() => void copy()}
        className="absolute top-2 right-2 inline-flex size-8 items-center justify-center rounded-control bg-(--json-button) text-(--json-button-ink) opacity-0 transition-opacity duration-fast group-hover:opacity-100 hover:bg-(--json-button-hover) hover:text-white focus-visible:opacity-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus"
      >
        {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
      </button>
    </div>
  );
}
