import { describe, expect, it } from "vitest";
import {
  groupStateFeedback,
  groupValidationFeedback,
  resolveFeedback,
  runValidationFeedback,
  softDeleteFeedback,
  validateFeedback
} from "@/lib/source-action-feedback";

type Arg<F extends (...args: never[]) => unknown> = Parameters<F>[0];

const validate = (over: object) =>
  validateFeedback({ source_match_set_id: "ms", ok: false, state: "draft", action: "validate_draft", ...over } as Arg<typeof validateFeedback>);
const run = (over: object) =>
  runValidationFeedback({ source_match_set_id: "ms", validator_version: "1", ...over } as Arg<typeof runValidationFeedback>);
const group = (state: string) =>
  groupStateFeedback("복원", { source_file_group_id: "g", state } as Parameters<typeof groupStateFeedback>[1]);
const recheck = (validation_state: string, state = "available") =>
  groupValidationFeedback({ validation_state, state, reasons: ["까닭"] } as Arg<typeof groupValidationFeedback>);
const resolved = (over: object) => resolveFeedback(over as Arg<typeof resolveFeedback>);

describe("원천 동작의 결과 알림", () => {
  it("구성 검증: 통과는 조용하고, 떨어지면 오류, 할 일이 없는 활성 세트는 안내다", () => {
    expect(validate({ ok: true, state: "validated" })).toBeNull();
    expect(validate({ reasons: ["a", "b"] })).toMatchObject({ tone: "error", description: "a · b" });
    expect(validate({ action: "reject", state: "active" })).toMatchObject({ tone: "info" });
    expect(validate({ action: "reject", state: "retired" })).toMatchObject({ tone: "error" });
  });

  it.each([
    [{ failed_count: 1 }, "error"],
    [{ quarantined_group_ids: ["g"], affected_match_set_ids: ["a", "b"] }, "error"],
    [{ runnable_count: 3 }, "success"],
    [{ runnable_count: 3, revalidated_case_codes: ["C11"] }, "info"]
  ])("원천 검사: %j는 %s", (over, tone) => {
    expect(run(over).tone).toBe(tone);
  });

  it("원천 검사는 격리한 수와 영향받은 세트를 적는다", () => {
    expect(run({ failed_count: 1, quarantined_group_ids: ["g"], affected_match_set_ids: ["a", "b"] }).description).toBe(
      "격리한 원천 1개 · 다시 검증할 세트 2개"
    );
  });

  it.each([
    ["available", "success"],
    ["validating", "info"],
    ["missing", "error"],
    ["quarantined", "error"]
  ])("복원한 그룹이 %s이면 %s", (state, tone) => {
    const feedback = group(state);
    expect(feedback.tone).toBe(tone);
    expect(feedback.description).toMatch(/그룹 상태: [가-힣]/);
  });

  it.each([
    ["passed", "success"],
    ["failed", "error"],
    ["warning", "info"],
    ["skipped", "info"]
  ])("재검증 결과가 %s이면 %s", (state, tone) => {
    expect(recheck(state).tone).toBe(tone);
  });

  it.each(["soft_deleted", "missing", "validating"])("재검증을 통과해도 그룹이 %s이면 성공으로 알리지 않는다", (state) => {
    expect(recheck("passed", state)).toMatchObject({ tone: "info", description: expect.stringMatching(/그룹 상태: [가-힣]/) });
  });

  it("삭제 표시는 결과를 알린다", () => {
    expect(softDeleteFeedback({ source_file_group_id: "g", state: "soft_deleted" } as Arg<typeof softDeleteFeedback>).tone).toBe("success");
  });

  it("이슈: 처리하면 조용하고, 처리하지 않았으면 까닭을 알린다", () => {
    expect(resolved({ state: "resolved", outcome: "marked_missing" })).toBeNull();
    expect(resolved({ state: "ignored", outcome: "까닭" })).toMatchObject({ tone: "error", description: "까닭" });
    expect(resolved({ state: "ignored", outcome: "blocked:x", message: "x" })).toMatchObject({ description: "x" });
  });
});
