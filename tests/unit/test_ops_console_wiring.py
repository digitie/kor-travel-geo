"""운영 콘솔 telemetry 연결 단위 시험(T-329) — DB 없이 보는 부분."""

from __future__ import annotations

import asyncio
import logging
import sys
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError

from kortravelgeo.api import ops_console
from kortravelgeo.api.app import create_app
from kortravelgeo.api.ops_console import (
    GeoOpsLogHandler,
    GeoRequestLogMiddleware,
    _QueryStrippedSink,
    _trusted_peer,
    derive_ops_key,
    install_ops_telemetry,
)
from kortravelgeo.infra import ops_calllog
from kortravelgeo.settings import Settings


def test_every_response_carries_a_server_issued_request_id() -> None:
    # 요청 ID 미들웨어가 가장 바깥이라 healthz처럼 다른 미들웨어를 지나는 응답에도 붙는다.
    client = TestClient(create_app())
    first = client.get("/v1/healthz", headers={"X-Request-ID": "not-a-uuid"})
    forged = client.get(
        "/v1/healthz", headers={"X-Request-ID": "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77"}
    )
    assert first.headers["x-request-id"] != "not-a-uuid"
    # TestClient peer("testclient")는 신뢰 프록시가 아니다 — 형식이 맞아도 재사용하지 않는다.
    assert forged.headers["x-request-id"] != "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77"


def test_trusted_peer_is_the_admin_proxy_cidr_only() -> None:
    trusted = _trusted_peer(Settings(admin_trusted_proxy_cidrs=("10.0.0.0/8",)))
    assert trusted({"client": ("10.1.2.3", 1)}) is True
    assert trusted({"client": ("192.168.1.9", 1)}) is False
    assert trusted({}) is False
    assert _trusted_peer(Settings())({"client": ("10.1.2.3", 1)}) is False
    # 공개 경로의 GeoIP 신뢰 프록시로 넓히지 않는다.
    assert _trusted_peer(Settings(geoip_trusted_proxies=("10.0.0.0/8",)))(
        {"client": ("10.1.2.3", 1)}
    ) is False


class _Sink:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def submit(self, record: dict[str, Any]) -> None:
        self.records.append(record)


def test_unhandled_500_still_carries_the_request_id_and_is_logged_as_500() -> None:
    app = FastAPI()

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("boom")

    telemetry = install_ops_telemetry(app, Settings())
    response = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert response.status_code == 500
    assert response.headers.get("x-request-id")  # ServerErrorMiddleware 응답에도 붙는다
    record = telemetry.request_sink._queue[-1]
    assert record["status"] == 500 and record["route"] == "/boom"
    assert record["request_id"] == response.headers["x-request-id"]


async def test_request_that_ends_without_a_response_is_499() -> None:
    sink = _Sink()

    async def no_response(scope: Any, receive: Any, send: Any) -> None:
        return None  # ClientDisconnectCancellationMiddleware가 끊긴 요청에서 하는 일

    middleware = GeoRequestLogMiddleware(no_response, sink=sink, client_key=b"k" * 32)
    await middleware({"type": "http", "method": "GET", "path": "/v2/x"}, None, None)

    async def raises(scope: Any, receive: Any, send: Any) -> None:
        raise RuntimeError("x")

    failing = GeoRequestLogMiddleware(raises, sink=sink, client_key=b"k" * 32)
    with pytest.raises(RuntimeError):
        await failing({"type": "http", "method": "GET", "path": "/v2/x"}, None, None)
    assert [r["status"] for r in sink.records] == [499, 500]


def test_live_log_masks_action_before_write() -> None:
    key = "018f6b2e-7c1a-7d3e-9a4b-2f1c0e5d8a77"
    record = logging.LogRecord(
        "api", logging.WARNING, __file__, 1, "GET /ops/actions/%s?serviceKey=abc", (key,), None
    )
    message = GeoOpsLogHandler().build_record(record)["message"]
    assert key not in message and "abc" not in message


def test_statement_errors_keep_no_sql_or_parameters() -> None:
    try:
        raise DBAPIError(
            "SELECT * FROM t WHERE addr = %(a)s",
            {"a": "서울 마포구 월드컵북로 396"},
            ValueError("x"),
        )
    except DBAPIError:
        record = logging.LogRecord(
            "kortravelgeo.client", logging.WARNING, __file__, 1, "cache write failed key=%s",
            ("serviceKey=abc&q=1",), sys.exc_info()
        )
    built = GeoOpsLogHandler().build_record(record)
    assert "월드컵북로" not in built["message"] and "SELECT" not in built["message"]
    assert "sqlalchemy.exc.DBAPIError" in built["message"]
    # geo 접근 로그 규칙(`…key` 이름)도 더해진다.
    assert "abc" not in built["message"]


def test_call_log_urls_lose_their_query() -> None:
    sink = _Sink()
    stripped = _QueryStrippedSink(sink)  # type: ignore[arg-type]
    stripped.submit({"url": "https://api.vworld.kr/req/address?address=Teheran-ro+152&key=x#f"})
    stripped.submit({"url": "http://127.0.0.1:12101/bucket/obj"})
    assert [r["url"] for r in sink.records] == [
        "https://api.vworld.kr/req/address?[REDACTED]",
        "http://127.0.0.1:12101/bucket/obj",
    ]


def test_ops_secret_must_be_32_bytes() -> None:
    with pytest.raises(ValueError, match="32 bytes"):
        Settings(ops_secret="short")


def test_ops_keys_are_derived_per_label_and_stable() -> None:
    settings = Settings(ops_secret="s" * 40)
    assert derive_ops_key(settings, "a") == derive_ops_key(settings, "a")
    assert derive_ops_key(settings, "a") != derive_ops_key(settings, "b")
    assert len(derive_ops_key(Settings(), "a")) == 32  # 비밀이 없으면 프로세스 무작위 키


def test_call_log_transport_is_off_without_a_sink() -> None:
    ops_calllog.set_call_sink(None)
    assert ops_calllog.call_log_client_kwargs("x") == {}  # client 생성 인자가 예전과 같다

    class Sink:
        def __init__(self) -> None:
            self.records: list[dict[str, object]] = []

        def submit(self, record: dict[str, object]) -> None:
            self.records.append(record)

    sink = Sink()
    ops_calllog.set_call_sink(sink)
    try:
        kwargs = ops_calllog.call_log_client_kwargs(
            "rustfs", inner=httpx.MockTransport(lambda r: httpx.Response(200))
        )
        assert set(kwargs) == {"transport"}
    finally:
        ops_calllog.set_call_sink(None)


def test_live_origins_are_canonicalized_and_unsafe_values_rejected() -> None:
    settings = Settings(ops_live_allowed_origins="https://Geo-Admin.test:443/, http://x.test:8080")
    assert settings.ops_live_allowed_origins == ("https://geo-admin.test", "http://x.test:8080")
    assert Settings(ops_live_allowed_origins="http://[::1]:80/").ops_live_allowed_origins == (
        "http://[::1]",
    )
    for bad in (
        "null", "*", "https://a.test/path", "ftp://a.test", "https://a.test:0",
        "https://*.test", "https://a.test?", "https://a.test,https://@b.test",
    ):
        with pytest.raises(ValueError):
            Settings(ops_live_allowed_origins=bad)


def test_unprefixed_ops_env_names_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_APP", "evil")
    monkeypatch.setenv("KT_OPS_LIVE_ALLOWED_ORIGINS", "")
    assert Settings().ops_app == "geo"
    monkeypatch.setenv("KT_OPS_APP", "geo2")
    assert Settings().ops_app == "geo2"


def test_viewer_capabilities_and_ticket_exclude_audit(monkeypatch: pytest.MonkeyPatch) -> None:
    from kortravelcommon.ops.ticket import verify_ticket

    from kortravelgeo.api import ops_console

    app = FastAPI()
    origin = "https://admin.example.test"
    settings = Settings(ops_live_allowed_origins=origin)
    live = ops_console.install_ops_live(
        app, settings, capabilities=("dagster", "logs", "resources"),
    )
    context = SimpleNamespace(actor="viewer", roles=frozenset({"source_file_viewer"}))
    monkeypatch.setattr(ops_console, "resolve_request_context", lambda *_: context)
    with TestClient(app) as client:
        caps = client.get("/v1/ops/capabilities").json()["data"]
        assert caps["capabilities"] == ["dagster", "live"]
        assert {"action", "log.tail", "dagster.run_log"}.isdisjoint(caps["topics"])
        data = client.post("/v1/ops/live/ticket", headers={"Origin": origin}).json()["data"]
        claims = verify_ticket(
            data["ticket"], live.hub.ticket_keys, aud=live.hub.audience, origin=origin,
        )
        assert claims.scopes == ("ops:read",)


@pytest.mark.parametrize(
    ("role", "audit", "scope"),
    [
        ("source_file_viewer", False, None),
        ("rebuild_operator", True, "reader"),
        ("destructive_admin", True, None),
    ],
)
def test_overview_audit_requires_logs(
    monkeypatch: pytest.MonkeyPatch, role: str, audit: bool, scope: str | None,
) -> None:
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock, MagicMock

    from kortravelgeo.api import ops_rest

    app = FastAPI()
    context = SimpleNamespace(actor="reader", roles=frozenset({role}))
    monkeypatch.setattr(ops_rest, "resolve_request_context", lambda *_: context)
    engine = MagicMock()
    conn = engine.connect.return_value.__aenter__.return_value
    action = (
        "action-id", "run.cancel", "run", "run-id", "accepted", "audit-actor", datetime.now(UTC),
    )
    conn.execute.side_effect = [[], [action]]
    rest = ops_rest.install_ops_rest(app, Settings(), engine)
    monkeypatch.setattr(rest, "snapshot_meta", AsyncMock(return_value={}))
    runs = {"runsOrError": {"__typename": "Runs", "results": []}}
    monkeypatch.setattr(rest, "gql", AsyncMock(return_value=runs))
    monkeypatch.setattr(ops_rest, "_datasets", AsyncMock(return_value=[]))

    response = TestClient(app).get("/v1/ops/overview")
    assert response.status_code == 200
    data = response.json()["data"]
    assert ("recent_actions" in data["provided"]) is audit
    assert ("audit-actor" in response.text) is audit
    calls = [c.args for c in conn.execute.await_args_list if "ops.ops_action" in str(c.args[0])]
    # 관리자가 아니면 자기 동작만 읽는다.
    assert [params for _, params in calls] == ([{"audit_actor": scope}] if audit else [])


def test_disabled_websocket_keeps_polling_behind_authentication(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.api import ops_console

    app = FastAPI()
    ops_console.install_ops_live(app, Settings(ops_live_allowed_origins=()))
    client = TestClient(app)
    monkeypatch.setattr(ops_console, "resolve_request_context", lambda *_: None)
    assert client.get("/v1/ops/live/events").status_code == 403
    context = SimpleNamespace(actor="viewer", roles=frozenset({"source_file_viewer"}))
    monkeypatch.setattr(ops_console, "resolve_request_context", lambda *_: context)
    # 인증은 통과하고 subs 검증에 도달한다. DB에 접속하지 않는다.
    assert client.get("/v1/ops/live/events").status_code == 422
    assert client.post("/v1/ops/live/ticket").status_code == 404


def test_collections_are_read_in_the_background_from_startup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """수집 화면이 처음 열릴 때 기다리지 않게 API가 뜰 때 읽고, 꺼질 때 멈춘다."""
    from kortravelcommon.ops.collection_console import CollectionConsole

    seen: list[str] = []

    async def warm(_self: CollectionConsole) -> None:
        seen.append("시작")
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            seen.append("멈춤")
            raise

    monkeypatch.setattr(CollectionConsole, "warm", warm)
    with TestClient(create_app()):
        assert seen == ["시작"]  # 다 읽기 전에도 요청을 받는다.
    assert seen == ["시작", "멈춤"]


def test_ops_console_db_pools_stay_inside_the_budget() -> None:
    # 연결 예산(architecture.md "DB 연결 예산"): REST·실시간 채널은 조회 엔진 하나를 나눠 쓰고,
    # 기록·브리지는 telemetry의 작은 엔진(2+1), 브리지 leader 전용 세션 1.
    from kortravelgeo.api.ops_console import ops_writer_engine
    from kortravelgeo.settings import get_settings

    app = create_app()
    settings = get_settings()
    shared = app.state.ops_engine
    assert app.state.ops_rest.engine is shared and app.state.ops_live.engine is shared
    assert app.state.ops_live.owns_engine is False  # 나눠 쓰는 엔진은 lifespan이 닫는다
    assert shared.pool.size() == settings.ops_pg_pool_size
    assert shared.pool._max_overflow == settings.ops_pg_max_overflow  # type: ignore[attr-defined]
    writer = ops_writer_engine(settings)
    assert (writer.pool.size(), writer.pool._max_overflow) == (2, 1)  # type: ignore[attr-defined]
    defaults = Settings.model_fields
    read = defaults["ops_pg_pool_size"].default + defaults["ops_pg_max_overflow"].default
    assert read + 3 + 1 == 9  # 조회 + 기록(2+1) + leader
    with pytest.raises(ValueError, match="at least 3"):
        Settings(ops_pg_pool_size=1, ops_pg_max_overflow=1)


async def test_purge_keeps_done_only_job_and_isolates_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order: list[str] = []
    engine = Mock()

    async def ledger(*args: object, **kwargs: object) -> None:
        order.append("ops.ops_event")
        raise RuntimeError

    async def older(_: object, table: str, *args: object, **kwargs: object) -> int:
        assert kwargs["budget_seconds"] == ops_console.PURGE_BUDGET_SECONDS
        order.append(table)
        return 1

    async def done(_: object) -> int:
        order.append("ops.ops_action")
        return 2

    monkeypatch.setattr(ops_console, "purge_ledger", ledger)
    monkeypatch.setattr(ops_console, "purge_older_than", older)
    monkeypatch.setattr(ops_console, "_purge_done_actions", done)
    result = await ops_console.purge_ops_tables(engine)
    tables = [table for table, _, _ in ops_console.TABLE_RETENTION]
    assert order == ["ops.ops_event", *tables, "ops.ops_action"]
    assert result == {"ops.ops_event": -1, **dict.fromkeys(tables, 1), "ops.ops_action": 2}
    monkeypatch.setattr(ops_console, "purge_ledger", AsyncMock(side_effect=asyncio.CancelledError))
    order.clear()
    with pytest.raises(asyncio.CancelledError):
        await ops_console.purge_ops_tables(engine)
    assert order == []
