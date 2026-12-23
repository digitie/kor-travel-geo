import { expect, test, type Page } from "@playwright/test";

import { ADMIN_PAGES, adminPageHeading } from "../../lib/admin-pages";

// 예전(#402 이전) 화면은 VWorld 키를 localStorage `kortravelgeo.vworldApiKey`에 오래 두었다.
// 지금은 XSS 노출면을 줄이려고 현재 탭(메모리)에서만 우선 적용하므로, 이 이름을 읽지도 않고
// local·session 저장소에 다시 쓰지도 않는지를 확인한다(lib/vworld-key.ts).
const LEGACY_VWORLD_STORAGE_KEY = "kortravelgeo.vworldApiKey";

// FieldLabel 옆 HelpTip 버튼(aria-label "VWorld 인증키 도움말")과의 substring 충돌을
// 피하기 위해 라벨 매칭은 exact로 한다.
const VWORLD_KEY_LABEL = "VWorld 인증키";

/** 공용 설정 구역(`@kor-travel/ui/settings` `SettingsSection`)을 제목으로 찾는다. */
function settingsSection(page: Page, title: string) {
  return page
    .locator('[data-slot="settings-section"]')
    .filter({ has: page.getByRole("heading", { exact: true, name: title }) });
}

/** "현재 적용 상태" 구역의 한 줄(라벨 span 옆 strong) 값. */
function statusValue(page: Page, label: string) {
  // 값이 라벨과 같은 글자(".env 기본값")일 수 있어 라벨은 span으로 한정한다.
  return settingsSection(page, "현재 적용 상태").locator(
    `xpath=.//span[normalize-space(.)="${label}"]/following-sibling::strong`
  );
}

async function routeRuntimeConfig(page: Page, vworldApiKey: string) {
  await page.route("**/api/runtime-config", async (route) => {
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ vworldApiKey }) });
  });
}

/** local·session 저장소에 VWorld 키 값이나 옛 키 이름이 남았는지 본다(쿠키·IndexedDB는 범위 밖). */
async function webStorageLeaks(page: Page, secret: string) {
  return page.evaluate(
    ({ legacyKey, value }) => {
      const scope = globalThis as unknown as Record<string, Storage>;
      const leaks: string[] = [];
      for (const name of ["local" + "Storage", "session" + "Storage"]) {
        const storage = scope[name];
        if (storage.getItem(legacyKey) !== null) leaks.push(`${name}:${legacyKey}`);
        for (let index = 0; index < storage.length; index += 1) {
          const key = storage.key(index);
          if (key !== null && storage.getItem(key)?.includes(value)) leaks.push(`${name}:${key}`);
        }
      }
      return leaks;
    },
    { legacyKey: LEGACY_VWORLD_STORAGE_KEY, value: secret }
  );
}

test.describe("VWorld 설정 UI", () => {
  test("runtime config의 .env 키를 기본값으로 표시하고 현재 탭 입력값으로 수정한다", async ({ page }) => {
    await routeRuntimeConfig(page, "env-key");

    await page.goto("/admin/settings");
    await expect(
      page.getByRole("heading", { exact: true, name: adminPageHeading(ADMIN_PAGES.settings.title) })
    ).toBeVisible();
    const input = page.getByLabel(VWORLD_KEY_LABEL, { exact: true });
    await expect(input).toHaveValue("env-key");
    await expect(statusValue(page, "적용 출처")).toHaveText(".env 기본값");
    await expect(statusValue(page, ".env 기본값")).toHaveText("설정됨");
    await expect(statusValue(page, "지도 렌더링")).toHaveText("VWorld WMTS 사용");

    await input.fill("browser-key");
    await settingsSection(page, "VWorld 인증키").getByRole("button", { exact: true, name: "저장" }).click();

    await expect(page.getByText("지도 설정을 저장했습니다.")).toBeVisible();
    await expect(statusValue(page, "적용 출처")).toHaveText("현재 탭 입력값");
    await expect(input).toHaveValue("browser-key");
    // 현재 탭 전용 값이라 장기·세션 웹 저장소 어디에도 쓰지 않는다.
    expect(await webStorageLeaks(page, "browser-key")).toEqual([]);
  });

  test("기본값 버튼은 현재 탭 입력값을 지우고 .env 키로 되돌린다", async ({ page }) => {
    await routeRuntimeConfig(page, "env-key");

    await page.goto("/admin/settings");
    const input = page.getByLabel(VWORLD_KEY_LABEL, { exact: true });
    await expect(input).toHaveValue("env-key");
    await input.fill("browser-key");
    await settingsSection(page, "VWorld 인증키").getByRole("button", { exact: true, name: "저장" }).click();
    await expect(statusValue(page, "적용 출처")).toHaveText("현재 탭 입력값");

    await page.getByRole("button", { exact: true, name: "기본값" }).click();

    await expect(input).toHaveValue("env-key");
    await expect(statusValue(page, "적용 출처")).toHaveText(".env 기본값");
    expect(await webStorageLeaks(page, "browser-key")).toEqual([]);
  });

  test("옛 localStorage 키는 읽지 않고 .env 키를 쓴다", async ({ page }) => {
    await page.addInitScript(
      ({ key, value }) => {
        const storage = (globalThis as unknown as Record<string, Storage>)["local" + "Storage"];
        storage.setItem(key, value);
      },
      { key: LEGACY_VWORLD_STORAGE_KEY, value: "legacy-browser-key" }
    );
    await routeRuntimeConfig(page, "env-key");

    await page.goto("/admin/settings");
    await expect(page.getByLabel(VWORLD_KEY_LABEL, { exact: true })).toHaveValue("env-key");
    await expect(statusValue(page, "적용 출처")).toHaveText(".env 기본값");
  });

  test("현재 탭 입력값은 새로 고침하면 남지 않고 .env 키로 돌아간다", async ({ page }) => {
    await routeRuntimeConfig(page, "env-key");

    await page.goto("/admin/settings");
    const input = page.getByLabel(VWORLD_KEY_LABEL, { exact: true });
    await expect(input).toHaveValue("env-key");
    await input.fill("browser-key");
    await settingsSection(page, "VWorld 인증키").getByRole("button", { exact: true, name: "저장" }).click();
    await expect(statusValue(page, "적용 출처")).toHaveText("현재 탭 입력값");

    await page.reload();
    await expect(input).toHaveValue("env-key");
    await expect(statusValue(page, "적용 출처")).toHaveText(".env 기본값");
  });

  test(".env 키가 없으면 미설정으로 보이고 좌표 프리뷰로 대체한다", async ({ page }) => {
    await routeRuntimeConfig(page, "");

    await page.goto("/admin/settings");
    await expect(page.getByLabel(VWORLD_KEY_LABEL, { exact: true })).toHaveValue("");
    await expect(statusValue(page, "적용 출처")).toHaveText("미설정");
    await expect(statusValue(page, ".env 기본값")).toHaveText("없음");
    await expect(statusValue(page, "지도 렌더링")).toHaveText("좌표 프리뷰 fallback");
  });

  test("키 표시 토글 전에는 마스킹된 입력으로 렌더된다", async ({ page }) => {
    await routeRuntimeConfig(page, "env-key");

    await page.goto("/admin/settings");
    const input = page.getByLabel(VWORLD_KEY_LABEL, { exact: true });
    await expect(input).toHaveAttribute("type", "password");
    const toggle = page.getByRole("button", { exact: true, name: "키 표시" });
    await expect(toggle).toHaveAttribute("aria-pressed", "false");
    await toggle.click();
    await expect(input).toHaveAttribute("type", "text");
    const hide = page.getByRole("button", { exact: true, name: "키 숨기기" });
    await expect(hide).toHaveAttribute("aria-pressed", "true");
    await hide.click();
    await expect(input).toHaveAttribute("type", "password");
  });
});

// 저장하려면 세션에 `destructive_admin`이 있어야 한다. 서버를 `KTG_ADMIN_SESSION_ROLES=admin`으로 띄운다.
test.describe("외부 주소 서비스 API 키", () => {
  const PATH = "**/api/proxy/v1/admin/settings";
  const VALUE = "example-vworld-value";
  const REASON = "암호화 키가 없어 비밀값을 저장할 수 없습니다.";
  const vworld = { key: "vworld_api_key", label: "VWorld 주소 조회", env_var: "KTG_VWORLD_API_KEY" };
  const env = { ...vworld, source: "env", status: { configured: true, hint: "envk" } };
  const saved = {
    ...vworld,
    source: "db",
    status: { configured: true, hint: "alue" },
    updated_at: "2026-12-23T01:00:00Z",
    updated_by: "admin"
  };

  for (const width of [390, 1280]) {
    test(`저장한 키를 바꾸고 지우며 값은 화면에 남지 않는다(${width}px)`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await routeRuntimeConfig(page, "env-key");
      const sent: unknown[] = [];
      let current: object = env;
      let fail = true;
      await page.route(PATH, async (route) => {
        if (route.request().method() === "PATCH") {
          const body = route.request().postDataJSON();
          sent.push(body);
          if (fail) {
            fail = false;
            await route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({
              status: "ERROR", query_id: "q", error: { code: "SECRET_KEY_MISSING", message: REASON }
            }) });
            return;
          }
          current = body.clear_provider_keys ? env : saved;
        }
        await route.fulfill({
          contentType: "application/json",
          body: JSON.stringify({ writable: true, provider_keys: [current] })
        });
      });

      await page.goto("/admin/settings");
      const section = settingsSection(page, "외부 주소 서비스 API 키");
      const input = section.getByLabel(vworld.label, { exact: true });
      await expect(input).toHaveValue("");
      await input.fill(VALUE);
      const save = section.getByRole("button", { exact: true, name: "저장" });
      await save.click();
      await expect(section.getByText("저장하지 못했습니다. 다시 시도해 주세요.")).toBeVisible();
      await expect(page.getByText(REASON)).toBeVisible();
      await expect(input).toHaveValue(VALUE);
      await save.click();
      await expect(input).toHaveValue("");
      expect(sent).toEqual(Array(2).fill({ provider_keys: { vworld_api_key: VALUE } }));

      const row = page.getByRole("list", { name: "외부 주소 서비스 API 키 출처" }).getByRole("listitem");
      await expect(row).toContainText("관리 화면에서 저장");
      expect(await page.content()).not.toContain(VALUE);
      expect(await webStorageLeaks(page, VALUE)).toEqual([]);
      expect(await page.evaluate("document.documentElement.scrollWidth <= innerWidth")).toBe(true);

      await row.getByRole("button", { name: `${vworld.label} 저장한 키 삭제` }).click();
      await page.getByRole("button", { exact: true, name: "삭제" }).click();
      await expect(row).toContainText("환경 변수");
      await expect(page.getByText(`${vworld.label}에 저장한 키를 삭제했습니다.`)).toBeFocused();
      expect(sent.at(-1)).toEqual({ clear_provider_keys: ["vworld_api_key"] });
    });
  }
});

test.describe("공용 설정 구역", () => {
  test("RustFS 비밀값은 설정 상태만 보이고, 공개 API 키 생성은 세션 역할 안내와 일치한다", async ({ page }) => {
    await routeRuntimeConfig(page, "env-key");
    await page.route("**/api/proxy/v1/admin/storage/rustfs/config", async (route) => {
      await route.fulfill({
        contentType: "application/json",
        body: JSON.stringify({
          enabled: true,
          endpoint_url: "http://127.0.0.1:12101",
          bucket: "kor-travel-geo",
          prefix: "",
          region: "",
          force_path_style: true,
          retention_days: 0,
          access_key: { configured: true, hint: "wxyz" },
          secret_key: { configured: false, hint: null }
        })
      });
    });
    await page.route("**/api/proxy/v1/admin/public-api-keys", async (route) => {
      await route.fulfill({ contentType: "application/json", body: "[]" });
    });
    await page.route("**/api/proxy/v1/admin/ops/audit-events?**", async (route) => {
      await route.fulfill({ contentType: "application/json", body: "[]" });
    });

    await page.goto("/admin/settings");
    for (const title of ["VWorld 인증키", "현재 적용 상태", "RustFS 저장소"]) {
      await expect(settingsSection(page, title)).toBeVisible();
    }

    // 비밀값 입력은 힌트로 미리 채우지 않는다 — 입력은 비어 있고 설정 여부·끝자리 힌트만 보인다.
    const rustfs = settingsSection(page, "RustFS 저장소");
    const accessKey = rustfs.getByLabel("Access key", { exact: true });
    await expect(accessKey).toHaveValue("");
    await expect(accessKey).toHaveAccessibleDescription(/설정됨/);
    await expect(rustfs.getByText("····wxyz")).toBeVisible();
    const secretKey = rustfs.getByLabel("Secret key", { exact: true });
    await expect(secretKey).toHaveValue("");
    await expect(secretKey).toHaveAccessibleDescription(/미설정/);

    // 역할 안내는 표시용이고 판정은 API가 하지만, "역할 없음" 안내와 생성 버튼 잠금은 함께 움직여야 한다.
    // CI(ci_admin_shell.sh)는 `admin` 세션 역할이라 잠금 해제 쪽만 돈다. 잠금 쪽은
    // KTG_ADMIN_SESSION_ROLES=viewer 등으로 띄운 서버에서 돌고, 단위 시험(settings-panel.test.tsx)이 함께 지킨다.
    const panel = page.locator('[data-slot="public-api-key-panel"]');
    await expect(panel.getByText(/필요 역할: source_file_manager \(원천 파일 관리\)/)).toBeVisible();
    const create = panel.getByRole("button", { exact: true, name: "랜덤 생성" });
    await expect(create).toBeVisible();
    if ((await panel.locator('[data-slot="role-note-missing"]').count()) > 0) {
      await expect(create).toBeDisabled();
    } else {
      await expect(create).toBeEnabled();
    }
    await expect(settingsSection(page, "로그인 기록")).toHaveCount(0);
    const audit = page.locator('a[href="/admin/audit"]').first();
    if (await audit.count()) {
      await audit.click();
      await expect(settingsSection(page, "로그인 기록")).toBeVisible();
      await expect(settingsSection(page, "관리자 행위")).toBeVisible();
    } else {
      await page.goto("/admin/audit");
      await expect(settingsSection(page, "로그인 기록")).toHaveCount(0);
    }
  });
});
