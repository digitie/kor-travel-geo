"""운영 REST·WebSocket이 Manager의 비소유 LOGIN으로 동작하는지 PostgreSQL에서 확인한다."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import uuid
from typing import TYPE_CHECKING

import httpx
import pytest
from anyio.from_thread import start_blocking_portal
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine
from starlette.testclient import TestClient

import kortravelgeo.settings as settings_mod
from kortravelgeo.api.app import create_app
from kortravelgeo.exceptions import InvalidInputError
from kortravelgeo.infra.backup import check_in_place_ops_revision
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.ops_console import (
    grant_ops_console_runtime,
    reset_ops_console_after_restore,
)
from kortravelgeo.infra.ops_console_runtime_sql import RUNTIME_ROLE
from tests.integration._backup_roundtrip import (
    drop_database,
    make_backup,
    missing_requirement,
    restore_into_new_database,
    roundtrip_settings,
)
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from sqlalchemy.ext.asyncio import AsyncEngine


@pytest.fixture
async def owner(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncEngine]:
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostgreSQL database")
    monkeypatch.setenv("KTG_PG_DSN", dsn)
    monkeypatch.setenv("KTG_GEOIP_GATE_MODE", "off")
    monkeypatch.setenv("KTG_ADMIN_TRUSTED_PROXY_CIDRS", "127.0.0.1/32")
    monkeypatch.setenv("KT_OPS_LIVE_ALLOWED_ORIGINS", "https://geo.test")
    monkeypatch.setenv("KTG_OPS_PG_DSN", "")
    monkeypatch.setattr(settings_mod, "_settings", None)
    owner = make_async_engine(settings_mod.Settings())
    await require_disposable_database(owner)
    password = uuid.uuid4().hex
    async with owner.begin() as conn:
        exists = await conn.scalar(
            text("SELECT EXISTS (SELECT FROM pg_roles WHERE rolname = :r)"), {"r": RUNTIME_ROLE}
        )
        assert not exists, "the integration database must use an isolated PostgreSQL instance"
        await conn.execute(text(f"CREATE ROLE \"{RUNTIME_ROLE}\" LOGIN PASSWORD '{password}'"))
    try:
        # Alembic's fileConfig must stay in its own process so it cannot disable test loggers.
        # CI stamps head on fresh init. Exercise the real upgrade after role creation.
        for verb, revision in (("downgrade", "0036_ops_action_requery"), ("upgrade", "head")):
            await asyncio.to_thread(
                subprocess.run, [sys.executable, "-m", "alembic", verb, revision], check=True
            )
        runtime_dsn = make_url(dsn).set(username=RUNTIME_ROLE, password=password)
        monkeypatch.setenv("KTG_OPS_PG_DSN", runtime_dsn.render_as_string(hide_password=False))
        monkeypatch.setattr(settings_mod, "_settings", None)
        yield owner
    finally:
        async with owner.begin() as conn:
            await conn.execute(text(f'DROP OWNED BY "{RUNTIME_ROLE}"'))
            await conn.execute(text(f'DROP ROLE "{RUNTIME_ROLE}"'))
        await owner.dispose()


@pytest.mark.asyncio
async def test_ops_rest_and_live_use_runtime_role(owner: AsyncEngine) -> None:
    app = create_app()
    engine: AsyncEngine = app.state.ops_engine
    signature = f"v1:{uuid.uuid4().hex[:12]}"
    key = str(uuid.uuid4())
    async with owner.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO ops.ops_failure_signature (signature, components, job_keys, "
                "first_seen_at, last_seen_at, count_total, last_run_id, state) "
                "VALUES (:s, '{}', ARRAY['test-job'], now(), now(), 1, :s, 'open')"
            ),
            {"s": signature},
        )
    headers = {"X-KTG-Actor": "runtime-test", "X-KTG-Roles": "destructive_admin"}
    try:
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT current_user")) == RUNTIME_ROLE
        await engine.dispose()  # TestClient creates a different loop.

        def exercise() -> None:
            with start_blocking_portal() as portal:
                client = TestClient(app, client=("127.0.0.1", 40000))
                client.portal = portal
                portal.call(app.state.ops_live.start)
                try:
                    assert client.get("/v1/ops/datasets", headers=headers).status_code == 200
                    body = {
                        "action": "failure.ack",
                        "target": {"kind": "failure_signature", "id": signature},
                    }
                    cursor = client.get("/v1/ops/failures", headers=headers).json()["meta"][
                        "live_cursor"
                    ]
                    ticket = client.post(
                        "/v1/ops/live/ticket", headers={**headers, "origin": "https://geo.test"}
                    )
                    assert ticket.status_code == 200, ticket.text
                    with client.websocket_connect(
                        "/v1/ops/live",
                        headers={"origin": "https://geo.test"},
                        subprotocols=["kt-ops-live.v1", ticket.json()["data"]["ticket"]],
                    ) as ws:
                        assert ws.receive_json()["type"] == "hello"
                        ws.send_json(
                            {
                                "type": "subscribe",
                                "id": "1",
                                "subs": [
                                    {
                                        "sub_id": "fail",
                                        "topic": "failure.signature",
                                        "since": cursor,
                                    }
                                ],
                            }
                        )
                        assert ws.receive_json()["type"] == "subscribed"
                        reply = client.post(
                            "/v1/ops/actions",
                            json=body,
                            headers={**headers, "Idempotency-Key": key},
                        )
                        assert reply.status_code == 200, reply.text
                        assert reply.json()["data"]["result"] == "accepted"
                        event = ws.receive_json()
                        assert event["type"] == "event" and event["key"] == signature
                        assert event["kind"] == "signature.ack"
                    assert client.get(f"/v1/ops/actions/{key}", headers=headers).status_code == 200
                finally:
                    client.close()
                    portal.call(app.state.ops_live.stop)
                    portal.call(engine.dispose)

        await asyncio.to_thread(exercise)
        async with owner.connect() as conn:
            assert (
                await conn.scalar(
                    text("SELECT count(*) FROM ops.ops_event WHERE key = :s"), {"s": signature}
                )
                == 1
            )
        forbidden = (
            ("UPDATE ops.ops_event SET kind = 'probe' WHERE key = :value", signature),
            ("DELETE FROM ops.ops_action WHERE action_id = CAST(:value AS uuid)", key),
            ("INSERT INTO ops.ops_action (state, result) VALUES ('done', 'accepted')", None),
            ("TRUNCATE ops.ops_action", None),
            ("SELECT ops.ops_event_advance_watermark(interval '24h')", None),
        )
        for sql, value in forbidden:
            with pytest.raises(DBAPIError) as error:
                async with engine.begin() as conn:
                    await conn.execute(text(sql), {"value": value})
            assert getattr(error.value.orig, "sqlstate", None) == "42501"
    finally:
        await engine.dispose()
        async with owner.begin() as conn:
            await conn.execute(
                text("DELETE FROM ops.ops_failure_signature WHERE signature = :s"), {"s": signature}
            )


@pytest.mark.asyncio
async def test_ops_log_runtime_columns(owner: AsyncEngine) -> None:
    """0037 이후 ops-runtime-grants를 적용한 비소유 역할로 실제 로그·검색·타임라인을 읽는다."""
    await grant_ops_console_runtime(owner)
    app = create_app()
    engine: AsyncEngine = app.state.ops_engine
    rid = str(uuid.uuid4())
    headers = {"X-KTG-Actor": "runtime-logs", "X-KTG-Roles": "rebuild_operator"}
    async with owner.begin() as conn:
        await conn.execute(text(
            "INSERT INTO ops.ops_request_log (request_log_id, request_id, at, method, route, "
            "status, duration_ms) VALUES (:id, :rid, now() - interval '1 minute', "
            "'GET', '/v2/search', 200, 12)"
        ), {"id": "r_" + uuid.uuid4().hex, "rid": rid})
    try:
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT current_user")) == RUNTIME_ROLE
            for table, column in (("ops_log", "detail"), ("ops_call_log", "url"),
                                  ("ops_request_log", "client")):
                assert not await conn.scalar(
                    text("SELECT has_column_privilege(:t, :c, 'SELECT')"),
                    {"t": "ops." + table, "c": column},
                )
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 40000))
        async with httpx.AsyncClient(
            transport=transport, base_url="http://geo", headers=headers
        ) as client:
            assert (await client.get("/v1/ops/logs")).status_code == 200
            system = (await client.get("/v1/ops/logs", params={"source": "system"})).json()
            assert system["meta"]["live_cursor"].isdigit() and system["meta"]["ledger_id"]
            assert system["data"]["first_cursor"] != system["meta"]["live_cursor"]
            page = await client.get("/v1/ops/logs", params={"q": rid, "source": "request"})
            assert "total" not in page.json()["meta"]["page"]
            assert "counts" not in page.json()["data"]
            cursor = page.json()["data"]["first_cursor"]
            again = await client.get(
                "/v1/ops/logs", params={"q": rid, "source": "request", "cursor": cursor}
            )
            assert again.json()["data"] == page.json()["data"]
            assert page.json()["data"]["items"][0]["request_id"] == rid
            timeline = (await client.get(f"/v1/ops/timeline/{rid}")).json()["data"]
            assert timeline["http"]["duration_ms"] == 12
            assert timeline["items"][0]["ref"] == rid
            # 요청 시작 시각은 조회 전이지만 응답이 끝난 뒤에야 기록되는 표본이다.
            async with owner.begin() as conn:
                await conn.execute(text(
                    "INSERT INTO ops.ops_request_log (request_log_id, request_id, at, method, "
                    "route, status, duration_ms) VALUES (:id, :rid, now() - interval '30 seconds', "
                    "'GET', '/v2/search', 200, 1000)"
                ), {"id": "r_" + uuid.uuid4().hex, "rid": rid})
            replay = await client.get(
                "/v1/ops/logs", params={"q": rid, "source": "request", "cursor": cursor}
            )
            assert replay.json()["data"] == page.json()["data"]
            fresh = await client.get("/v1/ops/logs", params={"q": rid, "source": "request"})
            assert len(fresh.json()["data"]["items"]) == 2
    finally:
        await engine.dispose()
        async with owner.begin() as conn:
            await conn.execute(
                text("DELETE FROM ops.ops_request_log WHERE request_id = :rid"), {"rid": rid}
            )


@pytest.mark.asyncio
async def test_ops_restore_reinstates_runtime_acl(owner: AsyncEngine) -> None:
    async with owner.begin() as conn:
        await conn.execute(text(f'REVOKE SELECT ON ops.ops_event FROM "{RUNTIME_ROLE}"'))
    assert await reset_ops_console_after_restore(owner)
    async with owner.connect() as conn:
        assert await conn.scalar(
            text("SELECT has_table_privilege(:r, 'ops.ops_event', 'SELECT')"),
            {"r": RUNTIME_ROLE},
        )


async def _alembic(verb: str, revision: str) -> None:
    await asyncio.to_thread(
        subprocess.run, [sys.executable, "-m", "alembic", verb, revision], check=True
    )


@pytest.mark.asyncio
async def test_backup_older_than_the_collection_tables_restores_with_this_image(
    owner: AsyncEngine, tmp_path: Path
) -> None:
    """0044 표가 없는 백업도 새 DB에 복원하고 head까지 올린 뒤 권한을 준다."""
    reason = missing_requirement()
    if reason:
        pytest.skip(reason)
    dsn = os.environ["KTG_TEST_PG_DSN"]
    settings = roundtrip_settings(dsn, tmp_path)
    target = "ktg_restore_older_revision"
    key = f"older-{uuid.uuid4().hex}"
    async with owner.begin() as conn:
        await conn.execute(
            text("SELECT ops.emit_event('x.geo.test', :key, 'probe', '{}'::jsonb)"), {"key": key}
        )
    await owner.dispose()
    await _alembic("downgrade", "0039_ops_action_resolution")
    try:
        async with owner.connect() as conn:
            assert await conn.scalar(text("SELECT to_regclass('ops.collection_run_load')")) is None
        artifact_id = await make_backup(owner, settings)
    finally:
        await owner.dispose()
        await _alembic("upgrade", "head")
    try:
        await restore_into_new_database(
            owner, settings, artifact_id=artifact_id, target_database=target
        )
        restored = create_async_engine(
            make_url(dsn).set(database=target).render_as_string(hide_password=False)
        )
        revision = text("SELECT version_num FROM public.alembic_version")
        try:
            async with owner.connect() as source, restored.connect() as conn:
                assert await conn.scalar(revision) == await source.scalar(revision)
                assert await conn.scalar(
                    text("SELECT count(*) FROM ops.ops_event WHERE key = :key"), {"key": key}
                ) == 1
                allowed = (await conn.execute(
                    text(
                        "SELECT has_table_privilege(:r, 'ops.collection_run_load', 'SELECT'), "
                        "has_table_privilege(:r, 'ops.ops_event', 'SELECT'), "
                        "has_column_privilege(:r, 'ops.ops_action', 'effect', 'INSERT')"
                    ),
                    {"r": RUNTIME_ROLE},
                )).one()
                assert tuple(allowed) == (True, True, True)
        finally:
            await restored.dispose()
    finally:
        await drop_database(dsn, target)


@pytest.mark.asyncio
async def test_in_place_restore_requires_matching_revision(
    owner: AsyncEngine, tmp_path: Path
) -> None:
    url = owner.url
    env = dict(os.environ, PGPASSWORD=url.password or "")

    def dump(path: Path) -> None:
        subprocess.run(
            [
                "pg_dump",
                "-h",
                url.host or "localhost",
                "-p",
                str(url.port or 5432),
                "-U",
                url.username or "postgres",
                "-d",
                url.database or "postgres",
                "-Fd",
                "-t",
                "public.alembic_version",
                "-f",
                str(path),
            ],
            env=env,
            check=True,
            capture_output=True,
        )

    current = tmp_path / "current"
    await asyncio.to_thread(dump, current)
    await check_in_place_ops_revision(owner, current)
    previous = tmp_path / "previous"
    async with owner.connect() as conn:
        original_rev = await conn.scalar(text("SELECT version_num FROM public.alembic_version"))
    async with owner.begin() as conn:
        await conn.execute(
            text("UPDATE public.alembic_version SET version_num = '0036_ops_action_requery'")
        )
    try:
        await asyncio.to_thread(dump, previous)
    finally:
        async with owner.begin() as conn:
            await conn.execute(
                text("UPDATE public.alembic_version SET version_num = :revision"),
                {"revision": original_rev},
            )
    with pytest.raises(InvalidInputError, match="must match the current Alembic revision"):
        await check_in_place_ops_revision(owner, previous)


@pytest.mark.asyncio
async def test_ops_calls_runtime_columns(owner: AsyncEngine) -> None:
    """실제 런타임 역할에서 허용 열로만 집계하고 동시각 요청 표본을 순서대로 조회한다."""
    await grant_ops_console_runtime(owner)
    app = create_app()
    engine: AsyncEngine = app.state.ops_engine
    rid = str(uuid.uuid4())
    target = f"probe-{uuid.uuid4().hex}"
    headers = {"X-KTG-Actor": "runtime-calls", "X-KTG-Roles": "rebuild_operator"}
    async with owner.begin() as conn:
        await conn.execute(
            text("""
                INSERT INTO ops.ops_call_log
                    (call_id, request_id, target, direction, started_at, ended_at, method,
                     url, status, duration_ms, error_class)
                SELECT CAST(:rid AS text) || CAST(n AS text), :rid,
                       CASE WHEN n = 9 THEN 'https://hidden.invalid/history' ELSE :target END,
                       direction, now() + shift, now() + shift,
                       'GET', 'https://hidden.invalid/', status, n * 10, error_class
                FROM (VALUES
                    (1, 'outbound', interval '-1 minute', 200, NULL),
                    (2, 'outbound', interval '-1 minute', 404, NULL),
                    (3, 'outbound', interval '-1 minute', 503, NULL),
                    (4, 'outbound', interval '-1 minute', NULL, 'TimeoutError'),
                    (5, 'outbound', interval '-1 minute', 200, 'ReadError'),
                    (6, 'outbound', interval '-25 hours', 503, NULL),
                    (7, 'outbound', interval '1 hour', 503, NULL),
                    (8, 'inbound', interval '-1 minute', 503, NULL),
                    (9, 'outbound', interval '-1 minute', 200, NULL)
                ) AS sample(n, direction, shift, status, error_class)
            """),
            {"rid": rid, "target": target},
        )
        await conn.execute(
            text("""
                INSERT INTO ops.ops_request_log
                    (request_log_id, request_id, at, method, route, status, duration_ms,
                     actor, client, bytes_out)
                SELECT CAST(:rid AS text) || CAST(n AS text), :rid, now(),
                       'GET', CASE WHEN n = 2 THEN 'https://hidden.invalid/history'
                                   ELSE '/v2/search?key=hidden' END,
                       503, 10, 'hidden', 'hidden', 100
                FROM generate_series(1, 2) AS ids(n)
            """),
            {"rid": rid},
        )
    try:
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT current_user")) == RUNTIME_ROLE
            for table, columns in (
                ("ops_call_log", ("url", "operation", "result_code", "bytes_in")),
                ("ops_request_log", ("actor", "client", "bytes_out")),
            ):
                for column in columns:
                    assert not await conn.scalar(
                        text("SELECT has_column_privilege(:t, :c, 'SELECT')"),
                        {"t": "ops." + table, "c": column},
                    )
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 40000))
        async with httpx.AsyncClient(
            transport=transport, base_url="http://geo", headers=headers
        ) as client:
            outbound = await client.get("/v1/ops/calls/outbound")
            assert outbound.status_code == 200 and "hidden.invalid" not in outbound.text
            rows = outbound.json()["data"]["targets"]
            (stats,) = [row for row in rows if row["target"] == target]
            assert (stats["calls"], stats["errors"], stats["p95_ms"]) == (5, 3, 48)
            assert "error_class" not in stats and "url" not in stats
            assert any(row["target"] == "unknown" for row in rows)
            timeline = await client.get(f"/v1/ops/timeline/{rid}")
            assert timeline.status_code == 200 and "hidden" not in timeline.text
            assert "ReadError" not in timeline.text
            items = timeline.json()["data"]["items"]
            calls = {row["ref"]: row for row in items if row["kind"] == "call"}
            assert calls[rid + "1"]["level"] == "INFO"
            assert calls[rid + "2"]["level"] == "WARNING"
            assert calls[rid + "5"]["level"] == "ERROR"
            assert calls[rid + "5"]["summary"] == f"GET {target} 200 (50ms)"
            assert calls[rid + "9"]["summary"] == "GET unknown 200 (90ms)"
            assert any(row["summary"] == "GET — 503 (10ms)" for row in items)
            params = {"page_size": "1", "request_id": rid, "method": "get", "min_status": "500"}
            for n in ("2", "1"):
                inbound = await client.get("/v1/ops/calls/inbound", params=params)
                assert inbound.status_code == 200 and "hidden" not in inbound.text
                (item,) = inbound.json()["data"]["items"]
                assert item["request_log_id"] == rid + n
                assert item["route"] == ("—" if n == "2" else "/v2/search")
                assert not {"actor", "client", "bytes_out"}.intersection(item)
                cursor = inbound.json()["meta"]["page"]["next_cursor"]
                if n == "2":
                    assert cursor
                    params["cursor"] = cursor
                else:
                    assert cursor is None
    finally:
        await engine.dispose()
        async with owner.begin() as conn:
            await conn.execute(
                text("DELETE FROM ops.ops_request_log WHERE request_id = :rid"), {"rid": rid}
            )
            await conn.execute(
                text("DELETE FROM ops.ops_call_log WHERE request_id = :rid"), {"rid": rid}
            )


@pytest.mark.asyncio
async def test_collection_screen_runtime_access(
    owner: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """수집 화면은 실행 기록을 읽고 보는 중이라는 표시만 쓴다."""
    async def no_runs(_graphql: object) -> list[object]:
        return []

    monkeypatch.setattr("kortravelcommon.ops.collection_console.read_active_runs", no_runs)
    await grant_ops_console_runtime(owner)
    app = create_app()
    engine: AsyncEngine = app.state.ops_engine
    headers = {"X-KTG-Actor": "runtime-collections", "X-KTG-Roles": "source_file_viewer"}
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 40000))
    try:
        async with httpx.AsyncClient(
            transport=transport, base_url="http://geo", headers=headers
        ) as client:
            listed = await client.get("/v1/ops/collections")
            assert listed.status_code == 200 and len(listed.json()["data"]["items"]) == 3
            assert (await client.get("/v1/ops/collections/live")).status_code == 200
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT current_user")) == RUNTIME_ROLE
            assert await conn.scalar(
                text("SELECT until > now() FROM ops.collection_run_load_watch")
            )
            for table in ("dagster_schedule_settings", "collection_run_load"):
                assert not await conn.scalar(
                    text("SELECT has_table_privilege(:t, 'INSERT, UPDATE, DELETE')"),
                    {"t": "ops." + table},
                )
    finally:
        await engine.dispose()
        async with owner.begin() as conn:
            await conn.execute(text("DELETE FROM ops.collection_run_load_watch"))
