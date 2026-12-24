"""Blue-green scratch-DB provisioning for staging full-loads (T-290j staging).

A ``full_load_batch`` runs its ENTIRE DAG against ONE engine — the control plane
(``load_jobs`` / ``ops.*`` rows, consistency reports, mv-release records) AND the data
plane (``tl_juso_text`` / ``mv_geocode_target`` + the MV swap). To validate the Dagster
full-load without opening the serving DB, the batch runs against an isolated *scratch*
database that is a full schema-initialised clone. This module creates + fresh-inits that
scratch DB — the same sequence as ``ktgctl init-db`` (SCHEMA_SQL + INDEX_SQL + MV_SQL +
consistency registry) — so it is a valid ``full_load_batch`` target. The serving DB is
never opened: DDL runs only against the scratch DSN (and the maintenance ``postgres`` DB
for the ``CREATE DATABASE``).
"""

from __future__ import annotations

import re
from contextlib import suppress
from typing import TYPE_CHECKING

from sqlalchemy import text as sa_text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from kortravelgeo.exceptions import ConflictError, InvalidInputError
from kortravelgeo.infra.backup import normalize_sqlalchemy_dsn
from kortravelgeo.infra.ops_console import ensure_ops_console_schema
from kortravelgeo.infra.sql import INDEX_SQL, MV_SQL, SCHEMA_SQL, iter_sql_statements

if TYPE_CHECKING:
    from kortravelgeo.settings import Settings

__all__ = ["create_scratch_database", "scratch_database_dsn", "validate_scratch_database_name"]

#: 작업용 DB 이름. 서빙·관리·복원 DB와 겹치지 않는 접두만 받는다. PostgreSQL은 63바이트를
#: 넘는 이름을 잘라 다른 이름으로 만들므로 길이도 여기서 막는다.
_SCRATCH_NAME_RE = re.compile(r"kor_travel_geo_(?:scratch|fullload)_[a-z0-9_]{1,39}")
#: duplicate_database, 그리고 같은 이름을 동시에 만들 때의 unique_violation.
_ALREADY_EXISTS = frozenset({"42P04", "23505"})


def validate_scratch_database_name(value: object) -> str:
    """요청이 적은 작업용 DB 이름을 확인한다."""
    if not isinstance(value, str) or not _SCRATCH_NAME_RE.fullmatch(value):
        raise InvalidInputError(
            "target_database는 kor_travel_geo_scratch_ 또는 kor_travel_geo_fullload_로 시작하는 "
            "소문자·숫자·밑줄 63자 이하의 새 이름이어야 합니다."
        )
    return value


def scratch_database_dsn(pg_dsn: str, db_name: str) -> str:
    """``pg_dsn`` with its database swapped to ``db_name`` (validated), SQLAlchemy-normalized."""
    validate_scratch_database_name(db_name)
    swapped = make_url(pg_dsn).set(database=db_name).render_as_string(hide_password=False)
    return normalize_sqlalchemy_dsn(swapped)


async def _create_new_database(pg_dsn: str, db_name: str) -> None:
    """``CREATE DATABASE db_name TEMPLATE template0`` via the cluster ``postgres`` DB.

    AUTOCOMMIT because ``CREATE DATABASE`` cannot run inside a transaction (mirrors
    :func:`kortravelgeo.infra.restore_drill._create_drill_database`).
    ``CREATE DATABASE``의 결과로 판정하므로, 이미 있는 DB는 동시에 요청해도 쓰지 않는다.
    """
    maintenance_dsn = (
        make_url(pg_dsn).set(database="postgres").render_as_string(hide_password=False)
    )
    engine = create_async_engine(
        normalize_sqlalchemy_dsn(maintenance_dsn), isolation_level="AUTOCOMMIT"
    )
    try:
        async with engine.connect() as conn:
            await conn.execute(
                sa_text(f'CREATE DATABASE "{db_name}" TEMPLATE template0 ENCODING \'UTF8\'')
            )
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) in _ALREADY_EXISTS:
            raise ConflictError("target_database가 이미 있습니다. 새 이름을 쓰세요.") from exc
        raise
    finally:
        await engine.dispose()


async def create_scratch_database(settings: Settings, db_name: str) -> str:
    """Create the new ``db_name`` and fresh-init its schema; return its scratch DSN.

    이미 있는 DB는 409로 거절한다. Applies SCHEMA_SQL (incl. ``CREATE EXTENSION postgis``) +
    INDEX_SQL + MV_SQL and seeds the C1~C17 consistency registry — identical to ``ktgctl init-db`` —
    so the scratch DB is a valid ``full_load_batch`` target. Serving is never opened:
    every statement runs against the scratch DSN (and the maintenance ``postgres`` DB for
    the ``CREATE``).
    """
    validate_scratch_database_name(db_name)
    await _create_new_database(settings.pg_dsn, db_name)
    target_dsn = scratch_database_dsn(settings.pg_dsn, db_name)

    engine = create_async_engine(target_dsn)
    try:
        for sql in iter_sql_statements(SCHEMA_SQL):
            async with engine.begin() as conn:
                await conn.execute(sa_text(sql))
        await ensure_ops_console_schema(engine)  # 운영 콘솔 원장·저장 표(init-db와 같다)
        # INDEX_SQL / MV_SQL are idempotent-by-retry: an already-present object is fine.
        for group in (INDEX_SQL, MV_SQL):
            for sql in iter_sql_statements(group):
                with suppress(Exception):
                    async with engine.begin() as conn:
                        await conn.execute(sa_text(sql))
        # Seed the C1~C17 consistency case registry so the batch's consistency stage +
        # report recording have their case definitions (parity with ``ktgctl init-db``).
        from kortravelgeo.infra.consistency_registry_service import ConsistencyRegistryService

        await ConsistencyRegistryService(engine).seed_registry()
    finally:
        await engine.dispose()
    return target_dsn
