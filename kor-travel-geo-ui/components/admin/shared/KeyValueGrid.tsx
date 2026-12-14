import { DetailPair } from "@kor-travel/ui/detail-list";
import { HelpTip } from "@/components/admin/shared/HelpTip";
import { cn } from "@/lib/utils";

export interface KeyValueItem {
  label: string;
  value: React.ReactNode;
  /** 라벨 옆 도움말 (API 필드명, 계산 방식 등 상세 설명). */
  help?: React.ReactNode;
  /** help 아이콘의 접근명. */
  helpLabel?: string;
}

/**
 * dt/dd 키-값 요약 그리드 공용 컴포넌트 (기존 .criteria-grid 마크업/클래스 유지).
 * admin 표면 9곳+에서 반복되던 <dl className="criteria-grid"> 패턴을 대체한다.
 */
export function KeyValueGrid({
  items,
  className
}: {
  items: KeyValueItem[];
  className?: string;
}) {
  return (
    <dl className={cn("criteria-grid", className)}>
      {items.map((item) => (
        <DetailPair
          key={item.label}
          label={item.label}
          help={item.help}
          helpLabel={item.helpLabel ?? "도움말"}
          HelpTip={HelpTip}
          titleClassName="flex items-center gap-1"
          valueClassName="break-all"
        >
          {item.value}
        </DetailPair>
      ))}
    </dl>
  );
}
