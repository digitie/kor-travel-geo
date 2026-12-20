import { act, render, screen } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { CoordinateMap } from "@/components/vworld/CoordinateMap";

type MapEvents = {
  onError: (event: { error: Error; sourceId: string }) => void;
  onLoad: () => void;
  onBasemapStatus: (event: { status: "ok" | "degraded"; retry: () => void; since: number; failures: number }) => void;
  errorFallback?: unknown;
  loadTimeoutMs?: number;
};

const map = vi.hoisted(() => vi.fn<(props: MapEvents) => null>(() => null));

vi.mock("maplibre-gl", () => ({ setWorkerUrl: vi.fn() }));
vi.mock("@kor-travel/ui/map-engine", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@kor-travel/ui/map-engine")>()),
  useVWorldKey: () => ({ apiKey: "fixture", configured: true, loading: false })
}));
vi.mock("@/lib/vworld", () => ({
  VWorldMap: map,
  getVWorldMaxZoom: () => 19,
  isVWorldTileError: ({ sourceId }: { sourceId: string }) => sourceId === "tile"
}));

function setup() {
  const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
  render(<CoordinateMap point={null} />);
  const { onError, onLoad } = map.mock.calls[0][0];
  function fail(status: number, message = "원본 메시지", sourceId = "tile") {
    const error = Object.assign(new Error(message), { status, url: "원본 주소", statusText: "원본 상태" });
    act(() => onError({ error, sourceId }));
  }
  return { warn, fail, load: () => act(onLoad) };
}

afterEach(() => {
  map.mockClear();
  vi.restoreAllMocks();
});

it("타일 한 건과 취소를 장애로 오인하지 않고 엔진의 감지와 복구를 따른다", () => {
  const { fail, warn } = setup();
  fail(500, "AbortError");
  expect(warn).not.toHaveBeenCalled();
  fail(500);
  expect(screen.queryByRole("status")).toBeNull();
  const { onBasemapStatus } = map.mock.calls[0][0];
  const event = { since: 1, failures: 8, retry: vi.fn() };
  act(() => onBasemapStatus({ ...event, status: "degraded" }));
  expect(screen.getByRole("status")).toHaveTextContent("바탕지도 서비스");
  act(() => onBasemapStatus({ ...event, status: "ok" }));
  expect(screen.queryByRole("status")).toBeNull();
  expect(screen.getByRole("combobox", { name: "바탕지도" })).toHaveValue("Base");
});

it.each([401, 403])("로드 이후에도 %i 인증 오류를 알리고 원본 오류를 노출하지 않는다", status => {
  const { fail, load, warn } = setup();
  load();
  fail(status);
  expect(JSON.stringify(warn.mock.calls)).not.toContain("원본");
  expect(screen.getByRole("status")).toHaveTextContent("VWorld 인증키 또는 도메인 설정을 확인하세요");
  expect(screen.queryByText(/원본/)).toBeNull();
  load();
  expect(screen.queryByRole("status")).toBeNull();
});

it("404만으로는 안내를 띄우지 않고 load 뒤 지도 자체 오류는 별도로 표시한다", () => {
  const { fail, load } = setup();
  for (let i = 0; i < 12; i++) fail(404);
  expect(screen.queryByText(/로딩이 지연/)).toBeNull();
  // load 전 지도 자체 오류는 엔진이 분류해 errorFallback 판으로 보인다 — 겹침 안내를 따로 띄우지 않는다.
  fail(500, "지도 초기화", "style");
  expect(screen.queryByText("지도 로딩 실패")).toBeNull();
  load();
  fail(500, "실행 중 오류", "style");
  expect(screen.getByText("지도 로딩 실패")).toBeInTheDocument();
  load();
  expect(screen.queryByText("지도 로딩 실패")).toBeNull();
});

it("엔진 실패는 common 지도 안내 판으로 보이고 원본 오류 대신 코드만 기록한다", () => {
  const { warn } = setup();
  const props = map.mock.calls[0][0];
  expect(props.loadTimeoutMs).toBe(15_000);
  expect(typeof props.errorFallback).toBe("function");
  const error = vi.spyOn(console, "error").mockImplementation(() => {});
  const fallback = props.errorFallback as (state: {
    code: string;
    error?: unknown;
    retryable?: boolean;
    retry?: () => void;
  }) => ReactElement;
  const retry = vi.fn();
  render(fallback({ code: "style-load-failed", error: new Error("https://api.vworld.kr/req/wmts/1.0.0/원본키/Base"), retryable: true, retry }));
  expect(screen.getByRole("alert")).toHaveTextContent("지도를 불러오지 못했습니다");
  expect(document.querySelector('[data-slot="map-status-overlay"]')).toHaveAttribute("data-code", "style-load-failed");
  act(() => screen.getByRole("button", { name: /다시 시도/ }).click());
  expect(retry).toHaveBeenCalledOnce();
  expect(JSON.stringify([...error.mock.calls, ...warn.mock.calls])).not.toContain("원본키");
  expect(error).toHaveBeenCalledWith(expect.any(String), { code: "style-load-failed" });
});
