"use client";

import { ArrowLeft, ArrowRight } from "lucide-react";
import { useLayoutEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";
import { tabDirection } from "./tab-direction";

export interface AdminTabItem<TValue extends string = string> {
  value: TValue;
  label: React.ReactNode;
}

function selectedTab(list: HTMLDivElement) {
  return list.querySelector<HTMLButtonElement>('[role="tab"][aria-selected="true"]');
}

function revealTab(list: HTMLDivElement, tab: HTMLElement) {
  const bounds = list.getBoundingClientRect();
  const rect = tab.getBoundingClientRect();
  if (rect.left >= bounds.left + 4 && rect.right <= bounds.right - 4) return;
  // 안내 버튼이 사라진 뒤의 폭으로 맞추고 바깥 페이지의 스크롤은 건드리지 않는다.
  const width = list.parentElement?.clientWidth ?? list.clientWidth;
  list.scrollLeft += rect.left + rect.width / 2 - bounds.left - width / 2;
}

function useTabDirection(value: string, items: readonly AdminTabItem[]) {
  const listRef = useRef<HTMLDivElement>(null);
  const returnRef = useRef<HTMLButtonElement>(null);
  const [direction, setDirection] = useState<ReturnType<typeof tabDirection>>(null);

  useLayoutEffect(() => {
    const list = listRef.current;
    const strip = list?.parentElement;
    if (!list || !strip) return;
    const measure = () => {
      const tab = selectedTab(list);
      const rect = tab?.getBoundingClientRect();
      const center = rect && rect.left + rect.width / 2 - list.getBoundingClientRect().left;
      // 버튼이 차지한 폭 때문에 안내가 계속 남지 않도록 원래 너비를 기준으로 한다.
      const next = center === undefined ? null : tabDirection(
        strip.clientWidth, list.scrollWidth, list.scrollLeft, center
      );
      // 안내가 사라지기 전에 버튼의 초점만 돌린다. 목록의 onFocus가 탭을 드러낸다.
      if (!next && returnRef.current === document.activeElement) {
        tab?.focus({ preventScroll: true });
      }
      setDirection(next);
    };
    // 라벨·글꼴 변화로 선택 탭 앞의 항목만 커져도 다시 측정한다.
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    observer?.observe(strip);
    observer?.observe(list);
    for (const tab of list.children) observer?.observe(tab);
    list.addEventListener("scroll", measure);
    const frame = requestAnimationFrame(measure);
    return () => {
      cancelAnimationFrame(frame);
      observer?.disconnect();
      list.removeEventListener("scroll", measure);
    };
  }, [value, items]);

  function reveal() {
    const list = listRef.current;
    const tab = list && selectedTab(list);
    if (!tab) return;
    tab.focus({ preventScroll: true });
    revealTab(list, tab);
  }

  return { listRef, returnRef, direction, reveal };
}

/**
 * admin 표면 공용 탭 셸 (radix Tabs 래핑 — 화살표 키 내비 포함).
 * 기존 수제 탭의 계약을 유지한다: tablist에 aria-label, TabsList에 case-tab-list
 * 클래스(단위 테스트가 toHaveClass로 검증), 탭 접근명은 label 텍스트.
 * 패널은 <AdminTabsContent value=...>로 감싼다 (role=tabpanel 자동).
 */
export function AdminTabs<TValue extends string>({
  label,
  value,
  onValueChange,
  items,
  className,
  children
}: {
  label: string;
  value: TValue;
  onValueChange: (value: TValue) => void;
  items: AdminTabItem<TValue>[];
  className?: string;
  children: React.ReactNode;
}) {
  const { listRef, returnRef, direction, reveal } = useTabDirection(value, items);
  return (
    <Tabs
      value={value}
      onValueChange={(next) => onValueChange(next as TValue)}
      className={cn("min-w-0", className)}
    >
      <div className="admin-tab-strip">
        <TabsList
          ref={listRef}
          aria-label={label}
          className="case-tab-list"
          onFocus={({ currentTarget, target }) => {
            if (target.getAttribute("role") === "tab") revealTab(currentTarget, target);
          }}
        >
          {items.map((item) => (
            <TabsTrigger key={item.value} value={item.value}>
              {item.label}
            </TabsTrigger>
          ))}
        </TabsList>
        {direction && (
          <Button
            ref={returnRef}
            type="button"
            className="tab-return"
            variant="outline"
            data-side={direction}
            aria-label={direction === "left" ? "왼쪽의 선택 탭으로 이동" : "오른쪽의 선택 탭으로 이동"}
            onClick={reveal}
          >
            {direction === "left" && <ArrowLeft aria-hidden="true" />}
            선택 탭
            {direction === "right" && <ArrowRight aria-hidden="true" />}
          </Button>
        )}
      </div>
      {children}
    </Tabs>
  );
}

export function AdminTabsContent({
  className,
  ...props
}: React.ComponentProps<typeof TabsContent>) {
  return <TabsContent className={cn("grid gap-4", className)} {...props} />;
}
