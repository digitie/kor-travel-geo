// @vitest-environment node
import { randomUUID } from "node:crypto";
import { mkdtempSync, rmSync, unlinkSync } from "node:fs";
import { createServer } from "node:http";
import { once } from "node:events";
import { NextRequest } from "next/server";
import { expect, it, vi } from "vitest";
import { hashAdminPassword } from "@kor-travel/ui/admin-password";
import { initializePasswordStore } from "@kor-travel/ui/admin-password-rotation";
import { GET, POST } from "@/app/api/auth/password/route";
import {
  SESSION_COOKIE_NAME,
  adminAccounts,
  createGeoSession
} from "@/lib/auth";

it("실제 HTTP 요청에서 세션·출처를 검사하고 재로그인 없이 교체하며 다른 세션을 끝낸다", async () => {
  const dir = mkdtempSync(process.cwd() + "/.rotation-");
  const path = dir + "/db";
  const current = randomUUID();
  const next = randomUUID();
  const username = "operator";
  const agent = "rotation-test";
  let origin = "";
  const server = createServer(async (req, res) => {
    const headers = new Headers();
    for (const [name, value] of Object.entries(req.headers)) {
      if (typeof value === "string") headers.set(name, value);
    }
    let body = "";
    for await (const chunk of req) body += chunk;
    const request = new NextRequest(origin + req.url, { headers, method: req.method, body: body || undefined });
    const result = await (req.method === "GET" ? GET(request) : POST(request));
    res.writeHead(result.status, Object.fromEntries(result.headers));
    res.end(await result.text());
  });
  try {
    server.listen(0, "127.0.0.1");
    await once(server, "listening");
    const address = server.address();
    if (!address || typeof address === "string") throw new Error("주소 오류");
    origin = "http://127.0.0.1:" + address.port;
    vi.stubEnv("KTG_UI_ADMIN_USERNAME", username);
    vi.stubEnv("KTG_UI_ADMIN_PASSWORD_HASH", await hashAdminPassword(current));
    vi.stubEnv("KTG_UI_SESSION_SECRET", randomUUID() + randomUUID());
    vi.stubEnv("KTG_UI_PASSWORD_DB", undefined);
    const source = new Headers({ "user-agent": agent });
    const session = await createGeoSession().issue(username, source);
    const url = origin + "/api/auth/password";
    const headers = { cookie: SESSION_COOKIE_NAME + "=" + session, "user-agent": agent };
    const get = () => fetch(url, { headers });
    const post = (site?: string) => fetch(url, {
      method: "POST",
      headers: { ...headers, "content-type": "application/json", ...(site ? { origin: site } : {}) },
      body: JSON.stringify({ current_password: current, new_password: next, expected_version: 0 })
    });
    expect((await fetch(url)).status).toBe(401);
    const off = await get();
    expect(off.status).toBe(200);
    expect(await off.json()).toEqual({ state: "unconfigured" });
    expect((await post(origin)).status).toBe(503);
    vi.stubEnv("KTG_UI_PASSWORD_DB", "");
    expect((await get()).status).toBe(503);
    initializePasswordStore(path, username);
    vi.stubEnv("KTG_UI_PASSWORD_DB", path);
    expect(await (await get()).json()).toEqual({ version: 0 });
    expect((await post()).status).toBe(403);
    expect((await post("https://other.invalid")).status).toBe(403);
    const changed = await post(origin);
    expect(changed.headers.get("cache-control")).toBe("no-store");
    expect(await changed.json()).toEqual({ version: 1 });
    // 지금 기기는 새 세션을 받고, 바꾸기 전에 발급한 세션은 끝난다.
    expect((await get()).status).toBe(401);
    const renewed = changed.headers.get("set-cookie")?.split(";")[0] ?? "";
    expect(renewed).toMatch(new RegExp(`^${SESSION_COOKIE_NAME}=.`));
    headers.cookie = renewed;
    expect(await (await get()).json()).toEqual({ version: 1 });
    expect(await adminAccounts().login.verifyPassword(current, username)).toBe(false);
    expect(await adminAccounts().login.verifyPassword(next, username)).toBe(true);
    await createGeoSession().revoke(renewed.slice(SESSION_COOKIE_NAME.length + 1), source);
    expect((await post(origin)).status).toBe(401);
    unlinkSync(path);
    await expect(adminAccounts().login.verifyPassword(current, username)).rejects.toThrow();
  } finally {
    server.close();
    vi.unstubAllEnvs();
    rmSync(dir, { recursive: true, force: true });
  }
});
