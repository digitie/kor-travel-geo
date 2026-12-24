import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? "http://127.0.0.1:12505";
// 관리 UI가 fail-closed 인증 뒤에 있으므로 mock 스위트는 PLAYWRIGHT_MOCK_LOGIN=1로
// 로그인 세션(storageState)을 공유받아야 한다 (tests/e2e/mock-auth-setup.ts).
const mockLogin = process.env.PLAYWRIGHT_MOCK_LOGIN === "1";
const allProjects = [
  {
    name: "chromium",
    use: { ...devices["Desktop Chrome"] }
  },
  {
    name: "firefox",
    use: { ...devices["Desktop Firefox"] }
  }
];
const selectedBrowser = process.env.PLAYWRIGHT_BROWSER;
const mockAuthStatePath = (browser: string) => `test-results/mock-auth/state-${browser}.json`;

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: false,
  // CI 실행기와 같은 수로 고정한다. 정하지 않으면 CPU 수에 따라 늘어나, 코어가 많은 개발 PC에서는
  // 화면 서버 하나에 요청이 몰려 로그인·계정 시험이 시간 초과로 실패한다. `--workers`로 바꿀 수 있다.
  workers: 2,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  globalSetup: mockLogin ? "./tests/e2e/mock-auth-setup.ts" : undefined,
  use: {
    baseURL,
    trace: "on-first-retry",
    ...(mockLogin ? { storageState: "test-results/mock-auth/state-chromium.json" } : {})
  },
  projects: selectedBrowser
    ? allProjects
        .filter((project) => project.name === selectedBrowser)
        .map((project) => ({
          ...project,
          use: mockLogin ? { ...project.use, storageState: mockAuthStatePath(project.name) } : project.use
        }))
    : allProjects.map((project) => ({
        ...project,
        use: mockLogin ? { ...project.use, storageState: mockAuthStatePath(project.name) } : project.use
      }))
});
