// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type Page } from "@playwright/test";

const requestId = "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77";
const at = "2026-12-14T01:00:00Z";
const meta = { request_id: requestId, generated_at: at, duration_ms: 5 };
const cursor = "a+/=";
const row = {
  request_log_id: "r_1", request_id: requestId, at, method: "GET", route: "/v2/geocode",
  status: 200, duration_ms: 95, client: "PRIVATE_CLIENT", url: "https://private.invalid/"
};

async function mockCalls(page: Page) {
  const calls: string[] = [];
  await page.route("**/api/proxy/v1/ops/**", async route => {
    const { pathname, search, searchParams } = new URL(route.request().url());
    const path = pathname.slice("/api/proxy/v1/ops".length);
    calls.push(path + search);
    if (path === "/calls/outbound") {
      return route.fulfill({ json: { data: {
        window_from: "2026-12-13T01:00:00Z", window_to: at,
        targets: [{ target: "juso", calls: 20, errors: 1, p95_ms: 1500, last_call_at: at }]
      }, meta } });
    }
    if (path === "/calls/inbound") {
      const next = searchParams.get("cursor") === cursor;
      const items = next ? [{ ...row, request_log_id: "r_2", route: "/v2/reverse" }] : [row];
      return route.fulfill({ json: {
        data: { items }, meta: { ...meta, page: { page_size: 50, next_cursor: next ? null : cursor } }
      } });
    }
    if (path === "/logs") {
      return route.fulfill({ json: { data: { items: [], first_cursor: "anchor" }, meta } });
    }
    if (path === `/timeline/${requestId}`) {
      return route.fulfill({ json: { data: {
        request_id: requestId,
        items: [{ at, app: "geo", kind: "request", ref: requestId, summary: "주소 조회 완료" }]
      }, meta } });
    }
    return route.abort();
  });
  return calls;
}

for (const width of [320, 390, 768, 1440]) {
  test(`API 호출 집계·요청 표본과 로그 이동 · ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 850 });
    const calls = await mockCalls(page);
    await page.goto("/admin/ops/calls");
    const explorer = page.locator('[data-slot="ops-call-explorer"]');
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Geocoder Admin UI - API 호출");
    await expect(page.getByText(/일반 조회의 10%/)).toBeVisible();
    await expect(explorer.getByRole("tab")).toHaveCount(2);
    await expect(explorer.getByRole("tab", { name: "상위 API별" })).toHaveAttribute("aria-selected", "true");
    await expect(explorer.getByText("juso")).toBeVisible();
    expect(calls).toEqual(["/calls/outbound"]);
    const fits = () => explorer.evaluate(element => element.scrollWidth <= element.clientWidth + 1
      && element.getBoundingClientRect().right <= innerWidth + 1
      && Array.from(element.querySelectorAll('[data-slot="table-container"]')).every(
        el => el.scrollWidth <= el.clientWidth + 1));
    expect(await fits()).toBe(true);
    await explorer.getByRole("tab", { name: "인바운드 요청" }).click();
    await expect(explorer.getByText("GET /v2/geocode")).toBeVisible();
    expect(calls.at(-1)).toBe("/calls/inbound?page_size=50");
    expect(await fits()).toBe(true);
    const json = explorer.getByRole("button", { name: /JSON 보기/ });
    for (const control of [json, explorer.getByRole("link", { name: requestId })]) {
      const box = (await control.boundingBox())!;
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width).toBeLessThanOrEqual(width);
      expect(Math.min(box.width, box.height)).toBeGreaterThanOrEqual(24);
    }
    await json.click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toContainText("r_1");
    expect(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth + 1 &&
      el.getBoundingClientRect().left >= 0 && el.getBoundingClientRect().right <= innerWidth + 1)).toBe(true);
    await expect(dialog).not.toContainText(/PRIVATE_CLIENT|private\.invalid/);
    await page.keyboard.press("Escape");
    await expect(dialog).not.toBeVisible();
    await explorer.getByRole("button", { name: "다음", exact: true }).click();
    await expect(explorer.getByText("GET /v2/reverse")).toBeVisible();
    expect(calls.at(-1)).toBe("/calls/inbound?page_size=50&cursor=a%2B%2F%3D");
    await explorer.getByRole("button", { name: "처음", exact: true }).click();
    await expect(explorer.getByText("GET /v2/geocode")).toBeVisible();
    await explorer.getByRole("link", { name: requestId }).click();
    await expect(page).toHaveURL(new RegExp(`/admin/ops/logs[?]request_id=${requestId}$`));
    await expect(page.getByText("주소 조회 완료")).toBeVisible();
  });
}

test("호출 조회 권한이 회수되면 숨겨진 집계도 폐기한다", async ({ page }) => {
  await mockCalls(page);
  await page.route("**/api/proxy/v1/ops/calls/inbound?**", route =>
    route.fulfill({ status: 403, json: { code: "SCOPE_DENIED", detail: "PRIVATE" } }));
  await page.goto("/admin/ops/calls");
  await expect(page.getByText("juso")).toBeVisible();
  await page.getByRole("tab", { name: "인바운드 요청" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("세션");
  await expect(page.locator('[data-slot="ops-call-explorer"]')).toHaveCount(0);
  await expect(page.locator("body")).not.toContainText(/PRIVATE|juso/);
});
