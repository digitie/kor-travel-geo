"use client";

import { useErrorRecovery } from "@kor-travel/ui/error-recovery";
import { Button } from "@/components/ui/button";
import { errorRecovery } from "@/lib/error-recovery";

import { ArrowLeft, RefreshCw } from "lucide-react";
import { createAppErrorPanel } from "@kor-travel/ui/app-error-panel";
export const AppErrorPanel = createAppErrorPanel({
  Button,
  useRecovery(error, reset) {
    return useErrorRecovery(error, reset, errorRecovery);
  },
  render({ details, retry, goBack, title, message, standalone }) {
    return (
      <section
        className={standalone ? "app-error-shell standalone" : "app-error-shell"}
        role="alert"
      >
        <div className="app-error-panel">
          <p className="eyebrow">UI runtime error</p>
          {/* 셸 안에서는 상단 바가 이미 h1을 갖는다 — 셸 밖(global-error)에서만 h1. */}
          {standalone ? <h1>{title}</h1> : <h2>{title}</h2>}
          <p className="app-error-copy">{message}</p>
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
  },
});
