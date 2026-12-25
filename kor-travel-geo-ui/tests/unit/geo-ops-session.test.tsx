// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GET } from "@/app/api/auth/session/route";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import { requestAdmin } from "@/lib/auth";
import { notifyGeoLogout } from "@/lib/ops/session-events";
import { accountSessionRoles } from "@/lib/roles";

vi.mock("@/lib/auth", async (importOriginal) => ({
  adminDenied: (await importOriginal<typeof import("@/lib/auth")>()).adminDenied,
  SESSION_COOKIE_NAME: "test_session",
  requestAdmin: vi.fn()
}));

const roles: string[] = accountSessionRoles(["operator"]);
const signedIn = (...accountRoles: string[]) => ({ status: "valid" as const, actor: "second", roles: accountRoles });
const path = "/api/auth/session";
const logout = "kor-travel-geo:logout";
const admin = vi.mocked(requestAdmin);
const request = (cookie = "sample-a") => new NextRequest("https://geo.invalid" + path, {
  headers: { cookie: "test_session=" + cookie, "x-ktg-roles": "destructive_admin" }
});

function logs(sessionRoles = roles) {
  return (
    <AdminRuntimeProvider value={{ sessionRoles, opsLiveUrl: "" }}>
      <GeoOpsSession><input aria-label="로그 검색" /></GeoOpsSession>
    </AdminRuntimeProvider>
  );
}

beforeEach(() => {
  admin.mockResolvedValue(signedIn("operator"));
});

afterEach(() => {
  admin.mockReset();
  vi.unstubAllGlobals();
  window.localStorage.removeItem(logout);
});

describe("Geo UI의 운영 로그 세션 확인", () => {
  it("서버의 세션 검사와 계정 권한을 사용하고 인증 정보 없이 재로그인을 구분한다", async () => {
    const req = request();
    const response = await GET(req);
    expect(admin).toHaveBeenCalledWith(req);
    expect(response.headers.get("cache-control")).toBe("no-store");
    const body = await response.json();
    expect(body).toEqual({ actor: "second", roles, revision: expect.stringMatching(/^[a-f0-9]{64}$/) });
    expect(await (await GET(request())).json()).toEqual(body);
    expect((await (await GET(request("sample-b"))).json()).revision).not.toEqual(body.revision);
  });

  it.each([["invalid", 401], ["password_change", 403], ["unavailable", 503], ["misconfigured", 503]] as const)(
    "세션이 %s이면 계정과 권한을 내보내지 않는다", async (status, code) => {
      admin.mockResolvedValueOnce({ status });
      const denied = await GET(request());
      expect(denied.status).toBe(code);
      expect(denied.headers.get("cache-control")).toBe("no-store");
      expect(Object.keys(await denied.json())).toEqual(["error"]);
    }
  );

  it("예상하지 못한 오류의 원문은 내보내지 않는다", async () => {
    admin.mockRejectedValueOnce(new Error("secret-detail"));
    const failed = await GET(request());
    expect(failed.status).toBe(500);
    expect(await failed.text()).not.toContain("secret-detail");
  });

  it("백엔드 없이 UI 서버에서 확인하고 역할이 바뀌면 다음 조회를 닫는다", async () => {
    const fetchSession = vi.fn(async (url: string) => {
      if (url !== path) throw new Error("외부 API 연결 끊김");
      return GET(request());
    });
    vi.stubGlobal("fetch", fetchSession);
    const { rerender } = render(logs([...roles].reverse()));
    await screen.findByRole("textbox");
    expect(fetchSession).toHaveBeenCalledExactlyOnceWith(path, expect.objectContaining({
      cache: "no-store", credentials: "same-origin", redirect: "error", signal: expect.any(AbortSignal)
    }));
    admin.mockResolvedValue(signedIn("admin"));
    fireEvent(window, new Event("focus"));
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(screen.queryByRole("textbox")).toBeNull();
    rerender(logs(accountSessionRoles(["admin"])));
    await screen.findByRole("textbox");
    rerender(logs(["source_file_viewer"]));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(fetchSession).toHaveBeenCalledTimes(3);
  });

  it.each([
    { roles: ["source_file_viewer"], revision: "가" },
    { roles, revision: "" },
    { roles, revision: 1 },
    { capabilities: ["ops:logs"] }
  ])("권한이 없거나 불완전한 응답으로 로그를 열지 않는다 (%#)", async body => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json(body)));
    render(logs());
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("다른 탭과 현재 탭의 로그아웃을 즉시 반영하고 저장소에는 시각만 쓴다", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => GET(request())));
    render(logs());
    await screen.findByRole("textbox");
    act(() => { window.dispatchEvent(new StorageEvent("storage", { key: logout })); });
    expect(screen.queryByRole("textbox")).toBeNull();
    fireEvent(window, new Event("focus"));
    await screen.findByRole("textbox");
    act(() => { notifyGeoLogout(); });
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(window.localStorage.getItem(logout)).toMatch(/^\d+$/);
  });
});
