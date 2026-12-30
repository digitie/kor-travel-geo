import { act, fireEvent, render, screen } from "@testing-library/react";
import type { ReactElement, ReactNode } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { CoordinateMap } from "@/components/vworld/CoordinateMap";

type TileEvent = {
  sourceId?: string;
  source?: { type: string; tiles: string[] };
  tile?: { state: string; aborted?: boolean };
};
type MapEvents = {
  children: ReactNode;
  onError: (event: TileEvent & { error: Error; target: unknown }) => void;
  onLoad: () => void;
  onBasemapStatus: (event: { status: "ok" | "degraded"; retry: () => void; since: number; failures: number }) => void;
  errorFallback?: unknown;
  loadTimeoutMs?: number;
};

// 첫 load 전에는 실제 SDK처럼 지도 자식이 마운트되지 않는다.
const map = vi.hoisted(() => vi.fn<(_props: MapEvents) => null>(() => null));
const { TestMap, sourceEvents } = vi.hoisted(() => {
  type Listener = (event: TileEvent) => void;
  class TestMap {
    listeners = new Set<Listener>();
    on = vi.fn((_type: string, listener: Listener) => this.listeners.add(listener));
    off = vi.fn((_type: string, listener: Listener) => this.listeners.delete(listener));
  }
  return { TestMap, sourceEvents: new TestMap() };
});

vi.mock("maplibre-gl", () => ({ Map: TestMap, setWorkerUrl: vi.fn() }));
vi.mock("@kor-travel/ui/map-engine", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@kor-travel/ui/map-engine")>()),
  useVWorldKey: () => ({ apiKey: "fixture", configured: true, loading: false })
}));
vi.mock("@/lib/vworld", () => ({
  VWorldMap: map,
  getVWorldMaxZoom: () => 19,
  getVWorldStyle: (_key: string, layer: string) => ({
    sources: {
      "vworld-base": { type: "raster", tiles: [layer] },
      ...(layer === "Hybrid" ? { "vworld-satellite": { type: "raster", tiles: ["Satellite"] } } : {})
    }
  }),
  isVWorldTileError: ({ sourceId }: TileEvent) => sourceId?.startsWith("vworld"),
  useMap: () => sourceEvents,
  useMapLoaded: () => false
}));

function tile(sourceId = "vworld-base", template = "Base", state = "loaded") {
  return { sourceId, source: { type: "raster", tiles: [template] }, tile: { state } };
}

function setup(layer: "Base" | "Hybrid" = "Base") {
  const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
  const { unmount } = render(<CoordinateMap point={null} layerType={layer} />);
  const { onError, onLoad } = map.mock.calls[0][0];
  function fail(status: number, message = "원본 메시지", event: TileEvent = tile("vworld-base", layer, "errored")) {
    const error = Object.assign(new Error(message), { status, url: "원본 주소", statusText: "원본 상태" });
    act(() => onError({ error, target: sourceEvents, ...event }));
  }
  function data(event: TileEvent) {
    expect(sourceEvents.listeners.size).toBeGreaterThan(0);
    act(() => { for (const listener of sourceEvents.listeners) listener(event); });
  }
  return { warn, fail, data, load: () => act(onLoad), unmount };
}

afterEach(() => {
  sourceEvents.listeners.clear();
  vi.clearAllMocks();
  vi.restoreAllMocks();
});

it("타일 한 건과 취소를 장애로 오인하지 않고 엔진의 감지와 복구를 따른다", () => {
  const { fail, warn } = setup();
  fail(500, "AbortError");
  expect(warn).not.toHaveBeenCalled();
  for (let i = 0; i < 10; i++) fail(500);
  expect(warn).not.toHaveBeenCalled();
  expect(screen.queryByRole("status")).toBeNull();
  const { onBasemapStatus } = map.mock.calls[0][0];
  const event = { since: 1, failures: 8, retry: vi.fn() };
  act(() => onBasemapStatus({ ...event, status: "degraded" }));
  expect(screen.getByRole("status")).toHaveTextContent("바탕지도 서비스");
  act(() => onBasemapStatus({ ...event, status: "ok" }));
  expect(screen.queryByRole("status")).toBeNull();
  expect(screen.getByRole("combobox", { name: "바탕지도" })).toHaveValue("Base");
});

it.each([401, 403])("첫 load 전에 %i 거절 다음 같은 소스가 복구되면 안내와 구독을 지운다", status => {
  const { fail, data, load } = setup();
  fail(status);
  fail(status);
  expect(sourceEvents.on).toHaveBeenCalledOnce();
  expect(screen.getByRole("status")).toHaveTextContent("인증키");
  data(tile());
  expect(sourceEvents.listeners.size).toBe(0);
  load();
  expect(screen.queryByRole("status")).toBeNull();
});

it("전량 거절 뒤 load만으로 지우지 않고 레이어 교체와 지도 해제 때 구독을 정리한다", () => {
  const { fail, load, unmount } = setup();
  fail(403);
  load();
  expect(screen.getByRole("status")).toHaveTextContent("인증키");
  expect(sourceEvents.listeners.size).toBe(1);
  fireEvent.change(screen.getByRole("combobox", { name: "바탕지도" }), { target: { value: "Satellite" } });
  expect(sourceEvents.listeners.size).toBe(0);
  expect(screen.queryByRole("status")).toBeNull();
  const { onError } = map.mock.calls.at(-1)![0];
  const error = Object.assign(new Error("거절"), { status: 401 });
  act(() => onError({ error, target: sourceEvents, ...tile("vworld-base", "Satellite", "errored") }));
  expect(sourceEvents.listeners.size).toBe(1);
  unmount();
  expect(sourceEvents.listeners.size).toBe(0);
});

it.each([401, 403])("로드 이후에도 %i 인증 오류를 알리고 원본 오류를 노출하지 않는다", status => {
  const { fail, load, data, warn, unmount } = setup();
  load();
  fail(status);
  expect(warn).not.toHaveBeenCalled();
  expect(screen.getByRole("status")).toHaveTextContent("VWorld 인증키 또는 도메인 설정을 확인하세요");
  expect(screen.queryByText(/원본/)).toBeNull();
  data(tile("overlay"));
  data(tile("vworld-base", "old"));
  data(tile("vworld-base", "Base", "errored"));
  data({ ...tile(), tile: { state: "loaded", aborted: true } });
  expect(screen.getByRole("status")).toHaveTextContent("인증키");
  data(tile());
  expect(screen.queryByRole("status")).toBeNull();
  unmount();
  expect(sourceEvents.off).toHaveBeenCalledWith("sourcedata", sourceEvents.on.mock.calls[0][1]);
});

it("서로 다른 위성·지명 소스는 실패한 쪽이 복구될 때까지 안내를 유지한다", () => {
  const { fail, load, data } = setup("Hybrid");
  load();
  fail(403);
  data(tile("vworld-satellite", "Satellite"));
  expect(screen.getByRole("status")).toHaveTextContent("인증키");
  fail(401, "위성", tile("vworld-satellite", "Satellite", "errored"));
  data(tile("vworld-base", "Hybrid"));
  expect(screen.getByRole("status")).toHaveTextContent("인증키");
  data(tile("vworld-satellite", "Satellite"));
  expect(screen.queryByRole("status")).toBeNull();
});

it("오버레이·교체된 타일·취소 오류는 로딩 실패나 인증 오류가 아니다", () => {
  const { fail, load, warn } = setup();
  load();
  fail(403, "overlay", tile("custom"));
  fail(500, "geometry", { sourceId: "geometry" });
  fail(401, "old", tile("vworld-base", "old"));
  fail(401, "AbortError");
  expect(screen.queryByRole("status")).toBeNull();
  expect(warn).not.toHaveBeenCalled();
});

it("404만으로는 안내를 띄우지 않고 load 뒤 지도 자체 오류는 별도로 표시한다", () => {
  const { fail, load } = setup();
  for (let i = 0; i < 12; i++) fail(404);
  expect(screen.queryByText(/로딩이 지연/)).toBeNull();
  // load 전 지도 자체 오류는 엔진이 분류해 errorFallback 판으로 보인다 — 겹침 안내를 따로 띄우지 않는다.
  fail(500, "지도 초기화", {});
  expect(screen.queryByText("지도 로딩 실패")).toBeNull();
  load();
  fail(500, "실행 중 오류", {});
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
