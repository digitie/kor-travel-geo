"""C11 sample exports shared by T-125, T-129, T-130 and T-132."""

import json
from typing import TYPE_CHECKING

import pytest
from kortravelcommon.geoio import GeoIOError, read_geojson

from scripts import run_t125_c11_serving_preflight as t125

if TYPE_CHECKING:
    from pathlib import Path


def test_recorded_points_keep_axis_order_outlier_and_properties(tmp_path: Path) -> None:
    # docs/t027-fullload-plan.md, geocode and C4 500+ samples. The anomalous
    # Busan entrance is evidence for triage, so do not correct its longitude.
    points = [
        ("서울특별시 종로구 자하문로 94", 126.97040554796257, 37.58441543603026),
        ("부산 출입구", 131.02008388, 35.09199694),
        ("부산 건물", 129.02021257, 35.09195243),
    ]
    rows = [
        {"candidate_lon": x, "candidate_lat": y, "label": label, "note": None}
        for label, x, y in points
    ]
    path = tmp_path / "samples.geojson"
    t125.write_geojson(path, [*rows, {"candidate_lon": None}, {"candidate_lat": 37}])
    expected = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [x, y]},
                "properties": {"label": label, "note": None},
            }
            for label, x, y in points
        ],
    }
    assert read_geojson(path.read_bytes()) == expected
    assert (
        path.read_text(encoding="utf-8")
        == json.dumps(expected, ensure_ascii=False, indent=2) + "\n"
    )


def test_no_coordinates_still_writes_empty_collection(tmp_path: Path) -> None:
    path = tmp_path / "empty.geojson"
    t125.write_geojson(path, [{"candidate_lon": 127, "candidate_lat": None}])
    assert read_geojson(path.read_bytes()) == {"type": "FeatureCollection", "features": []}


@pytest.mark.parametrize(
    "invalid",
    [
        {"candidate_lon": 37, "candidate_lat": 127},
        {"candidate_lon": float("nan")},
        {"candidate_lat": True},
        {"distance_m": float("inf")},
    ],
)
def test_bad_tail_leaves_previous_export_intact(tmp_path: Path, invalid: dict[str, object]) -> None:
    path = tmp_path / "samples.geojson"
    path.write_bytes(b"previous")
    point = {"candidate_lon": 127, "candidate_lat": 37}
    with pytest.raises(GeoIOError):
        t125.write_geojson(path, [point] * 500 + [point | invalid])
    assert path.read_bytes() == b"previous"
