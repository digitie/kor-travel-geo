import { randomBytes } from "node:crypto";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

import { expect, test, type Page } from "@playwright/test";

import { GEO_ADMIN_AREA, GEO_RAIL_SERVICE } from "../../lib/admin-pages";

// 실제 비밀번호 저장소로 계정을 더하고 멈춘다. 저장소가 없는 서버에서는 건너뛴다(`scripts/ci_admin_shell.sh`가 만든다).
const password = process.env.KTG_LIVE_E2E_ADMIN_PASSWORD ?? "";
test.skip(!process.env.KTG_UI_PASSWORD_DB || !password, "비밀번호 저장소가 있는 시험 서버가 필요하다");

// 사람이 볼 캡처를 남길 폴더. 없으면 찍지 않는다. 값은 모두 시험용이다.
const shots = process.env.KTG_ACCOUNTS_SHOTS;
async function shoot(page: Page, name: string) {
  if (!shots) return;
  mkdirSync(shots, { recursive: true });
  await page.screenshot({ animations: "disabled", path: join(shots, `accounts-${page.viewportSize()?.width}-${name}.png`) });
}

/** 로그인과 첫 비밀번호 화면의 메뉴 자리가 관리 화면의 메뉴와 같은 색이고, 단추도 그 색인지 본다. */
async function expectRailTone(page: Page, rail: string, submit: string) {
  const area = page.locator("[data-slot=admin-login-rail]");
  await expect(area.locator("[data-slot=login-brand]")).toHaveText(GEO_ADMIN_AREA);
  await expect(area).toHaveCSS("background-color", rail);
  await expect(page.locator(submit)).toHaveAttribute("data-kt-service", GEO_RAIL_SERVICE);
  await expect(page.locator(submit)).toHaveCSS("background-color", rail);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
}

for (const [width, height] of [[1440, 1000], [1100, 900], [390, 844]] as const) {
  test(`계정을 더하고 임시 비밀번호로 로그인해 새 비밀번호를 정한다(${width}px)`, async ({ page, browser }, info) => {
    const username = `reviewer-${info.project.name}-${width}`;
    await page.setViewportSize({ width, height });
    await page.goto("/admin/credentials");
    const accounts = page.locator("[data-slot=admin-accounts]");
    await expect(accounts.getByRole("list", { name: "관리자 계정 목록" })).toContainText("admin");
    await shoot(page, "1-list");
    const rail = await page.locator("[data-slot=admin-shell-rail]").evaluate((node) => getComputedStyle(node).backgroundColor);

    await accounts.getByRole("button", { name: "계정 추가" }).click();
    const create = page.getByRole("dialog", { name: "계정 추가" });
    await create.getByLabel("아이디").fill(username);
    await expect(create.getByRole("checkbox", { name: "운영자" })).toBeChecked();
    await shoot(page, "2-create");
    await create.getByLabel("내 비밀번호").fill(password);
    await create.getByRole("button", { name: "계정 추가" }).click();
    const issued = page.getByRole("dialog", { name: `${username}의 임시 비밀번호` });
    const temporary = await issued.getByLabel("임시 비밀번호", { exact: true }).inputValue();
    // 다른 창에 다녀와 권한을 다시 읽어도 임시 비밀번호가 남아 있어야 한다.
    await page.evaluate(() => {
      window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true }));
      window.dispatchEvent(new Event("focus"));
    });
    await expect(issued.getByLabel("임시 비밀번호", { exact: true })).toHaveValue(temporary);
    await issued.getByRole("button", { name: "전달했습니다" }).click();
    await expect(accounts).toContainText("비밀번호 변경 대기");
    await shoot(page, "3-added");
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);

    const other = await browser.newContext({ storageState: { cookies: [], origins: [] }, viewport: { width, height } });
    try {
      const second = await other.newPage();
      const next = randomBytes(12).toString("hex");
      await second.goto("/login?next=/admin/backups");
      await expectRailTone(second, rail, "[data-slot=login-submit]");
      await shoot(second, "0-login");
      await second.locator("[data-slot=login-username]").fill(username);
      await second.locator("[data-slot=login-password]").fill(temporary);
      await second.getByRole("button", { name: "로그인", exact: true }).click();
      await expect(second.getByRole("heading", { name: "새 비밀번호를 정하세요" })).toBeVisible();
      await expectRailTone(second, rail, "[data-slot=admin-first-password] button[type=submit]");
      await shoot(second, "4-first-password");
      // 새 비밀번호를 정하기 전에는 화면도 API도 쓰지 못한다.
      await second.goto("/admin/backups");
      await expect(second).toHaveURL(/\/password$/);
      expect((await second.request.get("/api/proxy/v1/admin/jobs")).status()).toBe(403);
      await second.getByLabel("임시 비밀번호", { exact: true }).fill(temporary);
      await second.getByLabel("새 비밀번호", { exact: true }).fill(next);
      await second.getByLabel("새 비밀번호 확인", { exact: true }).fill(next);
      await second.locator("[data-slot=admin-first-password] button[type=submit]").click();
      await expect(second).not.toHaveURL(/\/(password|login)/);

      await second.goto("/admin/credentials");
      await expect(second.getByRole("heading", { name: "내 비밀번호" })).toBeVisible();
      await expect(second.locator("[data-slot=admin-accounts]")).toHaveCount(0);
      expect((await second.request.get("/api/auth/accounts")).status()).toBe(403);
      await shoot(second, "5-operator");
      await second.goto("/admin/backups");
      await expect(second.getByRole("tab", { name: "백업", exact: true })).toBeVisible();
      await expect(second.getByRole("tab", { name: "복원", exact: true })).toHaveCount(0);

      await accounts.getByRole("button", { name: `${username} 관리` }).click();
      await page.getByRole("dialog", { name: username }).getByRole("button", { name: "사용 중지" }).click();
      const confirm = page.getByRole("dialog", { name: `${username} 계정을 사용 중지할까요?` });
      await shoot(page, "6-disable");
      await confirm.getByLabel("내 비밀번호").fill(password);
      await confirm.getByRole("button", { name: "사용 중지" }).click();
      await expect(confirm).toHaveCount(0);
      await second.goto("/admin/backups");
      await expect(second).toHaveURL(/\/login/);

      await page.goto("/admin/backups");
      await expect(page.getByRole("tab", { name: "복원", exact: true })).toBeVisible();
    } finally {
      await other.close();
    }
  });
}
