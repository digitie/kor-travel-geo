"use client";

import { useErrorRecovery } from "@kor-travel/ui/error-recovery";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { errorRecovery } from "@/lib/error-recovery";

type AppErrorPanelProps = {
  error: Error & { digest?: string };
  reset?: () => void;
  standalone?: boolean;
};

export function AppErrorPanel({ error, reset, standalone = false }: AppErrorPanelProps) {
  const { recoverable, details, retry, goBack } = useErrorRecovery(error, reset, errorRecovery);

  return (
    <section className={standalone ? "app-error-shell standalone" : "app-error-shell"} role="alert">
      <div className="app-error-panel">
        <p className="eyebrow">UI runtime error</p>
        {/* 셸 안에서는 상단 바가 이미 h1을 갖는다 — 셸 밖(global-error)에서만 h1. */}
        {standalone ? <h1>페이지를 다시 불러오지 못했습니다</h1> : <h2>페이지를 다시 불러오지 못했습니다</h2>}
        <p className="app-error-copy">
          {recoverable
            ? "현재 탭의 화면 런타임 상태가 서버와 맞지 않아 새로고침이 필요합니다."
            : "현재 탭의 UI 상태가 서버와 맞지 않거나, 화면 렌더링 중 오류가 발생했습니다."}
        </p>
        <div className="button-row">
          <Button onClick={retry} type="button">
            <RefreshCw aria-hidden="true" />
            다시 시도
          </Button>
          <Button onClick={goBack} type="button" variant="outline">
            <ArrowLeft aria-hidden="true" />
            이전 화면
          </Button>
        </div>
        <details className="app-error-details">
          <summary>오류 정보</summary>
          <pre>{details || "no details"}</pre>
        </details>
      </div>
    </section>
  );
}
