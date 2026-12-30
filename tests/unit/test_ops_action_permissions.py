"""현재 역할로 동작 표시·제출·원장 조회·복구를 매번 확인한다."""

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock, Mock, call
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from kortravelcommon.ops.action_store import ActionBegin, ActionRecord
from kortravelcommon.ops.dagster_bridge import DagsterUnavailable
from kortravelcommon.ops.failure_actions import FAILURE_TARGETS

import kortravelgeo.settings as settings_mod
from kortravelgeo.api.app import create_app
from kortravelgeo.api.ops_console import GEO_ACTIONS
from kortravelgeo.api.ops_rest import GeoActionStore, _replacement_run

if TYPE_CHECKING:
    from collections.abc import Iterator

    from fastapi import FastAPI

_ACTIONS = "/v1/ops/actions"
_ADMIN = "destructive_admin"
_OPERATOR = "rebuild_operator"
_VIEWER = "source_file_viewer"


def _headers(role: str) -> dict[str, str]:
    return {"X-KTG-Actor": "same-user", "X-KTG-Roles": role}


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Mock]]:
    monkeypatch.setenv("KTG_ADMIN_TRUSTED_PROXY_CIDRS", "127.0.0.1/32")
    monkeypatch.setenv("KTG_GEOIP_GATE_MODE", "off")
    monkeypatch.setattr(settings_mod, "_settings", None)
    app = create_app()
    store = Mock(spec=GeoActionStore)
    rest = app.state.ops_rest
    rest.actions = store
    rest.gql = AsyncMock(side_effect=AssertionError("권한 없는 Dagster 조회"))
    rest.raw_gql = AsyncMock(side_effect=AssertionError("권한 없는 Dagster 요청"))
    client = TestClient(app, client=("127.0.0.1", 40000))
    try:
        yield client, store
    finally:
        client.close()


def test_capabilities_follow_role_changes(api: tuple[TestClient, Mock]) -> None:
    client, _ = api
    for role, expected in (
        # Geo가 허용한 동작만 광고한다(Common 1.7.0의 job.launch·*.reset 등은 Geo가 켜지 않았다).
        (_ADMIN, sorted(GEO_ACTIONS)),
        (_OPERATOR, sorted(FAILURE_TARGETS)),
        ("source_file_manager", sorted(FAILURE_TARGETS)),
        (_VIEWER, []),
    ):
        response = client.get("/v1/ops/capabilities", headers=_headers(role))
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["actions"] == expected
        screens = {"collections", "dagster", "datasets", "failures", "overview"}
        if role != _VIEWER:
            screens.update(("logs", "calls", "resources"))
        assert set(data["capabilities"]) - {"live"} == screens
    assert client.get("/v1/ops/resources", headers=_headers(_VIEWER)).status_code == 403


@pytest.mark.parametrize("invalid", ["id", "repository", "missing"])
def test_run_identity_checked_before_events(api: tuple[TestClient, Mock], invalid: str) -> None:
    client, _ = api
    rest = cast("FastAPI", client.app).state.ops_rest
    run_id = str(uuid4())
    origin = {"repositoryLocationName": rest.location, "repositoryName": rest.repository}
    if invalid == "repository":
        origin["repositoryName"] = "other"
    if invalid == "missing":
        del origin["repositoryName"]
    rest.gql = AsyncMock(return_value={"runOrError": {
        "__typename": "Run", "runId": str(uuid4()) if invalid == "id" else run_id,
        "repositoryOrigin": origin,
    }})
    path = f"/v1/ops/dagster/runs/{run_id}/events"
    assert client.get(path, headers=_headers(_VIEWER)).status_code == 403
    assert client.get(path, headers=_headers(_ADMIN)).status_code == 404
    rest.gql.assert_awaited_once_with("KtOpsGeoRunDetail", {"runId": run_id})


def _run_record(key: str, result: str | None) -> ActionRecord:
    now = datetime.now(UTC)
    target = str(uuid4())
    return ActionRecord(
        actor="same-user", action_id=key, action="run.reexecute", target_kind="run",
        target_id=target, tier=1, reason=None, request_fingerprint="fixture",
        request_id=None, state="done" if result else "in_progress", result=result,
        http_status=202 if result else None, effect=None,
        reason_code="DAGSTER_UNKNOWN" if result == "unknown" else None,
        lease_until=None, created_at=now, updated_at=now, attempt=1, params={},
        dry_run=False, recovered_request_id=None,
    )


@pytest.mark.parametrize("names", [("same-user",), (), ("forged",), ("same-user", "same-user")])
def test_action_name_requires_proxy_confirmation_and_stays_out_of_empty_effect(
    api: tuple[TestClient, Mock], names: tuple[str, ...],
) -> None:
    client, store = api
    key = str(uuid4())
    record = replace(_run_record(key, "accepted"), effect={"actor_name": "same-user"})
    store.begin.return_value = ActionBegin(kind="replay", record=record, token=None)
    store.get.return_value = record
    headers = [*_headers(_ADMIN).items(), ("Idempotency-Key", key)]
    headers.extend(("X-KTG-Actor-Name", name) for name in names)
    body = {"action": "run.reexecute", "target": {"kind": "run", "id": record.target_id}}
    replay = client.post(_ACTIONS, headers=headers, json=body)
    assert replay.status_code == 202
    store.begin.assert_awaited_once()
    args = store.begin.await_args.kwargs
    assert args["actor"] == "same-user"
    assert args["actor_name"] == ("same-user" if names == ("same-user",) else None)
    assert "actor_name" not in args["body"]
    for response in (replay, client.get(f"{_ACTIONS}/{key}", headers=headers)):
        assert response.json()["data"]["effect"] is None
        assert "same-user" not in response.text
    store.complete.assert_not_awaited()

    # 실제 동작 결과가 있으면 공용 shown_effect의 기존 응답을 보존한다.
    effect = {"run_id": str(uuid4()), "actor_name": "same-user"}
    store.get.return_value = replace(record, effect=effect)
    assert client.get(f"{_ACTIONS}/{key}", headers=headers).json()["data"]["effect"] == effect


def test_probe_race_reads_only_the_original_action(
    api: tuple[TestClient, Mock], monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, store = api
    key = str(uuid4())
    record = _run_record(key, "unknown")
    store.get.return_value = record
    store.resolve_observed.return_value = None
    monkeypatch.setattr(
        "kortravelgeo.api.ops_rest._probe_unknown",
        AsyncMock(return_value=("accepted", 202, {"run_id": str(uuid4())})),
    )
    response = client.get(f"{_ACTIONS}/{key}", headers=_headers(_ADMIN))
    assert response.status_code == 200
    assert response.json()["data"]["result"] == "unknown"
    assert store.get.await_args_list == [
        call("same-user", key, allowed_actions=frozenset(GEO_ACTIONS)),
        call("same-user", key, allowed_actions=frozenset({record.action})),
    ]


@pytest.mark.parametrize("result", ["accepted", "unknown", None])
def test_revocation_precedes_replay_probe_and_recovery(
    api: tuple[TestClient, Mock], result: str | None,
) -> None:
    client, store = api
    key = str(uuid4())
    record = _run_record(key, result)
    store.get.return_value = record
    url = f"{_ACTIONS}/{key}"
    if result == "accepted":
        assert client.get(url, headers=_headers(_ADMIN)).status_code == 200
    if result is None:
        assert client.get(url, headers=_headers(_ADMIN)).status_code == 409
        assert client.post(url + "/recover", headers=_headers(_ADMIN)).status_code == 409
    store.get.reset_mock()
    for role, status in ((_OPERATOR, 404), (_VIEWER, 403)):
        headers = _headers(role)
        assert client.get(url, headers=headers).status_code == status
        assert client.post(url + "/recover", headers=headers).status_code == status
        response = client.post(
            _ACTIONS, headers={**headers, "Idempotency-Key": key},
            json={"action": "run.reexecute", "target": {"kind": "run", "id": record.target_id}},
        )
        assert response.status_code == 403
    denied = call("same-user", key, allowed_actions=frozenset(FAILURE_TARGETS))
    assert store.get.await_args_list == [denied, denied]
    # 저장소가 다른 주체의 레코드를 반환해도 조회·복구 전에 다시 막는다.
    other = {**_headers(_ADMIN), "X-KTG-Actor": "another-user"}
    assert client.get(url, headers=other).status_code == 404
    assert client.post(url + "/recover", headers=other).status_code == 404
    rest = cast("FastAPI", client.app).state.ops_rest
    rest.gql.assert_not_awaited()
    rest.raw_gql.assert_not_awaited()
    store.begin.assert_not_awaited()
    store.reopen_for_recover.assert_not_awaited()
    store.resolve_observed.assert_not_awaited()
    store.complete.assert_not_awaited()


@pytest.mark.parametrize("lost_lease", [False, True])
def test_switch_checks_role_and_repository_state(
    api: tuple[TestClient, Mock], lost_lease: bool,
) -> None:
    client, store = api
    rest = cast("FastAPI", client.app).state.ops_rest
    rest.snapshot_meta = AsyncMock(return_value={})
    repo = {
        "__typename": "Repository", "location": {"name": rest.location}, "name": rest.repository,
        "schedules": [{
            "name": "nightly", "pipelineName": "backup",
            "scheduleState": {"id": "state-1", "status": "RUNNING"},
        }],
        "sensors": [{"name": "watch", "sensorState": {"id": "state-2"}}],
    }
    rest.gql = AsyncMock(return_value={"repositoryOrError": repo})
    for role, expected in ((_ADMIN, ["schedule.stop"]), (_OPERATOR, []), (_VIEWER, [])):
        response = client.get("/v1/ops/dagster/schedules", headers=_headers(role))
        assert response.status_code == 200
        schedule, sensor = response.json()["data"]["items"]
        assert [item["action"] for item in schedule["allowed_actions"]] == expected
        assert sensor["allowed_actions"] == []  # 상태 미확인을 중지로 간주해 시작하지 않는다.

    key = str(uuid4())
    body = {"action": "schedule.stop", "target": {"kind": "schedule", "id": "nightly"}}
    denied = client.post(
        _ACTIONS, json=body, headers={**_headers(_OPERATOR), "Idempotency-Key": key},
    )
    assert denied.status_code == 403
    store.begin.assert_not_awaited()
    rest.raw_gql.assert_not_awaited()

    now = datetime.now(UTC)
    store.begin.return_value = ActionBegin(kind="new", record=None, token="fixture")
    store.complete.return_value = ActionRecord(
        actor="same-user", action_id=key, action="schedule.stop", target_kind="schedule",
        target_id="nightly", tier=1, reason=None, request_fingerprint="fixture",
        request_id=None, state="done", result="accepted", http_status=200, effect=None,
        reason_code=None, lease_until=None, created_at=now, updated_at=now, attempt=1,
        params={}, dry_run=False, recovered_request_id=None,
    )
    if lost_lease:
        store.get.return_value = store.complete.return_value
        store.complete.side_effect = LookupError
    rest.raw_gql = AsyncMock(side_effect=[
        {"data": {"repositoryOrError": repo}},
        {"data": {"change": {"__typename": "ScheduleStateResult"}}},
    ])
    result = client.post(_ACTIONS, json=body, headers={**_headers(_ADMIN), "Idempotency-Key": key})
    assert result.status_code == 200
    assert store.complete.await_args.kwargs["result"] == "accepted"
    if lost_lease:
        store.get.assert_awaited_once_with(
            "same-user", key, allowed_actions=frozenset({"schedule.stop"}),
        )
    query, change = rest.raw_gql.await_args_list
    assert query.args[1]["selector"]["repositoryLocationName"] == rest.location
    assert change.args[1] == {"id": "state-1"}


def test_failure_rejects_alias_and_null_before_ledger(api: tuple[TestClient, Mock]) -> None:
    client, store = api
    for kind, params in (("signature", {}), ("failure_signature", {"memo": None})):
        response = client.post(
            _ACTIONS, headers={**_headers(_OPERATOR), "Idempotency-Key": str(uuid4())},
            json={"action": "failure.ack", "target": {"kind": kind, "id": "sig"}, "params": params},
        )
        assert response.status_code == 422
    store.begin.assert_not_awaited()


def test_dagster_events_use_raw_page_and_validate_progress(api: tuple[TestClient, Mock]) -> None:
    client, _ = api
    rest = cast("FastAPI", client.app).state.ops_rest
    run_id = str(uuid4())
    path = f"/v1/ops/dagster/runs/{run_id}/events"
    node = {
        "__typename": "Run", "runId": run_id,
        "repositoryOrigin": {"repositoryLocationName": rest.location,
                             "repositoryName": rest.repository},
    }
    row = {"runId": run_id, "level": "ERROR", "timestamp": "1010000",
           "message": "token=fixture-secret"}
    page: dict[str, object] = {
        "__typename": "EventConnection", "hasMore": True, "cursor": "raw-next",
        "events": [{**row, "level": "DEBUG"}, {**row, "level": "INFO"}],
    }
    rest.gql = AsyncMock(return_value={"runOrError": node, "logsForRun": page})
    params = {"min_level": "CRITICAL", "errors_only": "true"}
    first = client.get(path, params=params, headers=_headers(_ADMIN)).json()
    assert first["data"]["items"] == []
    cursor = first["meta"]["page"]["next_cursor"]
    assert cursor and cursor != "raw-next"
    assert client.get(path, params={"cursor": cursor}, headers=_headers(_ADMIN)).status_code == 422
    params["cursor"] = cursor
    for bad in ({"level": "DEBUG"}, {"level": "DEBUG", "runId": "foreign"}):
        rest.gql.return_value["logsForRun"] = {**page, "cursor": "later", "events": [row, bad]}
        failed = client.get(path, params=params, headers=_headers(_ADMIN))
        assert failed.status_code == 503
        assert "later" not in failed.text and "fixture-secret" not in failed.text
    patches: list[dict[str, object]] = [
        {}, {"cursor": "x" * 2048}, {"cursor": " "}, {"cursor": None}, {"cursor": 0},
        {"hasMore": "true"}, {"hasMore": None}, {"__typename": "PythonError"},
        {"events": {}}, {"events": [1]}, {"events": [{**row, "timestamp": "fixture-secret"}]},
    ]
    for patch in patches:
        rest.gql.return_value["logsForRun"] = {**page, **patch}
        if "events" in patch or "__typename" in patch:
            rest.gql.return_value["logsForRun"]["hasMore"] = False
        failed = client.get(path, params=params, headers=_headers(_ADMIN))
        assert failed.status_code == 503
        assert "fixture-secret" not in failed.text
    rest.gql.return_value["logsForRun"] = {
        **page, "hasMore": False, "events": [
            {**row, "level": "DEBUG"}, {**row, "timestamp": None}, row, row,
        ],
    }
    final = client.get(path, params=params, headers=_headers(_ADMIN))
    assert rest.gql.await_args.args[1]["afterCursor"] == "raw-next"
    assert "fixture-secret" not in final.text
    data = final.json()["data"]
    assert [i["log_id"] for i in data["items"]] == [
        f"{run_id}:1010000:raw-next:2", f"{run_id}:1010000:raw-next:3",
    ]
    assert data["error_counts"] == data["step_counts"] == {"(run)": 3}
    assert final.json()["meta"]["page"]["next_cursor"] is None


async def test_replacement_requires_unique_owned_child(api: tuple[TestClient, Mock]) -> None:
    client, _ = api
    rest = cast("FastAPI", client.app).state.ops_rest
    parent, child = str(uuid4()), str(uuid4())
    row = {
        "runId": child, "tags": [{"key": "kortravel/operator-source-run", "value": parent}],
        "repositoryOrigin": {"repositoryLocationName": rest.location,
                             "repositoryName": rest.repository},
    }
    result = {"__typename": "Runs", "results": [row]}
    rest.gql = AsyncMock(return_value={"runsOrError": result})
    assert await _replacement_run(rest, parent) == (child, None)
    for rows in ([row, row], [{**row, "runId": parent}], [{**row, "tags": [None]}],
                 [{**row, "repositoryOrigin": {}}], [{**row, "tags": []}]):
        result["results"] = rows
        with pytest.raises(DagsterUnavailable):
            await _replacement_run(rest, parent)
    rest.raw_gql.assert_not_awaited()


def test_invalid_raw_run_boundary_stops_before_join(api: tuple[TestClient, Mock]) -> None:
    client, _ = api
    rest = cast("FastAPI", client.app).state.ops_rest
    rest.snapshot_meta = AsyncMock(return_value={})
    rest.gql = AsyncMock(return_value={"runsOrError": {"__typename": "Runs", "results": [{}]}})
    response = client.get("/v1/ops/dagster/runs?page_size=1", headers=_headers(_VIEWER))
    assert response.status_code == 503
