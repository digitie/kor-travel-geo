"""운영 콘솔 실시간 채널 `WS /v1/ops/live`를 실제 PostgreSQL 원장으로 확인한다(T-329, opt-in).

geo `create_app()`에 붙은 common `build_live_router`가 geo 설정(`KTG_OPS_SECRET` 파생 ticket 키,
`KT_OPS_LIVE_ALLOWED_ORIGINS`)으로 도는지 — `Origin` 거절, ticket 1회 사용, hello의 `ledger_id`,
`since` 구독 뒤 commit된 원장 이벤트 수신 — 를 본다.

``ktgctl init-db`` + ``alembic stamp head``로 만든 disposable DB가 필요하다::

    KTG_TEST_PG_DSN=postgresql+psycopg://<user>:<pw>@127.0.0.1:<port>/kor_travel_geo_test \
        pytest tests/integration/test_ops_console_live.py
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import time
import uuid
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from fastapi import FastAPI
from kortravelcommon.ops.events import emit_event, read_live_cursor
from kortravelcommon.ops.ticket import issue_ticket
from sqlalchemy import text
from starlette.testclient import TestClient, WebSocketDenialResponse
from starlette.websockets import WebSocketDisconnect

import kortravelgeo.settings as settings_mod
from kortravelgeo.api.app import create_app
from kortravelgeo.api.ops_console import GEO_TOPIC_NAMES, derive_ops_key
from kortravelgeo.infra.engine import make_async_engine
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import Iterator

    from kortravelgeo.settings import Settings

ADMIN_ORIGIN = "https://geo-admin.test"


@pytest.fixture
def live_app(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Settings]]:
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostgreSQL scratch DB")
    monkeypatch.setenv("KTG_PG_DSN", dsn)
    monkeypatch.setenv("KTG_OPS_SECRET", "t329-live-secret-" + "x" * 32)
    # 대소문자·기본 포트·끝 슬래시는 브라우저 Origin 꼴로 맞춘다.
    monkeypatch.setenv("KT_OPS_LIVE_ALLOWED_ORIGINS", "https://GEO-Admin.test:443/")
    monkeypatch.setenv("KTG_GEOIP_GATE_MODE", "off")
    monkeypatch.setenv("KTG_ADMIN_TRUSTED_PROXY_CIDRS", "127.0.0.1/32")
    monkeypatch.setattr(settings_mod, "_settings", None)
    settings = settings_mod.get_settings()
    assert settings.ops_live_allowed_origins == (ADMIN_ORIGIN,)

    async def guard() -> None:
        engine = make_async_engine(settings)
        try:
            await require_disposable_database(engine)
        finally:
            await engine.dispose()

    asyncio.run(guard())
    client = TestClient(create_app())  # lifespan 없이 — live hub는 자기 작은 pool을 쓴다
    try:
        yield client, settings
    finally:
        client.close()
        monkeypatch.setattr(settings_mod, "_settings", None)


def _ticket(settings: Settings, *, origin: str = ADMIN_ORIGIN) -> str:
    return issue_ticket(
        derive_ops_key(settings, "live-ticket"),
        aud="geo-ops-live",
        sub="t329-admin",
        scopes=["ops:read", "ops:logs"],
        origin=origin,
    )


def _db(settings: Settings, coro: Any) -> Any:
    async def run() -> Any:
        engine = make_async_engine(settings)
        try:
            return await coro(engine)
        finally:
            await engine.dispose()

    return asyncio.run(run())


def _until(ws: Any, kind: str, deadline_s: float = 8.0) -> dict[str, Any]:
    end = time.monotonic() + deadline_s
    while time.monotonic() < end:
        frame = ws.receive_json()
        if frame.get("type") == kind:
            return dict(frame)
    raise AssertionError(f"no {kind} frame within {deadline_s}s")


def test_origin_outside_the_allowlist_is_refused_before_accept(
    live_app: tuple[TestClient, Settings],
) -> None:
    client, settings = live_app
    evil = "https://evil.test"
    with pytest.raises(WebSocketDenialResponse) as denied, client.websocket_connect(
        "/v1/ops/live",
        subprotocols=["kt-ops-live.v1", _ticket(settings, origin=evil)],
        headers={"origin": evil},
    ):
        pass
    assert denied.value.status_code == 403  # accept 전 HTTP 거절(인증 전 자원 소모 없음)


def test_ticket_is_single_use_and_events_arrive_after_since(
    live_app: tuple[TestClient, Settings],
) -> None:
    client, settings = live_app
    ticket = _ticket(settings)

    async def cursor(engine: Any) -> tuple[str, str]:
        async with engine.connect() as conn:
            live_cursor = await read_live_cursor(conn, "ops")
            ledger_id = await conn.scalar(
                text("SELECT ledger_id::text FROM ops.ops_event_watermark")
            )
        return live_cursor, str(ledger_id)

    live_cursor, ledger_id = _db(settings, cursor)
    key = f"t329-live-{uuid.uuid4().hex}"
    with client.websocket_connect(
        "/v1/ops/live", subprotocols=["kt-ops-live.v1", ticket], headers={"origin": ADMIN_ORIGIN}
    ) as ws:
        assert ws.accepted_subprotocol == "kt-ops-live.v1"  # ticket을 되돌리지 않는다
        hello = _until(ws, "hello")
        assert hello["ledger_id"] == ledger_id
        # geo가 내는 topic만 허용한다(ops:read·ops:logs scope 안).
        assert hello["topics_allowed"] == sorted(GEO_TOPIC_NAMES)
        ws.send_json({"type": "subscribe", "id": "s1",
                      "subs": [{"sub_id": "log#1", "topic": "log.tail", "since": live_cursor}]})
        assert _until(ws, "subscribed")["subs"][0]["sub_id"] == "log#1"

        async def emit(engine: Any) -> None:
            async with engine.begin() as conn:
                await emit_event(conn, "ops", topic="log.tail", key=key, kind="log.line",
                                 data={"log_id": key, "level": "WARNING", "message": "m"})

        _db(settings, emit)
        event = _until(ws, "event")
        assert event["topic"] == "log.tail" and event["key"] == key
        assert event["sub_ids"] == ["log#1"] and int(event["seq"]) > int(live_cursor)

    # 같은 ticket 재사용은 accept 뒤 4401로 닫힌다(nonce claim).
    with client.websocket_connect(
        "/v1/ops/live", subprotocols=["kt-ops-live.v1", ticket], headers={"origin": ADMIN_ORIGIN}
    ) as ws, pytest.raises(WebSocketDisconnect) as closed:
        ws.receive_json()
    assert closed.value.code == 4401


def _admin_http(client: TestClient, method: str, path: str, **kwargs: Any) -> httpx.Response:
    """신뢰 프록시(127.0.0.1)에서 관리자 헤더를 실은 요청."""

    async def run() -> httpx.Response:
        transport = httpx.ASGITransport(app=client.app, client=("127.0.0.1", 40000))
        async with httpx.AsyncClient(transport=transport, base_url="http://geo") as http:
            return await http.request(method, path, **kwargs)

    return asyncio.run(run())


_ADMIN = {"X-KTG-Actor": "admin", "X-KTG-Roles": "rebuild_operator"}


def test_capabilities_and_ticket_issue_for_an_admin(live_app: tuple[TestClient, Settings]) -> None:
    client, _ = live_app
    caps = _admin_http(client, "GET", "/v1/ops/capabilities", headers=_ADMIN)
    assert caps.status_code == 200
    data = caps.json()["data"]
    assert "live" in data["capabilities"] and data["topics"] == sorted(GEO_TOPIC_NAMES)
    denied = _admin_http(client, "GET", "/v1/ops/capabilities")
    assert denied.status_code == 403
    assert denied.headers["content-type"].startswith("application/problem+json")
    issued = _admin_http(client, "POST", "/v1/ops/live/ticket",
                         headers={**_ADMIN, "Origin": ADMIN_ORIGIN})
    assert issued.status_code == 200 and issued.json()["data"]["ticket"].startswith("kt1.")
    payload = issued.json()["data"]["ticket"].split(".")[1]
    sub = json.loads(base64.urlsafe_b64decode(payload + "=="))["sub"]
    assert sub.startswith("u_") and sub != "admin"  # 로그인 이름이 아닌 불투명 sub
    evil = _admin_http(client, "POST", "/v1/ops/live/ticket",
                       headers={**_ADMIN, "Origin": "https://evil.test"})
    assert evil.status_code == 403


def test_ledger_replacement_closes_open_connections(
    live_app: tuple[TestClient, Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    import kortravelgeo.api.ops_console as ops_console
    from kortravelgeo.infra.ops_console import reset_ops_console_after_restore

    _, settings = live_app
    monkeypatch.setattr(ops_console, "_LEDGER_WATCH_SECONDS", 0.2)

    class FakeConnection:
        def __init__(self) -> None:
            self.closed: list[tuple[int, str]] = []

        def close(self, code: int, reason: str) -> None:
            self.closed.append((code, reason))

    async def scenario() -> list[tuple[int, str]]:
        engine = make_async_engine(settings)
        try:
            live = ops_console.install_ops_live(FastAPI(), settings)
            fake = FakeConnection()
            live.hub.connections.add(fake)  # type: ignore[arg-type]
            live.start()
            await asyncio.sleep(0.6)  # 첫 ledger_id를 기억한다
            assert fake.closed == []
            await reset_ops_console_after_restore(engine)  # 복원 뒤 정리 = 새 ledger_id
            for _ in range(50):
                if fake.closed:
                    break
                await asyncio.sleep(0.1)
            live.hub.connections.discard(fake)  # type: ignore[arg-type]
            await live.stop()
            return fake.closed
        finally:
            await engine.dispose()

    assert asyncio.run(scenario()) == [(4000, "ledger_changed")]


def test_websocket_goes_through_the_geoip_gate(
    live_app: tuple[TestClient, Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, settings = live_app
    strict = settings.model_copy(update={"geoip_gate_mode": "strict"})
    monkeypatch.setattr(settings_mod, "_settings", strict)
    client = TestClient(create_app())  # TestClient peer("testclient")는 대한민국 IP가 아니다
    with pytest.raises(WebSocketDenialResponse) as denied, client.websocket_connect(
        "/v1/ops/live",
        subprotocols=["kt-ops-live.v1", _ticket(strict)],
        headers={"origin": ADMIN_ORIGIN},
    ):
        pass
    assert denied.value.status_code == 403


@pytest.mark.parametrize("role", ["operator", "admin"])
def test_action_history_is_never_pushed(live_app: tuple[TestClient, Settings], role: str) -> None:
    """공용 채널은 계정으로 거르지 않으므로 WebSocket과 폴링 모두 동작 기록을 싣지 않는다."""
    client, settings = live_app
    headers = {"X-KTG-Actor": "someone", "X-KTG-Roles": role}
    key = f"action-{uuid.uuid4().hex}"

    async def emit(engine: Any) -> None:
        async with engine.begin() as conn:
            await emit_event(conn, "ops", topic="action", key=key, kind="action.done",
                             data={"actor": "other"})

    live_cursor = _db(settings, _cursor)
    _db(settings, emit)
    sub = {"sub_id": "a", "topic": "action", "since": live_cursor}

    polled = _admin_http(client, "GET", "/v1/ops/live/events", headers=headers,
                         params={"subs": json.dumps([sub])})
    assert key not in polled.text and "other" not in polled.text

    issued = _admin_http(client, "POST", "/v1/ops/live/ticket",
                         headers={**headers, "Origin": ADMIN_ORIGIN})
    assert issued.status_code == 200
    with client.websocket_connect(
        "/v1/ops/live",
        subprotocols=["kt-ops-live.v1", issued.json()["data"]["ticket"]],
        headers={"origin": ADMIN_ORIGIN},
    ) as ws:
        assert "action" not in _until(ws, "hello")["topics_allowed"]
        ws.send_json({"type": "subscribe", "id": "s1", "subs": [sub]})
        reply = ws.receive_json()
        assert reply["type"] == "error" and key not in json.dumps(reply), (polled.text, reply)


async def _cursor(engine: Any) -> str:
    async with engine.connect() as conn:
        return str(await read_live_cursor(conn, "ops"))
