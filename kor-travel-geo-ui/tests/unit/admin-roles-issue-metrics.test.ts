// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { ADMIN_ROLES_ISSUES } from "@kor-travel/ui/admin-roles-issues";
import { createAdminRolesIssueMetrics, parseAdminRolesIssueReport } from "@kor-travel/ui/admin-metrics";
import { SESSION_COOKIE_NAME, createSessionCookieValue } from "@/lib/auth";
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

function fixture(prefix: string, options = {}) {
  return createAdminRolesIssueMetrics({
    prefix, isAllowedOrigin: () => true,
    getSessionKey: (request) => request.headers.get("x-test-session") ?? "s1",
    ...options
  });
}

describe("세션 역할 형식 오류 지표(onIssue → ktg_ui_admin_roles_issues_total)", () => {
  it("알려진 종류만 중복 없이 계측하고 미지 값은 라벨로 쓰지 않는다", async () => {
    expect(parseAdminRolesIssueReport({ issues: ["missing", "missing", "other"] }))
      .toEqual({ issues: ["missing"], unknown: 1 });
    const metrics = fixture("mixed");
    for (const issue of ADMIN_ROLES_ISSUES) {
      expect(sample(metrics.render(), 'mixed_admin_roles_issues_total{issue="' + issue + '"}')).toBe(0);
    }
    const body = JSON.stringify({ issues: ["missing", "other"], roles: ["secret-role"], token: "sensitive" });
    const response = await metrics.handleReport(report(body));
    expect(response.status).toBe(204);
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(sample(metrics.render(), "mixed_admin_roles_issue_reports_dropped_total")).toBe(1);
    expect((await metrics.handleReport(report(JSON.stringify({ issues: ["missing"] })))).status).toBe(204);
    expect(sample(metrics.render(), 'mixed_admin_roles_issues_total{issue="missing"}')).toBe(1);
    expect(metrics.render()).not.toMatch(/secret-role|sensitive|other/);
  });

  it("잘못된 구조, 깨진 JSON, 상한 초과는 400이고 세지 않는다", async () => {
    const metrics = fixture("invalid");
    const before = metrics.render();
    for (const body of ["null", "{", "[]", ...[[], "missing", Array(17).fill("missing"), ["!"]]
      .map((issues) => JSON.stringify({ issues })), JSON.stringify({ issues: ["missing"], pad: "x".repeat(600) })]) {
      expect((await metrics.handleReport(report(body))).status).toBe(400);
    }
    expect((await metrics.handleReport(report("{}", { "content-length": "100000" }))).status).toBe(400);
    expect(metrics.render()).toBe(before);
  });

  it("같은 세션·종류의 중복은 최초 증가 후 한 시간 동안 무시하고 창을 연장하지 않는다", async () => {
    let now = 0;
    const metrics = fixture("hourly", { now: () => now });
    async function send(issue: string, session = "s1") {
      const request = report(JSON.stringify({ issues: [issue] }), { "x-test-session": session });
      expect((await metrics.handleReport(request)).status).toBe(204);
    }
    const count = (issue: string) => sample(metrics.render(), 'hourly_admin_roles_issues_total{issue="' + issue + '"}');
    await send("other");
    expect(sample(metrics.render(), "hourly_admin_roles_issue_reports_dropped_total")).toBe(1);
    for (const issue of ADMIN_ROLES_ISSUES) expect(count(issue)).toBe(0);
    for (const time of [0, 60_001, 3_599_999, 3_600_000]) {
      now = time;
      await send("missing");
      expect(count("missing")).toBe(time === 3_600_000 ? 2 : 1);
    }
    await send("not-array");
    await send("missing", "s2");
    expect(count("not-array")).toBe(1);
    expect(count("missing")).toBe(3);
    expect(sample(metrics.render(), "hourly_admin_roles_issue_reports_dropped_total")).toBe(1);
  });

  it("창별 전체·세션·세션 수 상한을 초과하면 dropped로만 센다", async () => {
    let now = 0;
    const metrics = fixture("cap", {
      maxReportsPerWindow: 3, maxReportsPerSessionPerWindow: 2, maxSessionsPerWindow: 2,
      now: () => now, dedupWindowMs: 60_000
    });
    async function send(session: string, issue: string) {
      const request = report(JSON.stringify({ issues: [issue] }), { "x-test-session": session });
      expect((await metrics.handleReport(request)).status).toBe(204);
    }
    await send("a", "missing");
    await send("a", "not-array");
    await send("a", "invalid-entry");
    await send("b", "missing");
    await send("c", "missing");
    now = 59_999;
    await send("b", "too-many");
    expect(sample(metrics.render(), "cap_admin_roles_issue_reports_dropped_total")).toBe(3);
    now++;
    await send("a", "missing");
    expect(sample(metrics.render(), 'cap_admin_roles_issues_total{issue="missing"}')).toBe(3);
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

  it("세션 수의 상한은 전체 보고 수가 남아도 신규 세션을 거부한다", async () => {
    const metrics = fixture("sessions", { maxSessionsPerWindow: 2 });
    for (const session of ["a", "b", "c"]) {
      await metrics.handleReport(report(JSON.stringify({ issues: ["missing"] }), { "x-test-session": session }));
    }
    expect(sample(metrics.render(), 'sessions_admin_roles_issues_total{issue="missing"}')).toBe(2);
    expect(sample(metrics.render(), "sessions_admin_roles_issue_reports_dropped_total")).toBe(1);
  });

  afterEach(() => { vi.unstubAllEnvs(); });

  it("같은 출처라도 세션이 없거나 유효하지 않으면 계측하지 않는다", async () => {
    for (const cookie of ["", SESSION_COOKIE_NAME + "=invalid"]) {
      const request = new NextRequest("http://ui.test/api/metrics/admin-roles-issues", {
        method: "POST", headers: { origin: "http://ui.test", cookie },
        body: JSON.stringify({ issues: ["not-array"] })
      });
      expect((await POST(request)).status).toBe(401);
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
    vi.stubEnv("KTG_UI_SESSION_SECRET", "0123456789abcdef".repeat(2));
    const cookie = SESSION_COOKIE_NAME + "=" + await createSessionCookieValue();
    const sameOrigin = new NextRequest("http://ui.test/api/metrics/admin-roles-issues", {
      method: "POST",
      headers: { "content-type": "application/json", origin: "http://ui.test", "sec-fetch-site": "same-origin", cookie },
      body: JSON.stringify({ issues: ["too-many"] })
    });
    expect((await POST(sameOrigin)).status).toBe(204);
    const text = await GET().text();
    expect(sample(text, 'ktg_ui_admin_roles_issues_total{issue="too-many"}')).toBe(1);
    expect(text).toContain("# HELP ktg_ui_http_requests_total");
    expect(sample(text, forbidden)).toBe(forbiddenBefore + 1);
  });
});
