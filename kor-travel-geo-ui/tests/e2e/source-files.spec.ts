import { expect, test } from "@playwright/test";
import { installSourceFilesMock, makeCaseDefinitions, makeConsistencyReports } from "./fixtures/source-files";

// /admin/source-files (T-209) e2e. 백엔드 admin API는 page.route로 목킹하므로 DB/백엔드 없이
// UI 단독으로 5개 기능 탭 + 동적 검증 케이스 탭과 핵심 상호작용을 검증한다.
// mock fixture는 T-225 공용 하네스(`./fixtures/source-files`)를 사용한다 — 이 spec의 기대값은
// 하네스 기본 fixture와 동일하다.

const mockSourceFilesApi = installSourceFilesMock;

test.describe("원천 파일 관리 /admin/source-files", () => {
  test("5개 기능 탭 + 검증 케이스 탭을 렌더한다", async ({ page }) => {
    await mockSourceFilesApi(page);
    await page.goto("/admin/source-files");

    const tabList = page.getByRole("tablist", { name: "원천 파일 관리 탭" });
    await expect(tabList).toBeVisible();
    for (const name of ["업로드", "목록", "매칭 세트", "RustFS 정합성", "현재 구성", "검증 케이스"]) {
      await expect(page.getByRole("tab", { name })).toBeVisible();
    }
  });

  test("업로드 탭: 카테고리 카드와 epost 받기 버튼(활성)을 보여 준다", async ({ page }) => {
    await mockSourceFilesApi(page);
    await page.goto("/admin/source-files");

    await expect(page.getByText("도로명주소 한글 전체분")).toBeVisible();
    const epostCard = page.locator(".source-card", { hasText: "epost 사서함" });
    await expect(epostCard.getByRole("button", { name: "epost 받기" })).toBeEnabled();
  });

  test("업로드 탭: serving_usage 분류와 현재 서빙 포함/미포함을 구분 표시한다 (T-221/T-224)", async ({
    page
  }) => {
    await mockSourceFilesApi(page);
    await page.goto("/admin/source-files");

    // serving core(좌표 정본) → '활용 중(서빙)' + 활성 세트에 포함되어 '현재 서빙 포함'.
    const roadCard = page.locator(".source-card", { hasText: "도로명주소 한글 전체분" });
    await expect(roadCard.getByText("활용 중(서빙)")).toBeVisible();
    await expect(roadCard.getByText("현재 서빙 포함")).toBeVisible();

    // 별도 기능 후보(epost) → serving augmentation처럼 보이지 않고 '현재 서빙 미포함'.
    const epostCard = page.locator(".source-card", { hasText: "epost 사서함" });
    await expect(epostCard.getByText("별도 기능 후보(서빙 미반영)")).toBeVisible();
    await expect(epostCard.getByText("현재 서빙 미포함")).toBeVisible();
    // ADR-054 상세 설명은 배지 옆 도움말(HelpTip Popover)로 이동 — 열어서 확인한다.
    await epostCard.getByRole("button", { name: "epost 사서함 서빙 반영 도움말" }).click();
    await expect(page.getByText(/등록됨 ≠ 활용 중/)).toBeVisible();
    await page.keyboard.press("Escape");
  });

  test("탭 교차 흐름: 모든 기능 탭을 오가도 선택 상태와 콘텐츠가 유지된다 (smoke)", async ({
    page
  }) => {
    await mockSourceFilesApi(page);
    await page.goto("/admin/source-files");
    await expect(page.getByText("도로명주소 한글 전체분")).toBeVisible();

    for (const name of ["목록", "매칭 세트", "RustFS 정합성", "현재 구성", "검증 케이스", "업로드"]) {
      await page.getByRole("tab", { name }).click();
      await expect(page.getByRole("tab", { name, selected: true })).toBeVisible();
    }
    // 마지막 업로드 탭으로 돌아왔을 때 카테고리 카드가 다시 보인다.
    await expect(page.getByText("도로명주소 한글 전체분")).toBeVisible();
  });

  test("매칭 세트 탭: 활성 세트와 무결성 경보를 표시한다", async ({ page }) => {
    await mockSourceFilesApi(page);
    await page.goto("/admin/source-files");
    await page.getByRole("tab", { name: "매칭 세트" }).click();

    // 세트명은 목록 span + 상세 패널 제목 두 곳에 나타나므로 first()로 한정한다.
    await expect(page.getByText("활성 세트").first()).toBeVisible();
    await expect(page.getByText(/무결성 경보/).first()).toBeVisible();
  });

  test("RustFS 정합성 탭: 실행/정리 대상/용량을 표시한다", async ({ page }) => {
    await mockSourceFilesApi(page);
    await page.goto("/admin/source-files");
    await page.getByRole("tab", { name: "RustFS 정합성" }).click();

    await expect(page.getByRole("heading", { name: "정합성 실행", exact: true })).toBeVisible();
    await expect(page.getByText("객체 있으나 DB row 없음")).toBeVisible();
    await expect(page.getByRole("button", { name: /선택 항목 영구 삭제/ })).toBeVisible();
    await expect(page.getByRole("heading", { name: "용량", exact: true })).toBeVisible();
  });

  for (const withReport of [false, true]) {
    for (const scale of [100, 150]) {
      test(`검증 탭 경계와 초점 유지 (보고서 ${withReport ? "있음" : "없음"}, ${scale}%)`, async ({ page }) => {
        await page.setViewportSize({ width: scale === 100 ? 390 : 360, height: 844 });
        const definitions = makeCaseDefinitions();
        const name = "내비 centroid와 건물 polygon centroid 거리 이상치";
        definitions[3].name = "출입구 좌표와 건물 polygon 거리 이상치";
        definitions[4].name = name;
        await mockSourceFilesApi(page, {
          caseDefinitions: definitions,
          consistencyReports: withReport ? makeConsistencyReports() : [],
          onRoute: async ({ pathname, route }) => {
            if (!pathname.endsWith("/consistency/rep_1")) return false;
            const cases = definitions.map(({ code }) => ({ code, severity: "WARN", count: 123 }));
            await route.fulfill({ json: { ...makeConsistencyReports()[0], cases } });
            return true;
          }
        });
        await page.goto("/admin/source-files");
        await page.getByRole("tab", { name: "검증 케이스" }).click();
        const list = page.getByRole("tablist", { name: "검증 케이스" });
        const selected = list.getByRole("tab", { selected: true });
        const jump = list.locator("..").getByRole("button", { name: /선택 탭으로 이동/ });
        await expect(list.getByRole("tab")).toHaveCount(17);
        if (withReport) await expect(selected).toContainText("123건");
        if (scale !== 100) await page.evaluate(() => { document.documentElement.style.fontSize = "150%"; });
        await list.getByRole("tab", { name: /^C4 / }).click();
        await expect(selected).toContainText("C4");
        await list.evaluate(node => { node.scrollLeft = 0; });
        await jump.press("Enter");

        async function checkTab(code: string) {
          await expect(selected).toBeFocused();
          await expect(selected.locator("strong")).toHaveText(code);
          await expect(selected).toBeInViewport({ ratio: 0.99 });
          await expect(selected.locator("strong")).toBeInViewport({ ratio: 1 });
          await expect(jump).toHaveCount(0);
          const failures = await list.getByRole("tab").evaluateAll(tabs => {
            const errors: string[] = [];
            let previousRight = -Infinity;
            for (const tab of tabs) {
              const bounds = tab.getBoundingClientRect();
              const code = tab.querySelector("strong")!;
              if (bounds.left < previousRight || code.scrollWidth > code.clientWidth + 1) {
                errors.push(code.textContent ?? "");
              }
              previousRight = bounds.right;
              for (const child of tab.querySelectorAll("strong, span, small")) {
                const rect = child.getBoundingClientRect();
                if (rect.left < bounds.left - 1 || rect.right > bounds.right + 1 ||
                    rect.top < bounds.top - 1 || rect.bottom > bounds.bottom + 1) {
                  errors.push(child.textContent ?? "");
                }
              }
            }
            return errors;
          });
          expect(failures).toEqual([]);
        }

        await checkTab("C4");
        await page.keyboard.press("ArrowRight");
        await expect(selected).toHaveAccessibleName(new RegExp(name));
        await checkTab("C5");
        await page.keyboard.press("Home");
        await checkTab("C1");
      });
    }
  }

  test("검증 케이스 탭: registry에서 C1~C17를 동적으로 렌더한다", async ({ page }) => {
    await mockSourceFilesApi(page);
    await page.goto("/admin/source-files");
    await page.getByRole("tab", { name: "검증 케이스" }).click();

    await expect(page.getByRole("tab", { name: /C17/ })).toBeVisible();
  });

  test("RustFS 정합성 탭: 정리 대상 선택→typed confirmation→일괄 영구 삭제", async ({ page }) => {
    await mockSourceFilesApi(page);
    await page.goto("/admin/source-files");
    await page.getByRole("tab", { name: "RustFS 정합성" }).click();

    await page.getByLabel(/정리 대상 선택:/).check();
    await page.getByRole("button", { name: /선택 항목 영구 삭제/ }).click();

    const dialog = page.getByRole("alertdialog", { name: "원천 객체 영구 삭제" });
    await expect(dialog).toBeVisible();
    // T-226: 위험작업 필요 역할 안내(destructive_admin).
    await expect(dialog.getByText(/필요 역할/)).toContainText("destructive_admin");
    const exec = dialog.getByRole("button", { name: /영구 삭제 실행/ });
    await expect(exec).toBeDisabled();
    await dialog.getByLabel("hard-delete 확인 문구").fill("HARD-DELETE-SOURCES");
    // manifest_ack는 UI 필수 게이트 — 체크 전에는 실행이 막힌다.
    await expect(exec).toBeDisabled();
    await dialog.getByRole("checkbox", { name: /manifest 없이 진행/ }).check();
    await expect(exec).toBeEnabled();
    await exec.click();

    // 구조화된 결과 요약(raw JSON 아님)
    const result = page.locator(".panel", { hasText: "최근 결과" });
    await expect(result.getByText("영구 삭제")).toBeVisible();
  });
});
