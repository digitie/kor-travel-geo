"""DB 접속 이름으로 API, Dagster, 백업을 구분한다."""

from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]


@pytest.mark.parametrize(
    ("dockerfile", "name"),
    [
        ("docker/api.Dockerfile", "geo-api"),
        ("kor-travel-geo-dagster/docker/dagster.Dockerfile", "geo-dagster"),
    ],
)
def test_runtime_image_names_its_connections(dockerfile: str, name: str) -> None:
    runtime = (ROOT / dockerfile).read_text(encoding="utf-8").rpartition("\nFROM ")[2]
    assert f"    PGAPPNAME={name}\n" in runtime
