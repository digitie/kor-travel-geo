import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProviderKeysSection } from "@/components/admin/ProviderKeysSection";
import { AdminRuntimeProvider } from "@/lib/admin-runtime";
import { ApiError, type ProviderKeySetting, type ProviderKeySettings } from "@/lib/api";

const api = vi.hoisted(() => ({ requestJson: vi.fn(), patchJson: vi.fn() }));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  ...api
}));

const VWORLD = {
  key: "vworld_api_key", label: "VWorld 주소 조회", env_var: "KTG_VWORLD_API_KEY",
  source: "env", status: { configured: true, hint: "envk" }
} satisfies ProviderKeySetting;
const EPOST = {
  key: "epost_api_key", label: "우체국 우편번호 파일", env_var: "KTG_EPOST_API_KEY",
  source: "none", status: { configured: false }
} satisfies ProviderKeySetting;
const SAVED = {
  ...VWORLD, source: "db", status: { configured: true, hint: "alue" },
  updated_at: "2026-12-23T01:00:00+00:00", updated_by: "admin"
} satisfies ProviderKeySetting;

function settings(...provider_keys: ProviderKeySetting[]): ProviderKeySettings {
  return { writable: true, provider_keys };
}

function apiError(status: number, body: object) {
  return new ApiError(status, JSON.stringify(body));
}

function renderAs(...sessionRoles: string[]) {
  return render(
    <AdminRuntimeProvider value={{ sessionRoles, sessionRolesError: null, opsLiveUrl: "" }}>
      <ProviderKeysSection />
    </AdminRuntimeProvider>
  );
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
  vi.resetAllMocks();
});

describe("외부 주소 서비스 API 키", () => {
  it("입력한 키만 저장하고 입력을 비운 뒤 출처를 새로 보인다", async () => {
    api.requestJson.mockResolvedValue(settings(VWORLD, EPOST));
    api.patchJson.mockResolvedValue(settings(SAVED, EPOST));
    renderAs("destructive_admin");
    const input = await screen.findByLabelText("VWorld 주소 조회");
    expect(input).toHaveValue("");
    expect(input).toHaveAttribute("type", "password");
    fireEvent.change(input, { target: { value: " example-vworld-value " } });
    fireEvent.click(screen.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(api.patchJson).toHaveBeenCalledWith("/admin/settings", {
      provider_keys: { vworld_api_key: "example-vworld-value" }
    }));
    const sources = screen.getByRole("list", { name: "외부 주소 서비스 API 키 출처" });
    await waitFor(() => expect(within(sources).getAllByRole("listitem")[0]).toHaveAttribute("data-source", "db"));
    expect(input).toHaveValue("");
    expect(within(sources).getAllByRole("listitem")[0]).toHaveTextContent("2026-12-23 10:00:00 · admin");
    expect(document.body).not.toHaveTextContent("example-vworld-value");
  });

  it("저장한 키는 확인한 뒤 삭제하고, 실패하면 이유를 보인다", async () => {
    api.requestJson.mockResolvedValue(settings(SAVED));
    api.patchJson.mockRejectedValueOnce(new Error("연결 실패")).mockResolvedValueOnce(settings(VWORLD));
    renderAs("destructive_admin");
    const remove = await screen.findByRole("button", { name: "VWorld 주소 조회 저장한 키 삭제" });
    fireEvent.click(remove);
    expect(api.patchJson).not.toHaveBeenCalled();
    fireEvent.click(await screen.findByRole("button", { name: "삭제" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("키를 삭제하지 못했습니다");

    fireEvent.click(screen.getByRole("button", { name: "VWorld 주소 조회 저장한 키 삭제" }));
    fireEvent.click(await screen.findByRole("button", { name: "삭제" }));
    const done = await screen.findByText("VWorld 주소 조회에 저장한 키를 삭제했습니다.");
    expect(api.patchJson).toHaveBeenLastCalledWith("/admin/settings", { clear_provider_keys: ["vworld_api_key"] });
    expect(screen.queryByRole("button", { name: "VWorld 주소 조회 저장한 키 삭제" })).toBeNull();
    await waitFor(() => expect(done).toHaveFocus());
  });

  it("서버가 거절한 이유를 보이고, 고치기 시작하면 지운다", async () => {
    api.requestJson.mockResolvedValue(settings(VWORLD));
    api.patchJson.mockRejectedValueOnce(apiError(400, {
      status: "ERROR", query_id: "q",
      error: { code: "INVALID_PROVIDER_KEY", message: "VWorld 주소 조회: 키는 8~1024자여야 합니다." }
    })).mockRejectedValueOnce(apiError(500, {
      status: "ERROR", query_id: "q", error: { code: "E0500", message: "database internal" }
    }));
    renderAs("destructive_admin");
    const input = await screen.findByLabelText("VWorld 주소 조회");
    fireEvent.change(input, { target: { value: "short" } });
    fireEvent.click(screen.getByRole("button", { name: "저장" }));
    const reason = await screen.findByText("VWorld 주소 조회: 키는 8~1024자여야 합니다.");
    expect(reason).toHaveAttribute("role", "alert");

    fireEvent.change(input, { target: { value: "example-vworld-value" } });
    expect(reason).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "저장" }));
    expect(await screen.findByText("저장하지 못했습니다. 다시 시도해 주세요.")).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent("database internal");
  });

  it("역할이 없으면 저장과 삭제를 막는다", async () => {
    api.requestJson.mockResolvedValue(settings(SAVED));
    renderAs("source_file_manager");
    expect(await screen.findByText("필요한 역할이 없어 변경할 수 없습니다.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "저장" })).toBeNull();
    expect(screen.queryByRole("button", { name: /저장한 키 삭제/ })).toBeNull();
  });

  it("암호화 키가 없으면 저장은 막고 저장한 키는 지울 수 있다", async () => {
    api.requestJson.mockResolvedValue({
      writable: false,
      provider_keys: [{ ...SAVED, status: { configured: true, error: "SECRET_KEY_MISSING" } }]
    });
    renderAs("destructive_admin");
    expect(await screen.findByText(/KTG_CREDENTIAL_ENCRYPTION_KEY/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "저장" })).toBeNull();
    expect(screen.getByRole("button", { name: /저장한 키 삭제/ })).toBeEnabled();
  });

  it("상태를 불러오지 못하면 다시 시도할 수 있다", async () => {
    api.requestJson.mockRejectedValueOnce(new Error("연결 실패")).mockResolvedValueOnce(settings(VWORLD));
    renderAs("destructive_admin");
    expect(await screen.findByRole("alert")).toHaveTextContent("연결 실패");
    fireEvent.click(screen.getByRole("button", { name: "다시 시도" }));
    expect(await screen.findByLabelText("VWorld 주소 조회")).toBeInTheDocument();
  });
});
