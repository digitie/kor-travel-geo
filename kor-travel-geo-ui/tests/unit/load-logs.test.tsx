import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { LogsPanel } from "@/components/admin/LogsPanel";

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
