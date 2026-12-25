import { expect, test } from "@playwright/test";
import type { components } from "../../types/api.gen";

// 수집 일정 목록은 공용 화면을 그대로 쓴다. 겹침의 빈도와 기록이 모자란 수집이 보이는지,
// 넓은 화면과 좁은 화면에서 옆으로 넘치지 않는지, 바꾸는 단추가 없는지 본다.
const shots = process.env.KTG_ACCOUNTS_SHOTS;
type Collection = components["schemas"]["OpsCollection"];
// 형을 붙여 두면 계약에 새 칸이 생길 때 형 검사가 빠진 값을 알려 준다.
const view = (text: string) => ({ cron: "0 6 * * *", text, period_seconds: 86_400, seasons: [], notes: [] });
const row = (schedule: string, label: string, extra: Partial<Collection>): Collection => ({
  schedule, label, kind: "internal", kind_label: "운영 작업", provides: `${label}에 쓰는 정기 작업`,
  current: view("매일 06:00"), default: view("매일 06:00"),
  recommended: { ...view("매일 06:00"), reason: "하루 한 번이면 된다", decided_by_owner: false },
  matches_recommended: true, overlap_pending: false, recent_together_pending: false, seasonal: false, cadence: null, enabled: true, next_run_at: "2026-12-25T06:00:00+09:00",
  next_run_may_skip: false, last_run: null, last_load: null, crowded_runs: 0, crowd: null, recent_together: 2, targets: null,
  edit: { editable: [], locked_reason: "운영 작업", min_interval_seconds: null, max_interval_seconds: null },
  revision: 0, applied: true, problem: null, allowed_actions: [], ...extra
});
const crowd = { at: ["06:00"], together: 4, others: ["주유소 가격", "단기예보", "대기질"] };
const items = [
  row("backup_retention_janitor_daily", "오래된 백업 정리", {
    crowded_runs: 1, crowd, often: { text: "사흘에 한 번쯤", runs: 20, needed: 10 }
  }),
  row("consistency_daily", "정합성 검사", { crowded_runs: 1, crowd, often: { text: null, runs: 4, needed: 10 } }),
  row("statistics_daily", "표 통계", { often: { text: null, runs: 20, needed: 10 } })
];

for (const width of [1440, 1100, 390]) {
  test(`수집 일정 목록이 ${width}px에서 넘치지 않고 겹침의 빈도를 보인다`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.route("**/api/proxy/v1/ops/collections**", async (route) => {
      const list = new URL(route.request().url()).pathname.endsWith("/collections");
      await route.fulfill({
        status: list ? 200 : 503,
        contentType: "application/json",
        body: JSON.stringify(list
          ? { data: { items }, meta: {} }
          : { code: "DAGSTER_UNAVAILABLE", status: 503, title: "x", request_id: "r" })
      });
    });
    await page.goto("/admin/ops/collections");

    await expect(page.getByRole("link", { name: "오래된 백업 정리" }).filter({ visible: true }).first()).toBeVisible();
    await expect(page.getByText("사흘에 한 번쯤").filter({ visible: true }).first()).toBeVisible();
    await expect(page.getByText("기록이 모자람").filter({ visible: true }).first()).toBeVisible();
    await expect(page.getByRole("button", { name: /바꾸기/ })).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    if (shots) await page.screenshot({ path: `${shots}/collections-${width}.png`, fullPage: true });
  });
}
