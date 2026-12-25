import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { kindLabel, statusLabel } from "@/lib/status-labels";

type Schema = { properties?: Record<string, unknown> };
const schemas = (
  JSON.parse(readFileSync(resolve(process.cwd(), "../openapi.json"), "utf-8")) as {
    components: { schemas: Record<string, Schema> };
  }
).components.schemas;

function codes(schema: string, field: string): string[] {
  const found: string[] = [];
  const walk = (node: unknown) => {
    if (Array.isArray(node)) node.forEach(walk);
    else if (node && typeof node === "object") {
      const { enum: values } = node as { enum?: unknown };
      if (Array.isArray(values)) found.push(...values.filter((v): v is string => typeof v === "string"));
      Object.values(node).forEach(walk);
    }
  };
  walk(schemas[schema]?.properties?.[field]);
  return found;
}

describe("상태와 종류 이름", () => {
  it.each([
    ["LoadJobStatus", "state"],
    ["UploadSessionStatus", "state"],
    ["UploadSessionStatus", "registration_state"],
    ["ServingRelease", "state"],
    ["DatasetSnapshot", "state"],
    ["MaintenanceWindow", "state"],
    ["OpsArtifact", "state"],
    ["AuditEvent", "outcome"],
    ["SourceReconcileRun", "state"],
    ["SourceReconcileItem", "severity"],
    ["SourceReconcileItem", "state"],
    ["ConsistencyReportSummary", "severity_max"]
  ])("%s.%s 코드에는 모두 한국어 이름이 있다", (schema, field) => {
    const values = codes(schema, field);
    expect(values.length).toBeGreaterThan(0);
    expect(values.filter((value) => !/[가-힣]/.test(statusLabel(value)))).toEqual([]);
  });

  it.each([
    ["LoadJobStatus", "kind"],
    ["ServingRelease", "release_kind"],
    ["ServingRelease", "change_type"],
    ["MaintenanceWindow", "kind"],
    ["TableStatsSnapshot", "object_kind"],
    ["UploadSessionStatus", "group_kind"]
  ])("%s.%s 코드에는 모두 한국어 이름이 있다", (schema, field) => {
    const values = codes(schema, field);
    expect(values.length).toBeGreaterThan(0);
    expect(values.filter((value) => !/[가-힣]/.test(kindLabel(value)))).toEqual([]);
  });

  it("모르는 코드는 그대로 보인다", () => {
    expect(statusLabel("brand_new")).toBe("brand_new");
    expect(kindLabel("constructor")).toBe("constructor");
  });
});
