import { AdminSectionCard } from "@kor-travel/ui/admin-section-card";

import { cn } from "@/lib/utils";

/**
 * admin/debug 공용 섹션 카드 — 표면·제목·동작 배치는 Common `AdminSectionCard`가 정본이다.
 * 바깥 `<section className="panel" data-ui="panel">`은 e2e가 컨테이너 셀렉터로 쓰는 계약이라
 * 유지한다(표면 스타일은 두지 않는다). 제목 접근명은 title 문자열만으로 구성된다 — 배지는
 * heading 밖(설명 줄)에 둔다. 제목은 `<h2>`가 아니라 `div[role=heading][aria-level=2]`다 —
 * 셀렉터는 `getByRole("heading", { name })`을 쓴다.
 */
export function Panel({
  title,
  badges,
  description,
  children,
  actions,
  className
}: {
  title: string;
  /** 제목 아래 배지 줄 (heading 접근명에 포함되지 않음). */
  badges?: React.ReactNode;
  /** 제목 아래 한 줄 부연 (짧게 — 상세는 HelpTip으로). */
  description?: React.ReactNode;
  children: React.ReactNode;
  actions?: React.ReactNode;
  className?: string;
}) {
  const detail =
    badges || description ? (
      <>
        {badges ? (
          <div className="flex min-w-0 flex-wrap items-center gap-2">{badges}</div>
        ) : null}
        {description ? <div>{description}</div> : null}
      </>
    ) : undefined;
  return (
    <section className={cn("panel", className)} data-ui="panel">
      <AdminSectionCard
        title={title}
        description={detail}
        descriptionClassName={badges ? "grid gap-1" : undefined}
        actions={actions}
        // `.grid.two` 등에서 늘어난 section 높이를 카드 표면이 채워 나란한 패널의 끝선을 맞춘다.
        className="h-full"
      >
        {children}
      </AdminSectionCard>
    </section>
  );
}
