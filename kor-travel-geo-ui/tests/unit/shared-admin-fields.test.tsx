import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SettingsPanel } from "@/components/admin/SettingsPanel";
import { NumberField } from "@/components/admin/shared/NumberField";
import { TypedConfirmField } from "@kor-travel/ui/typed-confirm-field";
import { YyyymmField } from "@/components/admin/shared/YyyymmField";
import { renderAs } from "./helpers/render-as";

vi.mock("@/lib/vworld-key", () => ({ useVWorldApiKey: () => ({ loading: true }) }));
vi.mock("@/lib/api", async importOriginal => ({
  ...await importOriginal<typeof import("@/lib/api")>(),
  requestJson: async (path: string) => path.endsWith("/rustfs/config") ? {
    enabled: true, endpoint_url: "", bucket: "", prefix: "", region: "",
    retention_days: 0, access_key: { configured: false }, secret_key: { configured: false }
  } : path === "/admin/settings" ? { writable: true, provider_keys: [] } : []
}));

afterEach(() => vi.unstubAllGlobals());

describe("관리자 입력 안내", () => {
  it("RustFS 오류는 제출 후에만 연결하고 비밀 키의 상태 표시와 비활성 동작을 유지한다", async () => {
    vi.stubGlobal("ResizeObserver", class {
      observe = vi.fn();
      unobserve = vi.fn();
      disconnect = vi.fn();
    });
    renderAs("admin", <SettingsPanel />);
    const endpoint = await screen.findByLabelText("Endpoint URL");
    const bucket = screen.getByLabelText("Bucket");
    expect(endpoint).not.toHaveAttribute("aria-describedby");
    fireEvent.submit(endpoint.closest("form")!);
    expect(endpoint).toHaveAccessibleDescription(/.+/);
    expect(bucket).toHaveAccessibleDescription(/.+/);
    expect(endpoint.getAttribute("aria-describedby")).not.toEqual(bucket.getAttribute("aria-describedby"));
    fireEvent.change(endpoint, { target: { value: "https://example.invalid" } });
    expect(endpoint).not.toHaveAttribute("aria-describedby");
    // 공용 SecretField: 저장된 값은 렌더하지 않고 설정 상태만 설명으로 연결한다.
    const secret = screen.getByLabelText("Secret key");
    expect(secret).toHaveAttribute("type", "password");
    expect(secret).toHaveValue("");
    expect(secret).toHaveAccessibleDescription("미설정");
    fireEvent.click(screen.getByLabelText("RustFS 업로드 저장소 사용"));
    expect(endpoint).toBeDisabled();
    expect(screen.getByLabelText("Access key")).toBeDisabled();
  });

  it("기준년월 오류만 설명으로 연결하고 숫자 필터와 기본 자동 완성을 유지한다", () => {
    const onChange = vi.fn();
    const { rerender } = render(<YyyymmField id="month" value="202613" onChange={onChange} />);
    const input = screen.getByLabelText("기준년월");
    expect(input).toHaveAccessibleDescription(/YYYYMM/);
    expect(document.getElementById(input.getAttribute("list")!)?.tagName).toBe("DATALIST");
    fireEvent.change(input, { target: { value: "20a26" } });
    expect(onChange).toHaveBeenCalledWith("2026");
    rerender(<YyyymmField id="month" value="202612" onChange={onChange} />);
    expect(input).not.toHaveAttribute("aria-describedby");
  });

  it("숫자 안내를 단위와 구분하고 범위 제한은 포커스를 잃을 때 적용한다", () => {
    const onChange = vi.fn();
    render(
      <NumberField id="days" label="보존 기간" min={0} max={10} value={12} onChange={onChange}
        suffix="일" description="0 = 무기한 보존" />
    );
    const input = screen.getByRole("spinbutton", { name: "보존 기간" });
    expect(input).toHaveAccessibleDescription("0 = 무기한 보존");
    fireEvent.blur(input);
    expect(onChange).toHaveBeenCalledWith(10);
  });

  it("확인 문구와 일치 여부를 입력별로 연결한다", () => {
    render(<>
      <TypedConfirmField phrase="A" label="첫 확인" value="A" onChange={vi.fn()} />
      <TypedConfirmField phrase="B" label="둘째 확인" value="A" onChange={vi.fn()} />
    </>);
    expect(screen.getByLabelText("첫 확인")).toHaveAccessibleDescription(/입력하세요: A 확인 문구가 일치합니다/);
    expect(screen.getByLabelText("둘째 확인")).toHaveAccessibleDescription(/입력하세요: B 확인 문구가 일치해야 합니다/);
  });
});
