import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SecurityPanel } from "@/components/admin/SecurityPanel";
import { LoginHistorySection, SettingsPanel } from "@/components/admin/SettingsPanel";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import type { AuditEvent, PublicApiKeySummary } from "@/lib/api";

const api = vi.hoisted(() => ({
  requestJson: vi.fn(),
  postJson: vi.fn(),
  deleteJson: vi.fn(),
  patchJson: vi.fn(),
  savePublicApiKeyForRequests: vi.fn(),
  clearPublicApiKeyForRequestsByHint: vi.fn()
}));

vi.mock("@/lib/vworld-key", () => ({ useVWorldApiKey: () => ({ loading: true }) }));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  ...api
}));

const KEY: PublicApiKeySummary = {
  public_api_key_id: "key-1",
  label: "운영 연동",
  key_hint: "abcd12",
  state: "active",
  created_at: "2026-12-17T01:00:00+00:00"
};

function audit(partial: Partial<AuditEvent> & Pick<AuditEvent, "audit_event_id" | "occurred_at">): AuditEvent {
  return { actor_type: "ui", action: "admin_auth.login", outcome: "succeeded", ...partial };
}

function routeRequests({ keys = [] as PublicApiKeySummary[], logins = [] as AuditEvent[], logouts = [] as AuditEvent[] } = {}) {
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

/** 키 관리 역할이 있는 관리 세션(레이아웃이 내려 주는 실행 값)으로 렌더한다. */
function renderAsManager() {
  return render(
    <AdminRuntimeProvider value={{ sessionRoles: ["source_file_manager"], sessionRolesError: null, opsLiveUrl: "" }}>
      <SettingsPanel />
    </AdminRuntimeProvider>
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

describe("설정 — 공용 설정 구역 어댑터", () => {
  it("공개 API 키를 만들면 요청 키로 적용하고, 원문이 떠 있는 키를 폐기하면 원문을 지운다(issue #515)", async () => {
    routeRequests();
    api.postJson.mockResolvedValue({ key: "ktg_live_secret_value_0001", item: { ...KEY } });
    api.deleteJson.mockResolvedValue({ ...KEY, state: "revoked", revoked_at: "2026-12-17T02:00:00+00:00" });
    renderAsManager();
    const panel = (await screen.findByText("발급한 공개 API 키가 없습니다.")).closest<HTMLElement>(
      '[data-slot="public-api-key-panel"]'
    )!;
    const label = within(panel).getByLabelText("라벨");
    expect(label).toHaveAttribute("maxLength", "80");
    fireEvent.change(label, { target: { value: "운영 연동" } });
    fireEvent.click(within(panel).getByRole("button", { name: "랜덤 생성" }));

    await waitFor(() => expect(document.querySelector('[data-slot="public-api-key-value"]')).toHaveTextContent(
      "ktg_live_secret_value_0001"
    ));
    expect(api.postJson).toHaveBeenCalledWith("/admin/public-api-keys", { label: "운영 연동" });
    expect(api.savePublicApiKeyForRequests).toHaveBeenCalledWith("ktg_live_secret_value_0001");

    fireEvent.click(screen.getByRole("button", { name: "운영 연동 키 폐기" }));
    fireEvent.click(await screen.findByRole("button", { name: "폐기" }));

    await waitFor(() => expect(document.querySelector('[data-slot="public-api-key-value"]')).toBeNull());
    expect(api.deleteJson).toHaveBeenCalledWith("/admin/public-api-keys/key-1");
    expect(api.clearPublicApiKeyForRequestsByHint).toHaveBeenCalledWith("abcd12");
    expect(screen.getByText("공개 API 키를 폐기했습니다.")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText("공개 API 키를 폐기했습니다.")).toHaveFocus());
    expect(document.querySelector('[data-slot="public-api-key-row"]')).toHaveAttribute("data-state", "revoked");
  });

  it("빈 라벨은 이름 없는 키(null)로 보낸다", async () => {
    routeRequests();
    api.postJson.mockResolvedValue({ key: "ktg_live_secret_value_0002", item: { ...KEY, label: null } });
    renderAsManager();
    fireEvent.click(await screen.findByRole("button", { name: "랜덤 생성" }));
    await waitFor(() => expect(api.postJson).toHaveBeenCalledWith("/admin/public-api-keys", { label: null }));
  });

  it("키 관리 역할이 없는 세션은 생성·폐기를 막고 필요 역할을 안내한다", async () => {
    routeRequests({ keys: [KEY] });
    render(
      <AdminRuntimeProvider value={{ sessionRoles: ["source_file_viewer"], sessionRolesError: null, opsLiveUrl: "" }}>
        <SettingsPanel />
      </AdminRuntimeProvider>
    );
    const row = await screen.findByText("운영 연동");
    const panel = row.closest<HTMLElement>('[data-slot="public-api-key-panel"]')!;
    expect(within(panel).getByRole("button", { name: "랜덤 생성" })).toBeDisabled();
    expect(within(panel).queryByRole("button", { name: "운영 연동 키 폐기" })).toBeNull();
    expect(within(panel).getByText(/필요 역할: source_file_manager \(원천 파일 관리\)/)).toBeInTheDocument();
    expect(within(panel).getByText(/현재 세션에는 이 역할이 없습니다/)).toBeInTheDocument();
  });

  it("세션 역할을 모르면(레이아웃 밖) 키 생성을 잠근다(AC-17 fail-closed)", async () => {
    routeRequests();
    render(<SettingsPanel />);
    const panel = (await screen.findByText("발급한 공개 API 키가 없습니다.")).closest<HTMLElement>(
      '[data-slot="public-api-key-panel"]'
    )!;
    expect(within(panel).getByRole("button", { name: "랜덤 생성" })).toBeDisabled();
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
    expect(rows[2]).toHaveTextContent("invalid_credentials");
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
    render(<SettingsPanel />);
    const access = await screen.findByLabelText("Access key");
    expect(access).toHaveValue("");
    expect(access).toHaveAccessibleDescription(/설정됨/);
    const groups = [...document.querySelectorAll("[data-section]")];
    expect(groups.map(group => group.getAttribute("data-section"))).toEqual(["providers", "storage", "credentials"]);
    expect(groups[1]).toContainElement(access);
    expect(groups[2].querySelector('[data-slot="public-api-key-panel"]')).not.toBeNull();
    const section = access.closest<HTMLElement>('[data-slot="settings-section"]')!;
    expect(within(section).getByText("····wxyz")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Secret key"), { target: { value: "  new-secret-value  " } });
    fireEvent.click(within(section).getByRole("button", { name: "저장" }));
    await waitFor(() => expect(api.patchJson).toHaveBeenCalledTimes(1));
    const [, patch] = api.patchJson.mock.calls[0] as [string, Record<string, unknown>];
    expect(patch.secret_key).toBe("new-secret-value");
    expect(patch).not.toHaveProperty("access_key");
    expect(within(section).getByRole("button", { name: "연결 테스트" })).toBeInTheDocument();
    await waitFor(() => expect(within(section).getByText("RustFS 설정을 저장했습니다.")).toBeInTheDocument());
  });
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
    return Response.json({ roles: ["source_file_manager"], revision });
  }));
  const pending: { signal: AbortSignal; resolve: (rows: AuditEvent[]) => void }[] = [];
  api.requestJson.mockImplementation((path: string, { signal }: { signal: AbortSignal }) => {
    if (!path.endsWith("action=admin_auth.login")) return Promise.resolve([]);
    return new Promise<AuditEvent[]>(resolve => pending.push({ signal, resolve }));
  });
  render(
    <AdminRuntimeProvider value={{ sessionRoles: ["source_file_manager"], sessionRolesError: null, opsLiveUrl: "" }}>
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
