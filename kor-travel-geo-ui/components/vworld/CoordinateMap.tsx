"use client";

import { MapTileNotice, mapTileState, type MapTileState } from "@kor-travel/ui/map-presentation";
import { setWorkerUrl } from "maplibre-gl";
import type {
  ErrorEvent as MapLibreErrorEvent,
  Map as MapLibreMap,
  MapMouseEvent
} from "maplibre-gl";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  getVWorldMaxZoom,
  isVWorldTileError,
  Marker,
  useMap,
  useMapLoaded,
  VWorldMap,
  type VWorldLayerType
} from "@/lib/vworld";
import {
  MapEngineState,
  MapStatusOverlay,
  createMapStatusFallback,
  isMapUsable,
  useMapRetry,
  useVWorldKey
} from "@kor-travel/ui/map-engine";

// 번들러가 라이브러리의 import.meta.url을 바꿔도 같은 설치 버전의 worker를 제공한다.
setWorkerUrl(new URL("maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url).href);

export type Coordinate = {
  x: number;
  y: number;
};

export type CoordinateBBox = {
  min_lon: number;
  min_lat: number;
  max_lon: number;
  max_lat: number;
};

export type MapGeometryOverlay = {
  kind?: string | null;
  geojson?: GeoJSON.Geometry | null;
};

const DEFAULT_CENTER = { x: 126.978, y: 37.5665 };
const DEFAULT_ZOOM = 15;
const TILE_ERROR_OVERLAY_THRESHOLD = 12;
const OVERLAY_SOURCE_ID = "kor-travel-geo-overlay";
const OVERLAY_FILL_LAYER_ID = "kor-travel-geo-overlay-fill";
const OVERLAY_LINE_LAYER_ID = "kor-travel-geo-overlay-line";
const OVERLAY_POINT_LAYER_ID = "kor-travel-geo-overlay-point";
// 스타일까지 15초 안에 못 받으면 엔진이 지도를 걷고 `load-timeout` 판을 보인다(common 지도 안내).
const MAP_LOAD_TIMEOUT_MS = 15_000;
type MapBBox = [number, number, number, number];

type MapResourceError = Error & {
  status?: number | string;
  statusText?: string;
};

type MapNotice = { message: string; tiles?: MapTileState };

export function CoordinateMap({
  point,
  bbox,
  geometry,
  onClick,
  layerType = "Base"
}: {
  point: Coordinate | null;
  bbox?: CoordinateBBox | null;
  geometry?: MapGeometryOverlay | null;
  onClick?: (point: Coordinate) => void;
  layerType?: VWorldLayerType;
}) {
  // 키 판정(빈 값·자리표시자·허용 밖 문자 = 키 없음)은 공용 VWorldKeyProvider가 한다(lib/vworld-key.tsx가 값을 넘긴다).
  const { apiKey, configured, loading } = useVWorldKey();

  if (!configured) {
    return <CoordinateFallback point={point} keyState={loading ? "key-loading" : "keyless"} />;
  }

  return (
    // Remount on apiKey/layerType change so map-init state (loaded/error) resets
    // naturally via a fresh mount instead of being adjusted inside an effect.
    <LoadedCoordinateMap
      apiKey={apiKey}
      bbox={bbox}
      geometry={geometry}
      key={`${apiKey}::${layerType}`}
      layerType={layerType}
      onClick={onClick}
      point={point}
    />
  );
}

function LoadedCoordinateMap({
  apiKey,
  bbox,
  geometry,
  layerType,
  point,
  onClick
}: {
  apiKey: string;
  bbox?: CoordinateBBox | null;
  geometry?: MapGeometryOverlay | null;
  layerType: VWorldLayerType;
  point: Coordinate | null;
  onClick?: (point: Coordinate) => void;
}) {
  const [initialCenter] = useState(() => point ?? DEFAULT_CENTER);
  // 로딩 지연 안내의 다시 시도는 지도를 새로 마운트한다(엔진 실패 판의 다시 시도는 엔진 `retry`).
  const { attempt, retry } = useMapRetry();
  const tiles = useRef<MapTileState | null>(null);
  const loadedOnceRef = useRef(false);
  const [notice, setNotice] = useState<MapNotice | null>(null);
  const resetNotice = useCallback(() => {
    tiles.current = null;
    setNotice(null);
  }, []);
  // 지연 안내의 다시 시도: 이전 시도의 타일 누적·겹침 안내를 지우고 지도를 새로 마운트한다.
  const retryMap = useCallback(() => {
    loadedOnceRef.current = false;
    resetNotice();
    retry();
  }, [resetNotice, retry]);
  // 엔진 실패 판이 지도 자리를 덮으면 이전 겹침 안내(타일 지연·인증)는 지운다 — 판이 둘 겹치지 않게.
  // 엔진 오류는 원본 메시지·주소에 VWorld 키가 경로 조각으로 들어갈 수 있어 코드만 남긴다.
  const mapStatusFallback = useMemo(
    () =>
      createMapStatusFallback({
        onFailure: ({ code }) => {
          resetNotice();
          console.error("[VWorldMap] 지도를 표시할 수 없습니다", { code });
        }
      }),
    [resetNotice]
  );
  const mapBounds = useMemo(
    () => boundsFromBBox(bbox, point) ?? boundsFromGeoJson(geometry?.geojson, point),
    [bbox, geometry?.geojson, point]
  );
  const cameraTarget = useMemo(() => {
    if (!point || mapBounds) return undefined;
    return { center: [point.x, point.y] as [number, number], zoom: DEFAULT_ZOOM };
  }, [mapBounds, point]);
  const handleLoad = useCallback(() => {
    loadedOnceRef.current = true;
    tiles.current = mapTileState(tiles.current, { type: "reset" });
    setNotice(null);
  }, []);
  const handleError = useCallback((event: MapLibreErrorEvent) => {
    if (!isVWorldTileError(event)) {
      // 첫 load 전 지도 자체 오류(스타일 실패 등)는 엔진이 분류해 `errorFallback` 판으로 보인다.
      // load 뒤 실행 중 오류만 겹침 안내로 알린다.
      if (loadedOnceRef.current) setNotice({ message: "지도 로딩 실패" });
      return;
    }
    if (isAbortedTileError(event)) return;

    const status = tileErrorStatus(event);
    // 오류 본문과 주소에 인증키가 들어갈 수 있으므로 상태 코드만 기록한다.
    console.warn("VWorld tile load warning", { status });
    const authError = status === 401 || status === 403;
    if (loadedOnceRef.current && !authError) return;
    tiles.current = mapTileState(tiles.current, {
      type: "failure",
      threshold: authError ? 1 : TILE_ERROR_OVERLAY_THRESHOLD
    });
    // 기존 정책대로 404도 누적하되 해당 응답 자체로는 안내를 띄우지 않는다.
    if (status !== 404 && tiles.current.visible) {
      setNotice({
        tiles: tiles.current,
        message: authError ? "VWorld 인증키 또는 도메인 설정을 확인하세요" : "지도 타일 로딩이 지연되고 있습니다"
      });
    }
  }, []);
  const emitClickedCoordinate = useCallback((event: MapMouseEvent) => {
    onClick?.({ x: event.lngLat.lng, y: event.lngLat.lat });
  }, [onClick]);

  return (
    // 지도 안내 판(`MapStatusOverlay`)은 이 영역을 덮는다. tabIndex=-1이면 다시 시도 뒤 초점이 여기로 돌아온다.
    <div aria-label="VWorld 지도" className="vworld-map-shell" role="region" tabIndex={-1}>
      <VWorldMap
        key={attempt}
        apiKey={apiKey}
        bbox={mapBounds}
        cameraTarget={cameraTarget}
        cameraTransition="instant"
        center={[initialCenter.x, initialCenter.y]}
        className="vworld-map"
        errorFallback={mapStatusFallback}
        geolocate={false}
        layerType={layerType}
        loadTimeoutMs={MAP_LOAD_TIMEOUT_MS}
        loadingSkeleton={<MapStatusOverlay onRetry={retryMap} state="loading" />}
        maxZoom={getVWorldMaxZoom(layerType)}
        onClick={emitClickedCoordinate}
        onError={handleError}
        onLoad={handleLoad}
        scale={false}
        style={{ width: "100%", height: "100%" }}
        zoom={DEFAULT_ZOOM}
      >
        <GeometryOverlay geometry={geometry} />
        {point ? <Marker color="#2563eb" lngLat={[point.x, point.y]} /> : null}
      </VWorldMap>
      {notice?.tiles ? (
        <MapTileNotice state={notice.tiles} message={notice.message} className="vworld-map-overlay" />
      ) : notice ? <MapOverlay text={notice.message} /> : null}
    </div>
  );
}

function GeometryOverlay({ geometry }: { geometry?: MapGeometryOverlay | null }) {
  const map = useMap();
  const loaded = useMapLoaded();

  useEffect(() => {
    if (!map || !loaded) return;

    removeGeometryOverlay(map);
    if (geometry?.geojson) {
      addGeometryOverlay(map, geometry);
    }

    return () => {
      removeGeometryOverlay(map);
    };
  }, [geometry, loaded, map]);

  return null;
}

function addGeometryOverlay(map: MapLibreMap, geometry: MapGeometryOverlay): void {
  if (!geometry.geojson) return;
  const feature: GeoJSON.Feature = {
    type: "Feature",
    properties: { kind: geometry.kind ?? "geometry" },
    geometry: geometry.geojson
  };
  map.addSource(OVERLAY_SOURCE_ID, {
    type: "geojson",
    data: feature
  });

  const geometryType = geometry.geojson.type;
  if (geometryType === "Polygon" || geometryType === "MultiPolygon") {
    map.addLayer({
      id: OVERLAY_FILL_LAYER_ID,
      source: OVERLAY_SOURCE_ID,
      type: "fill",
      paint: {
        "fill-color": "#769eec",
        "fill-opacity": 0.22
      }
    });
    map.addLayer({
      id: OVERLAY_LINE_LAYER_ID,
      source: OVERLAY_SOURCE_ID,
      type: "line",
      paint: {
        "line-color": "#2563eb",
        "line-width": 3
      }
    });
    return;
  }

  if (geometryType === "LineString" || geometryType === "MultiLineString") {
    map.addLayer({
      id: OVERLAY_LINE_LAYER_ID,
      source: OVERLAY_SOURCE_ID,
      type: "line",
      paint: {
        "line-color": "#2563eb",
        "line-width": 5,
        "line-opacity": 0.86
      }
    });
    return;
  }

  if (geometryType === "Point" || geometryType === "MultiPoint") {
    map.addLayer({
      id: OVERLAY_POINT_LAYER_ID,
      source: OVERLAY_SOURCE_ID,
      type: "circle",
      paint: {
        "circle-color": "#2563eb",
        "circle-radius": 7,
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 2
      }
    });
  }
}

function removeGeometryOverlay(map: MapLibreMap): void {
  // Cleanup can run after the underlying VWorld map was torn down (remount/unmount on
  // apiKey/layerType change or navigation). A removed map has its internal `style` deleted,
  // so getLayer/getSource would throw "this.style is undefined". Bail out instead of crashing.
  if (!isMapUsable(map)) return;
  for (const layerId of [
    OVERLAY_POINT_LAYER_ID,
    OVERLAY_LINE_LAYER_ID,
    OVERLAY_FILL_LAYER_ID
  ]) {
    if (map.getLayer(layerId)) {
      map.removeLayer(layerId);
    }
  }
  if (map.getSource(OVERLAY_SOURCE_ID)) {
    map.removeSource(OVERLAY_SOURCE_ID);
  }
}

function boundsFromBBox(
  bbox: CoordinateBBox | null | undefined,
  point?: Coordinate | null
): MapBBox | undefined {
  if (!bbox) return undefined;
  const expanded = expandBBoxWithPoint(bbox, point);
  if (expanded.min_lon >= expanded.max_lon || expanded.min_lat >= expanded.max_lat) return undefined;
  return [
    expanded.min_lon,
    expanded.min_lat,
    expanded.max_lon,
    expanded.max_lat
  ];
}

function boundsFromGeoJson(
  geometry: GeoJSON.Geometry | null | undefined,
  point?: Coordinate | null
): MapBBox | undefined {
  const bbox = geometry && "bbox" in geometry ? geometry.bbox : undefined;
  if (!bbox || bbox.length < 4) return undefined;
  return boundsFromBBox({
    min_lon: bbox[0],
    min_lat: bbox[1],
    max_lon: bbox[2],
    max_lat: bbox[3]
  }, point);
}

function expandBBoxWithPoint(bbox: CoordinateBBox, point?: Coordinate | null): CoordinateBBox {
  if (!point) return bbox;
  return {
    min_lon: Math.min(bbox.min_lon, point.x),
    min_lat: Math.min(bbox.min_lat, point.y),
    max_lon: Math.max(bbox.max_lon, point.x),
    max_lat: Math.max(bbox.max_lat, point.y)
  };
}

function isAbortedTileError(event: MapLibreErrorEvent): boolean {
  const error = event.error as MapResourceError;
  const message = error.message.toLowerCase();
  const statusText = (error.statusText ?? "").toLowerCase();
  return (
    message.includes("aborted") ||
    message.includes("aborterror") ||
    message.includes("cancelled") ||
    statusText.includes("aborted") ||
    statusText.includes("cancelled")
  );
}

function tileErrorStatus(event: MapLibreErrorEvent): number | null {
  const error = event.error as MapResourceError;
  if (typeof error.status === "number" && Number.isFinite(error.status)) {
    return error.status;
  }
  if (typeof error.status === "string") {
    const parsed = Number.parseInt(error.status, 10);
    if (Number.isFinite(parsed)) return parsed;
  }
  const matched = error.message.match(/HTTP error\s+(\d+)/i);
  return matched ? Number.parseInt(matched[1], 10) : null;
}

function MapOverlay({ text }: { text: string }) {
  return (
    <div className="vworld-map-overlay">
      <span>{text}</span>
    </div>
  );
}

function CoordinateFallback({
  point,
  keyState
}: {
  point: Coordinate | null;
  keyState: "key-loading" | "keyless";
}) {
  return (
    <div className="map-box relative">
      <div className="map-marker">
        <strong>{point ? `${point.x.toFixed(6)}, ${point.y.toFixed(6)}` : "좌표 대기"}</strong>
        <span>{point ? "EPSG:4326" : "지도 없이 좌표만 표시합니다"}</span>
      </div>
      <MapEngineState
        kind={keyState}
        overlay
        message={keyState === "key-loading" ? "VWorld API 키 확인 중" : "VWorld API 키 미설정"}
      />
    </div>
  );
}
