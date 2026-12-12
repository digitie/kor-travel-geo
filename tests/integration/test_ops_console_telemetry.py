"""운영 콘솔 요청 ID·요청 로그·system 로그·호출 로그·보존 삭제를 실제 PostgreSQL로
확인한다(T-329, opt-in).

``ktgctl init-db`` + ``alembic stamp head``로 만든 disposable DB가 필요하다::

    KTG_TEST_PG_DSN=postgresql+psycopg://<user>:<pw>@127.0.0.1:<port>/kor_travel_geo_test \
        pytest tests/integration/test_ops_console_telemetry.py
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import TYPE_CHECKING

import httpx
import pytest
from fastapi import FastAPI, Request
from sqlalchemy import text

from kortravelgeo.api.ops_console import install_ops_telemetry, purge_ops_tables
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.ops_calllog import call_log_client_kwargs
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from sqlalchemy.ext.asyncio import AsyncEngine

pytestmark = pytest.mark.asyncio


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


def _app(settings: Settings) -> tuple[FastAPI, object]:
    app = FastAPI()
    logger = logging.getLogger("kortravelgeo.test.ops")

    @app.get("/v1/ops-probe/{item}")
    async def probe(item: str, request: Request) -> dict[str, str]:
        request.state.actor = "actor-1"
        logger.warning("probe failed for item=%s serviceKey=abc", item)
        async with httpx.AsyncClient(
            **call_log_client_kwargs(
                "upstream", inner=httpx.MockTransport(lambda r: httpx.Response(204))
            )
        ) as client:
            await client.get("https://upstream.example/api?serviceKey=secret&x=1")
        return {"request_id": request.state.request_id}

    telemetry = install_ops_telemetry(app, settings)
    return app, telemetry


async def test_request_id_request_log_system_log_and_call_log(engine: AsyncEngine) -> None:
    settings = Settings(
        pg_dsn=os.environ["KTG_TEST_PG_DSN"], admin_trusted_proxy_cidrs=("127.0.0.1/32",)
    )
    app, telemetry = _app(settings)
    await telemetry.start()  # type: ignore[attr-defined]
    incoming = str(uuid.uuid4())
    try:
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 50000))
        async with httpx.AsyncClient(transport=transport, base_url="http://geo") as client:
            trusted = await client.post("/v1/ops-probe/a", headers={"X-Request-ID": incoming})
            # 신뢰 프록시가 아닌 peer의 X-Request-ID는 버리고 서버가 발급한다.
        untrusted_transport = httpx.ASGITransport(app=app, client=("10.9.9.9", 50000))
        async with httpx.AsyncClient(transport=untrusted_transport, base_url="http://geo") as c2:
            forged = await c2.get("/v1/ops-probe/b", headers={"X-Request-ID": incoming})
    finally:
        await telemetry.stop()  # type: ignore[attr-defined]
    assert trusted.status_code == 405  # POST는 없다 — 그래도 쓰기·오류라 표본에 든다
    assert trusted.headers["x-request-id"] == incoming
    assert forged.status_code == 200
    forged_id = forged.json()["request_id"]
    assert forged_id != incoming and forged.headers["x-request-id"] == forged_id

    async with engine.connect() as conn:
        req_rows = (await conn.execute(text(
            "SELECT request_id, method, route, status, actor FROM ops.ops_request_log "
            "WHERE request_id IN (:a, :b) ORDER BY at"), {"a": incoming, "b": forged_id})).all()
        log_row = (await conn.execute(text(
            "SELECT level, message, request_id, actor FROM ops.ops_log WHERE request_id = :b"),
            {"b": forged_id})).one()
        call_row = (await conn.execute(text(
            "SELECT target, status, url, request_id FROM ops.ops_call_log WHERE request_id = :b"),
            {"b": forged_id})).one()
        tail = await conn.scalar(text(
            "SELECT count(*) FROM ops.ops_event WHERE topic = 'log.tail' "
            "AND data->>'request_id' = :b"), {"b": forged_id})
    # 405(오류)는 표본에 반드시 든다. 200 GET은 10% 표본이라 단언하지 않는다.
    assert ("POST", 405) in {(r[1], r[3]) for r in req_rows}
    assert log_row[0] == "WARNING" and "serviceKey=[REDACTED]" in log_row[1]
    assert call_row[0] == "upstream" and call_row[1] == 204
    # query는 통째로 지운다(주소가 query에 실린다 — T-158).
    assert call_row[2] == "https://upstream.example/api?[REDACTED]"
    assert tail == 1


async def test_telemetry_restarts_on_a_second_lifespan(engine: AsyncEngine) -> None:
    settings = Settings(pg_dsn=os.environ["KTG_TEST_PG_DSN"])
    _, telemetry = _app(settings)
    for _ in range(2):
        await telemetry.start()  # type: ignore[attr-defined]
        await telemetry.stop()  # type: ignore[attr-defined]


async def test_purge_skips_in_progress_actions_and_keeps_going(engine: AsyncEngine) -> None:
    stuck, done = str(uuid.uuid4()), str(uuid.uuid4())
    async with engine.begin() as conn:
        await conn.execute(text("ALTER TABLE ops.ops_action DISABLE TRIGGER ops_action_guard"))
        for action_id, state in ((stuck, "in_progress"), (done, "done")):
            await conn.execute(text(
                "INSERT INTO ops.ops_action (actor, action_id, action, target_kind, target_id, "
                "tier, request_fingerprint, state, result, lease_until, attempt_token, created_at) "
                "VALUES ('t329', CAST(:i AS uuid), 'failure.ack', 'signature', 'v1:x', 0, 'fp', "
                ":s, CASE WHEN :s = 'done' THEN 'accepted' END, "
                "CASE WHEN :s = 'in_progress' THEN now() - interval '401 days' END, "
                "CASE WHEN :s = 'in_progress' THEN gen_random_uuid() END, "
                "now() - interval '402 days')"), {"i": action_id, "s": state})
        await conn.execute(text("ALTER TABLE ops.ops_action ENABLE TRIGGER ops_action_guard"))
    counts = await purge_ops_tables(engine)
    async with engine.connect() as conn:
        left = set((await conn.execute(text(
            "SELECT action_id::text FROM ops.ops_action WHERE action_id IN "
            "(CAST(:a AS uuid), CAST(:b AS uuid))"), {"a": stuck, "b": done})).scalars())
    assert left == {stuck}  # 완료 행만 지운다 — 진행 중 행이 묶음을 rollback시키지 않는다
    assert counts["ops.ops_action"] >= 1 and all(v >= 0 for v in counts.values())


async def test_purge_removes_only_expired_rows(engine: AsyncEngine) -> None:
    old_id, new_id = f"l_old_{uuid.uuid4().hex}", f"l_new_{uuid.uuid4().hex}"
    async with engine.begin() as conn:
        for log_id, age in ((old_id, "15 days"), (new_id, "1 day")):
            await conn.execute(text(
                "INSERT INTO ops.ops_log (log_id, at, level, logger, message) "
                "VALUES (:i, now() - CAST(:age AS interval), 'WARNING', 't', 'm')"),
                {"i": log_id, "age": age})
    counts = await purge_ops_tables(engine)
    async with engine.connect() as conn:
        left = set((await conn.execute(text(
            "SELECT log_id FROM ops.ops_log WHERE log_id IN (:a, :b)"),
            {"a": old_id, "b": new_id})).scalars())
    assert left == {new_id}
    assert counts["ops.ops_log"] >= 1
