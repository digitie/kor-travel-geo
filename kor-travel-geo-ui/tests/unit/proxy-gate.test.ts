// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { unstable_doesMiddlewareMatch } from "next/experimental/testing/server";
import { NextRequest } from "next/server";

import { SESSION_COOKIE_NAME, createSessionCookieValue } from "@/lib/auth";
import { PATHNAME_HEADER } from "@/lib/session-headers";
import { config, proxy } from "@/proxy";

function makeRequest(path: string, init: { method?: string; headers?: Record<string, string> } = {}): NextRequest {
  return new NextRequest(`http://ui.test${path}`, init);
}

async function signedIn(): Promise<Record<string, string>> {
  return { cookie: `${SESSION_COOKIE_NAME}=${await createSessionCookieValue()}` };
}

beforeEach(() => vi.stubEnv("KTG_UI_SESSION_SECRET", "0123456789abcdef0123456789abcdef"));
afterEach(() => vi.unstubAllEnvs());

const matches = (path: string) =>
  unstable_doesMiddlewareMatch({ config, url: `http://ui.test${path}` });

describe("Next request auth gate", () => {
  it("Prometheus aggregate scrape path is public without opening Web Vitals ingestion", async () => {
    const response = await proxy(makeRequest("/api/metrics?scrape=1"));

    expect(response.status).toBe(200);
  });

  it("keeps nested metrics paths behind the session gate", async () => {
    const response = await proxy(makeRequest("/api/metrics/web-vitals"));

    expect(response.status).toBe(401);
    expect(response.headers.get("cache-control")).toBe("no-store");
  });

  it("keeps the admin roles issue report path behind the session gate", async () => {
    const response = await proxy(makeRequest("/api/metrics/admin-roles-issues"));

    expect(response.status).toBe(401);
  });

  it("requires a session for API and page paths", async () => {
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

  it("sends a page without a session to the login page and back", async () => {
    const response = await proxy(makeRequest("/admin/ops?tab=runs"));
    expect(response.headers.get("location")).toBe("http://ui.test/login?next=%2Fadmin%2Fops%3Ftab%3Druns");
  });

  it("passes the requested path down once the session is valid", async () => {
    const response = await proxy(makeRequest("/admin/ops?tab=runs", { headers: await signedIn() }));
    expect(response.headers.get("x-middleware-next")).toBe("1");
    expect(response.headers.get(`x-middleware-request-${PATHNAME_HEADER}`)).toBe("/admin/ops?tab=runs");
  });

  it("refuses a state change from another site even with a session", async () => {
    const headers = { ...(await signedIn()), origin: "https://other.example" };
    expect((await proxy(makeRequest("/api/proxy/v1/admin/settings", { method: "PATCH", headers }))).status).toBe(403);
  });

  it("skips only the fixed public asset paths", () => {
    expect(matches("/_next/static/chunks/app.js")).toBe(false);
    expect(matches("/_next/image?url=%2Fa.png&w=64&q=75")).toBe(false);
    expect(matches("/favicon.ico")).toBe(false);
  });
});
