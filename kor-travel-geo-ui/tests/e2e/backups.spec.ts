import { expect, test, type Page } from "@playwright/test";

// /admin/backups (T-248~T-254) e2e. 백엔드 admin API는 page.route로 목킹하므로 DB/백엔드 없이
// 백업/복원 콘솔의 핵심 흐름(생성·진행률·다운로드·삭제·취소·만료/검증)을 검증한다 (T-255).

const ARTIFACTS = [
  {
    artifact_id: "art-available",
    artifact_type: "db_backup",
    state: "available",
    storage_kind: "local_file",
    display_name: "kor_travel_geo-20260616.tar.zst",
    size_bytes: 87_241_216,
    sha256: "abc123def456",
    retention_class: "scheduled",
    expires_at: "2026-07-16T00:00:00Z",
    created_at: "2026-06-16T00:00:00Z",
    download_url: "/v1/admin/backups/art-available/download?token=" + "t".repeat(64),
    source_set_yyyymm: { juso: "202603", locsum: "202604" },
    source_set_mixed: true,
    source_inventory_ok: false,
    manifest: {
      backup: { profile: "serving-ready" },
      database: { postgres_version: "16.4", postgis_version: "3.5.2" },
      row_counts: { mv_geocode_target: 6_419_795 },
      source_inventory_verification: { ok: false, missing: 2 },
      active_serving: {
        serving_release_id: "rel-9",
        dataset_snapshot_id: "snap-9",
        source_match_set_id: "ms-9"
      }
    }
  }
];

const RUNNING_JOB = {
  job_id: "job-running-1234",
  kind: "db_backup",
  state: "running",
  progress: 0.42,
  current_stage: "dump",
  started_at: "2026-06-16T00:00:00Z",
  log_tail: ["2026-06-16T00:00:30 [dump] pg_dump 디렉터리 12.0MiB/30.0MiB"]
};

function jsonRoute(body: unknown) {
  return { contentType: "application/json", body: JSON.stringify(body) };
}

async function mockBackupsApi(page: Page): Promise<void> {
  await page.route("**/api/runtime-config", async (route) => {
    await route.fulfill(jsonRoute({ vworldApiKey: "" }));
  });
  await page.route("**/api/proxy/v1/admin/**", async (route) => {
    const url = new URL(route.request().url());
    const pathname = url.pathname;
    const method = route.request().method();

    // SSE job-events: end the stream immediately so the hook closes (no reconnect).
    if (pathname.endsWith("/events")) {
      await route.fulfill({ contentType: "text/event-stream", body: "" });
      return;
    }
    if (method === "POST" && pathname.endsWith("/admin/backups")) {
      await route.fulfill(jsonRoute({ ...RUNNING_JOB, job_id: "job-new", progress: 0.01 }));
      return;
    }
    if (method === "POST" && /\/admin\/backups\/[^/]+\/delete$/.test(pathname)) {
      await route.fulfill(jsonRoute({ ...ARTIFACTS[0], state: "deleted" }));
      return;
    }
    if (method === "POST" && /\/admin\/jobs\/[^/]+\/cancel$/.test(pathname)) {
      await route.fulfill(jsonRoute({ ...RUNNING_JOB, state: "cancelled" }));
      return;
    }
    if (pathname.endsWith("/admin/backups/allowed-dirs")) {
      await route.fulfill(jsonRoute({ dirs: ["data/backups"], default_dir: "data/backups" }));
      return;
    }
    if (pathname.endsWith("/admin/backups")) {
      await route.fulfill(jsonRoute(ARTIFACTS));
      return;
    }
    if (pathname.endsWith("/admin/jobs")) {
      await route.fulfill(jsonRoute([RUNNING_JOB]));
      return;
    }
    if (pathname.endsWith("/admin/ops/artifacts")) {
      await route.fulfill(jsonRoute([]));
      return;
    }
    await route.fulfill({ status: 404, contentType: "application/json", body: "{}" });
  });
}

test.describe("백업/복원 콘솔 /admin/backups", () => {

  test("5개 탭과 개요의 다음-액션 가이드를 렌더한다", async ({ page }) => {
    await mockBackupsApi(page);
    await page.goto("/admin/backups");

    await expect(page.getByRole("tablist", { name: "백업/복원 관리 탭" })).toBeVisible();
    for (const name of ["개요", "백업", "복원", "DB 교체", "작업"]) {
      await expect(page.getByRole("tab", { name })).toBeVisible();
    }
    await expect(page.getByText("백업/복원 다음 액션")).toBeVisible();
  });

  test("백업 탭: 생성 폼 + 만료/검증 컬럼이 있는 artifact 목록을 보여 준다", async ({ page }) => {
    await mockBackupsApi(page);
    await page.goto("/admin/backups");
    await page.getByRole("tab", { name: "백업" }).click();

    await expect(page.getByRole("heading", { name: "DB 백업", exact: true })).toBeVisible();
    await expect(page.getByRole("heading", { name: "백업본", exact: true })).toBeVisible();
    // VirtualTable 행이 실제 브라우저 레이아웃에서 렌더된다(만료/검증 컬럼 포함).
    await expect(page.getByText("kor_travel_geo-20260616.tar.zst")).toBeVisible();
    await expect(page.getByText("정기", { exact: true })).toBeVisible();
    // source 인벤토리 검증 실패 → '불일치' 배지.
    await expect(page.getByText("불일치").first()).toBeVisible();
  });

  test("백업 탭: 마우스 화면에서는 줄의 단추가 한 줄로 놓인다", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await mockBackupsApi(page);
    await page.goto("/admin/backups");
    await page.getByRole("tab", { name: "백업" }).click();
    const row = page.getByRole("row").filter({ hasText: "kor_travel_geo-20260616.tar.zst" });
    const actions = row.locator(".icon-actions");
    await expect(actions).toBeVisible();
    const boxes = await Promise.all(
      (await actions.locator("> *").all()).map((action) => action.boundingBox())
    );
    expect(boxes.length).toBeGreaterThan(1);
    expect(new Set(boxes.map((box) => Math.round(box?.y ?? -1))).size).toBe(1);
  });

  test("백업 생성: 폼 제출이 db_backup 생성 요청을 보낸다", async ({ page }) => {
    await mockBackupsApi(page);
    await page.goto("/admin/backups");
    await page.getByRole("tab", { name: "백업" }).click();

    const createRequest = page.waitForRequest(
      (req) => req.url().includes("/admin/backups") && req.method() === "POST"
    );
    await page.getByRole("button", { name: "백업 시작" }).click();
    await createRequest;
  });

  test("백업 이력 표에서 일치하지 않는 검색을 지우면 행과 집계가 돌아온다", async ({ page }) => {
    await mockBackupsApi(page);
    await page.goto("/admin/backups");
    await page.getByRole("tab", { name: "백업" }).click();
    await expect(page.getByText("kor_travel_geo-20260616.tar.zst")).toBeVisible();

    const count = page.locator(".vtable-count");
    await expect(count).toHaveText("1 / 1");
    await page.getByLabel("목록 검색").fill("nomatch-xyz");
    await expect(count).toHaveText("0 / 1");
    await expect(page.getByText("백업본이 없습니다.", { exact: true })).toBeVisible();
    await expect(page.getByText("kor_travel_geo-20260616.tar.zst")).toHaveCount(0);
    await page.getByLabel("목록 검색").clear();
    await expect(count).toHaveText("1 / 1");
    await expect(page.getByText("백업본이 없습니다.", { exact: true })).toHaveCount(0);
    await expect(page.getByText("kor_travel_geo-20260616.tar.zst")).toBeVisible();
  });

  test("모바일에서 검색한 백업만 삭제하고 실패 후에는 확인을 다시 받는다", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await mockBackupsApi(page);
    const other = {
      ...ARTIFACTS[0],
      artifact_id: "art-other",
      display_name: "kor_travel_geo-20260617.tar.zst",
      download_url: null
    };
    const writes: string[] = [];
    let removed = false;
    await page.route("**/api/proxy/v1/admin/backups**", async (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;
      if (request.method() === "GET" && path.endsWith("/admin/backups")) {
        return route.fulfill(jsonRoute(removed ? ARTIFACTS : [...ARTIFACTS, other]));
      }
      if (!path.endsWith("/delete")) return route.fallback();
      writes.push(request.method() + " " + path);
      if (writes.length === 1) {
        return route.fulfill({ status: 503, json: { detail: "잠시 뒤 다시 시도하세요." } });
      }
      removed = true;
      return route.fulfill(jsonRoute({ ...other, state: "deleted" }));
    });

    await page.goto("/admin/backups");
    await page.getByRole("tab", { name: "백업" }).click();
    const search = page.getByLabel("목록 검색");
    const target = page.getByTestId("backup-row-art-other");
    const kept = page.getByTestId("backup-row-art-available");
    await expect(kept).toBeVisible();
    await search.fill("GEO-20260617");
    await expect(kept).toHaveCount(0);
    await expect(target.getByRole("link", { name: "다운로드" })).toHaveCount(0);
    const trigger = target.getByRole("button", { name: "삭제", exact: true });
    const dialog = page.getByRole("alertdialog", { name: "백업본을 삭제할까요?" });
    const confirm = dialog.getByRole("button", { name: "삭제", exact: true });
    await trigger.click();
    await expect(dialog).toContainText(other.display_name);
    await expect(confirm).toBeInViewport({ ratio: 0.95 });
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(trigger).toBeFocused();
    expect(writes).toEqual([]);

    await trigger.press("Enter");
    await confirm.click();
    await expect(page.getByText("백업본 삭제 실패", { exact: true })).toBeVisible();
    await expect(dialog).toBeHidden();
    await expect(target).toBeVisible();
    await expect(search).toHaveValue("GEO-20260617");
    const expected = "POST /api/proxy/v1/admin/backups/art-other/delete";
    expect(writes).toEqual([expected]);

    await trigger.click();
    await expect(dialog).toContainText(other.display_name);
    await confirm.click();
    await expect(target).toHaveCount(0);
    await search.clear();
    await expect(kept).toBeVisible();
    await expect(target).toHaveCount(0);
    await expect(page.locator(".vtable-count")).toHaveText("1 / 1");
    expect(writes).toEqual([expected, expected]);
  });

  test("artifact 삭제: 확인 다이얼로그를 거쳐야 삭제 요청을 보낸다", async ({ page }) => {
    await mockBackupsApi(page);
    await page.goto("/admin/backups");
    await page.getByRole("tab", { name: "백업" }).click();
    await expect(page.getByText("kor_travel_geo-20260616.tar.zst")).toBeVisible();

    // 확인 다이얼로그가 뜨고, 취소하면 요청이 나가지 않는다.
    let deleteRequested = false;
    page.on("request", (req) => {
      if (req.url().includes("/delete") && req.method() === "POST") deleteRequested = true;
    });
    await page.getByTitle("삭제").click();
    const dialog = page.getByRole("alertdialog", { name: "백업본을 삭제할까요?" });
    await expect(dialog).toBeVisible();
    await dialog.getByRole("button", { name: "취소" }).click();
    await expect(dialog).toBeHidden();
    expect(deleteRequested).toBe(false);

    // 확인을 누르면 delete 요청이 나간다.
    await page.getByTitle("삭제").click();
    const deleteRequest = page.waitForRequest(
      (req) => req.url().includes("/delete") && req.method() === "POST"
    );
    await page
      .getByRole("alertdialog", { name: "백업본을 삭제할까요?" })
      .getByRole("button", { name: "삭제" })
      .click();
    await deleteRequest;
  });

  test("manifest 재현성 뷰어를 열어 source_set·active serving lineage를 보여 준다", async ({
    page
  }) => {
    await mockBackupsApi(page);
    await page.goto("/admin/backups");
    await page.getByRole("tab", { name: "백업" }).click();
    await page.getByRole("button", { name: "manifest 보기" }).click();

    const dialog = page.getByRole("dialog", { name: "백업 manifest 재현성 뷰어" });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByText("source_set 기준월")).toBeVisible();
    await expect(dialog.getByText("release · rel-9")).toBeVisible();
    await dialog.getByRole("button", { name: "닫기" }).click();
    await expect(dialog).toBeHidden();
  });

  test("작업 탭: 진행 중 job의 실시간 진행률 카드와 취소를 보여 준다", async ({ page }) => {
    await mockBackupsApi(page);
    await page.goto("/admin/backups");
    await page.getByRole("tab", { name: "작업" }).click();

    await expect(page.getByText("백업·복원 작업")).toBeVisible();
    // JobProgress 카드(폴링 fallback row 기준): kind + job id prefix + 단계/퍼센트.
    await expect(page.getByText(/DB 백업 · job-runn/)).toBeVisible();
    await expect(page.getByText(/dump · 42%/)).toBeVisible();

    // 취소는 확인 다이얼로그를 거친다.
    await page.getByTitle("취소").click();
    const dialog = page.getByRole("alertdialog", { name: "작업을 취소할까요?" });
    await expect(dialog).toBeVisible();
    const cancelRequest = page.waitForRequest(
      (req) => req.url().includes("/cancel") && req.method() === "POST"
    );
    await dialog.getByRole("button", { name: "작업 취소" }).click();
    await cancelRequest;
  });

  test("작업 탭: 작업이 없으면 빈 상태 안내를 보여 준다 (T-226)", async ({ page }) => {
    await mockBackupsApi(page);
    // jobs를 빈 배열로 덮어쓴다(마지막 등록 route 우선).
    await page.route("**/api/proxy/v1/admin/jobs**", async (route) => {
      await route.fulfill({ contentType: "application/json", body: "[]" });
    });
    await page.goto("/admin/backups");
    await page.getByRole("tab", { name: "작업" }).click();

    await expect(page.getByText("백업·복원 작업")).toBeVisible();
    await expect(page.getByText("진행 중이거나 완료된 백업/복원 작업이 없습니다.")).toBeVisible();
  });

  test("백업 탭: Enter와 제출 단추를 이어 눌러도 백업은 한 번만 시작한다", async ({ page }) => {
    await mockBackupsApi(page);
    let finish = () => {};
    const answered = new Promise<void>((resolve) => {
      finish = resolve;
    });
    let posts = 0;
    await page.route("**/api/proxy/v1/admin/backups", async (route) => {
      if (route.request().method() !== "POST") return route.fallback();
      posts += 1;
      await answered;
      await route.fulfill(jsonRoute(RUNNING_JOB));
    });
    await page.goto("/admin/backups");
    await page.getByRole("tab", { name: "백업" }).click();

    const url = page.getByLabel("완료 알림 URL", { exact: true });
    await url.focus();
    await page.keyboard.press("Enter");
    await page.keyboard.press("Enter");
    const submit = page.getByRole("button", { name: "백업 시작" });
    await expect(submit).toHaveAttribute("aria-busy", "true");
    await expect(url).toBeFocused();
    await submit.focus();
    await page.keyboard.press("Enter");
    await submit.dispatchEvent("click");
    await expect(submit).toBeFocused();
    expect(posts).toBe(1);

    finish();
    await expect(submit).not.toHaveAttribute("aria-busy", "true");
    expect(posts).toBe(1);
  });
});
