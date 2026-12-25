"""복원한 DB를 head까지 올릴지 정하는 규칙."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from kortravelgeo.infra.restore_migrate import (
    alembic_config_path,
    head_revision,
    is_known_revision,
    upgrade_argv,
    upgrade_env,
)

if TYPE_CHECKING:
    import pytest

_ROOT = Path(__file__).resolve().parents[2]


def test_only_known_revisions_are_upgraded() -> None:
    ini = _ROOT / "alembic.ini"
    assert head_revision(ini) not in (None, "0039_ops_action_resolution")
    assert is_known_revision("0039_ops_action_resolution", ini)
    # 이미지만 되돌린 뒤 새 DB의 백업을 복원하는 경우다. 올릴 것이 없으므로 그대로 둔다.
    assert not is_known_revision("9999_from_a_newer_image", ini)


def test_config_is_found_outside_the_repository_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert is_known_revision("0039_ops_action_resolution", alembic_config_path())


def test_target_dsn_is_passed_only_by_environment() -> None:
    ini = _ROOT / "alembic.ini"
    dsn = "postgresql+psycopg://owner:secret@db/restored"
    assert "secret" not in " ".join(upgrade_argv(ini))
    assert upgrade_env(dsn, ini)["KTG_PG_DSN"] == dsn
    assert upgrade_env(dsn, ini)["KTG_MIGRATION_ROLE"] == ""
    assert upgrade_env(dsn, ini, "app role")["KTG_MIGRATION_ROLE"] == "app role"


def test_both_images_carry_the_migrations() -> None:
    for path in ("docker/api.Dockerfile", "kor-travel-geo-dagster/docker/dagster.Dockerfile"):
        runtime = (_ROOT / path).read_text(encoding="utf-8").rsplit("\nFROM ", 1)[1]
        assert "COPY alembic ./alembic" in runtime
        assert "alembic.ini" in runtime
