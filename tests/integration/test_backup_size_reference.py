"""T-328 backup preflight size reference against a real PostgreSQL.

`_query_backup_size_reference` picks the archive size the disk preflight budgets for. On odroid
(2026-12-03) the old `pg_database_size x 1.3` budget (63.6 GB per side for a 4.76 GB archive)
failed 63 scheduled backups in a row. The JSONB predicates (profile, MV choice, recorded db size)
and the "finished archives only" filter are what this checks — a mock cannot.

It also covers the two other T-328 inputs: whether the newest settled backup failed past
the preflight (forces the whole-db budget) and the failed-scheduled-attempt count that drives
the run-due backoff.

Run with a disposable scratch database that has the geo schema (`ktgctl init-db`)::

    KTG_TEST_PG_DSN=postgresql+psycopg://<user>:<password>@127.0.0.1:<port>/kor_travel_geo_test \
        pytest tests/integration/test_backup_size_reference.py
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import text

from kortravelgeo.infra.backup import (
    BackupSizeReference,
    _last_backup_failed_after_preflight,
    _query_backup_size_reference,
)
from kortravelgeo.infra.backup_schedule import (
    _scheduled_failures_since,
    latest_available_backup_at,
)
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from sqlalchemy.ext.asyncio import AsyncEngine

_MARK = "t328-size-reference-probe"


def _dsn() -> str:
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostgreSQL scratch DB")
    return dsn


@pytest_asyncio.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = make_async_engine(Settings(pg_dsn=_dsn()))
    await require_disposable_database(eng)
    await _cleanup(eng)
    try:
        yield eng
    finally:
        await _cleanup(eng)
        await eng.dispose()


async def _cleanup(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("DELETE FROM ops.artifacts WHERE display_name LIKE :p"), {"p": f"{_MARK}%"}
        )


async def _insert(
    engine: AsyncEngine,
    *,
    created_at: datetime,
    state: str,
    size_bytes: int | None,
    profile: str = "serving-ready",
    include_mv: bool | None = True,
    db_size_bytes: int | None = 48_000_000_000,
    failure: dict[str, object] | None = None,
) -> None:
    backup: dict[str, object] = {"profile": profile}
    if include_mv is not None:
        backup["include_materialized_views"] = include_mv
    manifest: dict[str, object] = {"backup": backup}
    if db_size_bytes is not None:
        manifest["database"] = {"database_size_bytes": db_size_bytes}
    if failure is not None:  # run_backup_job replaces the manifest on failure
        manifest = dict(failure)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                """
INSERT INTO ops.artifacts
  (artifact_id, artifact_type, state, storage_kind, display_name, size_bytes,
   retention_class, manifest, created_at)
VALUES
  (:id, 'db_backup', :state, 'local_file', :name, :size, 'scheduled',
   CAST(:manifest AS jsonb), :created_at)
"""
            ),
            {
                "id": str(uuid4()),
                "state": state,
                "name": f"{_MARK}-{uuid4().hex[:8]}",
                "size": size_bytes,
                "manifest": json.dumps(manifest),
                "created_at": created_at,
            },
        )


# Far-future timestamps keep the probe rows newest even on a scratch DB that holds other backups.
_BASE = datetime(2999, 1, 1, tzinfo=UTC)


@pytest.mark.asyncio
async def test_newest_finished_backup_of_same_shape_is_the_reference(engine: AsyncEngine) -> None:
    # Oldest matching finished backup (expired: the file is gone, the size is still a sample).
    await _insert(engine, created_at=_BASE, state="expired", size_bytes=4_000_000_000)
    # Newest finished matching backup → the expected reference.
    await _insert(
        engine,
        created_at=_BASE + timedelta(days=1),
        state="available",
        size_bytes=4_764_737_626,
        db_size_bytes=48_978_482_879,
    )
    # Newer rows that must NOT be picked:
    await _insert(  # failed run — no archive size
        engine, created_at=_BASE + timedelta(days=2), state="failed", size_bytes=None
    )
    await _insert(  # still creating
        engine, created_at=_BASE + timedelta(days=3), state="creating", size_bytes=None
    )
    await _insert(  # different profile
        engine,
        created_at=_BASE + timedelta(days=4),
        state="available",
        size_bytes=1,
        profile="lean-serving",
    )
    await _insert(  # MVs excluded → a different dump shape
        engine,
        created_at=_BASE + timedelta(days=5),
        state="available",
        size_bytes=2,
        include_mv=False,
    )
    await _insert(  # no recorded database size → cannot scale
        engine,
        created_at=_BASE + timedelta(days=6),
        state="available",
        size_bytes=3,
        db_size_bytes=None,
    )

    ref = await _query_backup_size_reference(
        engine, profile="serving-ready", include_materialized_views=True
    )
    assert ref == BackupSizeReference(archive_bytes=4_764_737_626, db_size_bytes=48_978_482_879)

    ref_no_mv = await _query_backup_size_reference(
        engine, profile="serving-ready", include_materialized_views=False
    )
    assert ref_no_mv is not None and ref_no_mv.archive_bytes == 2


@pytest.mark.asyncio
async def test_manifest_without_mv_flag_counts_as_mv_included(engine: AsyncEngine) -> None:
    # Older manifests may lack include_materialized_views; the request default is True.
    await _insert(
        engine, created_at=_BASE, state="available", size_bytes=4_200_000_000, include_mv=None
    )
    ref = await _query_backup_size_reference(
        engine, profile="serving-ready", include_materialized_views=True
    )
    assert ref is not None and ref.archive_bytes == 4_200_000_000


@pytest.mark.asyncio
async def test_no_matching_backup_returns_none(engine: AsyncEngine) -> None:
    await _insert(engine, created_at=_BASE, state="failed", size_bytes=None)
    ref = await _query_backup_size_reference(
        engine, profile="no-such-profile", include_materialized_views=True
    )
    assert ref is None


@pytest.mark.asyncio
async def test_failure_past_preflight_is_detected_only_when_newest(engine: AsyncEngine) -> None:
    await _insert(
        engine,
        created_at=_BASE,
        state="failed",
        size_bytes=None,
        failure={"error": "pg_dump: No space left on device", "failure_stage": "execution"},
    )
    # The current attempt's own artifact is 'creating' and must be ignored.
    await _insert(engine, created_at=_BASE + timedelta(hours=1), state="creating", size_bytes=None)
    assert await _last_backup_failed_after_preflight(engine) is True

    # A preflight failure on top is not an ENOSPC signal.
    await _insert(
        engine,
        created_at=_BASE + timedelta(hours=2),
        state="failed",
        size_bytes=None,
        failure={"error": "insufficient disk space", "failure_stage": "preflight"},
    )
    assert await _last_backup_failed_after_preflight(engine) is False

    # Nor is an operator cancel mid-dump.
    await _insert(
        engine,
        created_at=_BASE + timedelta(hours=3),
        state="failed",
        size_bytes=None,
        failure={"error": "cancelled", "failure_stage": "execution"},
    )
    assert await _last_backup_failed_after_preflight(engine) is False

    # A success clears it.
    await _insert(
        engine,
        created_at=_BASE + timedelta(hours=4),
        state="failed",
        size_bytes=None,
        failure={"error": "boom", "failure_stage": "execution"},
    )
    assert await _last_backup_failed_after_preflight(engine) is True
    await _insert(engine, created_at=_BASE + timedelta(hours=5), state="available", size_bytes=10)
    assert await _last_backup_failed_after_preflight(engine) is False


@pytest.mark.asyncio
async def test_scheduled_failures_are_counted_since_the_last_good_one(engine: AsyncEngine) -> None:
    good = _BASE + timedelta(days=1)
    await _insert(engine, created_at=_BASE, state="failed", size_bytes=None)  # before → ignored
    await _insert(engine, created_at=good, state="available", size_bytes=10)
    for minutes in (15, 30, 45):
        await _insert(
            engine, created_at=good + timedelta(minutes=minutes), state="failed", size_bytes=None
        )
    count, last = await _scheduled_failures_since(engine, good)
    assert count == 3
    assert last == good + timedelta(minutes=45)

    count_all, _ = await _scheduled_failures_since(engine, None)
    assert count_all >= 4  # no good backup yet → every failed scheduled attempt counts


@pytest.mark.asyncio
async def test_latest_available_backup_ignores_archives_that_cannot_be_restored(
    engine: AsyncEngine,
) -> None:
    """T-337: the backup-age metric must only see a backup that could still be used."""
    usable = _BASE + timedelta(days=1)
    await _insert(engine, created_at=_BASE, state="available", size_bytes=1)
    await _insert(engine, created_at=usable, state="available", size_bytes=1)
    for days, state in ((2, "expired"), (3, "failed"), (4, "creating"), (5, "deleted")):
        await _insert(
            engine, created_at=_BASE + timedelta(days=days), state=state, size_bytes=None
        )

    assert await latest_available_backup_at(engine) == usable
