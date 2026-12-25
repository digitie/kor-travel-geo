"""이미지에 적은 소스 커밋을 읽는 규칙."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from kortravelgeo import version
from kortravelgeo.api.routers.healthz import version as version_route

if TYPE_CHECKING:
    from pytest import MonkeyPatch

_ROOT = Path(__file__).resolve().parents[2]
SHA = "0123456789abcdef" * 2 + "01234567"


@pytest.mark.parametrize(
    ("content", "expected"),
    [(SHA, SHA), (f"{SHA}\n", SHA), ("", None), ("development", None), (SHA[:8], None)],
)
def test_only_a_full_commit_is_reported(
    tmp_path: Path, monkeypatch: MonkeyPatch, content: str, expected: str | None
) -> None:
    path = tmp_path / "GIT_COMMIT"
    path.write_text(content, encoding="ascii")
    monkeypatch.setattr(version, "_COMMIT_FILE", path)
    assert version.source_commit() == expected


async def test_version_ignores_a_commit_left_in_the_environment(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    path = tmp_path / "GIT_COMMIT"
    path.write_text(SHA, encoding="ascii")
    monkeypatch.setattr(version, "_COMMIT_FILE", path)
    # 컨테이너를 바꿀 때 옛 환경값이 이어져도 이미지에 적힌 새 커밋을 준다.
    for name in ("KTG_GIT_COMMIT", "GIT_COMMIT"):
        monkeypatch.setenv(name, "f" * 40)
    assert (await version_route()).commit == SHA


@pytest.mark.parametrize(
    "path", ["docker/api.Dockerfile", "kor-travel-geo-dagster/docker/dagster.Dockerfile"]
)
def test_images_write_the_commit_file(path: str) -> None:
    runtime = (_ROOT / path).read_text(encoding="utf-8").rsplit("\nFROM ", 1)[1]
    assert "ARG GIT_COMMIT=" in runtime
    assert "> /app/GIT_COMMIT" in runtime
