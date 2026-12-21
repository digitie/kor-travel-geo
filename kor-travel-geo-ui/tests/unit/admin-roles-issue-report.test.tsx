import { StrictMode } from "react";
import { render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { resetAdminRolesWarningsForTest } from "@kor-travel/ui/admin-identity";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import {
  ADMIN_ROLES_ISSUE_ENDPOINT,
  reportAdminRolesIssue
} from "@/lib/admin-roles-issue-report";

async function beaconBodies(sendBeacon: ReturnType<typeof vi.fn>): Promise<unknown[]> {
  return Promise.all(
    sendBeacon.mock.calls.map(async ([url, blob]) => {
      expect(url).toBe(new URL(ADMIN_ROLES_ISSUE_ENDPOINT, window.location.href).href);
      return JSON.parse(await (blob as Blob).text()) as unknown;
    })
  );
}

describe("세션 역할 형식 오류 보고(onIssue)", () => {
  let sendBeacon: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    resetAdminRolesWarningsForTest();
    sendBeacon = vi.fn().mockReturnValue(true);
    vi.stubGlobal("navigator", { ...navigator, sendBeacon });
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("오류 종류만 보내고 같은 문서에서 같은 묶음은 한 번만 보낸다", async () => {
    reportAdminRolesIssue({ status: "malformed", issues: ["not-array"], dropped: 3 });
    reportAdminRolesIssue({ status: "malformed", issues: ["not-array"], dropped: 9 });
    reportAdminRolesIssue({ status: "partial", issues: ["too-many", "unknown-role"], dropped: 1 });
    expect(await beaconBodies(sendBeacon)).toEqual([{ issues: ["not-array"] }, { issues: ["too-many", "unknown-role"] }]);
  });

  it("sendBeacon이 예외를 던져도 fetch로 보낸다", () => {
    sendBeacon.mockImplementation(() => {
      throw new TypeError("blob type not allowed");
    });
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);
    reportAdminRolesIssue({ status: "malformed", issues: ["missing"], dropped: 0 });
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("sendBeacon이 거절하면 같은 본문을 fetch로 보낸다", async () => {
    sendBeacon.mockReturnValue(false);
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);
    reportAdminRolesIssue({ status: "malformed", issues: ["too-many"], dropped: 99 });
    expect(fetchMock).toHaveBeenCalledOnce();
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe(new URL(ADMIN_ROLES_ISSUE_ENDPOINT, window.location.href).href);
    expect(JSON.parse(init.body as string)).toEqual({ issues: ["too-many"] });
    expect(init.credentials).toBe("same-origin");
  });

  it("서버 값의 형식이 틀리면 AdminRuntimeProvider가 한 번 보고한다(역할 값은 싣지 않는다)", async () => {
    const value = {
      sessionRoles: ["source_file_viewer", 1] as unknown as string[],
      sessionRolesError: null,
      opsLiveUrl: ""
    };
    // StrictMode의 effect 두 번 실행과 화면 이동(다시 mount)이 보고를 늘리지 않는다.
    const first = render(
      <StrictMode>
        <AdminRuntimeProvider value={value}>{null}</AdminRuntimeProvider>
      </StrictMode>
    );
    first.unmount();
    render(<AdminRuntimeProvider value={{ ...value, sessionRoles: [...value.sessionRoles] }}>{null}</AdminRuntimeProvider>);
    const bodies = await beaconBodies(sendBeacon);
    expect(bodies).toEqual([{ issues: ["invalid-entry"] }]);
    expect(JSON.stringify(bodies)).not.toContain("source_file_viewer");
  });

  it("모르는 역할이 섞인 partial도 보고한다", async () => {
    render(
      <AdminRuntimeProvider value={{ sessionRoles: ["source_file_viewer", "superuser"], sessionRolesError: null, opsLiveUrl: "" }}>
        {null}
      </AdminRuntimeProvider>
    );
    expect(await beaconBodies(sendBeacon)).toEqual([{ issues: ["unknown-role"] }]);
  });

  it("정상 역할과 서버가 거절한 환경변수(null)는 보고하지 않는다", () => {
    render(
      <AdminRuntimeProvider value={{ sessionRoles: ["source_file_viewer"], sessionRolesError: null, opsLiveUrl: "" }}>
        {null}
      </AdminRuntimeProvider>
    );
    render(
      <AdminRuntimeProvider value={{ sessionRoles: null, sessionRolesError: "bad roles", opsLiveUrl: "" }}>
        {null}
      </AdminRuntimeProvider>
    );
    expect(sendBeacon).not.toHaveBeenCalled();
  });
});
