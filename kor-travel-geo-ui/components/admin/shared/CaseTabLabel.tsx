import { StatusBadge } from "@/components/ui/StatusBadge";

export function CaseTabLabel({
  code,
  name,
  result
}: {
  code: string;
  name: string;
  result?: { severity: string; count: number };
}) {
  return (
    <span className="flex min-w-0 flex-wrap items-center justify-center gap-x-1.5 gap-y-1">
      <span className="flex min-w-0 max-w-full items-center gap-1.5">
        <strong className="shrink-0">{code}</strong>
        <span className="min-w-0 max-w-44 truncate">{name}</span>
      </span>
      {result && (
        <span className="flex max-w-full flex-wrap items-center justify-center gap-1.5">
          <StatusBadge value={result.severity} />
          <small className="whitespace-normal [overflow-wrap:anywhere]">{result.count.toLocaleString()}건</small>
        </span>
      )}
    </span>
  );
}
