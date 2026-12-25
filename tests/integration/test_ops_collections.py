"""수집 화면의 API와 표를 실제 PostgreSQL과 가짜 Dagster로 확인한다(opt-in)."""

from __future__ import annotations

import importlib.util
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from kortravelcommon.collection_load import LoadSample, collection_load_tables, save_samples
from kortravelcommon.schedule_settings import schedule_settings_table
from sqlalchemy import MetaData, text

import kortravelgeo.settings as settings_mod
from kortravelgeo.api.app import create_app
from kortravelgeo.api.ops_rest import OpsRest
from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.infra.collection_catalog import COLLECTION_LOAD_TABLES, SCHEDULE_CRONS
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from fastapi import FastAPI
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

LOCATION = "kortravelgeo_dagster.definitions"
JOBS = {
    "scheduled_backup": "scheduled_backup_run_due",
    "backup_restore_drill_daily": "backup_restore_drill",
    "backup_retention_janitor_daily": "backup_retention_janitor",
}
ADMIN = {"X-KTG-Actor": "ops-admin", "X-KTG-Roles": "destructive_admin"}
VIEWER = {"X-KTG-Actor": "ops-viewer", "X-KTG-Roles": "source_file_viewer"}
TABLES = ("dagster_schedule_settings", "collection_run_load", "collection_run_load_watch")
RUN = "5a1e0000-0000-4000-8000-000000000001"


@pytest.fixture
async def engine(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncEngine]:
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostgreSQL scratch DB")
    monkeypatch.setattr(
        settings_mod,
        "_settings",
        Settings(
            _env_file=None,
            pg_dsn=dsn,
            geoip_gate_mode="off",
            admin_trusted_proxy_cidrs="127.0.0.1/32",
        ),
    )
    engine = make_async_engine(settings_mod.get_settings())
    await require_disposable_database(engine)
    try:
        yield engine
    finally:
        async with engine.begin() as conn:
            for table in TABLES:
                await conn.execute(text(f"DELETE FROM ops.{table}"))
        await engine.dispose()


def _schedule(name: str, job: str, cron: str, *, running: bool = True) -> dict[str, Any]:
    return {
        "name": name, "pipelineName": job, "cronSchedule": cron,
        "executionTimezone": "Asia/Seoul", "metadataEntries": [],
        "scheduleState": {"status": "RUNNING" if running else "STOPPED"},
    }


def _job(name: str) -> dict[str, Any]:
    return {"name": name, "tags": [], "runTags": []}


async def _dagster(_rest: OpsRest, query: str, _variables: Any) -> dict[str, Any]:
    """공유 Dagster의 응답 본문. 같은 서버의 날씨 앱 일정도 함께 온다."""
    if "repositoriesOrError" in query:
        own = [
            _schedule(name, job, SCHEDULE_CRONS[name], running=name != "backup_restore_drill_daily")
            for name, job in JOBS.items()
        ]
        weather = [_schedule("forecast", "forecast_job", "0 6 * * *")]
        data: dict[str, Any] = {"repositoriesOrError": {
            "__typename": "RepositoryConnection",
            "nodes": [
                {"name": "__repository__", "location": {"name": LOCATION}, "schedules": own,
                 "jobs": [_job(name) for name in (*JOBS.values(), "db_backup")]},
                {"name": "__repository__", "schedules": weather, "jobs": [_job("forecast_job")],
                 "location": {"name": "kortravelweather_dagster.definitions"}},
            ],
        }}
    elif "OpsRunSeconds" in query or "OpsLastRuns" in query:
        run = {"runId": RUN, "status": "SUCCESS", "creationTime": 0.0,
               "startTime": 0.0, "endTime": 60.0, "allPools": []}
        data = {f"r{i}": {"results": [run]} for i in range(20)}
    else:
        data = {}
    return {"data": data}


@pytest.fixture
def app(engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    monkeypatch.setattr(OpsRest, "raw_gql", _dagster)
    return create_app()


async def _get(app: FastAPI, path: str, headers: dict[str, str] = ADMIN) -> httpx.Response:
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 40000))
    async with httpx.AsyncClient(transport=transport, base_url="http://geo") as http:
        return await http.get(f"/v1/ops/collections{path}", headers=headers)


def _sample(run_id: str, *, started: datetime, finished: bool = True) -> LoadSample:
    return LoadSample(
        run_id=run_id, job_name="db_backup", started_at=started, finished=finished,
        samples=4, cpu_seconds=1.5, peak_rss_bytes=200_000_000, read_bytes=0, write_bytes=0,
        db_active_seconds=0, db_lock_seconds=0, db_read_bytes=0, db_wal_bytes=0,
        now_cpu_cores=0, now_rss_bytes=0, now_read_per_second=0, now_write_per_second=0,
        now_db_sessions=0, now_db_active=0, now_db_waiting=0,
    )


async def _save(engine: AsyncEngine, *samples: LoadSample) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(lambda sync: save_samples(sync, COLLECTION_LOAD_TABLES, samples))


async def test_screen_reads_every_schedule_and_changes_nothing(
    app: FastAPI, engine: AsyncEngine
) -> None:
    await _save(engine, _sample(RUN, started=datetime.now(UTC) - timedelta(minutes=2)))
    response = await _get(app, "")
    assert response.status_code == 200, response.text
    items = {item["schedule"]: item for item in response.json()["data"]["items"]}
    assert items.keys() == JOBS.keys()
    for item in items.values():
        assert item["edit"]["locked_reason"] == "운영 작업" and item["allowed_actions"] == []
    assert [items[name]["enabled"] for name in JOBS] == [True, False, True]
    backup = items["scheduled_backup"]
    assert backup["last_load"]["peak_rss_bytes"] == 200_000_000
    assert backup["next_run_at"] and backup["last_run"]["run_id"] == RUN
    assert backup["crowded_runs"] is None  # 백업할 때를 미리 알 수 없어 겹침을 세지 않는다.

    detail = (await _get(app, "/scheduled_backup")).json()["data"]
    assert detail["loads"][0]["run_id"] == RUN and detail["changes"] == []
    rows = (await _get(app, "/timeline")).json()["data"]["rows"]
    assert {(row["app"], row["own"]) for row in rows} == {("주소", True), ("날씨", False)}
    preview = (await _get(app, "/scheduled_backup/preview?cron=0+3+*+*+*")).json()["data"]
    assert [issue["code"] for issue in preview["blockers"]] == ["SCHEDULE_LOCKED"]
    assert (await _get(app, "/missing")).status_code == 404

    # 동작을 붙이지 않았으므로 주기 변경 요청은 모르는 동작이다.
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 40000))
    async with httpx.AsyncClient(transport=transport, base_url="http://geo") as http:
        change = await http.post(
            "/v1/ops/actions",
            headers={**ADMIN, "Idempotency-Key": "0b0e8a5e-3b0c-4b8e-9d57-1f1f6f1b7a11"},
            json={"action": "schedule.set_cron", "reason": "시험",
                  "target": {"kind": "schedule", "id": "scheduled_backup"},
                  "params": {"cron": "0 3 * * *", "expected_revision": 0,
                             "expected_cron": "*/15 * * * *"}},
        )
    assert change.status_code in (404, 422), change.text
    async with engine.connect() as conn:
        count = await conn.scalar(text("SELECT count(*) FROM ops.dagster_schedule_settings"))
    assert count == 0
    await app.state.ops_engine.dispose()


async def test_screen_needs_a_role_and_hides_server_totals_from_viewers(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kortravelcommon.ops.collection_console import CollectionConsole
    from kortravelcommon.ops.models import OpsLiveServer

    async def server(_self: CollectionConsole) -> OpsLiveServer:
        return OpsLiveServer(cpu_pct=12, cpu_count=8, mem_used_bytes=1, mem_total_bytes=2,
                             io_wait_pct=None)

    async def no_runs(_graphql: Any) -> list[Any]:
        return []

    monkeypatch.setattr(CollectionConsole, "_live_server", server)
    monkeypatch.setattr("kortravelcommon.ops.collection_console.read_active_runs", no_runs)
    for path in ("", "/live", "/timeline", "/scheduled_backup"):
        assert (await _get(app, path, {})).status_code == 403
        assert (await _get(app, path, VIEWER)).status_code == 200
    assert (await _get(app, "/live", VIEWER)).json()["data"]["server"] is None
    assert (await _get(app, "/live")).json()["data"]["server"]["cpu_count"] == 8
    await app.state.ops_engine.dispose()


async def test_old_loads_are_purged(engine: AsyncEngine) -> None:
    now = datetime.now(UTC)
    await _save(
        engine, _sample(RUN, started=now), _sample("old", started=now - timedelta(days=91))
    )
    client = AsyncAddressClient(engine=engine, settings=settings_mod.get_settings())
    assert await client.purge_collection_loads() == 1
    async with engine.connect() as conn:
        left = (await conn.execute(text("SELECT run_id FROM ops.collection_run_load"))).scalars()
        assert left.all() == [RUN]


async def _shape(conn: AsyncConnection, schema: str) -> list[Any]:
    columns = await conn.execute(
        text(
            "SELECT table_name, column_name, data_type, character_maximum_length, is_nullable, "
            "column_default FROM information_schema.columns "
            "WHERE table_schema = :schema AND table_name = ANY(:tables) ORDER BY 1, 2"
        ),
        {"schema": schema, "tables": list(TABLES)},
    )
    constraints = await conn.execute(
        text(
            "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE connamespace = to_regnamespace(:schema) AND contype IN ('c', 'p') "
            "AND conrelid::regclass::text LIKE ANY(:names) ORDER BY 1"
        ),
        {"schema": schema, "names": [f"%{table}" for table in TABLES]},
    )
    indexes = await conn.execute(
        text(
            "SELECT indexname, replace(indexdef, :schema || '.', '') FROM pg_indexes "
            "WHERE schemaname = :schema AND tablename = ANY(:tables) ORDER BY 1"
        ),
        {"schema": schema, "tables": list(TABLES)},
    )
    return [tuple(row) for row in (*columns, *constraints, *indexes)]


async def test_init_db_migration_and_common_make_the_same_tables(engine: AsyncEngine) -> None:
    path = Path(__file__).parents[2] / "alembic/versions/0044_collection_screen.py"
    spec = importlib.util.spec_from_file_location("collection_screen", path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    metadata = MetaData()
    schedule_settings_table(metadata, schema="ktg_shape")
    collection_load_tables(metadata, schema="ktg_shape")
    async with engine.connect() as conn:  # commit하지 않아 되돌아간다
        fresh = await _shape(conn, "ops")
        await conn.execute(text("CREATE SCHEMA ktg_shape"))
        await conn.run_sync(metadata.create_all)
        assert await _shape(conn, "ktg_shape") == fresh
        for statement in (*migration.DOWNGRADE_SQL, *migration.UPGRADE_SQL):
            await conn.execute(text(statement))
        assert await _shape(conn, "ops") == fresh
        await conn.rollback()
