"""운영 콘솔 `{ops}` REST·동작을 실제 PostgreSQL로 확인한다(T-329, opt-in).

Dagster는 띄우지 않는다 — `OpsRest.gql`을 가짜로 바꾼다. 실패 서명 표는 직접 심는다.
``ktgctl init-db`` + ``alembic stamp head`` DB가 필요하다.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from sqlalchemy import text

import kortravelgeo.settings as settings_mod
from kortravelgeo.api.app import create_app
from kortravelgeo.infra.engine import make_async_engine
from tests.integration._pg_guard import require_disposable_database

if TYPE_CHECKING:
    from collections.abc import Iterator

    from fastapi import FastAPI

LOCATION = "kortravelgeo_dagster.definitions"
ADMIN = {"X-KTG-Actor": "ops-admin", "X-KTG-Roles": "destructive_admin"}
OPERATOR = {"X-KTG-Actor": "ops-operator", "X-KTG-Roles": "rebuild_operator"}
VIEWER = {"X-KTG-Actor": "ops-viewer", "X-KTG-Roles": "source_file_viewer"}


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch) -> Iterator[FastAPI]:
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostgreSQL scratch DB")
    monkeypatch.setenv("KTG_PG_DSN", dsn)
    monkeypatch.setenv("KTG_OPS_SECRET", "t329-rest-secret-" + "x" * 32)
    monkeypatch.setenv("KTG_GEOIP_GATE_MODE", "off")
    monkeypatch.setenv("KTG_ADMIN_TRUSTED_PROXY_CIDRS", "127.0.0.1/32")
    monkeypatch.setattr(settings_mod, "_settings", None)

    async def guard() -> None:
        engine = make_async_engine(settings_mod.get_settings())
        try:
            await require_disposable_database(engine)
        finally:
            await engine.dispose()

    asyncio.run(guard())
    yield create_app()
    monkeypatch.setattr(settings_mod, "_settings", None)


def _call(app: FastAPI, method: str, path: str, **kwargs: Any) -> httpx.Response:
    async def run() -> httpx.Response:
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 40000))
        async with httpx.AsyncClient(transport=transport, base_url="http://geo") as http:
            try:
                return await http.request(method, path, **kwargs)
            finally:
                await app.state.ops_engine.dispose()  # 루프마다 새 연결

    return asyncio.run(run())


def _seed_signature(app: FastAPI) -> str:
    signature = f"v1:{uuid.uuid4().hex[:12]}"

    async def run() -> None:
        engine = app.state.ops_rest.engine
        async with engine.begin() as conn:
            await conn.execute(text(
                "INSERT INTO ops.ops_failure_signature (signature, components, job_keys, "
                "first_seen_at, last_seen_at, count_total, last_run_id, sample_message, state) "
                "VALUES (:s, CAST(:c AS jsonb), ARRAY[:j], now(), now(), 2, :r, 'boom', 'open')"),
                {"s": signature, "c": '{"failure_reason": "STEP_FAILURE"}',
                 "j": f"{LOCATION}:db_backup", "r": str(uuid.uuid4())})
        await engine.dispose()

    asyncio.run(run())
    return signature


def test_failure_actions_are_idempotent_tiered_and_role_gated(app: FastAPI) -> None:
    signature = _seed_signature(app)
    key = str(uuid.uuid4())
    body = {"action": "failure.ack", "target": {"kind": "failure_signature", "id": signature},
            "params": {"memo": "공공데이터 한도 token=abc"}}
    first = _call(app, "POST", "/v1/ops/actions", json=body,
                  headers={**OPERATOR, "Idempotency-Key": key})
    assert first.status_code == 200 and first.json()["data"]["result"] == "accepted"
    replay = _call(app, "POST", "/v1/ops/actions", json=body,
                   headers={**OPERATOR, "Idempotency-Key": key})
    assert replay.status_code == 200 and replay.headers["Idempotency-Replayed"] == "true"
    mismatch = _call(app, "POST", "/v1/ops/actions", json={**body, "params": {}},
                     headers={**OPERATOR, "Idempotency-Key": key})
    assert mismatch.status_code == 409 and mismatch.json()["code"] == "IDEMPOTENCY_KEY_MISMATCH"
    again = _call(app, "POST", "/v1/ops/actions", json=body,
                  headers={**OPERATOR, "Idempotency-Key": str(uuid.uuid4())})
    assert again.json()["data"]["result"] == "unchanged"  # 이미 확인함
    # 다른 actor는 남의 action_id를 볼 수 없다.
    assert _call(app, "GET", f"/v1/ops/actions/{key}", headers=ADMIN).status_code == 404
    assert _call(app, "GET", f"/v1/ops/actions/{key}", headers=OPERATOR).status_code == 200

    viewer = _call(app, "POST", "/v1/ops/actions", json=body,
                   headers={**VIEWER, "Idempotency-Key": str(uuid.uuid4())})
    assert viewer.status_code == 403 and viewer.json()["result"] == "rejected"
    mute = {"action": "failure.mute", "target": {"kind": "failure_signature", "id": signature},
            "params": {"hours": 2}}
    no_reason = _call(app, "POST", "/v1/ops/actions", json=mute,
                      headers={**OPERATOR, "Idempotency-Key": str(uuid.uuid4())})
    assert no_reason.status_code == 422 and no_reason.json()["code"] == "REASON_REQUIRED"
    muted = _call(app, "POST", "/v1/ops/actions", json={**mute, "reason": "점검 중이라 음소거"},
                  headers={**OPERATOR, "Idempotency-Key": str(uuid.uuid4())})
    assert muted.json()["data"]["result"] == "accepted"

    detail = _call(app, "GET", f"/v1/ops/failures/{signature}", headers=OPERATOR).json()["data"]
    sig = detail["signature"]
    assert sig["state"] == "muted" and sig["ack"]["by"] == "ops-operator"
    assert "abc" not in sig["ack"]["memo"]  # 메모도 저장 전에 가린다
    assert sig["sample_message"] == "boom"
    plain = _call(app, "GET", f"/v1/ops/failures/{signature}", headers=VIEWER).json()["data"]
    assert plain["signature"]["sample_message"] is None  # ops:logs 없으면 자유 텍스트 없음
    # 감사 권한이 없으면 확인자와 메모를 함께 가린다(Common §10.1).
    assert plain["signature"]["ack"] is None
    assert plain["signature"]["allowed_actions"] == []


def test_failure_list_cursor_is_signed(app: FastAPI) -> None:
    for _ in range(3):
        _seed_signature(app)
    page = _call(app, "GET", "/v1/ops/failures?page_size=2", headers=OPERATOR)
    assert page.status_code == 200
    body = page.json()
    assert len(body["data"]["items"]) == 2 and body["meta"]["live_cursor"].isdigit()
    cursor = body["meta"]["page"]["next_cursor"]
    following = _call(app, "GET", f"/v1/ops/failures?page_size=2&cursor={cursor}",
                      headers=OPERATOR)
    assert following.status_code == 200
    seen = {i["signature"] for i in body["data"]["items"]}
    assert not seen & {i["signature"] for i in following.json()["data"]["items"]}
    other_query = _call(app, "GET", f"/v1/ops/failures?page_size=2&state=open&cursor={cursor}",
                        headers=OPERATOR)
    assert other_query.status_code == 422 and other_query.json()["code"] == "CURSOR_TAMPERED"


def test_runs_are_scoped_to_the_geo_location(app: FastAPI) -> None:
    run_id = str(uuid.uuid4())

    marks: list[dict[str, str]] = []

    async def fake_gql(operation: str, variables: dict[str, Any]) -> dict[str, Any]:
        run = {"runId": run_id, "jobName": "db_backup", "status": "FAILURE",
               "startTime": 1765500000.0, "endTime": 1765500060.0, "updateTime": 1765500060.0,
               "canTerminate": False, "parentRunId": None, "mode": "default",
               "solidSelection": None, "stepKeysToExecute": None, "assetSelectionCount": 0,
               "assetCheckSelectionCount": 0,
               "tags": [{"key": "dagster/schedule_name", "value": "nightly"},
                        {"key": "note", "value": "postgresql://u:pw@h/db"}, *marks],
               "repositoryOrigin": {"repositoryLocationName": LOCATION,
                                    "repositoryName": "__repository__"},
               "stepStats": [{"stepKey": "dump", "status": "FAILURE", "startTime": 1765500000.0,
                              "endTime": 1765500060.0,
                              "attempts": [{"startTime": 1765500000.0, "endTime": 1765500030.0},
                                           {"startTime": 1765500031.0, "endTime": 1765500060.0}]}]}
        other = {**run, "runId": str(uuid.uuid4()),
                 "repositoryOrigin": {"repositoryLocationName": "kor_travel_map"}}
        if operation == "KtOpsGeoRuns":
            keys = {t["key"] for t in variables["filter"].get("tags") or []}
            if "kortravel/operator-source-run" in keys:  # 대체 run 확인 — 아직 없다
                return {"runsOrError": {"__typename": "Runs", "results": []}}
            return {"runsOrError": {"__typename": "Runs", "results": [run, other]}}
        if operation == "KtOpsGeoRepository":
            return {"workspaceLocationEntryOrError": {"name": LOCATION, "loadStatus": "LOADED"},
                    "repositoryOrError": {
                        "__typename": "Repository",
                        "pipelines": [{"name": "db_backup", "isJob": True, "description": "백업",
                                       "tags": [{"key": "dagster/max_runtime", "value": "3600"}]},
                                      {"name": "__ASSET_JOB", "isJob": True, "tags": []}],
                        "assetNodes": [{"id": "a", "assetKey": {"path": ["geo", "dump"]},
                                        "jobNames": ["db_backup"]}],
                        "schedules": [{"name": "nightly", "pipelineName": "db_backup",
                                       "cronSchedule": "0 3 * * *",
                                       "executionTimezone": "Asia/Seoul",
                                       "defaultStatus": "STOPPED",
                                       "scheduleState": {"id": "st1", "status": "RUNNING",
                                                         "ticks": []},
                                       "futureTicks": {"results": [{"timestamp": 1765600000.0}]}}],
                        "sensors": [{"name": "watch", "defaultStatus": "RUNNING",
                                     "targets": [{"pipelineName": "db_backup"}],
                                     "sensorState": {"id": "se1", "status": "DECLARED_IN_CODE",
                                                     "ticks": [], "nextTick": None}}]}}
        assert operation == "KtOpsGeoRunDetail"
        node = run if variables["runId"] == run_id else other
        return {"runOrError": {"__typename": "Run", **node}}

    app.state.ops_rest.gql = fake_gql
    runs = _call(app, "GET", "/v1/ops/dagster/runs", headers=VIEWER).json()["data"]["items"]
    assert [r["run_id"] for r in runs] == [run_id]  # 다른 앱 run은 빠진다
    assert runs[0]["trigger"] == {"kind": "schedule", "name": "nightly"}
    assert runs[0]["duration_ms"] == 60000 and runs[0]["signature"] is None
    detail = _call(app, "GET", f"/v1/ops/dagster/runs/{run_id}", headers=VIEWER)
    data = detail.json()["data"]
    step = data["steps"][0]
    assert step["status"] == "FAILED" and [a["n"] for a in step["attempts"]] == [1, 2]
    assert all(a["ended_at"] for a in step["attempts"])  # 시도 끝 시각도 싣는다
    assert data["run"]["trigger"]["kind"] == "schedule" and data["stall"]["suspected"] is False
    assert data["run"]["started_at"].endswith("+09:00")  # KST
    assert data["allowed_actions"] == []
    admin = _call(app, "GET", f"/v1/ops/dagster/runs/{run_id}", headers=ADMIN).json()["data"]
    reasons = {a["action"]: a["disabled_reason"] for a in admin["allowed_actions"]}
    assert reasons["run.force_terminate"] == "NOT_RUNNING" and reasons["run.reexecute"] is None
    phrase = next(a for a in admin["allowed_actions"] if a["action"] == "run.force_terminate")
    assert phrase["confirm_phrase"] == run_id[:8]
    # 막힘 이유는 disabled_reason과 같은 코드(§4.9) — 끝난 run은 강제 종료할 수 없다.
    blocked = _call(app, "POST", "/v1/ops/actions",
                    json={"action": "run.force_terminate",
                          "target": {"kind": "run", "id": run_id},
                          "reason": "멈춘 실행 정리", "confirm_text": run_id[:8]},
                    headers={**ADMIN, "Idempotency-Key": str(uuid.uuid4())})
    assert blocked.status_code == 409 and blocked.json()["code"] == "NOT_RUNNING"
    assert blocked.json()["result"] == "blocked"
    no_phrase = _call(app, "POST", "/v1/ops/actions",
                      json={"action": "run.force_terminate",
                            "target": {"kind": "run", "id": run_id}, "reason": "멈춘 실행 정리"},
                      headers={**ADMIN, "Idempotency-Key": str(uuid.uuid4())})
    assert no_phrase.status_code == 422 and no_phrase.json()["code"] == "CONFIRM_TEXT_MISMATCH"
    tagged = _call(app, "GET", f"/v1/ops/dagster/runs/{run_id}", headers=VIEWER).json()["data"]
    assert tagged["run"]["tags"]["note"] == "postgresql://redacted@h/db"
    # 누가 실행했는지는 관리자와 본인만 본다.
    for actor, seen_by in (("ops-operator", [ADMIN, OPERATOR]), ("ops-admin", [ADMIN])):
        mine = {"kortravel/actor": actor, "kortravel/action_id": "a1"}
        marks[:] = [{"key": key, "value": value} for key, value in mine.items()]
        for headers in (ADMIN, OPERATOR, VIEWER):
            shown = _call(app, "GET", f"/v1/ops/dagster/runs/{run_id}", headers=headers).json()
            tags = shown["data"]["run"]["tags"]
            assert {k: v for k, v in tags.items() if k in mine} == (
                mine if headers in seen_by else {})
    events = _call(app, "GET", f"/v1/ops/dagster/runs/{run_id}/events", headers=VIEWER)
    assert events.status_code == 403  # 로그는 ops:logs


def test_capabilities_list_rest_surfaces(app: FastAPI) -> None:
    caps = _call(app, "GET", "/v1/ops/capabilities", headers=VIEWER).json()["data"]
    assert {"overview", "dagster", "failures", "datasets"} <= set(caps["capabilities"])
    assert caps["actions"] == []
    admin = _call(app, "GET", "/v1/ops/capabilities", headers=ADMIN).json()["data"]
    assert "failure.ack" in admin["actions"] and "run.reexecute" in admin["actions"]



@pytest.mark.parametrize("kind", ["PythonError", "InvalidPipelineRunsFilterError", "Runs"])
def test_overview_invalid_runs_are_unavailable(app: FastAPI, kind: str) -> None:
    async def fake_gql(operation: str, variables: dict[str, Any]) -> dict[str, Any]:
        return {"runsOrError": {"__typename": kind}}

    app.state.ops_rest.gql = fake_gql
    response = _call(app, "GET", "/v1/ops/overview", headers=VIEWER)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["running_runs"] is None
    assert data["stalled_runs"] is None
    assert data["dependencies"][0]["status"] == "unavailable"
    assert response.json()["meta"]["sources"][0]["status"] == "unavailable"


def test_pipeline_payloads_match_the_common_ui_contract(app: FastAPI) -> None:
    """공용 화면 부품(common `ops-contract-pipeline.ts`)이 변환 없이 받는 키·값 어휘."""

    async def fake_gql(operation: str, variables: dict[str, Any]) -> dict[str, Any]:
        if operation == "KtOpsGeoRuns":
            return {"runsOrError": {"__typename": "Runs", "results": []}}
        return {"workspaceLocationEntryOrError": {"name": LOCATION, "loadStatus": "LOADED"},
                "repositoryOrError": {
                    "__typename": "Repository",
                    "pipelines": [{"name": "db_backup", "isJob": True, "description": None,
                                   "tags": [{"key": "dagster/max_runtime", "value": "3600"},
                                            {"key": "dagster/max_retries", "value": "2"}]}],
                    "assetNodes": [], "sensors": [],
                    "schedules": [{"name": "nightly", "pipelineName": "db_backup",
                                   "cronSchedule": "0 3 * * *", "executionTimezone": "Asia/Seoul",
                                   "defaultStatus": "STOPPED",
                                   "scheduleState": {"id": "st1", "status": "RUNNING",
                                                     "ticks": []},
                                   "futureTicks": {"results": [{"timestamp": 1765600000.0}]}}]}}

    app.state.ops_rest.gql = fake_gql
    catalog = _call(app, "GET", "/v1/ops/dagster/catalog", headers=VIEWER).json()["data"]
    location = catalog["locations"][0]
    assert {"name", "load_status", "error_code", "updated_at", "jobs", "asset_count",
            "schedule_count", "sensor_count", "assets_stale"} <= set(location)
    job = location["jobs"][0]
    assert {"job_key", "name", "last_runs", "stats_7d", "next_run_at", "schedule_names",
            "open_signatures"} <= set(job)
    detail = _call(app, "GET", f"/v1/ops/dagster/jobs/{LOCATION}:db_backup",
                   headers=VIEWER).json()["data"]
    assert detail["policy"]["retry"] == {"max_retries": 2, "delay_ms": None, "backoff": None}
    assert detail["policy"]["max_runtime_ms"] == 3_600_000
    assert detail["policy"]["schedules"][0]["status"] == "RUNNING"
    assert {"duration_trend", "failure_causes", "trigger_distribution", "assets",
            "allowed_actions", "location"} <= set(detail)
    schedules = _call(app, "GET", "/v1/ops/dagster/schedules", headers=VIEWER).json()["data"]
    item = schedules["items"][0]
    assert item["holds"] == [] and item["src_ver"] == "0" and item["code_location"] == LOCATION
    assert item["flags"] == {"override": True, "overdue": False}
    overview = _call(app, "GET", "/v1/ops/overview", headers=VIEWER).json()["data"]
    assert "host_pressure" not in overview["provided"]  # 지표 원천 없음 — 카드를 그리지 않는다
    assert overview["running_runs"] == {"count": 0, "items": []}
    assert overview["dependencies"][0]["status"] == "ok"
    datasets = _call(app, "GET", "/v1/ops/datasets", headers=VIEWER).json()["data"]["items"]
    assert all(set(d["flags"]) == {"quarantined", "cooldown", "quota_exhausted"} for d in datasets)
    assert all({"revision", "expected_interval_ms", "sla_ms"} <= set(d["policy"]) for d in datasets)


def test_failure_state_filter_includes_muted_and_excludes_it_from_open(app: FastAPI) -> None:
    signature = _seed_signature(app)
    mute = {"action": "failure.mute", "target": {"kind": "failure_signature", "id": signature},
            "params": {"hours": 1}, "reason": "점검 중이라 음소거"}
    assert _call(app, "POST", "/v1/ops/actions", json=mute,
                 headers={**OPERATOR, "Idempotency-Key": str(uuid.uuid4())}).status_code == 200
    muted = _call(app, "GET", "/v1/ops/failures?state=muted&page_size=200", headers=VIEWER)
    assert signature in {i["signature"] for i in muted.json()["data"]["items"]}
    opened = _call(app, "GET", "/v1/ops/failures?state=open&page_size=200", headers=VIEWER)
    assert signature not in {i["signature"] for i in opened.json()["data"]["items"]}


def _reexecute_preflight(query: str, run: dict[str, Any]) -> dict[str, Any] | None:
    if "DagsterOperatorRun(" in query:
        return {"data": {"runOrError": {"__typename": "Run", **run}}}
    if "DagsterOperatorActiveRetry(" in query:
        return {"data": {"runsOrError": {"__typename": "Runs", "results": []}}}
    if "DagsterOperatorReplayConfig(" in query:
        return {"data": {"runOrError": {"__typename": "Run", "runConfig": {}, **run}}}
    assert query.lstrip().startswith("mutation DagsterOperatorReexecute")
    return None


def test_reexecute_points_at_the_existing_replacement_and_unknown_is_probed(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    import time as _time

    from kortravelcommon.ops.dagster_bridge import DagsterUnavailable

    from kortravelgeo.api import ops_rest

    run_id = str(uuid.uuid4())
    replacement = str(uuid.uuid4())
    # preflight: 사전 조회 실패, send: 보낸 뒤 답 없음(common 호출이 끊김)
    state = {"preflight_down": False, "send_down": False, "replaced": False,
             "created": 0.0}
    failed = {"runId": run_id, "jobName": "db_backup", "status": "FAILURE",
              "startTime": 1765500000.0, "endTime": 1765500060.0, "updateTime": 1765500060.0,
              "canTerminate": False, "parentRunId": None, "mode": "default",
              "solidSelection": None, "stepKeysToExecute": None, "assetSelectionCount": 0,
              "assetCheckSelectionCount": 0, "tags": [],
              "repositoryOrigin": {"repositoryLocationName": LOCATION,
                                   "repositoryName": "__repository__"},
              "stepStats": []}

    async def fake_gql(operation: str, variables: dict[str, Any]) -> dict[str, Any]:
        if operation == "KtOpsGeoRunDetail":
            return {"runOrError": {"__typename": "Run", **failed}}
        assert operation == "KtOpsGeoRuns"
        tags = {t["key"]: t["value"] for t in variables["filter"]["tags"]}
        assert tags["kortravel/operator-source-run"] == run_id
        if state["preflight_down"]:
            raise DagsterUnavailable("down")
        results = [{"runId": replacement, "creationTime": state["created"],
                    "repositoryOrigin": failed["repositoryOrigin"],
                    "tags": [{"key": "kortravel/operator-source-run", "value": run_id}]}] \
            if state["replaced"] else []
        return {"runsOrError": {"__typename": "Runs", "results": results}}

    async def fake_raw_gql(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        # common execute_run_action — 첫 시도: Dagster가 run을 만든 뒤 응답이 끊긴다.
        preflight = _reexecute_preflight(query, failed)
        if preflight is not None:
            return preflight
        assert state["send_down"]
        state.update(replaced=True, created=_time.time())
        raise httpx.ReadTimeout("lost")

    app.state.ops_rest.gql = fake_gql
    app.state.ops_rest.raw_gql = fake_raw_gql
    clock = [1000.0]
    monkeypatch.setattr(ops_rest, "_probe_clock", lambda: clock[0])
    body = {"action": "run.reexecute", "target": {"kind": "run", "id": run_id},
            "reason": "일시 오류 재실행"}

    def post(key: str) -> httpx.Response:
        return _call(app, "POST", "/v1/ops/actions", json=body,
                     headers={**ADMIN, "Idempotency-Key": key})

    def get(key: str, headers: dict[str, str] = ADMIN) -> httpx.Response:
        return _call(app, "GET", f"/v1/ops/actions/{key}", headers=headers)

    # 1) 사전 조회에서 막히면 재확인 대상이 되지 않는다(아무것도 보내지 않았다).
    state["preflight_down"] = True
    k1 = str(uuid.uuid4())
    preflight = post(k1)
    assert preflight.status_code == 409
    assert preflight.json()["code"] == "DAGSTER_UNAVAILABLE"
    state["preflight_down"] = False
    # 2) 보낸 뒤 답이 끊긴 unknown — 실제로는 대체 run이 생겼다.
    state["send_down"] = True
    k2 = str(uuid.uuid4())
    sent = post(k2)
    assert sent.status_code == 202 and sent.json()["data"]["reason_code"] == "DAGSTER_UNKNOWN"
    # 다른 actor는 남의 동작을 볼 수도 확정할 수도 없다(아직 unknown인 동안).
    assert get(k2, OPERATOR).status_code == 404
    clock[0] += 10
    resolved = get(k2).json()["data"]
    assert resolved["result"] == "accepted" and resolved["effect"] == {"run_id": replacement}
    assert get(k1).json()["data"]["result"] == "blocked"
    # 3) 다른 action_id로 다시 재실행 → 새 run 없이 기존 대체 run을 가리키는 unchanged.
    again = post(str(uuid.uuid4()))
    assert again.status_code == 200
    assert again.json()["data"] == {**again.json()["data"], "result": "unchanged",
                                    "effect": {"run_id": replacement}}
    # 4) 처음 요청은 차단을 확정했으므로 recover로 다시 보내지 않는다.
    rec = _call(app, "POST", f"/v1/ops/actions/{k1}/recover", headers=ADMIN)
    assert rec.status_code == 409 and rec.json()["code"] == "DAGSTER_UNAVAILABLE"
    # 5) 재실행 버튼은 막힌다.
    detail = _call(app, "GET", f"/v1/ops/dagster/runs/{run_id}", headers=ADMIN).json()["data"]
    reasons = {a["action"]: a["disabled_reason"] for a in detail["allowed_actions"]}
    assert reasons["run.reexecute"] == "ALREADY_REEXECUTED"


def test_recover_of_a_sent_reexecute_accepts_its_own_replacement(app: FastAPI) -> None:
    run_id = str(uuid.uuid4())
    replacement = str(uuid.uuid4())
    state: dict[str, Any] = {"replaced": False, "created": 0.0}
    failed = {"runId": run_id, "jobName": "db_backup", "status": "FAILURE",
              "startTime": 1765500000.0, "endTime": 1765500060.0, "updateTime": 1765500060.0,
              "canTerminate": False, "parentRunId": None, "mode": "default",
              "solidSelection": None, "stepKeysToExecute": None, "assetSelectionCount": 0,
              "assetCheckSelectionCount": 0, "tags": [],
              "repositoryOrigin": {"repositoryLocationName": LOCATION,
                                   "repositoryName": "__repository__"},
              "stepStats": []}

    async def fake_gql(operation: str, variables: dict[str, Any]) -> dict[str, Any]:
        if operation == "KtOpsGeoRunDetail":
            return {"runOrError": {"__typename": "Run", **failed}}
        results = [{"runId": replacement, "creationTime": state["created"],
                    "repositoryOrigin": failed["repositoryOrigin"],
                    "tags": [{"key": "kortravel/operator-source-run", "value": run_id}]}] \
            if state["replaced"] else []
        return {"runsOrError": {"__typename": "Runs", "results": results}}

    async def fake_raw_gql(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        import time as _time

        preflight = _reexecute_preflight(query, failed)
        if preflight is not None:
            return preflight
        state.update(replaced=True, created=_time.time())
        raise httpx.ReadTimeout("lost")

    app.state.ops_rest.gql = fake_gql
    app.state.ops_rest.raw_gql = fake_raw_gql
    key = str(uuid.uuid4())
    first = _call(app, "POST", "/v1/ops/actions",
                  json={"action": "run.reexecute", "target": {"kind": "run", "id": run_id},
                        "reason": "일시 오류 재실행"},
                  headers={**ADMIN, "Idempotency-Key": key})
    assert first.json()["data"]["result"] == "unknown"
    # recover는 첫 시도가 만든 run을 찾는다 — 이 동작의 것이니 accepted(§4.9 상태 확인·복구).
    rec = _call(app, "POST", f"/v1/ops/actions/{key}/recover", headers=ADMIN)
    assert rec.status_code == 202
    assert rec.json()["data"]["result"] == "accepted"
    assert rec.json()["data"]["effect"] == {"run_id": replacement}


def test_revoked_action_cannot_expire_a_lease(app: FastAPI) -> None:
    actor, key = ADMIN["X-KTG-Actor"], str(uuid.uuid4())
    store = app.state.ops_rest.actions
    store.lease_seconds = 1

    async def seed() -> None:
        try:
            begun = await store.begin(
                actor=actor, action_id=key, tier=1,
                body={"action": "run.reexecute",
                      "target": {"kind": "run", "id": str(uuid.uuid4())}},
            )
            assert begun.kind == "new"
            await asyncio.sleep(1.1)
        finally:
            await app.state.ops_engine.dispose()

    async def check_lease() -> None:
        try:
            async with app.state.ops_engine.connect() as conn:
                row = (await conn.execute(text(
                    "SELECT state, result, lease_until < now() FROM ops.ops_action "
                    "WHERE actor = :actor AND action_id = CAST(:key AS uuid)"
                ), {"actor": actor, "key": key})).one()
                assert tuple(row) == ("in_progress", None, True)
        finally:
            await app.state.ops_engine.dispose()

    asyncio.run(seed())
    url = f"/v1/ops/actions/{key}"
    # 같은 작업자의 현재 권한은 실패 서명 조작뿐이다. 만료 처리도 쓰기에 해당한다.
    revoked = {**OPERATOR, "X-KTG-Actor": actor}
    assert _call(app, "GET", url, headers=revoked).status_code == 404
    assert _call(app, "POST", url + "/recover", headers=revoked).status_code == 404
    asyncio.run(check_lease())
    restored = _call(app, "GET", url, headers=ADMIN)
    assert restored.status_code == 200 and restored.json()["data"]["result"] == "unknown"


def test_stale_requery_cannot_resolve_a_newer_unknown_attempt(app: FastAPI) -> None:
    async def exercise() -> None:
        store = app.state.ops_rest.actions
        action_id, actor = str(uuid.uuid4()), ADMIN["X-KTG-Actor"]
        body = {"action": "run.cancel", "target": {"kind": "run", "id": str(uuid.uuid4())},
                "reason": "정상 종료 요청"}
        try:
            first = await store.begin(actor=actor, action_id=action_id, body=body, tier=2)
            observed = await store.complete(
                actor=actor, action_id=action_id, token=first.token, result="unknown",
                http_status=202,
            )
            retry = await store.reopen_for_recover(actor, action_id)
            current = await store.complete(
                actor=actor, action_id=action_id, token=retry, result="unknown", http_status=202,
            )
            assert current.attempt == observed.attempt + 1
            assert await store.resolve_observed(
                observed, result="accepted", http_status=202, effect=None, request_id=None,
            ) is None
            assert (await store.get(actor, action_id)).result == "unknown"
            resolved = await store.resolve_observed(
                current, result="accepted", http_status=202, effect=None, request_id=None,
            )
            assert resolved.attempt == current.attempt and resolved.resolved_by == "requery"
        finally:
            await app.state.ops_rest.engine.dispose()

    asyncio.run(exercise())


def test_resource_scope_and_partial_sources(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def transport(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return httpx.Response(200, json={"data": {
            "queued": {"count": 2}, "active": {"count": 0},
            "instance": {"concurrencyLimits": [], "runQueueConfig": {"maxConcurrentRuns": 8}},
        }})

    rest = app.state.ops_rest
    monkeypatch.setattr(rest, "_resource_http", httpx.AsyncClient(
        transport=httpx.MockTransport(transport), trust_env=False,
    ))
    monkeypatch.setattr(rest, "settings", rest.settings.model_copy(update={
        "ops_prometheus_url": "", "dagster_url": "http://127.0.0.1:11002",
        "dagster_graphql_url": None, "dagster_allowed_hosts": ("127.0.0.1",),
    }))
    path = "/v1/ops/resources"
    assert _call(app, "GET", path, headers=VIEWER).status_code == 403
    assert not calls
    response = _call(app, "GET", path + "?query=ignored", headers=ADMIN)
    assert response.headers["cache-control"] == "no-store"
    result = response.json()
    assert calls == ["/graphql"]
    queue = result["data"]["run_queue"]
    assert queue["counts_scope"] == queue["limit_scope"] == "instance"
    assert (queue["queued"], queue["in_progress"], queue["max_concurrent"]) == (2, 0, 8)
    assert result["data"]["hosts"] is None
    sources = {s["name"]: s["status"] for s in result["meta"]["sources"]}
    assert sources["prometheus"] == "unavailable"
    assert sources["dagster"] == "ok"
