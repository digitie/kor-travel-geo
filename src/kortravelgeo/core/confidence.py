"""Central confidence scoring helpers for candidate-producing paths."""

from __future__ import annotations

import math
from typing import Literal

from kortravelgeo.dto.common import ResultSource
from kortravelgeo.dto.geocode import JibunRegionMatch

PointSource = Literal["entrance", "centroid"]

LOCAL_EXACT_CONFIDENCE = 1.0
CENTROID_CONFIDENCE_CAP = 0.82
# 지번 조회가 행정구역을 하나로 정하지 못했거나(ambiguous), 바뀐 읍면 이름을 추정했을 때의 상한.
# 이름만으로는 바뀐 이름과 잘못 적은 이름을 가를 수 없어 지도 핀 기준(0.9)보다 낮게 둔다. 외부
# 공급자의 답도 적은 행정구역이 여러 곳이면 ambiguous다.
JIBUN_REGION_CONFIDENCE_CAPS: dict[JibunRegionMatch, float] = {
    "ambiguous": 0.5,
    "eup_myeon_changed": 0.7,
}
# 행정구역 이름만으로 찾은 후보가 여러 구역에서 동점일 때의 상한. 지번의 ambiguous와 같다.
REGION_AMBIGUOUS_CONFIDENCE_CAP = JIBUN_REGION_CONFIDENCE_CAPS["ambiguous"]
SPPN_GRID_CONFIDENCE = 0.72
VWORLD_FALLBACK_CONFIDENCE = 0.70
JUSO_FALLBACK_CONFIDENCE = 0.65
GEOMETRY_FALLBACK_CONFIDENCE = 0.90


def clamp_confidence(value: float | int | None, *, default: float = 0.0) -> float:
    """Clamp a score-like value into the public confidence range."""
    raw = default if value is None else float(value)
    if not math.isfinite(raw):
        raw = default
    return max(0.0, min(1.0, raw))


def geocode_lookup_confidence(
    value: float | int | None,
    *,
    pt_source: PointSource | None,
    region_match: JibunRegionMatch | None = None,
) -> float:
    confidence = clamp_confidence(value, default=LOCAL_EXACT_CONFIDENCE)
    if pt_source == "centroid":
        confidence = min(confidence, CENTROID_CONFIDENCE_CAP)
    if region_match is not None:
        confidence = min(confidence, JIBUN_REGION_CONFIDENCE_CAPS.get(region_match, 1.0))
    return confidence


def sppn_geocode_confidence() -> float:
    return SPPN_GRID_CONFIDENCE


def sppn_reverse_confidence() -> float:
    return SPPN_GRID_CONFIDENCE


def external_geocode_confidence(
    source: ResultSource, *, region_match: JibunRegionMatch | None = None
) -> float:
    confidence = {
        "api_vworld": VWORLD_FALLBACK_CONFIDENCE,
        "api_juso": JUSO_FALLBACK_CONFIDENCE,
    }.get(source, LOCAL_EXACT_CONFIDENCE)
    if region_match is not None:
        confidence = min(confidence, JIBUN_REGION_CONFIDENCE_CAPS.get(region_match, 1.0))
    return confidence


def reverse_distance_confidence(distance_m: float | int | None, radius_m: float | int) -> float:
    if distance_m is None:
        return LOCAL_EXACT_CONFIDENCE
    radius = float(radius_m)
    if radius <= 0:
        return 0.0
    return clamp_confidence(1.0 - (float(distance_m) / radius))


def search_confidence(score: float | int | None) -> float:
    return clamp_confidence(score)


def geometry_confidence(score: float | int | None) -> float:
    return clamp_confidence(score, default=GEOMETRY_FALLBACK_CONFIDENCE)
