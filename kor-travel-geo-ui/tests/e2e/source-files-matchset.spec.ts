import { expect, test } from "@playwright/test";
import {
  installSourceFilesMock,
  makeMatchSetDetail,
  makeMatchSets
} from "./fixtures/source-files";

// T-262 단계별 e2e: 매칭 세트. match set 검증(invalid→revalidatable)·활성화·integrity_alert
// 표시를 T-225 공용 하네스로 백엔드 없이 고정한다. (match set '생성'은 매칭 세트 탭에 전용 UI가
// 없고 CLI/업로드 register로 out-of-band 수행되므로 여기서는 lifecycle 액션을 고정한다.)
// (의존: T-225)

const ACTIVE = makeMatchSets()[0]; // ms_active · active · integrity_alert:true · "활성 세트"

test.describe("매칭 세트 /admin/source-files (T-262)", () => {
  test("목록: 상태 라벨과 integrity_alert 배지를 구분 표시한다", async ({ page }) => {
    const invalid = {
      ...ACTIVE,
      source_match_set_id: "ms_invalid",
      name: "무효 세트",
      state: "invalid",
      integrity_alert: false,
      integrity_alert_at: null,
      integrity_alert_detail: null
    };
    await installSourceFilesMock(page, {
      matchSets: [ACTIVE, invalid],
      matchSetDetail: makeMatchSetDetail(ACTIVE)
    });
    await page.goto("/admin/source-files");
    await page.getByRole("tab", { name: "매칭 세트" }).click();

    const list = page.locator(".report-list");
    await expect(list.getByText("활성 세트")).toBeVisible();
    await expect(list.getByText("무효 세트")).toBeVisible();
    await expect(list.getByText("활성", { exact: true })).toBeVisible();
    await expect(list.getByText("무효", { exact: true })).toBeVisible();
    await expect(list.getByText("무결성 경보")).toBeVisible();
  });

  test("세부: integrity_alert 경보 박스(alert)와 detail을 표시한다", async ({ page }) => {
    await installSourceFilesMock(page); // 기본: ms_active(alert) + 상세
    await page.goto("/admin/source-files");
    await page.getByRole("tab", { name: "매칭 세트" }).click();

    // 경보 박스(alert)는 detail 전용 — API 필드명(integrity_alert)은 HelpTip으로 이동했다.
    const alertBox = page.locator(".confirm-box[role='alert']");
    await expect(alertBox).toBeVisible();
    await expect(alertBox).toContainText("무결성 경보");
    await expect(alertBox).toContainText("hash_mismatch");
  });

  test("원천 검사: 격리한 원천이 있으면 성공이 아니라 오류로 알린다", async ({ page }) => {
    const invalid = {
      ...ACTIVE,
      source_match_set_id: "ms_inv",
      name: "무효 세트",
      state: "invalid",
      integrity_alert: false,
      integrity_alert_at: null,
      integrity_alert_detail: null
    };
    await installSourceFilesMock(page, {
      matchSets: [invalid],
      matchSetDetail: makeMatchSetDetail(invalid),
      responses: {
        "/run-validation": {
          source_match_set_id: "ms_inv",
          validator_version: "test",
          quarantined_group_ids: ["grp_1"],
          affected_match_set_ids: ["ms_inv", "ms_active"],
          runnable_count: 0,
          skipped_count: 0,
          failed_count: 1
        }
      }
    });
    await page.goto("/admin/source-files");
    await page.getByRole("tab", { name: "매칭 세트" }).click();

    await page.getByRole("button", { name: "원천 검사", exact: true }).click();
    const dialog = page.getByRole("alertdialog", { name: "‘무효 세트’ 세트의 원천 파일을 검사할까요?" });
    await dialog.getByRole("button", { name: "원천 검사", exact: true }).click();

    const result = page.locator(".panel", { hasText: "최근 결과" });
    await expect(result.locator("pre")).toContainText('"quarantined_group_ids"');
    await expect(page.getByText("원천 검사에서 문제를 찾았습니다", { exact: true })).toBeVisible();
    await expect(page.getByText("격리한 원천 1개 · 다시 검증할 세트 2개", { exact: true })).toBeVisible();
  });

  test("활성화: activate가 active 전이를 노출한다", async ({ page }) => {
    const validated = {
      ...ACTIVE,
      source_match_set_id: "ms_val",
      name: "검증 세트",
      state: "validated",
      integrity_alert: false,
      integrity_alert_at: null,
      integrity_alert_detail: null
    };
    await installSourceFilesMock(page, {
      matchSets: [validated],
      matchSetDetail: makeMatchSetDetail(validated),
      responses: {
        "/activate": { source_match_set_id: "ms_val", state: "active", activated: true }
      }
    });
    await page.goto("/admin/source-files");
    await page.getByRole("tab", { name: "매칭 세트" }).click();

    await page.getByRole("button", { name: "활성화", exact: true }).click();
    const dialog = page.getByRole("alertdialog", { name: "‘검증 세트’ 세트를 활성화할까요?" });
    await dialog.getByRole("button", { name: "활성화", exact: true }).click();

    const result = page.locator(".panel", { hasText: "최근 결과" });
    await expect(result.locator("pre")).toContainText('"state": "active"');
    await expect(result.locator("pre")).toContainText('"activated": true');
  });

  test("네 동작은 확인한 뒤에만 실행하고 취소하면 단추로 돌아온다", async ({ page }) => {
    await installSourceFilesMock(page, {
      matchSets: [ACTIVE],
      matchSetDetail: makeMatchSetDetail(ACTIVE)
    });
    const sent: string[] = [];
    page.on("request", (request) => {
      const action = /\/source-match-sets\/[^/]+\/([a-z-]+)$/.exec(new URL(request.url()).pathname);
      if (request.method() === "POST" && action) sent.push(action[1]);
    });
    await page.goto("/admin/source-files");
    await page.getByRole("tab", { name: "매칭 세트" }).click();

    for (const [label, action, note] of [
      ["구성 검증", "validate", "이 화면에서는 이전 상태로 되돌릴 수 없습니다"],
      ["활성화", "activate", "이 화면에서는 다시 활성화할 수 없습니다"],
      ["원천 검사", "run-validation", "같은 원천을 쓰는 모든 세트에 경보가 붙거나"],
      ["은퇴", "retire", "활성 세트가 없는 상태가 됩니다"]
    ]) {
      const trigger = page.getByRole("button", { name: label, exact: true });
      const dialog = page.getByRole("alertdialog");
      sent.length = 0;
      await trigger.click();
      await expect(dialog).toContainText(note);
      await dialog.getByRole("button", { name: "취소", exact: true }).click();
      await expect(dialog).toBeHidden();
      await expect(trigger).toBeFocused();
      expect(sent).toEqual([]);

      await trigger.click();
      await dialog.getByRole("button", { name: label, exact: true }).click();
      await expect.poll(() => sent).toEqual([action]);
      await expect(trigger).toBeEnabled();
    }
  });
});
