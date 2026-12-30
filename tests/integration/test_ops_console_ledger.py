"""공용 운영 콘솔 원장·저장 표를 실제 PostgreSQL에서 geo 엔진(psycopg)으로 확인한다(T-329, opt-in).

common P0 시험은 asyncpg로 돌았다. geo는 SQLAlchemy async + psycopg라서, 얼린 DDL(0033)과
common 런타임 도우미(`emit_event`·`read_live_cursor`·`purge_ledger`·`ActionStore`)가 이 드라이버
조합에서 그대로 도는지(`%`가 든 plpgsql 본문, `CAST(:x AS jsonb)` 바인드, deferred trigger)를 본다.

``ktgctl init-db`` + ``alembic stamp head``로 만든 disposable DB가 필요하다::

    KTG_TEST_PG_DSN=postgresql+psycopg://<user>:<pw>@127.0.0.1:<port>/kor_travel_geo_test \
        pytest tests/integration/test_ops_console_ledger.py
"""

from __future__ import annotations

import os
import uuid
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from kortravelcommon.ops.action_store import ActionStore
from kortravelcommon.ops.events import LedgerConfig, emit_event, purge_ledger, read_live_cursor
from sqlalchemy import text

from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.ops_console import OPS_CONSOLE_NAMESPACE, OPS_CONSOLE_SCHEMA
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

pytestmark = pytest.mark.asyncio

_CFG = LedgerConfig(namespace_key=OPS_CONSOLE_NAMESPACE, schema=OPS_CONSOLE_SCHEMA)


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostgreSQL scratch DB")
    eng = make_async_engine(Settings(pg_dsn=dsn))
    try:
        await require_disposable_database(eng)
        yield eng
    finally:
        await eng.dispose()


async def _events(engine: AsyncEngine, key: str) -> list[tuple[int, str, dict[str, object]]]:
    async with engine.connect() as conn:
        rows = await conn.execute(
            text("SELECT seq, kind, data FROM ops.ops_event WHERE key = :k ORDER BY seq"),
            {"k": key},
        )
        return [(int(r[0]), str(r[1]), dict(r[2])) for r in rows]


async def test_emit_lands_at_commit_with_seq_and_rollback_leaves_nothing(
    engine: AsyncEngine,
) -> None:
    key = f"t329-{uuid.uuid4().hex}"
    async with engine.begin() as conn:
        before = int(await read_live_cursor(conn, OPS_CONSOLE_SCHEMA))
        await emit_event(conn, OPS_CONSOLE_SCHEMA, topic="x.geo.test", key=key, kind="a",
                         data={"n": 1, "serviceKey": "abc"})
        await emit_event(conn, OPS_CONSOLE_SCHEMA, topic="x.geo.test", key=key, kind="b",
                         data={"n": 2})
        # commit 전에는 원장에 없다(pending → commit 직전 deferred trigger가 옮긴다).
        assert await _events_in(conn, key) == 0
    rows = await _events(engine, key)
    assert [kind for _, kind, _ in rows] == ["a", "b"]
    assert rows[0][0] > before and rows[1][0] > rows[0][0]
    assert rows[0][2] == {"n": 1, "serviceKey": "[REDACTED]"}  # 저장 전 가림
    async with engine.connect() as conn:
        assert int(await read_live_cursor(conn, OPS_CONSOLE_SCHEMA)) >= rows[1][0]
        pending = await conn.scalar(text("SELECT count(*) FROM ops.ops_event_pending"))
        assert pending == 0

    rolled = f"t329-{uuid.uuid4().hex}"
    async with engine.connect() as conn:
        trans = await conn.begin()
        await emit_event(conn, OPS_CONSOLE_SCHEMA, topic="x.geo.test", key=rolled, kind="a",
                         data={})
        await trans.rollback()
    assert await _events(engine, rolled) == []


async def _events_in(conn: AsyncConnection, key: str) -> int:
    value = await conn.scalar(text("SELECT count(*) FROM ops.ops_event WHERE key = :k"), {"k": key})
    return int(value or 0)


async def test_dedupe_key_absorbs_replays(engine: AsyncEngine) -> None:
    key = f"t329-{uuid.uuid4().hex}"
    for _ in range(2):
        async with engine.begin() as conn:
            await emit_event(conn, OPS_CONSOLE_SCHEMA, topic="x.geo.test", key=key, kind="a",
                             data={}, dedupe_key=f"dedupe:{key}")
    assert len(await _events(engine, key)) == 1


async def test_action_store_roundtrip_and_audit_guard(engine: AsyncEngine) -> None:
    store = ActionStore(engine, _CFG, fingerprint_key=b"k" * 32)
    actor = f"t329-{uuid.uuid4().hex[:8]}"
    action_id = str(uuid.uuid4())
    body = {"action": "failure.ack", "target": {"kind": "signature", "id": "v1:abc"},
            "reason": None, "confirm_text": None, "params": {"memo": "token=secret"},
            "dry_run": False}
    begun = await store.begin(
        actor=actor, actor_name="sample-admin", action_id=action_id, body=body, tier=0,
    )
    assert begun.kind == "new" and begun.token is not None
    # 처리 도중 프로세스가 끊겨도 접수 시점의 이름을 읽을 수 있어야 한다.
    pending = await store.get(actor, action_id)
    assert pending is not None and pending.state == "in_progress"
    assert pending.actor_name == "sample-admin"
    record = await store.complete(actor=actor, action_id=action_id, token=begun.token,
                                  result="accepted", http_status=200)
    assert record is not None and record.result == "accepted"
    assert record.params == {"memo": "token=[REDACTED]"}
    replay = await store.begin(actor=actor, action_id=action_id, body=body, tier=0)
    assert replay.kind == "replay"
    assert replay.record is not None and replay.record.actor_name == "sample-admin"
    # 원장 action 이벤트가 같은 transaction에서 났다.
    assert [k for _, k, _ in await _events(engine, f"{actor}:{action_id}")] == ["action.accepted"]
    # 감사 행의 감사 열은 바꾸지 못한다(guard trigger: 허용되지 않는 상태 전이).
    with pytest.raises(Exception, match="허용되지 않는 상태 전이"):
        async with engine.begin() as conn:
            await conn.execute(
                text("UPDATE ops.ops_action SET state = 'in_progress' "
                     "WHERE actor = :a AND action_id = CAST(:i AS uuid)"),
                {"a": actor, "i": action_id},
            )


async def test_purge_ledger_keeps_recent_rows(engine: AsyncEngine) -> None:
    key = f"t329-{uuid.uuid4().hex}"
    async with engine.begin() as conn:
        await emit_event(conn, OPS_CONSOLE_SCHEMA, topic="x.geo.test", key=key, kind="a",
                         data={})
    purged, _ = await purge_ledger(engine, OPS_CONSOLE_SCHEMA, keep=timedelta(hours=24))
    rows = await _events(engine, key)
    assert len(rows) == 1 and rows[0][0] > purged


async def test_reset_after_restore_rotates_ledger_reseeds_and_revokes(engine: AsyncEngine) -> None:
    from kortravelgeo.infra.ops_console import reset_ops_console_after_restore

    async with engine.connect() as conn:
        before = await conn.scalar(text("SELECT ledger_id FROM ops.ops_event_watermark"))
    # partial restore가 singleton 데이터를 건너뛰고 role-neutral 복원이 REVOKE를 버린 상태.
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM ops.ops_event_watermark"))
        await conn.execute(text("DELETE FROM ops.ops_bridge_state"))
        await conn.execute(text(
            "GRANT EXECUTE ON FUNCTION "
            "ops.emit_event(text, text, text, jsonb, text, text) TO PUBLIC"
        ))
    try:
        assert await reset_ops_console_after_restore(engine) is True
        async with engine.connect() as conn:
            row = (await conn.execute(text(
                "SELECT ledger_id, purged_through, "
                "(SELECT COALESCE(max(seq), 0) FROM ops.ops_event) FROM ops.ops_event_watermark"
            ))).one()
            bridge = await conn.scalar(text("SELECT count(*) FROM ops.ops_bridge_state"))
            public_exec = await conn.scalar(text(
                "SELECT has_function_privilege('public', "
                "'ops.emit_event(text, text, text, jsonb, text, text)', 'EXECUTE')"
            ))
        assert row[0] != before
        assert row[1] == row[2]  # 남은 원장의 최대 seq부터 — 옛 번호를 다시 내주지 않는다
        assert bridge == 1
        assert public_exec is False
        # 이미 있는 행에도 ledger_id는 다시 바뀐다.
        await reset_ops_console_after_restore(engine)
        async with engine.connect() as conn:
            again = await conn.scalar(text("SELECT ledger_id FROM ops.ops_event_watermark"))
        assert again != row[0]
    finally:
        async with engine.begin() as conn:
            await conn.execute(text(
                "INSERT INTO ops.ops_bridge_state (id) VALUES (1) ON CONFLICT (id) DO NOTHING"
            ))
