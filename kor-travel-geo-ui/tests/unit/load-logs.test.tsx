import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { LogsPanel } from "@/components/admin/LogsPanel";
import { ApiError } from "@/lib/api";

const read = vi.fn();
vi.mock("@/lib/ops/use-geo-ops-signal", () => ({ useGeoOpsRequest: () => read }));

afterEach(() => { vi.restoreAllMocks(); read.mockReset(); });

it("줄 수 변경 전에 시작한 요청이 나중에 끝나도 최신 목록을 유지한다", async () => {
  let resolveOld!: (lines: string[]) => void;
  const first = new Promise<string[]>((resolve) => { resolveOld = resolve; });
  read.mockReturnValueOnce(first).mockResolvedValueOnce(["WARN 최신"]);
  render(<LogsPanel />);
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  fireEvent.change(screen.getByLabelText("표시 줄 수"), { target: { value: "50" } });
  expect(await screen.findByText("WARN 최신")).toBeVisible();
  await act(async () => resolveOld(["이전"]));
  expect(screen.queryByText("이전")).not.toBeInTheDocument();
  expect(screen.getByText("WARN 최신")).toHaveClass("text-amber-300");
});

it("접두부와 중복 행을 구분하며 오류 강조를 유지한다", async () => {
  const errors = vi.spyOn(console, "error").mockImplementation(() => undefined);
  const prefix = "ERROR " + "a".repeat(80);
  read.mockResolvedValue([prefix + "1", prefix + "2", prefix + "1", "WARN token=fixture-only"]);
  render(<LogsPanel />);
  expect(await screen.findAllByText(prefix + "1")).toHaveLength(2);
  expect(screen.getByText(prefix + "2")).toHaveClass("text-red-300");
  expect(screen.getByText("WARN token=[REDACTED]")).toHaveClass("text-amber-300");
  expect(screen.queryByText(/fixture-only/)).not.toBeInTheDocument();
  expect(errors.mock.calls.flat().join(" ")).not.toMatch(/same key/i);
});

it.each([
  [new ApiError(503, JSON.stringify({ detail: "token=fixture-only", code: "fixture-code" }), "req-1"), "요청에 실패했습니다(HTTP 503).요청 번호req-1"],
  [new ApiError(404, "fixture-plain"), "찾을 수 없습니다."],
  [new Error("fixture-network"), "서버에 연결하지 못했습니다."]
] as const)("실패 본문을 숨기고 재시도 성공 시 안내를 지운다 (%#)", async (error, message) => {
  read.mockRejectedValueOnce(error).mockResolvedValueOnce(["INFO token=fixture-success"]);
  render(<LogsPanel />);
  expect(await screen.findByRole("alert")).toHaveTextContent(message);
  expect(document.body.textContent).not.toContain("fixture-");
  fireEvent.click(screen.getByRole("button", { name: "새로고침" }));
  expect(await screen.findByText("INFO token=[REDACTED]")).toBeVisible();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(document.body.textContent).not.toContain("fixture-");
});
