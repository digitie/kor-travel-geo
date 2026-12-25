// @vitest-environment node
import { mkdtempSync, rmSync } from "node:fs";
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { POST as logout } from "@/app/api/auth/logout/route";
import { POST as login } from "@/app/api/auth/login/route";
import { SESSION_COOKIE_NAME, adminAccounts, createGeoSession } from "@/lib/auth";

vi.mock("@/lib/auth", async (original) => {
  const auth = await original<typeof import("@/lib/auth")>();
  return { ...auth, adminAccounts: vi.fn(auth.adminAccounts) };
});

const PASSWORD = "unit-test-admin-password";
// UI 1.9.0으로 옮기기 전 이 앱이 만들던 해시 형식(310,000회). 이미 저장한 값이 그대로 통해야 한다.
const STORED_HASH = "pbkdf2_sha256$310000$AQEBAQEBAQEBAQEBAQEBAQ$J-CcOiAbjCiisbxhup7cn6qpIa_8OE240_Kl5MGw4rg";
type AuditBody = { outcome: string; reason: string; attempted_username: string | null; client_ip: string | null };

let recorded: AuditBody[] = [];
let address = 0;

function post(path: string, body: string, headers: Record<string, string> = {}) {
  return new NextRequest(`http://ui.test${path}`, {
    method: "POST",
    headers: { "user-agent": "unit-test", "x-forwarded-for": `198.51.100.${address}`, ...headers },
    body
  });
}

const attempt = (username: string, password: string, headers?: Record<string, string>) =>
  login(post("/api/auth/login", JSON.stringify({ username, password, next: "/admin/settings" }), headers));

beforeEach(() => {
  address += 1;
  recorded = [];
  vi.stubEnv("KTG_UI_SESSION_SECRET", "0123456789abcdef0123456789abcdef");
  vi.stubEnv("KTG_UI_ADMIN_PASSWORD_HASH", STORED_HASH);
  vi.stubEnv("KTG_UI_TRUSTED_PROXY_HOPS", "1");
  vi.stubGlobal("fetch", vi.fn(async (_url: unknown, init?: RequestInit) => {
    recorded.push(JSON.parse(String(init?.body)));
    return Response.json({});
  }));
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("로그인", () => {
  it("저장된 비밀번호로 로그인하고, 로그아웃한 쿠키는 다시 쓸 수 없다", async () => {
    const response = await attempt("admin", PASSWORD);
    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ ok: true, next: "/admin/settings" });
    const cookie = response.headers.get("set-cookie") ?? "";
    expect(cookie).toMatch(/^ktg_ui_session=[^;]+; Path=\/; Max-Age=28800; HttpOnly; SameSite=Strict$/);
    expect(recorded).toEqual([expect.objectContaining({
      outcome: "succeeded", reason: "authenticated", attempted_username: "admin", client_ip: `198.51.100.${address}`
    })]);
    const value = cookie.slice(SESSION_COOKIE_NAME.length + 1, cookie.indexOf(";"));
    const source = new Headers({ "user-agent": "unit-test" });
    expect((await createGeoSession().verify(value, source)).status).toBe("valid");
    const out = await logout(post("/api/auth/logout", "", { cookie: `${SESSION_COOKIE_NAME}=${value}` }));
    expect(out.status).toBe(200);
    expect((await createGeoSession().verify(value, source)).status).toBe("invalid");
    expect(recorded.at(-1)).toMatchObject({ outcome: "succeeded", reason: "user_logout" });
  });

  it("틀린 비밀번호와 아이디를 같은 응답으로 거절하고, 입력한 다른 아이디는 남기지 않는다", async () => {
    for (const [username, password] of [["admin", "wrong"], ["typed-secret", PASSWORD]] as const) {
      const response = await attempt(username, password);
      expect(response.status).toBe(401);
      expect(await response.json()).toEqual({ error: "INVALID_CREDENTIALS" });
    }
    expect(JSON.stringify(recorded)).not.toContain("typed-secret");
  });

  it.each([
    ["비밀번호 설정 없음", { KTG_UI_ADMIN_PASSWORD_HASH: "" }],
    ["약한 세션 비밀", { KTG_UI_SESSION_SECRET: "short" }]
  ])("%s이면 503이다", async (_name, env) => {
    for (const [name, value] of Object.entries(env)) vi.stubEnv(name, value);
    const response = await attempt("admin", PASSWORD);
    expect(response.status).toBe(503);
    expect(await response.json()).toEqual({ error: "AUTH_MISCONFIGURED" });
  });

  it("비밀번호 저장소를 읽지 못하면 초기 비밀번호로 돌아가지 않는다", async () => {
    const dir = mkdtempSync(process.cwd() + "/.login-");
    try {
      vi.stubEnv("KTG_UI_PASSWORD_DB", dir + "/missing.db");
      const response = await attempt("admin", PASSWORD);
      expect(response.status).toBe(503);
      expect(recorded.at(-1)).toMatchObject({ outcome: "failed", reason: "password_state_unavailable" });
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it.each([["null", 400], ["{", 400], [JSON.stringify({ username: "x".repeat(20_000) }), 413]])(
    "읽을 수 없거나 너무 큰 본문은 인증 전에 거절한다(%#)", async (body, status) => {
      const response = await login(post("/api/auth/login", body));
      expect(response.status).toBe(status);
      expect(recorded).toHaveLength(1);
    }
  );

  it("다른 출처의 요청은 본문을 읽지 않고 거절한다", async () => {
    const request = post("/api/auth/login", "null", { origin: "https://other.example" });
    expect((await login(request)).status).toBe(403);
    expect(request.bodyUsed).toBe(false);
  });
});

describe("로그인 실패 제한", () => {
  // 비밀번호 계산은 한 번에 60만 회라 수십 번 부르면 붐비는 PC에서 시간을 넘긴다. 계산은 위 묶음에서 보고 여기서는 횟수만 센다.
  const real = vi.mocked(adminAccounts).getMockImplementation()!;
  beforeEach(() => {
    vi.mocked(adminAccounts).mockImplementation((env) => {
      const accounts = real(env);
      return { ...accounts, login: { ...accounts.login, verifyPassword: async (password) => password === PASSWORD } };
    });
  });
  afterEach(() => { vi.mocked(adminAccounts).mockImplementation(real); });

  it("한 주소가 다섯 번 틀리면 그 주소만 막고, 성공하면 다시 센다", async () => {
    for (let index = 0; index < 4; index += 1) expect((await attempt("admin", "wrong")).status).toBe(401);
    expect((await attempt("admin", PASSWORD)).status).toBe(200);
    for (let index = 0; index < 5; index += 1) expect((await attempt("admin", "wrong")).status).toBe(401);
    const limited = await attempt("admin", PASSWORD);
    expect(limited.status).toBe(429);
    expect(Number(limited.headers.get("retry-after"))).toBeGreaterThan(0);
    expect((await attempt("admin", PASSWORD, { "x-forwarded-for": "192.0.2.7" })).status).toBe(200);
  });

  it("실패를 계정별로 센다", async () => {
    for (let index = 0; index < 5; index += 1) expect((await attempt("someone", "wrong")).status).toBe(401);
    expect((await attempt("someone", "wrong")).status).toBe(429);
    expect((await attempt("admin", PASSWORD)).status).toBe(200);
    // 한 계정으로 로그인해도 다른 계정의 실패는 남는다.
    expect((await attempt("someone", "wrong")).status).toBe(429);
  });

  // 이 묶음은 다른 시험과 함께 쓰므로 마지막에 둔다.
  it("앞단 프록시가 없으면 전달 헤더를 믿지 않고 모두 한 묶음으로 센다", async () => {
    vi.stubEnv("KTG_UI_TRUSTED_PROXY_HOPS", "true");
    for (let index = 0; index < 20; index += 1) {
      expect((await attempt("admin", "wrong", { "x-forwarded-for": `203.0.113.${index}` })).status).toBe(401);
    }
    expect((await attempt("admin", PASSWORD, { "x-forwarded-for": "203.0.113.99" })).status).toBe(429);
    expect(recorded.every((row) => row.client_ip === null)).toBe(true);
  });
});
