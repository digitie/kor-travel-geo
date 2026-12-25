"""Geo 로그와 요청 타임라인. 외부 DB 없이 실제 조회 SQL과 ASGI 경로를 함께 검사한다."""

from __future__ import annotations

import re
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

import kortravelgeo.settings as settings_mod
from kortravelgeo.api.app import create_app

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

    from sqlalchemy.engine import Connection

_OPERATOR = {"X-KTG-Actor": "operator", "X-KTG-Roles": "rebuild_operator"}
_VIEWER = {"X-KTG-Actor": "viewer", "X-KTG-Roles": "source_file_viewer"}
_LOGS = "/v1/ops/logs"
_INBOUND = "/v1/ops/calls/inbound"
_OUTBOUND = "/v1/ops/calls/outbound"
_RID = str(uuid4())
_TIMELINE = f"/v1/ops/timeline/{_RID}"


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Connection]]:
    monkeypatch.setenv("KTG_ADMIN_TRUSTED_PROXY_CIDRS", "127.0.0.1/32")
    monkeypatch.setenv("KTG_GEOIP_GATE_MODE", "off")
    monkeypatch.setattr(settings_mod, "_settings", None)
    app = create_app()
    db = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    with db.connect() as conn:
        conn.connection.create_function("split_part", 3, lambda s, delim, i: s.split(delim)[i - 1])
        conn.connection.create_function(
            "regexp_like", 2, lambda value, pattern: re.search(pattern, value) is not None
        )
        conn.exec_driver_sql("ATTACH DATABASE ':memory:' AS ops")
        for ddl in (
            "ops_log(log_id, at, level, logger, event, message, request_id, run_id, actor, detail)",
            "ops_request_log(request_log_id, request_id, at, method, route, status, duration_ms, "
            "actor, client, error_code)",
            "ops_action(id, created_at, request_id, action, state, result, actor, action_id, "
            "params, reason, effect, lease_until)",
            "ops_run_summary(run_id, job_key, status, ended_at)",
            "ops_call_log(call_id, request_id, started_at, target, method, status, "
            "duration_ms, url, error_class)",
        ):
            conn.exec_driver_sql("CREATE TABLE ops." + ddl)
        at = datetime.now(UTC) - timedelta(minutes=1)
        conn.exec_driver_sql(
            "INSERT INTO ops.ops_log VALUES "
            "('l_1', ?, 'ERROR', 'geo', 'db', 'Timeout token=hidden', ?, NULL, 'a', 'hidden'),"
            "('l_2', ?, 'WARNING', 'geo', NULL, 'retry 5%', ?, 'job1', NULL, NULL),"
            "('l_3', ?, 'INFO', 'geo', NULL, 'old', NULL, NULL, NULL, NULL)",
            (str(at), _RID, str(at), _RID, str(at - timedelta(minutes=20))),
        )
        conn.exec_driver_sql(
            "INSERT INTO ops.ops_request_log VALUES "
            "('r_1', ?, ?, 'GET', '/v2/search', 503, 123, 'a', 'hidden', NULL)",
            (_RID, str(at)),
        )
        conn.exec_driver_sql(
            "INSERT INTO ops.ops_action VALUES "
            "(7, ?, ?, 'failure.ack', 'done', 'accepted', 'operator', 'hidden-id', "
            "'hidden-params', 'hidden-reason', 'hidden-effect', NULL)",
            (str(at), _RID),
        )
        conn.exec_driver_sql(
            "INSERT INTO ops.ops_run_summary VALUES ('job1', 'geo:backup', 'SUCCESS', ?)",
            (str(at),),
        )
        conn.exec_driver_sql(
            "INSERT INTO ops.ops_call_log VALUES "
            "('c_1', ?, ?, 'vworld', 'GET', 200, 5, 'https://hidden/', NULL)",
            (_RID, str(at + timedelta(seconds=1))),
        )

        class LocalDB:
            @asynccontextmanager
            async def connect(self) -> AsyncIterator[LocalDB]:
                yield self

            async def execute(self, statement: Any, params: Any) -> Any:
                return conn.execute(
                    statement,
                    {k: str(v) if isinstance(v, datetime) else v for k, v in params.items()},
                )

            @asynccontextmanager
            async def stream(self, statement: Any, params: Any) -> AsyncIterator[Any]:
                async def rows() -> AsyncIterator[Any]:
                    for row in await self.execute(statement, params):
                        if "log_id" in row._mapping:
                            conn.info.setdefault("streamed", []).append(row.log_id)
                        yield row

                yield rows()

        async def position(_connection: Any, schema: str) -> tuple[str, str]:
            assert schema == "ops"
            return "10", _RID

        monkeypatch.setattr(app.state.ops_rest, "engine", LocalDB())
        monkeypatch.setattr("kortravelgeo.api.ops_rest.read_live_position", position)
        client = TestClient(app, client=("127.0.0.1", 40000))
        yield client, conn
        client.close()
    db.dispose()


def test_logs_scope_and_validation_before_sql(api: tuple[TestClient, Connection]) -> None:
    client, conn = api
    conn.close()
    for path in (_LOGS, _TIMELINE):
        assert client.get(path).status_code == 403
        assert client.get(path, headers=_VIEWER).status_code == 403
    for query in (
        "source=misc",
        "minutes=30",
        "min_level=FATAL",
        "page_size=0",
        "page_size=201",
        "cursor=",
        "cursor=bad",
        "q=%00",
        "q=" + "a" * 201,
    ):
        response = client.get(f"{_LOGS}?{query}", headers=_OPERATOR)
        assert response.status_code == 422, query
        if query == "minutes=30":
            assert response.json()["code"] == "BAD_FILTER"
    assert client.get("/v1/ops/timeline/bad", headers=_OPERATOR).status_code == 422
    caps = client.get("/v1/ops/capabilities", headers=_OPERATOR).json()["data"]
    assert "logs" in caps["capabilities"]


def test_overdue_action_reads_as_unknown(api: tuple[TestClient, Connection]) -> None:
    """처리할 시간이 지나도록 결과를 적지 못한 동작은 결과를 모르는 것이고, 남았으면 처리 중이다."""
    client, conn = api
    now = datetime.now(UTC)
    for key, lease in ((8, now - timedelta(minutes=5)), (9, now + timedelta(minutes=5))):
        conn.exec_driver_sql(
            "INSERT INTO ops.ops_action VALUES (?, ?, NULL, 'run.cancel', 'in_progress', NULL, "
            "'operator', 'a', NULL, NULL, NULL, ?)",
            (key, str(now - timedelta(seconds=30)), str(lease)),
        )
    response = client.get(f"{_LOGS}?minutes=15&source=audit&q=run.cancel", headers=_OPERATOR)
    rows = {row["log_id"]: row for row in response.json()["data"]["items"]}
    assert {key: (row["level"], row["message"]) for key, row in rows.items()} == {
        "audit:8": ("WARNING", "run.cancel → unknown"),
        "audit:9": ("INFO", "run.cancel → in_progress"),
    }


def test_logs_filters_and_counts(api: tuple[TestClient, Connection]) -> None:
    client, conn = api

    def read(query: str) -> dict[str, Any]:
        response = client.get(f"{_LOGS}?{query}", headers=_OPERATOR)
        assert response.status_code == 200 and "hidden" not in response.text
        assert response.headers["cache-control"] == "no-store"
        body: dict[str, Any] = response.json()
        return body

    system = read("minutes=15&source=system")
    assert system["meta"]["live_cursor"] == "10" and system["meta"]["ledger_id"] == _RID
    restored = client.get(
        _LOGS, headers=_OPERATOR,
        params={"minutes": "15", "source": "system", "cursor": system["data"]["first_cursor"]},
    ).json()
    assert restored["meta"].get("live_cursor") is None and restored["meta"].get("ledger_id") is None
    body = read("minutes=15&source=request")
    assert body["meta"].get("live_cursor") is None and body["meta"].get("ledger_id") is None
    assert body["data"]["counts"] == {"all": 5, "system": 1, "request": 1, "audit": 1, "run": 2}
    assert body["meta"]["page"] == {"total": 1, "page_size": 9, "next_cursor": None}
    (item,) = body["data"]["items"]
    assert item["source"] == "request" and item["request_id"] == _RID
    assert item["level"] == "ERROR" and "/v2/search" in item["message"]
    assert item["at"].endswith("+09:00")
    assert read("min_level=ERROR")["data"]["counts"]["all"] == 2
    assert [r["source"] for r in read("q=tiMEout")["data"]["items"]] == ["system"]
    assert [r["log_id"] for r in read("q=%25")["data"]["items"]] == ["l_2"]
    assert [r["log_id"] for r in read("q=redacted")["data"]["items"]] == ["l_1"]
    assert read("q=hidden")["data"]["items"] == []
    assert [r["source"] for r in read("q=failure.ack")["data"]["items"]] == ["audit"]
    assert read("minutes=1440")["meta"]["page"]["total"] == 6
    conn.exec_driver_sql("UPDATE ops.ops_request_log SET route = '/v2/search?key=hidden'")
    assert read("q=hidden")["data"]["items"] == []
    assert "?" not in read("source=request")["data"]["items"][0]["message"]
    assert client.get(_TIMELINE, headers=_OPERATOR).json()["data"]["http"]["route"] == "/v2/search"


def test_search_uses_only_display_fields(api: tuple[TestClient, Connection]) -> None:
    client, conn = api
    conn.exec_driver_sql("UPDATE ops.ops_run_summary SET job_key = 'oops token=hidden'")
    result = client.get(_LOGS, params={"q": "hidden"}, headers=_OPERATOR).json()
    assert "counts" not in result["data"] and "total" not in result["meta"]["page"]
    assert result["data"]["items"] == []


def test_logs_signed_anchor_and_ties(api: tuple[TestClient, Connection]) -> None:
    client, conn = api
    params = {"minutes": "15", "page_size": "2"}
    ids: list[str] = []
    for page in range(3):
        response = client.get(_LOGS, params=params, headers=_OPERATOR)
        assert response.status_code == 200
        body = response.json()
        assert body["meta"]["page"]["total"] == 5
        ids.extend(i["log_id"] for i in body["data"]["items"])
        cursor = body["meta"]["page"]["next_cursor"]
        if page == 0:
            conn.exec_driver_sql(
                "INSERT INTO ops.ops_run_summary VALUES ('job2', 'new', 'SUCCESS', ?)",
                (str(datetime.now(UTC)),),
            )
            for change in (
                {"minutes": "60"},
                {"source": "system"},
                {"min_level": "INFO"},
                {"q": "x"},
                {"cursor": cursor + "x"},
            ):
                bad = client.get(
                    _LOGS, params={**params, "cursor": cursor, **change}, headers=_OPERATOR
                )
                assert bad.status_code == 422 and bad.json()["code"] == "CURSOR_TAMPERED"
        params["cursor"] = cursor
    assert cursor is None and len(set(ids)) == len(ids) == 5


def test_timeline_and_repeated_request(api: tuple[TestClient, Connection]) -> None:
    client, conn = api
    response = client.get(_TIMELINE, headers=_OPERATOR)
    assert response.status_code == 200 and "hidden" not in response.text
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["meta"]["sources"][0]["status"] == "ok"
    data = body["data"]
    assert data["request_id"] == _RID
    assert data["http"] == {
        "method": "GET",
        "route": "/v2/search",
        "status": 503,
        "duration_ms": 123,
    }
    items = data["items"]
    assert sorted(i["kind"] for i in items) == ["action", "call", "log", "log", "request"]
    assert all(i["at"].endswith("+09:00") for i in items)
    assert items[-1]["kind"] == "call" and "vworld" in items[-1]["summary"]
    conn.exec_driver_sql(
        "INSERT INTO ops.ops_request_log SELECT 'r_2', request_id, at, method, "
        "route, status, duration_ms, actor, client, error_code FROM ops.ops_request_log"
    )
    repeated = client.get(_TIMELINE, headers=_OPERATOR).json()["data"]
    assert repeated["http"] is None
    assert [i["ref"] for i in repeated["items"] if i["kind"] == "request"] == [_RID, _RID]
    rows = client.get(_LOGS + "?source=request", headers=_OPERATOR).json()["data"]["items"]
    assert len({r["log_id"] for r in rows}) == 2
    empty = client.get(f"/v1/ops/timeline/{uuid4()}", headers=_OPERATOR).json()["data"]
    assert empty["http"] is None and not empty["items"]


def test_only_admins_read_other_accounts_actions(api: tuple[TestClient, Connection]) -> None:
    client, conn = api
    admin = {"X-KTG-Actor": "admin", "X-KTG-Roles": "admin"}
    operator = {"X-KTG-Actor": "operator", "X-KTG-Roles": "operator"}

    def seen(headers: dict[str, str]) -> tuple[int, int, int]:
        logs = client.get(_LOGS, headers=headers).json()["data"]
        audit = client.get(f"{_LOGS}?source=audit", headers=headers).json()["data"]["items"]
        timeline = client.get(_TIMELINE, headers=headers).json()["data"]["items"]
        actions = [i for i in timeline if i["kind"] == "action"]
        return logs["counts"]["audit"], len(audit), len(actions)

    assert seen(operator) == seen(admin) == (1, 1, 1)
    conn.exec_driver_sql("UPDATE ops.ops_action SET actor = 'admin'")
    assert seen(operator) == (0, 0, 0)
    assert seen(admin) == (1, 1, 1)
    found = client.get(_LOGS, params={"q": "failure.ack"}, headers=operator).json()
    assert found["data"]["items"] == []


def test_action_keys_in_error_messages_cannot_be_searched(
    api: tuple[TestClient, Connection],
) -> None:
    client, conn = api
    key = str(uuid4())
    conn.exec_driver_sql(
        "UPDATE ops.ops_log SET message = ? WHERE log_id = 'l_1'",
        (f"ops db pool busy: GET /v1/ops/actions/{key} action_id={key}",),
    )
    assert key not in client.get(_TIMELINE, headers=_OPERATOR).text
    assert key not in client.get(_LOGS, headers=_OPERATOR).text
    result = client.get(_LOGS, params={"q": key}, headers=_OPERATOR).json()
    assert result["data"]["items"] == []


def test_search_cursor_without_totals(api: tuple[TestClient, Connection]) -> None:
    client, _ = api
    params = {"q": _RID, "page_size": "2", "source": "all"}
    first = client.get(_LOGS, params=params, headers=_OPERATOR).json()
    assert first["meta"]["page"]["next_cursor"]
    params["cursor"] = first["meta"]["page"]["next_cursor"]
    second = client.get(_LOGS, params=params, headers=_OPERATOR).json()
    assert second["meta"]["page"]["next_cursor"] is None
    for page in (first, second):
        assert "counts" not in page["data"] and "total" not in page["meta"]["page"]
    assert len({i["log_id"] for p in (first, second) for i in p["data"]["items"]}) == 4


def test_timeline_limit_is_visible(api: tuple[TestClient, Connection]) -> None:
    client, conn = api
    conn.exec_driver_sql(
        "INSERT INTO ops.ops_log (log_id, at, level, logger, message, request_id) "
        "VALUES (?, ?, 'INFO', 'geo', 'test', ?)",
        [(f"row{i}", str(datetime.now(UTC)), _RID) for i in range(500)],
    )
    result = client.get(_TIMELINE, headers=_OPERATOR).json()
    assert len(result["data"]["items"]) == 500
    assert result["data"]["http"] is None
    assert result["meta"]["sources"][0]["reason"] == "TIMELINE_TRUNCATED"


@pytest.mark.parametrize("q", ["", "geo"])
def test_first_cursor_replays_anchor(api: tuple[TestClient, Connection], q: str) -> None:
    client, conn = api
    params = {"page_size": "1", "q": q}
    first = client.get(_LOGS, params=params, headers=_OPERATOR).json()
    anchor = first["data"]["first_cursor"]
    assert anchor and anchor != first["meta"]["page"]["next_cursor"]
    conn.exec_driver_sql(
        "INSERT INTO ops.ops_run_summary VALUES ('new', 'geo:sync', 'SUCCESS', ?)",
        (str(datetime.now(UTC)),),
    )
    second = client.get(
        _LOGS, params={**params, "cursor": first["meta"]["page"]["next_cursor"]}, headers=_OPERATOR
    ).json()
    assert second["data"]["first_cursor"] == anchor
    assert second["data"]["items"] != first["data"]["items"]
    back = client.get(_LOGS, params={**params, "cursor": anchor}, headers=_OPERATOR).json()
    assert back["data"] == first["data"]
    assert back["meta"]["page"] == first["meta"]["page"]
    fresh = client.get(_LOGS, params=params, headers=_OPERATOR).json()
    assert fresh["data"]["items"][0]["run_id"] == "new"
    for change in ({"page_size": "2"}, {"q": "other"}, {"cursor": anchor + "x"}):
        bad = client.get(_LOGS, params={**params, "cursor": anchor, **change}, headers=_OPERATOR)
        assert bad.status_code == 422 and bad.json()["code"] == "CURSOR_TAMPERED"


def test_broad_search_streams_only_page_and_lookahead(
    api: tuple[TestClient, Connection],
) -> None:
    client, conn = api
    conn.exec_driver_sql(
        "INSERT INTO ops.ops_log (log_id, at, level, logger, message) "
        "VALUES (?, ?, 'INFO', 'geo', 'test')",
        [(f"row{i:03}", str(datetime.now(UTC))) for i in range(500)],
    )
    seen: list[str] = conn.info.setdefault("streamed", [])
    params = {"q": "geo", "source": "system", "page_size": "9"}
    first = client.get(_LOGS, params=params, headers=_OPERATOR).json()
    ids = [i["log_id"] for i in first["data"]["items"]]
    assert len(seen) == 10 and seen[:9] == ids
    seen.clear()
    params["cursor"] = first["meta"]["page"]["next_cursor"]
    second = client.get(_LOGS, params=params, headers=_OPERATOR).json()
    assert len(seen) == 10 and not set(ids).intersection(seen)
    assert seen[:9] == [i["log_id"] for i in second["data"]["items"]]
    seen.clear()
    run = client.get(_LOGS, params={"q": "geo", "source": "run"}, headers=_OPERATOR).json()
    assert seen == [i["log_id"] for i in run["data"]["items"]] and len(seen) == 2


def test_search_budget_independent_of_hidden_matches(
    api: tuple[TestClient, Connection],
) -> None:
    client, conn = api
    at = str(datetime.now(UTC))
    conn.exec_driver_sql(
        "INSERT INTO ops.ops_log (log_id, at, level, logger, message) "
        "VALUES (?, ?, 'INFO', 'geo', 'token=timeout')",
        [(f"row{i}", at) for i in range(10_001)],
    )
    for query in ("timeout", "missing"):
        response = client.get(_LOGS, params={"q": query}, headers=_OPERATOR)
        assert response.status_code == 422 and response.json()["code"] == "LOG_SEARCH_LIMIT"
        assert "data" not in response.json()
    # 원래 여섯 건과 합쳐 한도와 정확히 같을 때도 가린 일치는 건너뛴다.
    conn.exec_driver_sql(
        "DELETE FROM ops.ops_log WHERE log_id = ?", [(f"row{i}",) for i in range(7)]
    )
    page = client.get(_LOGS, params={"q": "timeout"}, headers=_OPERATOR).json()
    assert [row["log_id"] for row in page["data"]["items"]] == ["l_1"]
    assert page["meta"]["page"]["next_cursor"] is None


def test_calls_permission_and_filters_before_sql(api: tuple[TestClient, Connection]) -> None:
    client, conn = api
    conn.close()
    for path in (_OUTBOUND, _INBOUND):
        assert client.get(path).status_code == 403
        denied = client.get(path, headers=_VIEWER)
        assert denied.status_code == 403 and denied.json()["code"] == "SCOPE_DENIED"
    caps = client.get("/v1/ops/capabilities", headers=_OPERATOR).json()["data"]
    assert "calls" in caps["capabilities"]
    for query in (
        "page_size=0",
        "page_size=201",
        "client=x",
        "route=%00",
        "method=G1",
        "min_status=99",
        "min_status=600",
        "request_id=bad",
        "route=" + "a" * 201,
    ):
        bad = client.get(f"{_INBOUND}?{query}", headers=_OPERATOR)
        assert bad.status_code == 422 and bad.json()["code"] == "BAD_FILTER", query
    for cursor in ("", "bad"):
        bad = client.get(_INBOUND, params={"cursor": cursor}, headers=_OPERATOR)
        assert bad.status_code == 422 and bad.json()["code"] == "CURSOR_TAMPERED"
    bad = client.get(_OUTBOUND, params={"window_hours": "48"}, headers=_OPERATOR)
    assert bad.status_code == 422 and bad.json()["code"] == "BAD_FILTER"


def test_calls_inbound_redacted_filters_and_signed_ties(api: tuple[TestClient, Connection]) -> None:
    client, conn = api
    secret = str(uuid4())
    conn.exec_driver_sql(
        "UPDATE ops.ops_request_log SET route = '/v2/search?token=hidden', actor='hidden'"
    )
    conn.exec_driver_sql(
        "INSERT INTO ops.ops_request_log SELECT 'r_2', request_id, at, method, "
        "'/v2/search#hidden', status, duration_ms, actor, client, 'UPSTREAM_ERROR' "
        "FROM ops.ops_request_log"
    )
    conn.exec_driver_sql(
        "INSERT INTO ops.ops_request_log VALUES ('r_3', ?, ?, 'POST', ?, 200, 9, NULL, NULL, NULL)",
        (str(uuid4()), str(datetime.now(UTC)), f"/v1/ops/actions/{secret}"),
    )

    def read(**params: str) -> dict[str, Any]:
        response = client.get(_INBOUND, params=params, headers=_OPERATOR)
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        assert "hidden" not in response.text and secret not in response.text
        result: dict[str, Any] = response.json()
        return result

    baseline = read()
    assert baseline["meta"]["page"] == {"page_size": 50, "next_cursor": None}
    assert [item["request_log_id"] for item in baseline["data"]["items"]] == ["r_3", "r_2", "r_1"]
    assert read(route=secret)["data"]["items"] == []
    assert read(route="hidden")["data"]["items"] == []
    assert read(route="%")["data"]["items"] == []
    assert read(route="REDACTED")["data"]["items"][0]["request_log_id"] == "r_3"
    assert read(method="get", min_status="504")["data"]["items"] == []
    assert read(method="POST", request_id=_RID)["data"]["items"] == []
    query = {
        "method": "get",
        "min_status": "500",
        "request_id": _RID,
        "route": "SEARCH",
        "page_size": "1",
    }
    first = read(**query)
    (item,) = first["data"]["items"]
    assert set(item) == {
        "request_log_id",
        "request_id",
        "at",
        "method",
        "route",
        "status",
        "duration_ms",
        "error_code",
    }
    assert item["request_log_id"] == "r_2" and item["request_id"] == _RID
    assert item["route"] == "/v2/search" and item["error_code"] == "UPSTREAM_ERROR"
    assert item["at"].endswith("+09:00")
    cursor = first["meta"]["page"]["next_cursor"]
    assert cursor
    for change in (
        {"method": "POST"},
        {"route": "other"},
        {"request_id": str(uuid4())},
        {"min_status": "400"},
        {"page_size": "2"},
        {"cursor": cursor + "x"},
    ):
        bad = client.get(_INBOUND, params={**query, "cursor": cursor, **change}, headers=_OPERATOR)
        assert bad.status_code == 422 and bad.json()["code"] == "CURSOR_TAMPERED"
    second = read(**query, cursor=cursor)
    assert [row["request_log_id"] for row in second["data"]["items"]] == ["r_1"]
    assert second["meta"]["page"] == {"page_size": 1, "next_cursor": None}
    assert client.get(_LOGS, params={"cursor": cursor}, headers=_OPERATOR).status_code == 422


def test_calls_inbound_route_search_limit(api: tuple[TestClient, Connection]) -> None:
    client, conn = api
    at = str(datetime.now(UTC))
    conn.exec_driver_sql(
        "INSERT INTO ops.ops_request_log (request_log_id, request_id, at, method, route, "
        "status, duration_ms) VALUES (?, ?, ?, 'GET', '/v2/search?key=hidden', 200, 10)",
        [(f"r_page_{i}", _RID, at) for i in range(10_000)],
    )
    for term in ("hidden", "absent"):
        response = client.get(_INBOUND, params={"route": term}, headers=_OPERATOR)
        assert response.status_code == 422 and response.json()["code"] == "LOG_SEARCH_LIMIT"
        assert "data" not in response.json()
    page = client.get(_INBOUND, params={"route": "search", "page_size": 1}, headers=_OPERATOR)
    assert page.status_code == 200 and page.json()["meta"]["page"]["next_cursor"]
    assert "hidden" not in page.text


def test_calls_outbound_window_and_contract(
    api: tuple[TestClient, Connection],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = api
    last = datetime.now(UTC) - timedelta(minutes=2)
    result = MagicMock()
    result.all.return_value = [
        MagicMock(target="juso", calls=4, errors=2, p95_ms=29.8, last_call_at=last)
    ]
    execute = AsyncMock(return_value=result)
    assert isinstance(client.app, FastAPI)
    monkeypatch.setattr(client.app.state.ops_rest.engine, "execute", execute)
    response = client.get(_OUTBOUND, headers=_OPERATOR)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    data = response.json()["data"]
    start = datetime.fromisoformat(data["window_from"])
    end = datetime.fromisoformat(data["window_to"])
    assert end - start == timedelta(hours=24) and start <= last < end
    assert end.utcoffset() == timedelta(hours=9)
    (target,) = data["targets"]
    assert target["target"] == "juso" and target["p95_ms"] == 30
    assert target["calls"] == 4 and target["errors"] == 2
    assert target["last_call_at"].endswith("+09:00") and target.get("quota") is None


@pytest.mark.parametrize(
    "route",
    [
        "https://private.invalid/history?key=hidden",
        "//private.invalid/history",
        "private.invalid/history",
        "https:private",
        "/https://private.invalid/history",
        r"/\private.invalid/history",
        "/%2fprivate.invalid/history",
        "/\t/private.invalid/history",
    ],
)
def test_unsafe_routes_are_not_displayed_or_searchable(
    api: tuple[TestClient, Connection],
    route: str,
) -> None:
    client, conn = api
    conn.exec_driver_sql("UPDATE ops.ops_request_log SET route = ?", (route,))
    for path in (_INBOUND, _LOGS, _TIMELINE):
        response = client.get(path, headers=_OPERATOR)
        assert response.status_code == 200 and "private" not in response.text
        data = response.json()["data"]
        if path == _INBOUND:
            assert data["items"][0]["route"] == "—"
        elif path == _TIMELINE:
            assert data["http"]["route"] == "—"
    for path, field in ((_INBOUND, "route"), (_LOGS, "q")):
        search = client.get(path, params={field: "private"}, headers=_OPERATOR)
        assert search.json()["data"]["items"] == []


def test_timeline_restricts_call_target_and_marks_body_failure(
    api: tuple[TestClient, Connection],
) -> None:
    client, conn = api
    conn.exec_driver_sql(
        "UPDATE ops.ops_call_log SET target = 'https://private.invalid/history', "
        "error_class = 'ReadError' WHERE status = 200"
    )
    response = client.get(_TIMELINE, headers=_OPERATOR)
    (call,) = [row for row in response.json()["data"]["items"] if row["kind"] == "call"]
    assert call["level"] == "ERROR"
    assert call["summary"] == "GET unknown 200 (5ms)"
    assert "private" not in response.text and "ReadError" not in response.text
    conn.exec_driver_sql(
        "UPDATE ops.ops_call_log SET target = 'backup-callback', status = 404, error_class = NULL"
    )
    data = client.get(_TIMELINE, headers=_OPERATOR).json()["data"]
    (call,) = [row for row in data["items"] if row["kind"] == "call"]
    assert call["level"] == "WARNING" and "backup-callback" in call["summary"]


@pytest.mark.parametrize("path", ["/", "/v2/search", "/v1/ops/runs/{run_id}", "/v1/x-y_z.json/"])
def test_relative_route_templates_survive_redaction(
    api: tuple[TestClient, Connection],
    path: str,
) -> None:
    client, conn = api
    conn.exec_driver_sql("UPDATE ops.ops_request_log SET route = ?", (path + "?key=hidden",))
    data = client.get(_INBOUND, headers=_OPERATOR).json()["data"]
    assert data["items"][0]["route"] == path
