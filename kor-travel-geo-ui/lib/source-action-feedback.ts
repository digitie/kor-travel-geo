import type { components } from "@/types/api.gen";
import type {
  ReconcileResolveResponse,
  SourceGroupRelinkResponse,
  SourceGroupRestoreResponse,
  SourceGroupSoftDeleteResponse,
  SourceMatchSetValidateResponse
} from "@/lib/source-files";
import { statusLabel } from "@/lib/status-labels";
import { toast } from "@/lib/toast";

type RunValidationResponse = components["schemas"]["ConsistencyRunValidationResponse"];
type UnverifiedReason = components["schemas"]["UnverifiedSourceStorage"]["reason"];
type GroupValidationResult = components["schemas"]["GroupValidationResult"];

export type Feedback = { tone: "success" | "error" | "info"; title: string; description?: string; duration?: number };

export function showFeedback({ tone, title, description, duration }: Feedback): void {
  toast[tone](title, description, duration);
}

/** 서버는 구성 검증을 통과하지 못해도 200으로 답한다. 통과하면 세트의 상태가 바로 바뀌어 따로 알리지 않는다. */
export function validateFeedback(result: SourceMatchSetValidateResponse): Feedback | null {
  if (result.ok) return null;
  if (result.action !== "reject") {
    return {
      tone: "error",
      title: "구성 검증을 통과하지 못했습니다",
      description: (result.reasons ?? []).join(" · ")
    };
  }
  return result.state === "active"
    ? { tone: "info", title: "활성 세트에 풀 경보가 없어 그대로 두었습니다" }
    : { tone: "error", title: "지금 상태에서는 구성을 검증할 수 없습니다" };
}

const UNVERIFIED_REASONS: Record<UnverifiedReason, string> = {
  disabled: "RustFS 저장소가 꺼져 있습니다",
  credentials_missing: "RustFS 저장소의 접속 키가 없습니다",
  credentials_unreadable: "저장한 RustFS 비밀 키를 읽지 못했습니다",
  invalid_config: "RustFS 저장소 설정이 잘못되었습니다",
  unreachable: "RustFS 저장소가 답하지 않습니다",
  bucket_missing: "RustFS 저장소에 설정한 버킷이 없습니다",
  error_response: "RustFS 저장소가 오류로 답했습니다"
};
const NAMED_GROUPS = 3;

/** 세트의 원천 표에서 찾을 수 있게 그 표와 같은 카테고리와 줄인 ID로 적는다. */
function recheckText(groups: NonNullable<RunValidationResponse["revalidation_groups"]>): string {
  const names = groups
    .slice(0, NAMED_GROUPS)
    .map((group) => `${group.category}(${group.source_file_group_id.slice(0, 12)}…)`)
    .join(", ");
  const rest = groups.length - NAMED_GROUPS;
  return `검증 기준이 바뀌어 목록에서 재검증할 그룹: ${names}${rest > 0 ? ` 외 ${rest}개` : ""}`;
}

/** 원천 검사는 접수가 아니라 끝난 결과를 준다. 원천을 격리해도 200이다. */
export function runValidationFeedback(result: RunValidationResponse): Feedback {
  const failed = result.failed_count ?? 0;
  const quarantined = result.quarantined_group_ids?.length ?? 0;
  const affected = result.affected_match_set_ids?.length ?? 0;
  // 검증기가 바뀌면 전에 통과한 그룹이 확인 중으로 돌아간다. 실패 수와 영향받은 세트에는 잡히지 않는다.
  const groups = result.revalidation_groups ?? [];
  const recheck = groups.length > 0 ? recheckText(groups) : null;
  const unverified = (result.unverified_storages ?? []).map(({ reason }) => UNVERIFIED_REASONS[reason] ?? "RustFS 저장소를 확인하지 못했습니다").join(" · ") || null;
  if (failed > 0 || quarantined > 0) {
    return {
      tone: "error",
      title: "원천 검사에서 문제를 찾았습니다",
      description: [`격리한 원천 ${quarantined}개 · 다시 검증할 세트 ${affected}개`, unverified, recheck].filter(Boolean).join(" · ")
    };
  }
  if (unverified) {
    return {
      tone: "error",
      title: "원천 파일을 확인하지 못했습니다",
      description: [unverified, recheck].filter(Boolean).join(" · ")
    };
  }
  if (recheck) {
    // 그룹 이름을 읽고 찾아갈 수 있게 오류만큼 오래 둔다.
    return { tone: "info", title: "원천 검사를 마쳤지만 할 일이 남았습니다", description: recheck, duration: 8000 };
  }
  return {
    tone: "success",
    title: "원천 검사를 마쳤습니다",
    description:
      `검사한 항목 ${result.runnable_count ?? 0}개 · 원천이 없어 건너뛴 항목 ${result.skipped_count ?? 0}개` +
      (affected > 0 ? ` · 다시 검증할 세트 ${affected}개` : "")
  };
}

export function softDeleteFeedback(result: SourceGroupSoftDeleteResponse): Feedback {
  const affected = result.affected_match_set_ids?.length ?? 0;
  return {
    tone: "success",
    title: "그룹을 삭제 표시했습니다",
    description: affected > 0 ? `상태가 바뀐 매칭 세트 ${affected}개` : undefined
  };
}

/** 복원과 재연결은 파일이 없거나 달라도 200으로 답하고 그룹의 상태에 적는다. */
export function groupStateFeedback(
  label: "복원" | "재연결",
  result: SourceGroupRestoreResponse | SourceGroupRelinkResponse
): Feedback {
  const state = statusLabel(result.state);
  if (result.state === "available") {
    return { tone: "success", title: `${label}을 마쳤습니다`, description: `그룹 상태: ${state}` };
  }
  if (result.state === "validating") {
    return { tone: "info", title: `${label} 뒤 확인이 남았습니다`, description: `그룹 상태: ${state}` };
  }
  return { tone: "error", title: `${label}했지만 쓸 수 없는 그룹입니다`, description: `그룹 상태: ${state}` };
}

export function groupValidationFeedback(result: GroupValidationResult): Feedback {
  // 재검증은 삭제 표시했거나 없음으로 표시한 그룹의 상태를 되살리지 않는다. 쓸 수 없으면 상태를 함께 적는다.
  const usable = result.state === "available";
  const state = `그룹 상태: ${statusLabel(result.state)}`;
  const reasons = [usable ? null : state, ...(result.reasons ?? [])].filter(Boolean).join(" · ") || undefined;
  if (result.validation_state === "passed") {
    return usable
      ? { tone: "success", title: "재검증을 통과했습니다" }
      : { tone: "info", title: "재검증은 통과했지만 아직 쓸 수 없는 그룹입니다", description: state };
  }
  if (result.validation_state === "failed") {
    return { tone: "error", title: "재검증을 통과하지 못했습니다", description: reasons };
  }
  return {
    tone: "info",
    title: `재검증 결과: ${statusLabel(result.validation_state)}`,
    description: reasons
  };
}

/** 그새 상황이 바뀌었거나 막힌 이슈는 200으로 답하지만 처리되지 않는다. 처리하면 표의 상태가 바뀐다. */
export function resolveFeedback(result: ReconcileResolveResponse): Feedback | null {
  if (result.state === "resolved") return null;
  return {
    tone: "error",
    title: "이슈를 처리하지 않았습니다",
    description: result.message ?? result.outcome
  };
}
