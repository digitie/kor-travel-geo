// @vitest-environment node
import { describe, expect, it } from "vitest";
import { NextRequest } from "next/server";
import { renderPrometheusText } from "@kor-travel/ui/admin-metrics";
import {
  ADMIN_ROLES_ISSUE_KINDS,
  createAdminRolesIssueMetrics,
  parseAdminRolesIssueReport
} from "@/lib/admin-roles-issue-metrics";
import { GET } from "@/app/api/metrics/route";
import { POST } from "@/app/api/metrics/admin-roles-issues/route";

function report(body: string, headers: Record<string, string> = {}): Request {
  return new Request("http://ui.test/api/metrics/admin-roles-issues", {
    method: "POST",
    headers: { "content-type": "application/json", ...headers },
    body
  });
}

function sample(text: string, line: string): number | null {
  const found = text.split("\n").find((row) => row.startsWith(`${line} `));
  return found === undefined ? null : Number(found.slice(line.length + 1));
}

function render(metrics: ReturnType<typeof createAdminRolesIssueMetrics>): string {
  return renderPrometheusText(metrics.metrics);
}

describe("세션 역할 형식 오류 지표(onIssue → ktg_ui_admin_roles_issues_total)", () => {
  it("보고 본문은 닫힌 오류 종류 목록만 받는다", () => {
    expect(parseAdminRolesIssueReport({ issues: ["unknown-role"] })).toEqual(["unknown-role"]);
    expect(parseAdminRolesIssueReport({ issues: ["missing", "missing"] })).toEqual(["missing"]);
    expect(parseAdminRolesIssueReport({ issues: ["unknown-role", "superuser"] })).toBeNull();
    expect(parseAdminRolesIssueReport({ issues: [] })).toBeNull();
    expect(parseAdminRolesIssueReport({ issues: [...ADMIN_ROLES_ISSUE_KINDS, "missing"] })).toBeNull();
    expect(parseAdminRolesIssueReport({ issues: "missing" })).toBeNull();
    expect(parseAdminRolesIssueReport([{ issues: ["missing"] }])).toBeNull();
    expect(parseAdminRolesIssueReport(null)).toBeNull();
  });

  it("라벨은 issue 하나이고 다섯 종류가 0부터 보인다", () => {
    const text = render(createAdminRolesIssueMetrics({ prefix: "t" }));
    for (const issue of ADMIN_ROLES_ISSUE_KINDS) {
      expect(sample(text, `t_admin_roles_issues_total{issue="${issue}"}`)).toBe(0);
    }
    expect(sample(text, "t_admin_roles_issue_reports_dropped_total")).toBe(0);
    const series = text.split("\n").filter((row) => row.startsWith("t_admin_roles_issues_total"));
    expect(series).toHaveLength(ADMIN_ROLES_ISSUE_KINDS.length);
  });

  it("보고는 204로 받아 종류별로 센다. 응답 본문·역할 값 같은 다른 키는 지표에 들어가지 않는다", async () => {
    const metrics = createAdminRolesIssueMetrics({ prefix: "t" });
    const response = await metrics.handleReport(
      report(JSON.stringify({ issues: ["invalid-entry"], roles: ["secret-role"], user: "admin", token: "tok" })),
      "s1"
    );
    expect(response.status).toBe(204);
    expect(response.headers.get("cache-control")).toBe("no-store");
    const text = render(metrics);
    expect(sample(text, 't_admin_roles_issues_total{issue="invalid-entry"}')).toBe(1);
    expect(text).not.toMatch(/secret-role|"admin"|"tok"/);
  });

  it("모르는 종류·깨진 JSON·크기 초과는 400이고 세지 않는다", async () => {
    const metrics = createAdminRolesIssueMetrics({ prefix: "t" });
    const before = render(metrics);
    expect((await metrics.handleReport(report(JSON.stringify({ issues: ["superuser"] })), "s1")).status).toBe(400);
    expect((await metrics.handleReport(report("{not json"), "s1")).status).toBe(400);
    const padded = JSON.stringify({ issues: ["missing"], pad: "x".repeat(600) });
    expect((await metrics.handleReport(report(padded), "s1")).status).toBe(400);
    expect((await metrics.handleReport(report("{}", { "content-length": "100000" }), "s1")).status).toBe(400);
    expect(render(metrics)).toBe(before);
  });

  it("창마다 받아들이는 보고 수에 상한이 있고, 넘친 보고는 dropped로만 센다", async () => {
    let now = 1_000;
    const metrics = createAdminRolesIssueMetrics({
      prefix: "t",
      windowMs: 60_000,
      maxReportsPerWindow: 3,
      maxReportsPerSessionPerWindow: 100,
      now: () => now
    });
    for (let i = 0; i < 10; i += 1) {
      expect((await metrics.handleReport(report(JSON.stringify({ issues: ["unknown-role"] })), `s${i}`)).status).toBe(204);
    }
    let text = render(metrics);
    expect(sample(text, 't_admin_roles_issues_total{issue="unknown-role"}')).toBe(3);
    expect(sample(text, "t_admin_roles_issue_reports_dropped_total")).toBe(7);

    now += 59_999;
    expect(metrics.record(["unknown-role"], "s1")).toBe(false);
    now += 1;
    expect(metrics.record(["unknown-role"], "s1")).toBe(true);
    text = render(metrics);
    expect(sample(text, 't_admin_roles_issues_total{issue="unknown-role"}')).toBe(4);
    expect(sample(text, "t_admin_roles_issue_reports_dropped_total")).toBe(8);
  });

  it("세션 하나는 창마다 자기 몫까지만 쓰므로 다른 세션의 보고를 밀어내지 못한다", () => {
    let now = 0;
    const metrics = createAdminRolesIssueMetrics({
      prefix: "t",
      maxReportsPerWindow: 30,
      maxReportsPerSessionPerWindow: 5,
      now: () => now
    });
    for (let i = 0; i < 100; i += 1) metrics.record(["missing"], "noisy");
    expect(metrics.record(["too-many"], "other")).toBe(true);
    let text = render(metrics);
    expect(sample(text, 't_admin_roles_issues_total{issue="missing"}')).toBe(5);
    expect(sample(text, 't_admin_roles_issues_total{issue="too-many"}')).toBe(1);
    expect(sample(text, "t_admin_roles_issue_reports_dropped_total")).toBe(95);
    now += 60_000;
    expect(metrics.record(["missing"], "noisy")).toBe(true);
    text = render(metrics);
    expect(sample(text, 't_admin_roles_issues_total{issue="missing"}')).toBe(6);
  });

  it("창마다 기억하는 세션 수에도 상한이 있다", () => {
    const metrics = createAdminRolesIssueMetrics({ prefix: "t", maxSessionsPerWindow: 2, now: () => 0 });
    expect(metrics.record(["missing"], "a")).toBe(true);
    expect(metrics.record(["missing"], "b")).toBe(true);
    expect(metrics.record(["missing"], "c")).toBe(false);
    expect(metrics.record(["missing"], "a")).toBe(true);
    expect(sample(render(metrics), "t_admin_roles_issue_reports_dropped_total")).toBe(1);
  });

  it("route는 Origin이 없거나 다른 요청을 403으로 막는다", async () => {
    const cases: Record<string, string>[] = [
      {},
      { origin: "https://evil.example" },
      { origin: "http://ui.test", "sec-fetch-site": "cross-site" }
    ];
    for (const headers of cases) {
      const request = new NextRequest("http://ui.test/api/metrics/admin-roles-issues", {
        method: "POST",
        headers: { "content-type": "application/json", ...headers },
        body: JSON.stringify({ issues: ["not-array"] })
      });
      expect((await POST(request)).status).toBe(403);
    }
    expect(sample(await GET().text(), 'ktg_ui_admin_roles_issues_total{issue="not-array"}')).toBe(0);
  });

  it("route는 다른 사이트 요청을 403으로 막고 같은 출처 보고를 scrape에 싣는다", async () => {
    const forbidden = 'ktg_ui_http_requests_total{method="POST",route="/api/metrics/admin-roles-issues",status_code="403"}';
    const forbiddenBefore = sample(await GET().text(), forbidden) ?? 0;
    const crossSite = new NextRequest("http://ui.test/api/metrics/admin-roles-issues", {
      method: "POST",
      headers: { "content-type": "application/json", origin: "https://evil.example", "sec-fetch-site": "cross-site" },
      body: JSON.stringify({ issues: ["too-many"] })
    });
    expect((await POST(crossSite)).status).toBe(403);

    const before = sample(await GET().text(), 'ktg_ui_admin_roles_issues_total{issue="too-many"}');
    expect(before).toBe(0);
    const sameOrigin = new NextRequest("http://ui.test/api/metrics/admin-roles-issues", {
      method: "POST",
      headers: { "content-type": "application/json", origin: "http://ui.test", "sec-fetch-site": "same-origin" },
      body: JSON.stringify({ issues: ["too-many"] })
    });
    expect((await POST(sameOrigin)).status).toBe(204);
    const text = await GET().text();
    expect(sample(text, 'ktg_ui_admin_roles_issues_total{issue="too-many"}')).toBe(1);
    expect(text).toContain("# HELP ktg_ui_http_requests_total");
    expect(sample(text, forbidden)).toBe(forbiddenBefore + 1);
  });
});
