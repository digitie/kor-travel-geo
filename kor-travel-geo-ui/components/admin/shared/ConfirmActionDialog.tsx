"use client";

import { TriggerConfirm } from "@kor-travel/ui/confirm-dialog";
import {
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogAction,
} from "@/components/ui/alert-dialog";

/**
 * 파괴적/되돌리기 어려운 액션의 표준 확인 다이얼로그.
 * 확인 없이 즉시 실행되던 버튼(artifact 삭제, job 취소, 키 폐기, 전체 재검증 등)을
 * 이 컴포넌트로 감싼다. typed confirmation이 필요한 흐름은 children으로
 * TypedConfirmField를 넣고 confirmDisabled로 게이트한다.
 */
export function ConfirmActionDialog({
  trigger,
  title,
  description,
  confirmLabel,
  cancelLabel = "취소",
  destructive = true,
  confirmDisabled = false,
  onConfirm,
  onOpenChange,
  children,
}: {
  /** 트리거 버튼 (asChild로 감싼다). */
  trigger: React.ReactNode;
  /** "…할까요?"처럼 묻는 제목. */
  title: string;
  description?: React.ReactNode;
  /** 무엇을 하는지 적은 동사. 기본값을 두지 않는다. */
  confirmLabel: string;
  cancelLabel?: string;
  destructive?: boolean;
  confirmDisabled?: boolean;
  onConfirm: () => void | Promise<void>;
  onOpenChange?: (open: boolean) => void;
  children?: React.ReactNode;
}) {
  return (
    <TriggerConfirm
      Content={AlertDialogContent}
      trigger={trigger}
      title={title}
      description={description}
      onOpenChange={onOpenChange}
      footer={() => (
        <>
          <AlertDialogCancel>{cancelLabel}</AlertDialogCancel>
          <AlertDialogAction
            variant={destructive ? "destructive" : "default"}
            disabled={confirmDisabled}
            onClick={() => void onConfirm()}
          >
            {confirmLabel}
          </AlertDialogAction>
        </>
      )}
    >
      {children}
    </TriggerConfirm>
  );
}
