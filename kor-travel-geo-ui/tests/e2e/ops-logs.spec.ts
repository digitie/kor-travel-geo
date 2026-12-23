import { captureLogSearchPosition, expectLogControls, expectMobileLogDetail } from "@kor-travel/ui/ops-browser-test";
import { expect, test, type Page } from "@playwright/test";

const requestId = "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77";
const at = "2026-12-13T17:02:03.123Z";
const meta = { request_id: requestId, duration_ms: 4, generated_at: at };
const cursor = "c+/=";
const logs = ["system", "run", "audit", "request", ...Array<string>(6).fill("system")].map((source, i) => ({
  at, source, log_id: `${source}:${i}`, level: "WARNING", app: "geo",
  message: source === "request" ? "주소 조회 지연" : `기록 ${i}`,
  request_id: source === "request" ? requestId : null,
  run_id: source === "run" ? "run-1" : null,
  detail: { sql: "PRIVATE_STATEMENT" }
}));

/** 창이 스스로 닫히면 창의 방문 기록은 조금 뒤에 치워진다. 그 전에 뒤로 가면 창의 기록만 지난다. */
async function expectSheetEntryRemoved(page: Page) {
  await expect.poll(() => page.evaluate(() => history.state?.ktBack?.above ?? 0)).toBe(0);
}

async function mockLogs(page: Page) {
  const queries: URLSearchParams[] = [];
  await page.route("**/api/proxy/v1/ops/**", async route => {
    const { pathname, searchParams } = new URL(route.request().url());
    if (pathname === `/api/proxy/v1/ops/timeline/${requestId}`) {
      return route.fulfill({ json: {
        data: {
          request_id: requestId,
          http: { method: "GET", route: "/v2/geocode", status: 200, duration_ms: 1240 },
          items: [{ at, app: "geo", kind: "request", ref: requestId, summary: "주소 조회 완료" }]
        },
        meta: { ...meta, sources: [{ name: "geo", status: "ok", checked_at: at }] }
      } });
    }
    if (pathname !== "/api/proxy/v1/ops/logs") return route.abort();
    queries.push(searchParams);
    const source = searchParams.get("source");
    const rows = logs.filter(row => source === "all" || row.source === source);
    const start = searchParams.get("cursor") === cursor ? 9 : 0;
    const next = start + 9 < rows.length ? cursor : null;
    return route.fulfill({ json: {
      data: { first_cursor: "anchor", items: rows.slice(start, start + 9), counts: { all: 10, system: 7, run: 1, audit: 1, request: 1 } },
      meta: { ...meta, page: { page_size: 9, total: rows.length, next_cursor: next } }
    } });
  });
  return queries;
}

test("공용 로그 목록에서 필터·쪽 이동·요청 상세와 KST 타임라인을 연결한다", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const queries = await mockLogs(page);
  await page.goto("/admin/ops/logs");
  const consoleView = page.locator('[data-slot="ops-log-console"]');
  const rows = consoleView.locator('button[data-slot="ops-log-row"]');
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  await expect(rows).toHaveCount(9);
  await expect(rows.nth(1)).toContainText("run-1");
  await expect(rows.nth(2)).toContainText("감사");
  await expect(rows.nth(3)).toContainText("02:02:03.123");
  await consoleView.getByRole("button", { name: "다음 페이지" }).click();
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText("기록 9");
  expect(queries.at(-1)?.get("cursor")).toBe(cursor);
  await consoleView.getByRole("button", { name: "이전 페이지" }).click();
  await expect(rows).toHaveCount(9);

  const sources = consoleView.getByRole("group", { name: "로그 원천" });
  await sources.getByRole("button", { name: /^요청/ }).click();
  await consoleView.getByLabel("조회 기간").selectOption("1440");
  await consoleView.getByLabel("최소 로그 수준").selectOption("WARNING");
  await consoleView.getByLabel("로그 검색").fill("주소 조회");
  await expect.poll(() => Object.fromEntries(queries.at(-1)!)).toEqual({
    source: "request", minutes: "1440", min_level: "WARNING", q: "주소 조회", page_size: "9"
  });
  await expect(rows).toHaveCount(1);
  await rows.first().click();
  await consoleView.getByRole("button", { name: "로그 상세" }).click();
  await expect(consoleView.locator("pre")).toContainText("request:3");
  await expect(consoleView.locator("pre")).not.toContainText("PRIVATE_STATEMENT");
  await consoleView.getByRole("button", { name: "요청 타임라인" }).click();
  await expect(consoleView.getByText("주소 조회 완료")).toBeVisible();
  await expect(consoleView.getByText("/v2/geocode")).toBeVisible();
  await consoleView.getByRole("button", { name: "필터 초기화" }).click();
  await expect(rows).toHaveCount(9);
  expect(Object.fromEntries(queries.at(-1)!)).toEqual({ source: "all", minutes: "60", page_size: "9" });
});

test("모바일 요청 ID 링크는 타임라인을 바로 열고 닫아도 검색을 유지한다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockLogs(page);
  await page.goto(`/admin/ops/logs?request_id=${requestId}`);
  const detail = await expectMobileLogDetail(page);
  await expect(detail.getByText("주소 조회 완료")).toBeVisible();
  await detail.getByRole("button", { name: "상세 닫기" }).click();
  await expect(detail).not.toBeVisible();
  await expect(page.getByLabel("로그 검색")).toHaveValue(requestId);
});

test("한도 초과는 조회 범위를 좁히도록 안내하고 새 검색에서 해제한다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await mockLogs(page);
  await page.route("**/api/proxy/v1/ops/logs?**", route =>
    new URL(route.request().url()).searchParams.get("q") === "limit"
      ? route.fulfill({ status: 422, json: { code: "LOG_SEARCH_LIMIT" } })
      : route.fallback());
  await page.goto("/admin/ops/logs");
  await expect(page.locator('[data-slot="ops-log-row"]')).toHaveCount(9);
  await page.evaluate(() => document.fonts.ready);
  const input = page.getByLabel("로그 검색");
  const position = await input.boundingBox();
  await input.fill("limit");
  const notice = page.getByText(/조회 범위가 1만 건/);
  await expect(notice).toBeInViewport();
  expect(await input.boundingBox()).toEqual(position);
  await page.getByLabel("필터 초기화").click();
  await expect(page.locator('[data-slot="ops-log-row"]')).toHaveCount(9);
  await expect(notice).toHaveCount(0);
  expect(await input.boundingBox()).toEqual(position);
});

test.describe("모바일 로그 검색", () => {
  test.use({ hasTouch: true, viewport: { width: 390, height: 850 } });

  test("집계와 목록이 사라져도 스크롤과 검색 터치 위치를 유지한다", async ({ page }) => {
    await mockLogs(page);
    let release!: () => void;
    const pending = new Promise<void>(resolve => { release = resolve; });
    await page.route("**/api/proxy/v1/ops/logs?**", async route => {
      if (!new URL(route.request().url()).searchParams.has("q")) return route.fallback();
      await pending;
      return route.fulfill({ json: { data: { first_cursor: "anchor", items: [logs[0]] }, meta: { ...meta, page: { page_size: 9 } } } });
    });
    await page.goto("/admin/ops/logs");
    const rows = page.locator('[data-slot="ops-log-row"]');
    const sources = page.getByRole("group", { name: "로그 원천" });
    const input = page.getByLabel("로그 검색");
    await expect(rows).toHaveCount(9);
    await expect(sources.getByRole("button").first()).toContainText("10");
    await page.evaluate(() => document.fonts.ready);
    const stable = await captureLogSearchPosition(page, 100);
    const checkPosition = () => stable({ x: 6, y: 6 });
    try {
      await input.fill("기록 0");
      await expect(rows).toHaveCount(0);
      await expect(sources.locator("span")).toHaveCount(0);
      await checkPosition();
    } finally {
      release();
    }
    await expect(rows).toHaveCount(1);
    await checkPosition();
    await expectLogControls(page);
    await page.getByLabel("필터 초기화").tap();
    await expect(rows).toHaveCount(9);
    await checkPosition();
  });
});

test("로그아웃 알림과 복귀 시 권한 거부가 이전 행과 상세 조회를 제거한다", async ({ page }) => {
  await mockLogs(page);
  await page.goto("/admin/ops/logs");
  const rows = page.locator('[data-slot="ops-log-row"]');
  await expect(rows).toHaveCount(9);
  await rows.nth(3).click();
  await expect(page.getByText("주소 조회 완료")).toBeVisible();
  await page.route("**/api/auth/session", route => route.fulfill({ status: 401, json: { error: "AUTH_REQUIRED" } }));
  await page.evaluate(() => window.dispatchEvent(new StorageEvent("storage", { key: "kor-travel-geo:logout" })));
  await expect(rows).toHaveCount(0);
  await expect(page.getByText("주소 조회 완료")).toHaveCount(0);
  const verified = page.waitForResponse("**/api/auth/session");
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  expect((await verified).status()).toBe(401);
  await expect(rows).toHaveCount(0);
  await expect(page.locator('[data-slot="ops-log-console"]')).toHaveCount(0);
});

test("타임라인 권한을 거부하면 먼저 허용된 목록과 선택 행도 사라진다", async ({ page }) => {
  await mockLogs(page);
  await page.route("**/api/proxy/v1/ops/timeline/**", route =>
    route.fulfill({ status: 403, json: { code: "SCOPE_DENIED" } }));
  await page.goto("/admin/ops/logs");
  const rows = page.locator('[data-slot="ops-log-row"]');
  await expect(rows).toHaveCount(9);
  await rows.nth(3).click();
  await expect(page.getByText(/세션 또는 권한을 확인할 수 없습니다/)).toBeVisible();
  await expect(rows).toHaveCount(0);
  await expect(page.locator('[data-slot="ops-log-console"]')).toHaveCount(0);
});

test("모바일 상세 중 탭 이탈은 뒤로 가기를 일으키지 않고 복귀 후 뒤로 가기는 상세만 닫는다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await mockLogs(page);
  await page.goto("/admin/ops");
  await page.goto("/admin/ops/logs");
  const rows = page.locator('[data-slot="ops-log-row"]');
  const dialog = page.getByRole("dialog", { name: "선택 로그 상세" });
  await rows.first().click();
  await expect(dialog).toBeVisible();
  const back = await page.evaluate(() => {
    let calls = 0;
    const original = history.back;
    history.back = () => { calls++; };
    window.dispatchEvent(new PageTransitionEvent("pagehide", { persisted: true }));
    return new Promise<number>(resolve => requestAnimationFrame(() => {
      history.back = original;
      resolve(calls);
    }));
  });
  expect(back).toBe(0);
  await expect(dialog).toHaveCount(0);
  await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true })));
  await expect(rows).toHaveCount(9);
  await expectSheetEntryRemoved(page);
  await page.goBack();
  await expect(page).toHaveURL(/\/admin\/ops$/);
  await page.goto("/admin/ops/logs");
  await rows.first().click();
  await expect(dialog).toBeVisible();
  await page.goBack();
  await expect(dialog).toHaveCount(0);
  await expect(rows).toHaveCount(9);
  await page.goBack();
  await expect(page).toHaveURL(/\/admin\/ops$/);
});

test("모바일 상세에서 권한이 거부돼도 뒤로 가기는 이전 화면으로 돌아간다", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await mockLogs(page);
  await page.goto("/admin/ops");
  await page.goto("/admin/ops/logs");
  await page.route("**/api/proxy/v1/ops/timeline/**", route =>
    route.fulfill({ status: 403, json: { code: "SCOPE_DENIED" } }));
  await page.locator('[data-slot="ops-log-row"]').nth(3).click();
  await expect(page.getByText(/세션 또는 권한을 확인할 수 없습니다/)).toBeVisible();
  await expectSheetEntryRemoved(page);
  await page.goBack();
  await expect(page).toHaveURL(/\/admin\/ops$/);
});

test("첫 목록과 실시간 재개 위치를 구분하고 원장 교체 뒤 중복 없이 이어 읽는다", async ({ page }) => {
  const since: string[] = [];
  let snapshots = 0;
  await page.route("**/api/proxy/v1/ops/**", async route => {
    const { pathname, searchParams } = new URL(route.request().url());
    if (pathname.endsWith("/logs")) {
      const system = searchParams.get("source") === "system";
      if (system) snapshots++;
      return route.fulfill({ json: {
        data: { first_cursor: "signed-anchor", items: system ? [logs[0]] : logs.slice(0, 6) },
        meta: { ...meta, ledger_id: snapshots === 1 ? "before" : "after", live_cursor: snapshots === 1 ? "10" : "20" }
      } });
    }
    if (!pathname.endsWith("/live/events")) return route.abort();
    const [sub] = JSON.parse(Buffer.from(searchParams.get("subs")!, "base64url").toString());
    since.push(sub.since);
    const events = ["기록 0", "주소 정규화 완료"].map((message, i) => ({
      type: "event", sub_ids: [sub.sub_id], seq: String(21 + i), topic: "log.tail", key: String(i),
      ts: at, kind: "log.line", data: { ...logs[0], log_id: "system:" + i, message }
    }));
    return route.fulfill({ json: { data: { ledger_id: "after", resets: [], delivered_through: {}, events }, meta } });
  });
  await page.goto("/admin/ops/logs");
  await page.getByRole("button", { name: "실시간 로그 보기" }).click();
  const messages = page.locator('[data-slot="ops-log-message"]');
  await expect(messages).toHaveText(["주소 정규화 완료", "기록 0"]);
  expect(since.slice(0, 2)).toEqual(["10", "20"]);
  if (process.env.KTG_CAPTURE_FIXTURE === "1") await page.screenshot({ path: "test-results/log-live.png" });
  await page.getByRole("button", { name: "기간별 로그 검색으로 돌아가기" }).click();
  await expect(page.locator('[data-slot="ops-log-console"]')).toBeVisible();
});
