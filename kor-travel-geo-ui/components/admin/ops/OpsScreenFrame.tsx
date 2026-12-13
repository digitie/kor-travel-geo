"use client";

import { useSyncExternalStore, type ReactNode } from "react";
import { OpsLiveBadge, OpsStatusProvider, opsSafeHref } from "@kor-travel/ui/ops";
import { PageHeader } from "@/components/ui/PageHeader";
import { geoOpsStatusRegistry } from "@/lib/ops/registry";
import type { OpsScreenLiveResult } from "@/lib/ops/use-ops-live";

const compactQuery = "(max-width: 639px)";

function subscribeToWidth(notify: () => void) {
  const query = window.matchMedia?.(compactQuery);
  query?.addEventListener("change", notify);
  return () => query?.removeEventListener("change", notify);
}

const compactSnapshot = () => window.matchMedia?.(compactQuery).matches ?? false;
const serverSnapshot = () => false;

/**
 * 운영 콘솔 화면 틀: geo 상태 레지스트리(앱 확장 표)를 내려 주고, 상단 바에 제목·동작과 실시간 연결 배지를
 * 둔다(common ADR-021 단일 상단 바, 설계 §2.2 — 배지는 상단 바 오른쪽).
 */
export function OpsScreenFrame({
  title,
  description,
  live,
  actions,
  children
}: {
  title: string;
  description?: string;
  /** 실시간 갱신을 쓰는 화면만 준다. */
  live?: OpsScreenLiveResult;
  actions?: ReactNode;
  children: ReactNode;
}) {
  const compact = useSyncExternalStore(subscribeToWidth, compactSnapshot, serverSnapshot);
  const headerActions =
    actions || live ? (
      <>
        {actions}
        {live ? <OpsLiveBadge state={live.state} lastUpdatedAt={live.lastEventAt} /> : null}
      </>
    ) : undefined;
  return (
    <OpsStatusProvider registry={geoOpsStatusRegistry}>
      <PageHeader
        title={title}
        description={description}
        actions={compact ? undefined : headerActions}
        meta={compact ? headerActions : undefined}
      />
      {live?.rejected ? (
        <p role="status" data-slot="ops-live-rejected" className="mb-3 text-xs text-muted-foreground">
          서버가 실시간 구독을 거절했습니다({live.rejected.replace(/^error:/, "")}). 새로 고침해야 최신 상태가 보입니다.
        </p>
      ) : null}
      {children}
    </OpsStatusProvider>
  );
}

/** 외부 Dagster UI로 가는 링크("Dagster에서 열기"). http(s) 주소만 링크로 그린다. */
export function DagsterOpenLink({ href, label = "Dagster에서 열기" }: { href: string | null | undefined; label?: string }) {
  const safe = opsSafeHref(href);
  if (!safe || !/^https?:\/\//i.test(safe)) return null;
  return (
    <a
      href={safe}
      target="_blank"
      rel="noopener noreferrer"
      data-slot="ops-dagster-open"
      className="inline-flex h-control-sm items-center rounded-control border border-kt-border px-3 text-xs font-medium text-text-secondary hover:bg-surface-subtle hover:text-text-primary"
    >
      {label}
      <span className="sr-only"> (새 창)</span>
    </a>
  );
}
