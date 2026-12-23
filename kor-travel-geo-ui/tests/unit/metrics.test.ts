import { describe, expect, it } from "vitest";
import { backendRoute, uiMetrics, webVitalRoute } from "@/lib/metrics";

describe("Prometheus metrics (공용 admin-metrics + Geo 설정)", () => {
  it("동적 route segment를 낮은 cardinality label로 정규화한다", () => {
    expect(backendRoute("/v1/admin/loads/12345")).toBe("/v1/admin/loads/:id");
    expect(backendRoute("/v2/geocode/550e8400-e29b-41d4-a716-446655440000")).toBe("/v2/geocode/:id");
    // timeline 요청 ID는 형식과 무관하게 접는다(기존 Geo 동작).
    expect(backendRoute("/v1/ops/timeline/req-short")).toBe("/v1/ops/timeline/:id");
  });

  it("Web Vitals 경로는 알려진 화면과 동적 화면만 라벨로 남긴다", () => {
    expect(webVitalRoute("/admin/backups")).toBe("/admin/backups");
    expect(webVitalRoute("/admin/consistency/:id")).toBe("/admin/consistency/:id");
    expect(webVitalRoute("/admin/ops/dagster/jobs/geo_backup_job")).toBe("/admin/ops/dagster/jobs/:jobKey");
    expect(webVitalRoute("/admin/ops/collections/scheduled_backup")).toBe("/admin/ops/collections/:schedule");
    expect(webVitalRoute("/admin/ops/collections/load")).toBe("/admin/ops/collections/load");
    expect(backendRoute("/v1/ops/collections/scheduled_backup/preview")).toBe("/v1/ops/collections/:schedule/preview");
    expect(backendRoute("/v1/ops/collections/anything")).toBe("/v1/ops/collections/:schedule");
    expect(backendRoute("/v1/ops/collections/timeline")).toBe("/v1/ops/collections/timeline");
    expect(webVitalRoute("/admin/ops/dagster/runs/:id")).toBe("/admin/ops/dagster/runs/:runId");
    expect(webVitalRoute("/attacker/9f8e7d6c")).toBeNull();
  });

  it("UI request, proxy upstream, Web Vitals metric을 기존 ktg_ui 이름으로 렌더링한다", () => {
    uiMetrics.recordRequest({
      method: "GET",
      route: "/api/runtime-config",
      statusCode: 200,
      elapsedSeconds: 0.012
    });
    uiMetrics.recordProxyUpstream({
      method: "POST",
      backendRoute: "/v1/ops/timeline/01JQFWTZFP2T9K7F5DVPF4Y1CR",
      statusCode: 200,
      elapsedSeconds: 0.05
    });
    expect(uiMetrics.recordWebVital({ name: "LCP", route: "/admin/load", rating: "good", value: 1200 })).toBe(true);

    const body = uiMetrics.render();

    expect(body).toContain("ktg_ui_http_requests_total");
    expect(body).toContain("ktg_ui_http_request_duration_seconds_bucket");
    expect(body).toContain("ktg_ui_proxy_upstream_request_duration_seconds_bucket");
    expect(body).toContain("ktg_ui_web_vitals_total");
    expect(body).toContain("ktg_ui_web_vital_value_bucket");
    expect(body).toContain('route="/api/runtime-config"');
    expect(body).toContain('backend_route="/v1/ops/timeline/:id"');
    expect(body).toContain('name="LCP"');
    expect(body).toContain('route="/admin/load"');
  });

  it("사용자 입력이 method와 Web Vitals label cardinality를 늘리지 않게 정규화한다", () => {
    uiMetrics.recordRequest({
      method: "CUSTOM-METHOD-9f8e7d6c",
      route: "/api/metrics",
      statusCode: 405,
      elapsedSeconds: 0.001
    });
    expect(
      uiMetrics.recordWebVital({ name: "LCP", route: "/admin", rating: "good", value: Number.POSITIVE_INFINITY })
    ).toBe(false);
    expect(
      uiMetrics.recordWebVital({
        name: "unbounded-name-9f8e7d6c",
        route: "/attacker/9f8e7d6c",
        rating: "unbounded-rating-9f8e7d6c",
        value: 1
      })
    ).toBe(true);

    const body = uiMetrics.render();

    expect(body).toContain('method="other"');
    expect(body).not.toContain('method="CUSTOM-METHOD-9f8e7d6c"');
    expect(body).toContain('name="other"');
    expect(body).toContain('route="/other"');
    expect(body).toContain('rating="unknown"');
    expect(body).not.toContain("9f8e7d6c");
  });
});
