// @vitest-environment node
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import tailwindcss from "@tailwindcss/postcss";
import postcss from "postcss";
import { expect, it } from "vitest";

it("CSS 테마만으로 기존 유틸리티를 생성한다", async () => {
  const from = resolve("app/globals.css");
  const source = readFileSync(from, "utf8");
  expect(source).not.toMatch(/@config\s/);
  const probe = ".theme-probe { @apply bg-primary text-text-strong border-success; }";
  const result = await postcss([tailwindcss({ optimize: false })]).process(source + probe, { from });
  const rule = result.root.nodes.find((node) => node.type === "rule" && node.selector === ".theme-probe");
  expect(rule?.toString()).toContain("background-color: var(--brand);");
  expect(rule?.toString()).toContain("color: var(--text-strong);");
  expect(rule?.toString()).toContain("border-color: var(--ok);");
});
