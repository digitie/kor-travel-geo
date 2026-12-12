import { expect, test } from "@playwright/test";

import { ADMIN_PAGES, adminPageHeading } from "../../../lib/admin-pages";
import {
  LIVE_TIMEOUT,
  expectNoErrorScreen,
  isLiveE2EEnabled,
  loginLiveAdminPage
} from "./_live";

// LIVE read-only coverage of the T-290 Dagster observe page (`/admin/dagster`).
//
// Drives the real UI against the real observe API (`/v1/ops/legacy-dagster/summary`) and the
// running geo Dagster webserver. Read-only: it navigates and asserts the observe panels
// render; it never enables a schedule, launches a run, or triggers a backup.
//
// This is the M2 "live UI e2e #1" gate for the observe surface (dagster-migration-plan §3).

test.describe("LIVE admin Dagster observe page", () => {
  test.beforeEach(async ({ page }) => {
    test.skip(!isLiveE2EEnabled(), "Live full-stack test — run with LIVE_E2E=1 and the stack up");
    await loginLiveAdminPage(page, "/admin/dagster");
  });

  test("/admin/dagster renders the observe panels (summary, runs, code locations, console embed)", async ({
    page
  }) => {
    await page.goto("/admin/dagster");
    await expect(
      page.getByRole("heading", { name: adminPageHeading(ADMIN_PAGES.dagster.title), exact: true })
    ).toBeVisible({ timeout: LIVE_TIMEOUT });
    await expectNoErrorScreen(page);

    // Core observe panels render against the live backend (they render even on a Dagster
    // outage via the 200/status=unavailable path; here the geo Dagster webserver is up).
    for (const title of ["Recent runs", "Code locations", "Schedules and sensors", "Dagster 콘솔"]) {
      await expect(page.getByText(title, { exact: false }).first()).toBeVisible({
        timeout: LIVE_TIMEOUT
      });
    }

    // The single Dagster console embed (DagsterEmbed, #486) renders the browser-facing
    // KTG_DAGSTER_PUBLIC_URL as an iframe. In prod this is the router-proxied public domain;
    // in dev it falls back to the internal URL. Either way it must be an absolute http(s) URL.
    const frame = page.locator('iframe[title="Dagster 웹서버"]');
    await expect(frame).toBeVisible({ timeout: LIVE_TIMEOUT });
    const src = await frame.getAttribute("src");
    expect(src ?? "").toMatch(/^https?:\/\//);
  });

  // T-290h (M3): the recent run-failure alerts panel is wired to the live
  // `/v1/ops/legacy-dagster/run-failures` endpoint. On a healthy prod stack it renders the empty
  // state; the failure banner / op-log grouping / ack are exercised by the unit suite.
  test("/admin/dagster renders the T-290h run-failure alerts panel", async ({ page }) => {
    await page.goto("/admin/dagster");
    await expectNoErrorScreen(page);
    await expect(page.getByText("최근 실패 알림", { exact: false }).first()).toBeVisible({
      timeout: LIVE_TIMEOUT
    });
  });
});
