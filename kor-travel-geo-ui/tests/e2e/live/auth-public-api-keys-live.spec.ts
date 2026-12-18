// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { expect, test, type APIResponse } from "@playwright/test";

import { ADMIN_PAGES, adminPageHeading } from "../../../lib/admin-pages";
import {
  KNOWN,
  directApiGet,
  directApiPost,
  isLiveE2EEnabled,
  liveAdminCredentials,
  liveApiBaseUrl,
  loginLiveAdmin,
  loginLiveAdminPage,
  proxyGet,
  proxyPost
} from "./_live";

type Row = Record<string, unknown>;

const LIVE_TIMEOUT = 15_000;

test.describe("LIVE admin auth and session security", () => {
  test.beforeEach(() => {
    test.skip(!isLiveE2EEnabled(), "Live full-stack test — run with LIVE_E2E=1 and the stack up");
  });

  test("unauthenticated admin navigation redirects to login with next path", async ({ page }) => {
    await page.goto("/admin/settings");

    const main = page.getByRole("main");
    await expect(main).toHaveCount(1, { timeout: LIVE_TIMEOUT });
    await expect(main).toHaveAttribute("data-kt-surface");
    await expect(main.getByRole("heading", { name: "관리자 로그인" })).toBeVisible();
    const form = main.getByTestId("geo-common-login");
    await expect(form.getByLabel("아이디", { exact: true })).toHaveValue("admin");
    await expect(main.getByText("Geocoder Admin UI", { exact: true })).toBeVisible();
    expect(page.url()).toContain("/login");
    expect(decodeURIComponent(page.url())).toContain("next=/admin/settings");
  });

  test("invalid and successful login attempts are stored and visible in Settings", async ({
    page
  }) => {
    const credentials = liveAdminCredentials();
    test.skip(credentials === null, "Set KTG_LIVE_E2E_ADMIN_PASSWORD for live admin auth tests");
    if (credentials === null) return;

    await page.goto("/login?next=/admin/settings");
    await page.getByLabel("아이디").fill(credentials.username);
    await page.getByLabel("비밀번호").fill(`wrong-${Date.now()}`);

    const [failedLogin] = await Promise.all([
      page.waitForResponse(
        (res) => res.url().includes("/api/auth/login") && res.request().method() === "POST"
      ),
      page.getByRole("button", { name: "로그인" }).click()
    ]);
    expect(failedLogin.status()).toBe(401);
    await expect(page.getByTestId("geo-common-login").getByRole("alert")).toHaveText(
      "아이디 또는 비밀번호가 올바르지 않습니다."
    );
    const password = page.getByLabel("비밀번호", { exact: true });
    await expect(password).toHaveValue("");
    await expect(password).toHaveAttribute("aria-invalid", "true");
    await expect(password).toBeFocused();
    const historyLength = await page.evaluate(() => window.history.length);

    await password.fill(credentials.password);
    const [successfulLogin] = await Promise.all([
      page.waitForResponse(
        (res) => res.url().includes("/api/auth/login") && res.request().method() === "POST"
      ),
      page.getByRole("button", { name: "로그인" }).click()
    ]);
    expect(successfulLogin.status()).toBe(200);
    await page.waitForURL("**/admin/settings", { timeout: LIVE_TIMEOUT });
    expect(await page.evaluate(() => window.history.length)).toBe(historyLength);

    await expect(
      page.getByRole("heading", { name: adminPageHeading(ADMIN_PAGES.settings.title), exact: true })
    ).toBeVisible({
      timeout: LIVE_TIMEOUT
    });
    await expect(page.getByRole("heading", { name: "로그인 기록" })).toBeVisible();
    await expect(page.getByText(/authenticated|invalid_credentials/).first()).toBeVisible({
      timeout: LIVE_TIMEOUT
    });
    await expect(page.getByText(/ip:[0-9a-f-]{1,10}|ip:-/).first()).toBeVisible({
      timeout: LIVE_TIMEOUT
    });
    await expect(page.getByText(/ua:[0-9a-f-]{1,10}|ua:-/).first()).toBeVisible({
      timeout: LIVE_TIMEOUT
    });
  });

  test("login cookie is httpOnly Strict and logout invalidates the admin session", async ({
    page
  }) => {
    await loginLiveAdminPage(page, "/admin/settings");
    const sessionCookie = (await page.context().cookies()).find(
      (cookie) => cookie.name === "ktg_ui_session"
    );
    expect(sessionCookie?.httpOnly).toBe(true);
    expect(sessionCookie?.sameSite).toBe("Strict");

    await page.goto("/admin/settings");
    await expect(
      page.getByRole("heading", { name: adminPageHeading(ADMIN_PAGES.settings.title), exact: true })
    ).toBeVisible({
      timeout: LIVE_TIMEOUT
    });

    const [logout] = await Promise.all([
      page.waitForResponse(
        (res) => res.url().includes("/api/auth/logout") && res.request().method() === "POST"
      ),
      page.getByRole("button", { name: "로그아웃" }).click()
    ]);
    expect(logout.status()).toBe(200);
    const clearedCookie = (await page.context().cookies()).find(
      (cookie) => cookie.name === "ktg_ui_session"
    );
    expect(clearedCookie).toBeUndefined();

    await page.goto("/admin/settings");
    await expect(page.getByRole("heading", { name: "관리자 로그인" })).toBeVisible({
      timeout: LIVE_TIMEOUT
    });
  });

  test("auth audit API exposes login events with redacted client metadata", async ({ request }) => {
    await loginLiveAdmin(request, "/admin/settings");

    const response = await proxyGet(request, "v1/admin/ops/audit-events", {
      action: "admin_auth.login",
      limit: 20
    });
    expect(response.status()).toBe(200);
    const rows = (await response.json()) as Row[];
    expect(rows.length).toBeGreaterThan(0);
    const latest = rows[0];
    expect(latest.action).toBe("admin_auth.login");
    expect(["succeeded", "denied", "failed"]).toContain(latest.outcome);
    expect(typeof latest.payload_redacted).toBe("object");
    expect((latest.payload_redacted as Row).attempted_username).toBeTruthy();
    // Direct UI deployments intentionally drop untrusted X-Forwarded-For, so client IP can be null.
    if (latest.client_ip_hash !== null && latest.client_ip_hash !== undefined) {
      expect(String(latest.client_ip_hash).length).toBeGreaterThan(0);
    }
    expect(String(latest.user_agent_hash ?? "").length).toBeGreaterThan(0);
  });
});

test.describe("LIVE public API key security", () => {
  test.beforeEach(async ({ request }) => {
    test.skip(!isLiveE2EEnabled(), "Live full-stack test — run with LIVE_E2E=1 and the stack up");
    await loginLiveAdmin(request);
  });

  test("trusted same-origin UI proxy can call v1 and v2 without a key or with a wrong key", async ({
    request
  }) => {
    const v1NoKey = await proxyGet(request, "v1/address/geocode", { address: KNOWN.address });
    expect(v1NoKey.status()).toBe(200);

    const v1WrongKey = await proxyGet(request, "v1/address/geocode", {
      address: KNOWN.address,
      key: "wrong-live-e2e-key"
    });
    expect(v1WrongKey.status()).toBe(200);

    const v2NoKey = await proxyPost(request, "v2/geocode", {
      query: KNOWN.address,
      limit: 1
    });
    expect(v2NoKey.status()).toBe(200);

    const v2WrongKey = await proxyPost(request, "v2/geocode?key=wrong-live-e2e-key", {
      query: KNOWN.address,
      limit: 1
    });
    expect(v2WrongKey.status()).toBe(200);
  });

  test("direct untrusted public API requires key for v1 and v2", async ({ request }) => {
    test.skip(liveApiBaseUrl() === null, "Set KTG_LIVE_E2E_API_BASE_URL for direct API checks");

    const missingV1 = await directApiGet(request, "v1/address/geocode", {
      address: KNOWN.address
    });
    expect(missingV1.status()).toBeGreaterThanOrEqual(400);
    const missingV1Body = (await missingV1.json()) as Row;
    expect((missingV1Body.response as Row).status).toBe("ERROR");

    const missingV2 = await directApiPost(request, "v2/geocode", {
      query: KNOWN.address,
      limit: 1
    });
    expect(missingV2.status()).toBe(400);
    const missingV2Body = (await missingV2.json()) as Row;
    expect(missingV2Body.status).toBe("ERROR");
    expect(String((missingV2Body.error as Row).hint ?? "")).toContain("key");

    const invalidV2 = await directApiPost(
      request,
      "v2/geocode",
      {
        query: KNOWN.address,
        limit: 1
      },
      { key: "wrong-live-e2e-key" }
    );
    expect(invalidV2.status()).toBe(401);
    const invalidV2Body = (await invalidV2.json()) as Row;
    expect((invalidV2Body.error as Row).code).toBe("E0401");
  });

  test("UI can generate a DB-backed key, use it directly, then revoke it", async ({
    browserName,
    page,
    request
  }) => {
    test.skip(
      process.env.KTG_LIVE_E2E_MUTATE_PUBLIC_KEYS !== "1",
      "Creates and revokes a DB public API key; set KTG_LIVE_E2E_MUTATE_PUBLIC_KEYS=1"
    );
    test.skip(liveApiBaseUrl() === null, "Set KTG_LIVE_E2E_API_BASE_URL for direct API checks");

    await loginLiveAdminPage(page, "/admin/settings");
    await page.goto("/admin/settings");
    const label = `live-e2e-${browserName}-${Date.now()}`;
    // 공용 PublicApiKeyPanel(@kor-travel/ui/settings): 라벨 입력 `라벨`, 생성 `랜덤 생성`, 원문 `public-api-key-value`.
    const panel = page.locator('[data-slot="public-api-key-panel"]');
    // 목록(또는 빈 상태)이 뜬 뒤에 입력한다 — 하이드레이션 전에 채운 라벨이 사라지면 폐기 정리가 키를 못 찾는다.
    await expect(
      panel.locator('[data-slot="public-api-key-row"], [data-slot="public-api-key-empty"]').first()
    ).toBeVisible({ timeout: LIVE_TIMEOUT });
    await panel.getByLabel("라벨").fill(label);

    const [createResponse] = await Promise.all([
      page.waitForResponse(
        (res) =>
          res.url().includes("/api/proxy/v1/admin/public-api-keys") &&
          res.request().method() === "POST",
        { timeout: LIVE_TIMEOUT }
      ),
      panel.getByRole("button", { name: "랜덤 생성" }).click()
    ]);
    expect(createResponse.status()).toBe(200);

    const generatedValue = panel.locator('[data-slot="public-api-key-value"]');
    await expect(generatedValue).toBeVisible({ timeout: LIVE_TIMEOUT });
    const generatedKey = (await generatedValue.textContent())?.trim() ?? "";
    expect(generatedKey.length).toBeGreaterThanOrEqual(24);
    await expect(panel.getByText(/지금 한 번만 표시되니/)).toBeVisible();

    const directOk = await directApiPost(
      request,
      "v2/geocode",
      {
        query: KNOWN.address,
        limit: 1
      },
      { key: generatedKey }
    );
    expectStatusOk(directOk);

    // 키 폐기는 확인창을 거친다 — 트리거 클릭 후 확인창의 "폐기"를 눌러야 DELETE가 발생한다.
    // exact:true 필수(트리거 접근명에도 "폐기" 포함).
    await panel.getByRole("button", { name: `${label} 키 폐기` }).click();
    const [revokeResponse] = await Promise.all([
      page.waitForResponse(
        (res) =>
          res.url().includes("/api/proxy/v1/admin/public-api-keys/") &&
          res.request().method() === "DELETE",
        { timeout: LIVE_TIMEOUT }
      ),
      page.getByRole("button", { name: "폐기", exact: true }).click()
    ]);
    expect(revokeResponse.status()).toBe(200);
    const revokedNotice = page.getByText("공개 API 키를 폐기했습니다.");
    await expect(revokedNotice).toBeVisible({ timeout: LIVE_TIMEOUT });
    // 폐기 버튼이 사라진 뒤 포커스가 body로 빠지지 않고 결과 안내에 머문다(공용 패널 P3 — 느린 폐기 응답 포함).
    await expect(revokedNotice).toBeFocused();

    // Issue #515: revoking the key that is currently displayed must also clear its PLAINTEXT
    // from the screen. It used to linger — a dead secret left readable over the operator's
    // shoulder, and the "한 번만 표시" promise broken in the worst direction.
    // The adapter matches on the key id, so revoking a DIFFERENT key keeps the shown one.
    await expect(generatedValue).toHaveCount(0);
    await expect(page.getByText(generatedKey, { exact: false })).toHaveCount(0);
    await expect(panel.locator(`[data-slot="public-api-key-row"][data-state="revoked"]`, { hasText: label })).toBeVisible();

    const directRevoked = await directApiPost(
      request,
      "v2/geocode",
      {
        query: KNOWN.address,
        limit: 1
      },
      { key: generatedKey }
    );
    expect(directRevoked.status()).toBe(401);
  });
});

function expectStatusOk(response: APIResponse): void {
  expect(response.status()).toBe(200);
}
