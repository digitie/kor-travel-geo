"""복원한 DB를 이 이미지의 Alembic head까지 올릴지 정한다."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.util.exc import CommandError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


def alembic_config_path() -> Path:
    """실행 폴더(이미지는 `/app`)나 저장소에 있는 `alembic.ini`."""
    for root in (Path.cwd(), Path(__file__).resolve().parents[3], Path("/app")):
        path = root / "alembic.ini"
        if path.is_file() and (root / "alembic" / "env.py").is_file():
            return path
    raise RuntimeError("alembic.ini and its migrations are not available to the restore job")


def is_older_revision(revision: str, config_path: Path) -> bool:
    """``revision``이 이 이미지가 아는 옛 판인가.

    모르는 판은 이 이미지보다 새 DB다. 이미지만 되돌린 상태에서 복원할 때 생기며, 올릴 것이 없다.
    """
    scripts = ScriptDirectory.from_config(Config(str(config_path)))
    if revision == scripts.get_current_head():
        return False
    try:
        return scripts.get_revision(revision) is not None
    except CommandError:
        return False


async def restored_revision(target_dsn: str) -> str | None:
    engine = create_async_engine(target_dsn)
    try:
        async with engine.connect() as conn:
            if await conn.scalar(text("SELECT to_regclass('public.alembic_version')")) is None:
                return None
            value = await conn.scalar(text("SELECT version_num FROM public.alembic_version"))
    finally:
        await engine.dispose()
    return None if value is None else str(value)


def upgrade_argv(config_path: Path) -> tuple[str, ...]:
    return (sys.executable, "-m", "alembic", "-c", str(config_path), "upgrade", "head")


def upgrade_env(target_dsn: str, config_path: Path) -> dict[str, str]:
    """대상 DB는 env로만 준다. 명령줄과 작업 로그에 접속 값이 남지 않는다."""
    paths = [str(config_path.parent / "src"), os.environ.get("PYTHONPATH", "")]
    return {"KTG_PG_DSN": target_dsn, "PYTHONPATH": os.pathsep.join(p for p in paths if p)}
