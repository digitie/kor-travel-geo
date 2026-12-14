// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, screen } from "@testing-library/react";
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GET } from "@/app/api/auth/session/route";
import { GeoOpsSession } from "@/components/admin/ops/GeoOpsSession";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import { requestHasValidSession } from "@/lib/auth";
import { notifyGeoLogout } from "@/lib/ops/session-events";
import { ADMIN_SESSION_ROLES_ENV } from "@/lib/roles";

vi.mock("@/lib/auth", () => ({
  SESSION_COOKIE_NAME: "test_session",
  requestHasValidSession: vi.fn()
}));

const roles = ["source_file_viewer", "rebuild_operator"];
const path = "/api/auth/session";
const logout = "kor-travel-geo:logout";
const valid = vi.mocked(requestHasValidSession);
const request = (cookie = "sample-a") => new NextRequest("https://geo.invalid" + path, {
  headers: { cookie: "test_session=" + cookie, "x-ktg-roles": "destructive_admin" }
});

function logs(sessionRoles = roles) {
  return (
    <AdminRuntimeProvider value={{ sessionRoles, sessionRolesError: null, opsLiveUrl: "" }}>
      <GeoOpsSession><input aria-label="로그 검색" /></GeoOpsSession>
    </AdminRuntimeProvider>
  );
}

beforeEach(() => {
  valid.mockResolvedValue(true);
  vi.stubEnv(ADMIN_SESSION_ROLES_ENV, roles.join(","));
});

afterEach(() => {
  valid.mockReset();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  window.localStorage.removeItem(logout);
});

describe("Geo UI의 운영 로그 세션 확인", () => {
  it("서버의 세션 검사와 역할 설정을 사용하고 인증 정보 없이 재로그인을 구분한다", async () => {
    const req = request();
    const response = await GET(req);
    expect(valid).toHaveBeenCalledWith(req);
    expect(response.headers.get("cache-control")).toBe("no-store");
    const body = await response.json();
    expect(body).toEqual({ roles, revision: expect.stringMatching(/^[a-f0-9]{64}$/) });
    expect(await (await GET(request())).json()).toEqual(body);
    expect((await (await GET(request("sample-b"))).json()).revision).not.toEqual(body.revision);
  });

  it("폐기된 세션과 역할 설정 오류를 거부하고 오류 원문도 내보내지 않는다", async () => {
    valid.mockResolvedValueOnce(false);
    const denied = await GET(request());
    expect(denied.status).toBe(401);
    expect(denied.headers.get("cache-control")).toBe("no-store");
    vi.stubEnv(ADMIN_SESSION_ROLES_ENV, "invalid-role");
    const invalid = await GET(request());
    expect(invalid.status).toBe(500);
    expect(invalid.headers.get("cache-control")).toBe("no-store");
    expect(await invalid.text()).not.toContain("invalid-role");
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
    vi.stubEnv(ADMIN_SESSION_ROLES_ENV, "source_file_manager");
    fireEvent(window, new Event("focus"));
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(screen.queryByRole("textbox")).toBeNull();
    rerender(logs(["source_file_manager"]));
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
