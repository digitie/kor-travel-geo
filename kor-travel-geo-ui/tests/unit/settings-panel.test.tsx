import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SecurityPanel } from "@/components/admin/SecurityPanel";
import { LoginHistorySection, SettingsPanel } from "@/components/admin/SettingsPanel";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import type { ExternalKey } from "@kor-travel/ui/public-api-keys";
import { ApiError, type AuditEvent } from "@/lib/api";
import { renderAs } from "./helpers/render-as";

const api = vi.hoisted(() => ({
  requestJson: vi.fn(),
  postJson: vi.fn(),
  deleteJson: vi.fn(),
  patchJson: vi.fn()
}));

vi.mock("@/lib/vworld-key", () => ({ useVWorldApiKey: () => ({ loading: true }) }));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  ...api
}));

/** 한도 기능 전에 발급한 키. */
const KEY: ExternalKey = {
  id: "key-1",
  label: "운영 연동",
  key_hint: "abcd12",
  status: "active",
  scopes: ["public:read"],
  created_at: "2026-12-17T01:00:00+00:00",
  created_by: "admin",
  expires_at: null,
  revoked_at: null,
  revoked_by: null,
  per_minute: null,
  per_day: null,
  sites: null,
  last_used_at: null,
  today_requests: 0,
  today_limited: 0
};

function audit(partial: Partial<AuditEvent> & Pick<AuditEvent, "audit_event_id" | "occurred_at">): AuditEvent {
  return { actor_type: "ui", action: "admin_auth.login", outcome: "succeeded", ...partial };
}

function routeRequests({ keys = [] as ExternalKey[], logins = [] as AuditEvent[], logouts = [] as AuditEvent[] } = {}) {
  api.requestJson.mockImplementation(async (path: string) => {
    if (path === "/admin/public-api-keys") return keys;
    if (path === "/admin/settings") return { writable: true, provider_keys: [] };
    if (path.endsWith("action=admin_auth.login")) return logins;
    if (path.endsWith("action=admin_auth.logout")) return logouts;
    if (path.endsWith("/rustfs/config")) {
      return {
        enabled: true, endpoint_url: "http://127.0.0.1:12101", bucket: "kor-travel-geo", prefix: "", region: "",
        force_path_style: true, retention_days: 0,
        access_key: { configured: true, hint: "wxyz" }, secret_key: { configured: false, hint: null }
      };
    }
    throw new Error(`unexpected ${path}`);
  });
}

beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class {
    observe = vi.fn();
    unobserve = vi.fn();
    disconnect = vi.fn();
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

describe("설정 — 공용 설정 구역 어댑터", () => {
  it("키를 발급하면 값은 창에서 한 번만 보이고, 바꾸기와 폐기는 그 키의 주소로 보낸다", async () => {
    const keys: ExternalKey[] = [];
    routeRequests({ keys });
    api.postJson.mockImplementation(async () => {
      keys.push(KEY);
      return { api_key: "issued-key-value-0001", item: KEY };
    });
    renderAs("admin", <SettingsPanel />);
    await screen.findByText("발급한 키가 없습니다.");
    fireEvent.click(screen.getByRole("button", { name: "키 발급" }));
    fireEvent.change(await screen.findByLabelText("이름"), { target: { value: "운영 연동" } });
    fireEvent.click(screen.getByRole("button", { name: "발급" }));
    expect(await screen.findByText("issued-key-value-0001")).toBeInTheDocument();
    expect(api.postJson).toHaveBeenCalledWith("/admin/public-api-keys", expect.objectContaining({
      label: "운영 연동", scopes: ["public:read"], sites: [], per_minute: 60, per_day: 10_000
    }));
    fireEvent.click(screen.getAllByRole("button", { name: "닫기" })[0]!);
    await waitFor(() => expect(screen.queryByText("issued-key-value-0001")).toBeNull());

    fireEvent.click((await screen.findAllByRole("button", { name: "운영 연동 키 바꾸기" }))[0]!);
    fireEvent.change(await screen.findByLabelText("하루 한도(회)"), { target: { value: "500" } });
    fireEvent.click(screen.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(api.patchJson).toHaveBeenCalledWith("/admin/public-api-keys/key-1", { per_day: 500 }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    fireEvent.click(screen.getAllByRole("button", { name: "운영 연동 키 폐기" })[0]!);
    fireEvent.click(await screen.findByRole("button", { name: "폐기" }));
    await waitFor(() => expect(api.deleteJson).toHaveBeenCalledWith("/admin/public-api-keys/key-1"));
  });

  it("운영자는 키와 저장소 설정을 보기만 하고 필요한 권한을 안내받는다", async () => {
    routeRequests({ keys: [KEY] });
    renderAs("operator", <SettingsPanel />);
    expect((await screen.findAllByText("운영 연동")).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "키 발급" })).toBeNull();
    expect(screen.queryByRole("button", { name: "운영 연동 키 폐기" })).toBeNull();
    expect(screen.getAllByText(/필요한 권한: 관리자/).length).toBeGreaterThan(0);
    const storage = document.querySelector<HTMLElement>('[data-section="storage"]')!;
    expect(await within(storage).findByLabelText("버킷")).toBeDisabled();
    expect(within(storage).getByRole("checkbox")).toBeDisabled();
    expect(within(storage).queryByRole("button", { name: "저장" })).toBeNull();
    expect(within(storage).getByRole("button", { name: "연결 테스트" })).toBeEnabled();
  });

  it("세션 역할을 모르면(레이아웃 밖) 키 발급을 잠근다(AC-17 fail-closed)", async () => {
    routeRequests();
    render(<SettingsPanel />);
    await screen.findByText("발급한 키가 없습니다.");
    expect(screen.queryByRole("button", { name: "키 발급" })).toBeNull();
  });

  it("로그인·로그아웃 감사 기록을 합쳐 최신순 공용 로그인 기록으로 보인다", async () => {
    routeRequests({
      logins: [
        audit({
          audit_event_id: "a1", occurred_at: "2026-12-17T01:00:00+00:00", outcome: "denied",
          payload_redacted: { attempted_username: "mallory", reason: "invalid_credentials" },
          client_ip_hash: "0123456789abcdef"
        }),
        audit({
          audit_event_id: "a2", occurred_at: "2026-12-17T03:00:00+00:00",
          payload_redacted: { attempted_username: "admin" }
        })
      ],
      logouts: [
        audit({
          audit_event_id: "a3", occurred_at: "2026-12-17T02:00:00+00:00", action: "admin_auth.logout",
          payload_redacted: { attempted_username: "admin" }
        })
      ]
    });
    render(<LoginHistorySection sessionKey="first" />);
    const table = await screen.findByRole("table", { name: "로그인 기록" });
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows.map((row) => row.getAttribute("data-outcome"))).toEqual(["success", "success", "failure"]);
    expect(rows[0]).toHaveTextContent("로그인");
    expect(rows[0]).toHaveTextContent("2026-12-17 12:00");
    expect(rows[1]).toHaveTextContent("로그아웃");
    expect(rows[2]).toHaveTextContent("실패");
    expect(rows[2]).toHaveTextContent("mallory");
    expect(rows[2]).toHaveTextContent("아이디나 비밀번호가 틀림");
    expect(rows[2]).toHaveTextContent("ip:0123456789 · ua:-");
  });

  it("RustFS 비밀 키는 설정 상태만 보이고 비워 두면 보내지 않는다", async () => {
    routeRequests();
    api.patchJson.mockImplementation(async (_path: string, body: unknown) => ({
      enabled: true, endpoint_url: "http://127.0.0.1:12101", bucket: "kor-travel-geo", prefix: "", region: "",
      force_path_style: true, retention_days: 0,
      access_key: { configured: true, hint: "wxyz" }, secret_key: { configured: true, hint: null },
      _body: body
    }));
    renderAs("admin", <SettingsPanel />);
    const access = await screen.findByLabelText("접근 키");
    expect(access).toHaveValue("");
    expect(access).toHaveAccessibleDescription(/설정됨/);
    const groups = [...document.querySelectorAll("[data-section]")];
    expect(groups.map(group => group.getAttribute("data-section"))).toEqual(["providers", "storage", "credentials"]);
    expect(groups[1]).toContainElement(access);
    expect(groups[2].querySelector('[data-slot="external-keys"]')).not.toBeNull();
    const section = access.closest<HTMLElement>('[data-slot="settings-section"]')!;
    expect(within(section).getByText("····wxyz")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("비밀 키"), { target: { value: "  new-secret-value  " } });
    fireEvent.click(within(section).getByRole("button", { name: "저장" }));
    await waitFor(() => expect(api.patchJson).toHaveBeenCalledTimes(1));
    const [, patch] = api.patchJson.mock.calls[0] as [string, Record<string, unknown>];
    expect(patch.secret_key).toBe("new-secret-value");
    expect(patch).not.toHaveProperty("access_key");
    expect(within(section).getByRole("button", { name: "연결 테스트" })).toBeInTheDocument();
    await waitFor(() => expect(within(section).getByText("RustFS 설정을 저장했습니다.")).toBeInTheDocument());
  });
});

it("로그인 기록을 읽지 못하면 서버 원문 없이 요청 번호를 보인다", async () => {
  api.requestJson.mockRejectedValue(new ApiError(503, JSON.stringify({ detail: "database internal" }), "req-1"));
  render(<LoginHistorySection sessionKey="first" />);
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("로그인 기록을 불러오지 못했습니다.");
  expect(within(alert).getByRole("button", { name: "요청 번호 복사" })).toBeInTheDocument();
  expect(alert).not.toHaveTextContent("database internal");
  routeRequests();
  fireEvent.click(within(alert).getByRole("button", { name: "다시 시도" }));
  expect(await screen.findByText("로그인 기록이 없습니다.")).toBeInTheDocument();
});

it("조회 세대가 바뀌면 이전 요청 두 건을 취소하고 이전 계정의 행을 남기지 않는다", async () => {
  const signals: AbortSignal[] = [];
  api.requestJson.mockImplementation((_path: string, init: RequestInit) => {
    signals.push(init.signal as AbortSignal);
    return new Promise<AuditEvent[]>(() => undefined);
  });
  const view = render(<LoginHistorySection sessionKey="first" />);
  await waitFor(() => expect(signals).toHaveLength(2));
  routeRequests();
  view.rerender(<LoginHistorySection sessionKey="next" />);
  await screen.findByText("로그인 기록이 없습니다.");
  expect(signals.every(signal => signal.aborted)).toBe(true);
});

it("다른 탭에서 로그아웃하면 이전 감사 요청을 취소하고 같은 역할로 다시 검증한다", async () => {
  let revision = "first";
  let resume!: () => void;
  const blocked = new Promise<void>(done => { resume = done; });
  vi.stubGlobal("fetch", vi.fn(async () => {
    if (revision === "third") await blocked;
    return Response.json({ roles: ["destructive_admin"], revision });
  }));
  const pending: { signal: AbortSignal; resolve: (rows: AuditEvent[]) => void }[] = [];
  api.requestJson.mockImplementation((path: string, { signal }: { signal: AbortSignal }) => {
    if (!path.endsWith("action=admin_auth.login")) return Promise.resolve([]);
    return new Promise<AuditEvent[]>(resolve => pending.push({ signal, resolve }));
  });
  render(
    <AdminRuntimeProvider value={{ sessionRoles: ["destructive_admin"], opsLiveUrl: "" }}>
      <SecurityPanel section="audit" />
    </AdminRuntimeProvider>
  );
  await waitFor(() => expect(pending).toHaveLength(1));
  act(() => { window.dispatchEvent(new StorageEvent("storage", { key: "kor-travel-geo:logout" })); });
  expect(pending[0]!.signal.aborted).toBe(true);
  revision = "second";
  fireEvent.click(await screen.findByText("세션 다시 확인"));
  await waitFor(() => expect(pending).toHaveLength(2));
  revision = "third";
  act(() => { window.dispatchEvent(new Event("focus")); });
  expect(pending[1]!.signal.aborted).toBe(true);
  expect(screen.getByRole("status")).toHaveTextContent("세션과 권한");
  await act(async () => resume());
  await waitFor(() => expect(pending).toHaveLength(3));
  expect(pending[1]!.signal.aborted).toBe(true);
  await act(async () => {
    pending[2]!.resolve([]);
    pending[0]!.resolve([audit({ audit_event_id: "prev", occurred_at: "2026-12-17T01:00:00Z" })]);
    pending[1]!.resolve([]);
  });
  expect(document.querySelector('[data-slot="auth-event-row"]')).toBeNull();
});
