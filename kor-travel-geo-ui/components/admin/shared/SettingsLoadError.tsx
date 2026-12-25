"use client";

import { ErrorText } from "@kor-travel/ui/request-id-note";
import { withRequestId } from "@kor-travel/ui/request-id";
import { AdminButton } from "@kor-travel/ui/admin-feedback";
import { ApiError } from "@/lib/api";

/** 설정 구역을 읽지 못했을 때의 안내. 서버 원문은 보이지 않고 요청 번호만 함께 보인다. */
export function SettingsLoadError({ error, message, onRetry, retryLabel }: {
  error: unknown;
  message: string;
  onRetry: () => void;
  retryLabel: string;
}) {
  return (
    <div className="grid justify-items-start gap-2 text-sm" role="alert">
      <p className="m-0">
        <ErrorText>{withRequestId(message, error instanceof ApiError ? error.requestId : null)}</ErrorText>
      </p>
      <AdminButton onClick={onRetry} size="sm" type="button" variant="outline">{retryLabel}</AdminButton>
    </div>
  );
}
