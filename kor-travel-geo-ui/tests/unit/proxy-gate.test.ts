import { describe, expect, it, vi } from "vitest";
import { unstable_doesMiddlewareMatch } from "next/experimental/testing/server";
import type { NextRequest } from "next/server";

const { requestHasValidSession } = vi.hoisted(() => ({
  requestHasValidSession: vi.fn().mockResolvedValue(false)
}));

vi.mock("@/lib/auth", () => ({
  requestHasValidSession,
  sanitizeLocalPath: (value: string | null) => value ?? "/admin"
}));

import { config, proxy } from "@/proxy";

function makeRequest(pathname: string, search = ""): NextRequest {
  return {
    nextUrl: { pathname, search, searchParams: new URLSearchParams(search) },
    url: `http://ui.test${pathname}${search}`,
    headers: new Headers()
  } as unknown as NextRequest;
}

const matches = (path: string) =>
  unstable_doesMiddlewareMatch({ config, url: `http://ui.test${path}` });

describe("Next request auth gate", () => {
  it("Prometheus aggregate scrape path is public without opening Web Vitals ingestion", async () => {
    requestHasValidSession.mockClear();

    const response = await proxy(makeRequest("/api/metrics", "?scrape=1"));

    expect(response.status).toBe(200);
    expect(requestHasValidSession).not.toHaveBeenCalled();
  });

  it("keeps nested metrics paths behind the session gate", async () => {
    requestHasValidSession.mockClear();

    const response = await proxy(makeRequest("/api/metrics/web-vitals"));

    expect(response.status).toBe(401);
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(requestHasValidSession).toHaveBeenCalledOnce();
  });

  it("keeps the admin roles issue report path behind the session gate", async () => {
    requestHasValidSession.mockClear();

    const response = await proxy(makeRequest("/api/metrics/admin-roles-issues"));

    expect(response.status).toBe(401);
    expect(requestHasValidSession).toHaveBeenCalledOnce();
  });

  it("gates API and page paths regardless of file extension", async () => {
    const extensions = ["ico", "png", "jpg", "jpeg", "svg", "webp", "gif", "css", "js", "map"];
    for (const extension of extensions) {
      const api = `/api/proxy/v1/item.${extension}`;
      expect(matches(api)).toBe(true);
      expect((await proxy(makeRequest(api))).status).toBe(401);

      const page = `/admin/consistency/item.${extension}`;
      expect(matches(page)).toBe(true);
      expect((await proxy(makeRequest(page))).status).toBe(307);
    }
  });

  it("skips only the fixed public asset paths", () => {
    expect(matches("/_next/static/chunks/app.js")).toBe(false);
    expect(matches("/_next/image?url=%2Fa.png&w=64&q=75")).toBe(false);
    expect(matches("/favicon.ico")).toBe(false);
  });
});
