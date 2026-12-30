import { expect, test, type Page } from "@playwright/test";
import { ADMIN_PAGES, adminPageHeading } from "../../lib/admin-pages";

// /admin/consistency 진입 프리즈 회귀를 검증한다. 백엔드 API는 page.route로 목킹하므로
// DB 없이 UI 단독으로 실행할 수 있다. 메인 스레드가 멈추면(프리즈) 아래 단언이 타임아웃으로
// 실패하므로, 테스트가 끝까지 진행되는 것 자체가 "멈추지 않음"의 1차 신호다.

const REPORT_ID = "consistency_1";
const CASE_CODES = Array.from({ length: 10 }, (_, index) => `C${index + 1}`);
const CASES = CASE_CODES.map((code, index) => ({
  code,
  name: code === "C4" ? "출입구 좌표와 건물 polygon 거리 이상치" : `${code} 정합성 케이스`,
  severity: code === "C4" ? "ERROR" : "OK",
  count: index + 1
}));

const SAMPLE_WITH_POINT = {
  sample_id: "sample-1",
  report_id: REPORT_ID,
  case_code: "C4",
  severity: "ERROR",
  sample_rank: 0,
  bd_mgt_sn: "41463114441215800016900000",
  sig_cd: "41463",
  distance_m: 609.42,
  source_kind: "locsum",
  case_metric: { distance_m: 609.42, threshold_m: 50 },
  source_snapshot: { distance_m: 609.42 },
  point: { x: 127.163213, y: 37.295898 },
  bbox_4326: {},
  has_polygon: true,
  has_line: false,
  decision_state: "unreviewed",
  created_at: "2026-05-30T00:00:00Z"
};

async function mockConsistencyApi(page: Page): Promise<void> {
  // VWorld 키 조회는 빈 값으로 고정해 외부 타일 요청을 막는다. 좌표 표시 자체는 키 없이도
  // CoordinateFallback으로 렌더되므로 프리즈 회귀 검증에는 영향이 없다.
  await page.route("**/api/runtime-config", async (route) => {
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({ vworldApiKey: "" })
    });
  });

  await page.route("**/api/proxy/v1/admin/consistency**", async (route) => {
    const pathname = new URL(route.request().url()).pathname;
    const body = resolveConsistencyBody(pathname);
    if (body === null) {
      await route.fulfill({ status: 404, contentType: "application/json", body: "{}" });
      return;
    }
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(body) });
  });
}

function resolveConsistencyBody(pathname: string): unknown {
  if (pathname.endsWith("/admin/consistency")) {
    return [
      {
        report_id: REPORT_ID,
        scope: "full",
        severity_max: "ERROR",
        source_set: {},
        started_at: "2026-05-30T00:00:00Z",
        finished_at: "2026-05-30T00:01:00Z",
        generated_by: "cli"
      }
    ];
  }
  if (pathname.includes("/case-definitions")) {
    return CASES.map((item) => ({
      code: item.code,
      name: item.name,
      compares: "대표 출입구 좌표와 건물 polygon",
      abnormal_criteria: "출입구와 nearest polygon 거리가 50m를 초과한다.",
      evidence: ["출입구 점", "건물 polygon"],
      likely_causes: ["좌표 원천 이상치", "polygon 누락"],
      decision_guide: "지도 확인 후 승인 또는 거절",
      default_severity: item.severity,
      sample_schema: { distance_m: "number", bd_mgt_sn: "string" }
    }));
  }
  if (pathname.includes("/summary")) {
    return {
      report_id: REPORT_ID,
      case_code: "C4",
      total: 1,
      by_severity: { ERROR: 1 },
      by_decision: { unreviewed: 1 },
      by_sig_cd: { "41463": 1 },
      distance: { max_m: 100 }
    };
  }
  if (pathname.includes("/samples")) {
    return {
      report_id: REPORT_ID,
      case_code: "C4",
      total: 1,
      page: 1,
      page_size: 50,
      items: [SAMPLE_WITH_POINT]
    };
  }
  if (pathname.endsWith(`/admin/consistency/${REPORT_ID}`)) {
    return {
      report_id: REPORT_ID,
      scope: "full",
      severity_max: "ERROR",
      source_set: {},
      started_at: "2026-05-30T00:00:00Z",
      finished_at: "2026-05-30T00:01:00Z",
      generated_by: "cli",
      cases: CASES
    };
  }
  return null;
}

test.describe("Consistency 분석 콘솔", () => {
  test("진입 시 멈추지 않고 표본 선택 전에는 지도 대신 안내를 보여 준다", async ({ page }) => {
    await mockConsistencyApi(page);

    await page.goto("/admin/consistency");

    // 진입 직후 핵심 UI가 렌더되면 메인 스레드가 멈추지 않은 것이다.
    await expect(
      page.getByRole("heading", { name: adminPageHeading(ADMIN_PAGES.consistency.title) })
    ).toBeVisible();
    await expect(page.getByText(REPORT_ID).first()).toBeVisible();
    await expect(page.getByRole("button", { name: "#1" })).toBeVisible();

    // 표본 선택 전에는 지도 대신 안내 박스만 보인다.
    await expect(page.getByText("표본 선택 대기")).toBeVisible();
  });

  test("C1~C10 선택을 가로 스크롤 탭으로 렌더한다", async ({ page }) => {
    await mockConsistencyApi(page);

    await page.goto("/admin/consistency");

    const tabList = page.getByRole("tablist", { name: "정합성 케이스" });
    await expect(tabList).toBeVisible();
    await expect(page.getByRole("tab", { name: /^C1\b/ })).toHaveCount(1);
    await expect(page.getByRole("tab", { name: /^C10\b/ })).toHaveCount(1);
    await expect(page.getByRole("tab", { selected: true })).toContainText("C4");

    const overflowX = await tabList.evaluate((node) => window.getComputedStyle(node).overflowX);
    expect(overflowX).toBe("auto");
  });

  test("화면을 넓혀 안내가 사라지면 버튼의 초점만 선택 탭으로 돌린다", async ({ page }) => {
    await page.setViewportSize({ width: 350, height: 844 });
    await mockConsistencyApi(page);
    await page.goto("/admin/consistency");
    const jump = page.getByRole("button", { name: /선택 탭으로 이동/ });
    const selected = page.getByRole("tab", { selected: true });
    await expect(selected).toContainText("C4");
    await jump.focus();
    await expect(jump).toBeFocused();
    await page.setViewportSize({ width: 1500, height: 900 });
    await expect(jump).toHaveCount(0);
    await expect(selected).toBeFocused();
    await expect(selected).toContainText("C4");
    await expect(selected).toBeInViewport({ ratio: 0.99 });
    await page.keyboard.press("ArrowRight");
    await expect(selected).toContainText("C5");
    await expect(selected).toBeFocused();

    await page.setViewportSize({ width: 350, height: 844 });
    await page.getByRole("tablist", { name: "정합성 케이스" }).evaluate(node => { node.scrollLeft = 0; });
    await expect(jump).toBeVisible();
    const sample = page.getByRole("button", { name: "#1", exact: true });
    await sample.focus();
    await expect(sample).toBeFocused();
    await page.setViewportSize({ width: 1600, height: 900 });
    await expect(jump).toHaveCount(0);
    await expect(sample).toBeFocused();
  });

  test("좁은 화면에서 선택 탭으로 돌아가며 방향키와 선택 상태를 유지한다", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await mockConsistencyApi(page);
    await page.goto("/admin/consistency");
    const list = page.getByRole("tablist", { name: "정합성 케이스" });
    const selected = list.getByRole("tab", { selected: true });
    const jump = page.getByRole("button", { name: /선택 탭으로 이동/ });
    await expect(selected).toContainText("C4");
    await expect(jump).toHaveAccessibleName("오른쪽의 선택 탭으로 이동");
    await jump.click();
    await expect(selected).toBeFocused();
    await expect(selected).toContainText("C4");
    await expect(jump).toHaveCount(0);
    await expect(selected).toBeInViewport({ ratio: 0.99 });

    await list.evaluate(node => { node.scrollLeft = node.scrollWidth; });
    await expect(jump).toHaveAccessibleName("왼쪽의 선택 탭으로 이동");
    await jump.press("Enter");
    await expect(jump).toHaveCount(0);
    await expect(selected).toBeFocused();
    await expect(selected).toContainText("C4");
    await page.keyboard.press("ArrowRight");
    await expect(selected).toContainText("C5");
    await expect(selected).toBeFocused();
    await expect(selected).toBeInViewport({ ratio: 0.95 });

    await list.evaluate(node => { node.scrollLeft = 0; });
    await expect(jump).toHaveCount(1);
    await page.setViewportSize({ width: 1600, height: 900 });
    await expect(jump).toHaveCount(0);

    await page.setViewportSize({ width: 360, height: 800 });
    await page.evaluate(() => { document.documentElement.style.fontSize = "150%"; });
    await expect(jump).toHaveCount(1);
    await jump.click();
    await expect(jump).toHaveCount(0);
    await page.keyboard.press("ArrowLeft");
    await expect(selected).toContainText("C4");
    await expect(selected).toBeFocused();
    await expect(selected).toBeInViewport({ ratio: 0.99 });
  });

  test("표본을 선택하면 지도 섹션과 범례가 나타난다", async ({ page }) => {
    await mockConsistencyApi(page);

    await page.goto("/admin/consistency");
    await page.getByRole("button", { name: "#1" }).click();

    // 선택 후에는 안내가 사라지고 지도 범례가 표시된다.
    await expect(page.getByText("표본 선택 대기")).toHaveCount(0);
    await expect(page.getByText("분류 C4")).toBeVisible();
    await expect(page.getByText("건물 도형 있음")).toBeVisible();
  });

  test("검증 case drilldown: 추정 원인·기본 심각도·sample_schema·case_metric을 노출한다 (T-226)", async ({
    page
  }) => {
    await mockConsistencyApi(page);
    await page.goto("/admin/consistency");

    // CriteriaPanel(선택된 C4): 판정 기준은 기본 접힘 Collapsible 안에 있다.
    await page.getByRole("button", { name: "판정 기준 보기" }).click();
    await expect(page.getByText("추정 원인")).toBeVisible();
    await expect(page.getByText("좌표 원천 이상치, polygon 누락")).toBeVisible();
    await expect(page.getByText("기본 심각도")).toBeVisible();

    // sample_schema JSON은 접이식(JsonDetails)으로 노출된다.
    await page.getByRole("button", { name: "표본 구조" }).click();
    await expect(page.locator(".criteria-panel pre.json-box")).toContainText("bd_mgt_sn");

    // 표본 선택 → DecisionPanel의 구조화된 case_metric.
    await page.getByRole("button", { name: "#1" }).click();
    const metric = page.locator(".case-metric");
    await expect(metric.getByText("지표", { exact: true })).toBeVisible();
    await expect(metric.getByText("distance_m")).toBeVisible();
    await expect(metric.getByText("threshold_m")).toBeVisible();
  });
});

test.describe("손가락으로 쓰는 화면", () => {
  test.skip(({ browserName }) => browserName !== "chromium", "터치 흉내는 Chromium에서만 한다");
  test.use({ hasTouch: true, isMobile: true, viewport: { width: 1100, height: 900 } });

  test("앱 CSS가 정한 필터와 케이스 탭도 44px 이상이다", async ({ page }) => {
    await mockConsistencyApi(page);
    await page.goto("/admin/consistency");
    await expect(page.getByLabel("심각도 필터")).toBeVisible();
    await expect(page.getByRole("tab", { name: /^C10\b/ })).toHaveCount(1);
    const heights = await page
      .locator(".filter-bar :is(input[data-slot=input], select), .case-tab-list > [role=tab]")
      .evaluateAll((nodes) => nodes.map((node) => node.getBoundingClientRect().height));
    expect(heights.length).toBeGreaterThan(10);
    expect(Math.min(...heights)).toBeGreaterThanOrEqual(44);
  });
});

async function openSampleMap(page: Page, initialStatus: number, afterFirst?: Promise<void>) {
  await mockConsistencyApi(page);
  await page.route("**/api/runtime-config", (route) =>
    route.fulfill({ json: { vworldApiKey: "local-tile-fixture" } })
  );
  const png = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
    "base64"
  );
  const headers = { "access-control-allow-origin": "*", "cache-control": "no-store" };
  const tiles = { status: initialStatus, successes: 0, failures: 0 };
  const transitions: string[] = [];
  let individualWarnings = 0;
  page.on("console", (message) => {
    const text = message.text();
    if (text.includes("VWorld tile load warning")) individualWarnings++;
    if (text.startsWith("[VWorldMap] basemap ")) transitions.push(text);
  });
  let requests = 0;
  await page.route("https://api.vworld.kr/**", async (route) => {
    if (afterFirst && ++requests > 1) await afterFirst;
    if (tiles.status === 200) {
      await route.fulfill({ headers, contentType: "image/png", body: png });
      tiles.successes++;
    } else {
      await route.fulfill({ headers, status: tiles.status, body: "unavailable" });
      tiles.failures++;
    }
  });
  await page.goto("/admin/consistency");
  await page.getByRole("button", { name: "#1" }).click();
  const canvas = page.locator(".maplibregl-canvas").first();
  await expect(canvas).toBeVisible();
  return { canvas, tiles, transitions, individualWarnings: () => individualWarnings };
}

test("바탕지도 첫 화면 전체가 인증 거절이면 load 뒤에도 인증 안내를 유지한다", async ({ page }) => {
  const { tiles, transitions } = await openSampleMap(page, 403);
  // 표본 마커는 SDK의 첫 load 이후에만 마운트된다.
  await expect(page.locator(".maplibregl-marker").first()).toBeVisible();
  expect(tiles.failures).toBeGreaterThan(1);
  expect(tiles.successes).toBe(0);
  await expect(page.getByText("VWorld 인증키 또는 도메인 설정을 확인하세요")).toBeVisible();
  expect(transitions).toEqual([]);
});

for (const status of [401, 403]) {
  test(`바탕지도 첫 타일만 ${status}이면 이동 없이 최초 로드에서 인증 안내가 사라진다`, async ({ page }) => {
    let resume!: () => void;
    const pending = new Promise<void>((resolve) => { resume = resolve; });
    const { tiles, transitions, individualWarnings } = await openSampleMap(page, status, pending);
    const notice = page.getByText("VWorld 인증키 또는 도메인 설정을 확인하세요");
    try {
      await expect(notice).toBeVisible();
      await expect(page.locator(".maplibregl-marker")).toHaveCount(0);
    } finally {
      tiles.status = 200;
      resume();
    }
    await expect(page.locator(".maplibregl-marker").first()).toBeVisible();
    expect(tiles.failures).toBe(1);
    expect(tiles.successes).toBeGreaterThan(0);
    await expect(notice).toHaveCount(0);
    expect(transitions).toEqual([]);
    expect(individualWarnings()).toBe(0);
  });

  test(`바탕지도 ${status} 뒤 정상 타일을 받으면 같은 지도에서 인증 안내가 사라진다`, async ({ page }) => {
    const { canvas, tiles, transitions, individualWarnings } = await openSampleMap(page, 200);
    await expect.poll(() => tiles.successes).toBeGreaterThan(5);
    const notice = page.getByText("VWorld 인증키 또는 도메인 설정을 확인하세요");
    // 중앙 표본 마커와 모서리의 지도 조작부를 피한다.
    await canvas.hover({ position: { x: 100, y: 140 } });
    tiles.status = status;
    await page.mouse.wheel(0, 480);
    await expect(notice).toBeVisible();
    await expect.poll(() => tiles.failures).toBeGreaterThan(2);
    const before = tiles.successes;
    tiles.status = 200;
    await page.mouse.wheel(0, 480);
    await expect.poll(() => tiles.successes).toBeGreaterThan(before + 2);
    await expect(notice).toHaveCount(0);
    await expect(page.getByText("분류 C4")).toBeVisible();
    expect(transitions).toEqual([]);
    expect(individualWarnings()).toBe(0);
  });
}

test("바탕지도 500이 반복되면 장애와 복구를 한 번씩만 기록한다", async ({ page }) => {
  const { tiles, transitions, individualWarnings } = await openSampleMap(page, 500);
  const banner = page.locator('[data-slot="basemap-notice"]');
  await expect(banner).toHaveCount(1);
  expect(tiles.failures).toBeGreaterThanOrEqual(6);
  tiles.status = 200;
  await banner.getByRole("button", { name: "바탕지도 다시 불러오기" }).click();
  await expect.poll(() => tiles.successes).toBeGreaterThanOrEqual(3);
  await expect(banner).toHaveCount(0);
  expect(transitions).toEqual(["[VWorldMap] basemap degraded", "[VWorldMap] basemap ok"]);
  expect(individualWarnings()).toBe(0);
});
