"""Dagster observability router tests."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from kortravelgeo.api.app import create_app
from kortravelgeo.api.deps import get_client
from kortravelgeo.api.routers import dagster as dagster_mod
from kortravelgeo.dto.admin import OpsArtifact, RunFailureAlert
from kortravelgeo.settings import Settings, get_settings

_HEADERS = {"X-KTG-Actor": "dagster-test", "X-KTG-Roles": "source_file_viewer"}


def test_observability_budget_is_separate_and_bounded() -> None:
    from pydantic import ValidationError

    settings = Settings(_env_file=None, dagster_request_timeout_seconds=0.5)
    assert settings.dagster_request_timeout_seconds == 0.5
    assert settings.dagster_observability_timeout_seconds == 10.0
    assert (
        Settings(
            _env_file=None, dagster_observability_timeout_seconds=20
        ).dagster_observability_timeout_seconds
        == 20
    )
    for invalid in (0, 20.1, float("inf")):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, dagster_observability_timeout_seconds=invalid)


def _alert(run_id: str, *, acknowledged: bool = False, **overrides: Any) -> RunFailureAlert:
    fields: dict[str, Any] = {
        "run_id": run_id,
        "job_id": "job-1",
        "job_name": "db_backup",
        "job_kind": "db_backup",
        "status": "FAILURE",
        "error_code": "Failure",
        "run_failed_at": datetime(2026, 7, 10, tzinfo=UTC),
        "recorded_at": datetime(2026, 7, 10, tzinfo=UTC),
        "acknowledged_at": datetime(2026, 7, 10, 1, tzinfo=UTC) if acknowledged else None,
    }
    fields.update(overrides)
    return RunFailureAlert(**fields)


class _ArtifactClient:
    def __init__(
        self,
        artifacts_by_job_id: dict[str, OpsArtifact] | None = None,
        *,
        failure_alerts: dict[str, RunFailureAlert] | None = None,
        failure_alert_list: list[RunFailureAlert] | None = None,
    ) -> None:
        self.artifacts_by_job_id = artifacts_by_job_id or {}
        self.failure_alerts = failure_alerts or {}
        self.failure_alert_list = failure_alert_list or []
        self.calls: list[tuple[str, str | None]] = []
        self.list_calls: list[tuple[int, bool]] = []
        self.ack_calls: list[str] = []

    async def get_artifact_by_job_id(
        self,
        job_id: str,
        *,
        artifact_type: str | None = None,
    ) -> OpsArtifact | None:
        self.calls.append((job_id, artifact_type))
        return self.artifacts_by_job_id.get(job_id)

    async def get_run_failure_alert(self, run_id: str) -> RunFailureAlert | None:
        return self.failure_alerts.get(run_id)

    async def list_run_failure_alerts(
        self, *, limit: int = 50, unacknowledged_only: bool = True
    ) -> list[RunFailureAlert]:
        self.list_calls.append((limit, unacknowledged_only))
        return list(self.failure_alert_list)

    async def acknowledge_run_failure_alert(self, run_id: str) -> RunFailureAlert | None:
        self.ack_calls.append(run_id)
        return self.failure_alerts.get(run_id)


def _app(
    settings: Settings | None = None,
    *,
    artifact_client: _ArtifactClient | None = None,
):
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: (
        settings
        or Settings(
            _env_file=None,
            admin_trusted_proxy_cidrs="127.0.0.0/8",
            dagster_url="http://dagster.example:12502",
            dagster_allowed_hosts=("dagster.example",),
            dagster_request_timeout_seconds=1.0,
            geoip_gate_mode="off",
        )
    )
    app.dependency_overrides[get_client] = lambda: artifact_client or _ArtifactClient()
    return app


@pytest.mark.asyncio
async def test_dagster_summary_parses_graphql_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []

    async def _fake_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        assert client
        assert graphql_url == "http://dagster.example:12502/graphql"
        calls.append({"query": query, "variables": variables})
        return {
            "data": {
                "version": "1.9.99",
                "repositoryOrError": {
                    "__typename": "Repository",
                    "name": "__repository__",
                    "location": {"name": "kortravelgeo_dagster.definitions"},
                    "pipelines": [{"name": "mv_refresh", "isJob": True}],
                    "schedules": [
                        {
                            "name": "scheduled_backup",
                            "cronSchedule": "0 3 * * *",
                            "executionTimezone": "Asia/Seoul",
                            "scheduleState": {
                                "status": "RUNNING",
                                "ticks": [
                                    {
                                        "tickId": "tick-1",
                                        "status": "SUCCESS",
                                        "timestamp": 1710000000.0,
                                        "endTimestamp": 1710000010.0,
                                        "runIds": ["run-1"],
                                        "runKeys": ["scheduled"],
                                        "skipReason": None,
                                        "cursor": "cursor-1",
                                        "error": None,
                                    }
                                ],
                            },
                        }
                    ],
                    "sensors": [
                        {
                            "name": "run_failure_sensor",
                            "sensorState": {
                                "status": "STOPPED",
                                "ticks": [
                                    {
                                        "tickId": "sensor-tick-1",
                                        "status": "FAILURE",
                                        "timestamp": 1710000200.0,
                                        "endTimestamp": None,
                                        "runIds": [],
                                        "runKeys": [],
                                        "skipReason": None,
                                        "cursor": None,
                                        "error": {
                                            "message": "sensor failed",
                                            "stack": ["frame 1"],
                                            "className": "SensorFailure",
                                        },
                                    }
                                ],
                            },
                        }
                    ],
                    "assetNodes": [
                        {
                            "id": "asset-1",
                            "groupName": "ops",
                            "assetKey": {"path": ["db_backup_artifact"]},
                        }
                    ],
                },
                "activeRuns": {"__typename": "Runs", "results": []},
                "runsOrError": {
                    "__typename": "Runs",
                    "results": [
                        {
                            "runId": "run-1",
                            "jobName": "mv_refresh",
                            "status": "SUCCESS",
                            "startTime": 1.0,
                            "endTime": 2.0,
                            "updateTime": 2.0,
                            "tags": [{"key": "dagster/job", "value": "mv_refresh"}],
                        }
                    ],
                },
            }
        }

    monkeypatch.setattr(dagster_mod, "_post_graphql", _fake_post_graphql)

    transport = httpx.ASGITransport(app=_app(), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary?page_size=3", headers=_HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert "duration_ms" in body["meta"]
    data = body["data"]
    assert data["status"] == "ok"
    assert data["dagster_url"] == "http://dagster.example:12502"
    assert data["graphql_url"] == "http://dagster.example:12502/graphql"
    assert data["version"] == "1.9.99"
    assert data["repository_count"] == 1
    assert data["job_count"] == 1
    assert data["asset_count"] == 1
    assert data["schedule_count"] == 1
    assert data["sensor_count"] == 1
    assert data["run_counts"] == {"SUCCESS": 1}
    assert data["repositories"][0]["schedules"][0]["recent_ticks"][0]["run_ids"] == ["run-1"]
    assert data["repositories"][0]["sensors"][0]["recent_ticks"][0]["error"] == {
        "message": "sensor failed",
        "stack": ["frame 1"],
        "class_name": "SensorFailure",
    }
    assert data["repositories"][0]["asset_groups"] == [
        {"group_name": "ops", "asset_count": 1, "assets": ["db_backup_artifact"]}
    ]
    assert data["recent_runs"][0]["run_id"] == "run-1"
    # Scoped to geo's own code location (dagster-shared stage 3): the selector and the
    # ``.dagster/repository`` run-tag label both come from settings.
    assert calls == [
        {
            "query": dagster_mod._DAGSTER_SUMMARY_QUERY,
            "variables": {
                "limit": 3,
                "repositoryLocationName": "kortravelgeo_dagster.definitions",
                "repositoryName": "__repository__",
                "repositoryLabel": "__repository__@kortravelgeo_dagster.definitions",
            },
        },
    ]


@pytest.mark.asyncio
async def test_dagster_run_detail_parses_graphql_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []
    artifact = OpsArtifact(
        artifact_id="artifact-1",
        artifact_type="db_backup",
        state="available",
        storage_kind="local_file",
        storage_uri="/backups/backup-r1.tar.zst",
        display_name="backup-r1.tar.zst",
        media_type="application/zstd",
        compression="zstd",
        size_bytes=12345,
        sha256="a" * 64,
        job_id="job-1",
        manifest={},
        created_at=datetime(2026, 7, 9, tzinfo=UTC),
    )
    artifact_client = _ArtifactClient({"job-1": artifact})

    async def _fake_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        assert client
        assert graphql_url == "http://dagster.example:12502/graphql"
        calls.append({"query": query, "variables": variables})
        return {
            "data": {
                "runOrError": {
                    "__typename": "Run",
                    "runId": "run-1",
                    "jobName": "db_backup",
                    "status": "FAILURE",
                    "startTime": 1710000000.0,
                    "endTime": 1710000030.0,
                    "updateTime": 1710000030.0,
                    "tags": [
                        {"key": "dagster/job", "value": "db_backup"},
                        {"key": "kor_travel_geo.job_id", "value": "job-1"},
                    ],
                    "repositoryOrigin": {
                        "repositoryLocationName": "kortravelgeo_dagster.definitions",
                        "repositoryName": "__repository__",
                    },
                    "eventConnection": {
                        "cursor": "event-cursor-1",
                        "hasMore": True,
                        "events": [
                            {
                                "__typename": "StepStartEvent",
                                "message": "step started",
                                "timestamp": "1710000001.0",
                                "level": "INFO",
                                "stepKey": "backup",
                                "eventType": "STEP_START",
                            },
                            {
                                "__typename": "RunFailureEvent",
                                "message": "run failed",
                                "timestamp": "1710000030.0",
                                "level": "ERROR",
                                "stepKey": None,
                                "eventType": "RUN_FAILURE",
                                "error": {
                                    "message": "boom",
                                    "stack": ["traceback"],
                                    "className": "RuntimeError",
                                },
                            },
                        ],
                    },
                }
            }
        }

    monkeypatch.setattr(dagster_mod, "_post_graphql", _fake_post_graphql)

    transport = httpx.ASGITransport(
        app=_app(artifact_client=artifact_client),
        client=("127.0.0.1", 12345),
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/v1/ops/legacy-dagster/runs/run-1?page_size=5&after=cursor-0",
            headers=_HEADERS,
        )

    assert response.status_code == 200
    body = response.json()
    data = body["data"]
    assert data["status"] == "ok"
    assert data["run"]["run_id"] == "run-1"
    assert data["run"]["status"] == "FAILURE"
    assert data["backup_artifact"]["artifact_id"] == "artifact-1"
    assert data["backup_artifact"]["display_name"] == "backup-r1.tar.zst"
    assert data["backup_artifact"]["state"] == "available"
    assert data["backup_artifact"]["size_bytes"] == 12345
    assert data["backup_artifact"]["download_url"].startswith(
        "/v1/admin/backups/artifact-1/download?token="
    )
    assert data["event_cursor"] == "event-cursor-1"
    assert data["event_has_more"] is True
    assert data["events"][0]["dagster_event_type"] == "STEP_START"
    assert data["events"][1]["error"] == {
        "message": "boom",
        "stack": ["traceback"],
        "class_name": "RuntimeError",
    }
    assert calls == [
        {
            "query": dagster_mod._DAGSTER_RUN_DETAIL_QUERY,
            "variables": {"runId": "run-1", "eventLimit": 5, "afterCursor": "cursor-0"},
        },
    ]
    assert artifact_client.calls == [("job-1", "db_backup")]


@pytest.mark.asyncio
async def test_dagster_run_detail_returns_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fake_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        assert client
        assert graphql_url
        assert variables
        assert query
        return {
            "data": {
                "runOrError": {
                    "__typename": "RunNotFoundError",
                    "message": "Run not found",
                    "runId": "missing-run",
                }
            }
        }

    monkeypatch.setattr(dagster_mod, "_post_graphql", _fake_post_graphql)

    transport = httpx.ASGITransport(app=_app(), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/runs/missing-run", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "not_found"
    assert data["run"] is None
    assert data["events"] == []
    assert data["errors"] == ["Run not found"]


@pytest.mark.asyncio
async def test_dagster_summary_returns_unavailable_when_graphql_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _raise_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        assert client
        assert graphql_url
        assert variables
        assert query
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(dagster_mod, "_post_graphql", _raise_post_graphql)

    transport = httpx.ASGITransport(app=_app(), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "unavailable"
    assert data["repository_count"] == 0
    assert data["recent_runs"] == []
    # Sanitized: class name tag only, never the raw exception text.
    assert data["errors"] == ["Dagster 요청 실패 (ConnectError)"]
    assert "connection refused" not in data["errors"][0]


@pytest.mark.asyncio
async def test_dagster_summary_sanitizes_http_status_error_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _raise_status_error(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        assert client
        assert variables
        assert query
        request = httpx.Request("POST", graphql_url)
        response = httpx.Response(500, request=request)
        raise httpx.HTTPStatusError(
            f"Server error '500 Internal Server Error' for url '{graphql_url}'",
            request=request,
            response=response,
        )

    monkeypatch.setattr(dagster_mod, "_post_graphql", _raise_status_error)

    transport = httpx.ASGITransport(app=_app(), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "unavailable"
    # The internal Dagster host/URL must never reach the client.
    assert data["errors"] == ["Dagster 요청 실패 (HTTPStatusError)"]
    assert "dagster.example" not in data["errors"][0]
    assert "12502" not in data["errors"][0]


@pytest.mark.asyncio
async def test_dagster_run_detail_sanitizes_http_status_error_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _raise_status_error(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        assert client
        assert variables
        assert query
        request = httpx.Request("POST", graphql_url)
        response = httpx.Response(502, request=request)
        raise httpx.HTTPStatusError(
            f"Server error '502 Bad Gateway' for url '{graphql_url}'",
            request=request,
            response=response,
        )

    monkeypatch.setattr(dagster_mod, "_post_graphql", _raise_status_error)

    transport = httpx.ASGITransport(app=_app(), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/runs/run-1", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "unavailable"
    assert data["errors"] == ["Dagster 요청 실패 (HTTPStatusError)"]
    assert "dagster.example" not in data["errors"][0]


def test_graphql_error_message_falls_back_to_generic_without_message() -> None:
    # Structured error lacking ``message`` -> generic, never echo the raw structure.
    assert (
        dagster_mod._graphql_error_message({"locations": [{"line": 1, "column": 2}]})
        == "Dagster GraphQL 오류 응답"
    )
    # Non-dict raw error -> generic, does not echo the raw string.
    assert dagster_mod._graphql_error_message("internal detail") == "Dagster GraphQL 오류 응답"


@pytest.mark.asyncio
async def test_dagster_summary_rejects_disallowed_url_before_http_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        _env_file=None,
        admin_trusted_proxy_cidrs="127.0.0.0/8",
        dagster_url="http://169.254.169.254:12502",
        dagster_allowed_hosts=("127.0.0.1",),
        geoip_gate_mode="off",
    )

    async def _unexpected_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        assert client
        assert graphql_url
        assert variables
        assert query
        raise AssertionError("disallowed Dagster URL must not be requested")

    monkeypatch.setattr(dagster_mod, "_post_graphql", _unexpected_post_graphql)

    transport = httpx.ASGITransport(app=_app(settings), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "error"
    assert data["repository_count"] == 0
    assert data["errors"] == ["dagster_url host is not in dagster_allowed_hosts"]
    assert data["dagster_url"] == ""


@pytest.mark.asyncio
async def test_dagster_run_detail_graphql_error_extracts_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fake_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        assert client
        assert graphql_url
        assert variables
        assert query
        return {
            "errors": [
                {
                    "message": "Field 'bogus' doesn't exist",
                    "locations": [{"line": 3, "column": 5}],
                    "path": ["runOrError"],
                }
            ]
        }

    monkeypatch.setattr(dagster_mod, "_post_graphql", _fake_post_graphql)

    transport = httpx.ASGITransport(app=_app(), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/runs/run-1", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "error"
    assert data["errors"] == ["Field 'bogus' doesn't exist"]
    assert "locations" not in data["errors"][0]


def test_dagster_summary_openapi_path_is_mounted() -> None:
    paths = set(_app().openapi()["paths"])

    assert "/v1/ops/legacy-dagster/runs/{run_id}" in paths
    assert "/v1/ops/legacy-dagster/summary" in paths
    assert "/v1/ops/legacy-dagster/run-failures" in paths
    assert "/v1/ops/legacy-dagster/runs/{run_id}/ack" in paths


# --- T-290h: schedule overdue computation (pure) -----------------------------------


def test_schedule_overdue_flags_missed_running_schedule() -> None:
    # last tick 1000s ago; interval 60, grace 100 -> 1000 > 160 -> overdue.
    assert (
        dagster_mod._schedule_overdue(
            status="RUNNING",
            last_tick_ts=0.0,
            future_ticks=[60.0, 120.0],
            now_ts=1000.0,
            grace_seconds=100.0,
        )
        is True
    )


def test_schedule_overdue_within_grace_not_flagged() -> None:
    # last tick 100s ago; interval 60 + grace 100 = 160 -> 100 <= 160 -> not overdue.
    assert (
        dagster_mod._schedule_overdue(
            status="RUNNING",
            last_tick_ts=0.0,
            future_ticks=[60.0, 120.0],
            now_ts=100.0,
            grace_seconds=100.0,
        )
        is False
    )


def test_schedule_overdue_ignores_stopped_schedule() -> None:
    assert (
        dagster_mod._schedule_overdue(
            status="STOPPED",
            last_tick_ts=0.0,
            future_ticks=[60.0, 120.0],
            now_ts=1_000_000.0,
            grace_seconds=0.0,
        )
        is False
    )


def test_schedule_overdue_needs_two_future_ticks() -> None:
    assert (
        dagster_mod._schedule_overdue(
            status="RUNNING",
            last_tick_ts=0.0,
            future_ticks=[60.0],
            now_ts=1_000_000.0,
            grace_seconds=0.0,
        )
        is False
    )


def test_schedule_overdue_without_last_tick_not_flagged() -> None:
    assert (
        dagster_mod._schedule_overdue(
            status="RUNNING",
            last_tick_ts=None,
            future_ticks=[60.0, 120.0],
            now_ts=1_000_000.0,
            grace_seconds=0.0,
        )
        is False
    )


# --- T-290h: run-failure alerts endpoints + run-detail surface ---------------------


@pytest.mark.asyncio
async def test_dagster_run_failures_lists_unacknowledged() -> None:
    client_stub = _ArtifactClient(failure_alert_list=[_alert("run-a"), _alert("run-b")])
    transport = httpx.ASGITransport(
        app=_app(artifact_client=client_stub), client=("127.0.0.1", 12345)
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/v1/ops/legacy-dagster/run-failures?limit=25", headers=_HEADERS
        )

    assert response.status_code == 200
    data = response.json()["data"]
    assert [a["run_id"] for a in data["alerts"]] == ["run-a", "run-b"]
    assert data["alerts"][0]["error_code"] == "Failure"
    assert data["alerts"][0]["acknowledged_at"] is None
    assert "checked_at" in data
    # default is unacknowledged-only, honoring the requested limit.
    assert client_stub.list_calls == [(25, True)]


@pytest.mark.asyncio
async def test_dagster_run_failures_include_acknowledged() -> None:
    client_stub = _ArtifactClient(failure_alert_list=[_alert("run-a", acknowledged=True)])
    transport = httpx.ASGITransport(
        app=_app(artifact_client=client_stub), client=("127.0.0.1", 12345)
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/v1/ops/legacy-dagster/run-failures?include_acknowledged=true", headers=_HEADERS
        )

    assert response.status_code == 200
    assert client_stub.list_calls == [(50, False)]


@pytest.mark.asyncio
async def test_dagster_run_failure_ack_returns_alert() -> None:
    client_stub = _ArtifactClient(failure_alerts={"run-a": _alert("run-a", acknowledged=True)})
    transport = httpx.ASGITransport(
        app=_app(artifact_client=client_stub), client=("127.0.0.1", 12345)
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/v1/ops/legacy-dagster/runs/run-a/ack", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["run_id"] == "run-a"
    assert data["acknowledged_at"] is not None
    assert client_stub.ack_calls == ["run-a"]


@pytest.mark.asyncio
async def test_dagster_run_failure_ack_not_found_returns_404() -> None:
    client_stub = _ArtifactClient()  # no alert for "missing"
    transport = httpx.ASGITransport(
        app=_app(artifact_client=client_stub), client=("127.0.0.1", 12345)
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/v1/ops/legacy-dagster/runs/missing/ack", headers=_HEADERS)

    assert response.status_code == 404
    assert client_stub.ack_calls == ["missing"]


@pytest.mark.asyncio
async def test_dagster_run_detail_surfaces_failure_alert(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client_stub = _ArtifactClient(failure_alerts={"run-1": _alert("run-1")})

    async def _fake_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        return {
            "data": {
                "runOrError": {
                    "__typename": "Run",
                    "runId": "run-1",
                    "jobName": "db_backup",
                    "status": "FAILURE",
                    "tags": [],
                    "repositoryOrigin": {
                        "repositoryLocationName": "kortravelgeo_dagster.definitions",
                        "repositoryName": "__repository__",
                    },
                    "eventConnection": {"cursor": None, "hasMore": False, "events": []},
                }
            }
        }

    monkeypatch.setattr(dagster_mod, "_post_graphql", _fake_post_graphql)
    transport = httpx.ASGITransport(
        app=_app(artifact_client=client_stub), client=("127.0.0.1", 12345)
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/runs/run-1", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "ok"
    assert data["failure_alert"]["run_id"] == "run-1"
    assert data["failure_alert"]["error_code"] == "Failure"
    assert data["errors"] == []


@pytest.mark.asyncio
async def test_dagster_summary_surfaces_next_tick_and_overdue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # RUNNING schedule whose last tick is far in the past with a small future interval
    # -> overdue; the summary handler uses real now(), so a year-2001 last tick is stale.
    async def _fake_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        return {
            "data": {
                "version": "1.13.13",
                "repositoryOrError": {
                    "__typename": "Repository",
                    "name": "__repository__",
                    "location": {"name": "loc"},
                    "pipelines": [],
                    "schedules": [
                        {
                            "name": "scheduled_backup",
                            "cronSchedule": "0 3 * * *",
                            "executionTimezone": "Asia/Seoul",
                            "scheduleState": {
                                "status": "RUNNING",
                                "ticks": [
                                    {
                                        "tickId": "t1",
                                        "status": "SUCCESS",
                                        "timestamp": 1_000_000_000.0,
                                        "endTimestamp": None,
                                        "runIds": [],
                                        "runKeys": [],
                                        "skipReason": None,
                                        "cursor": None,
                                        "error": None,
                                    }
                                ],
                            },
                            "futureTicks": {
                                "results": [
                                    {"timestamp": 1_000_000_060.0},
                                    {"timestamp": 1_000_000_120.0},
                                ]
                            },
                        }
                    ],
                    "sensors": [],
                    "assetNodes": [],
                },
                "activeRuns": {"__typename": "Runs", "results": []},
                "runsOrError": {"__typename": "Runs", "results": []},
            }
        }

    monkeypatch.setattr(dagster_mod, "_post_graphql", _fake_post_graphql)
    transport = httpx.ASGITransport(app=_app(), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)

    assert response.status_code == 200
    schedule = response.json()["data"]["repositories"][0]["schedules"][0]
    assert schedule["next_tick_at"] == 1_000_000_060.0
    assert schedule["overdue"] is True


def _empty_summary_payload() -> dict[str, Any]:
    return {
        "data": {
            "repositoryOrError": {
                "__typename": "Repository",
                "name": "__repository__",
                "location": {"name": "kortravelgeo_dagster.definitions"},
            },
            "activeRuns": {"__typename": "Runs", "results": []},
            "runsOrError": {"__typename": "Runs", "results": []},
        }
    }


@pytest.mark.asyncio
async def test_dagster_summary_returns_public_url_not_allowlisted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Browser-facing dagster_url echoes the public domain (T-290) even though its host
    is not in dagster_allowed_hosts; the backend GraphQL target stays the internal host.
    """
    settings = Settings(
        _env_file=None,
        admin_trusted_proxy_cidrs="127.0.0.0/8",
        dagster_url="http://dagster.example:12502",
        dagster_public_url="https://geo-dagster.digitie.mywire.org/",
        dagster_allowed_hosts=("dagster.example",),
        dagster_request_timeout_seconds=1.0,
        geoip_gate_mode="off",
    )

    async def _fake_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        # Backend GraphQL still targets the internal, allowlisted host.
        assert graphql_url == "http://dagster.example:12502/graphql"
        return _empty_summary_payload()

    monkeypatch.setattr(dagster_mod, "_post_graphql", _fake_post_graphql)

    transport = httpx.ASGITransport(app=_app(settings), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "ok"
    # Browser-facing URL = public domain (trailing slash normalized; host not allowlisted).
    assert data["dagster_url"] == "https://geo-dagster.digitie.mywire.org"
    # Backend GraphQL URL stays internal.
    assert data["graphql_url"] == "http://dagster.example:12502/graphql"


@pytest.mark.asyncio
async def test_dagster_summary_unavailable_uses_validated_public_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        _env_file=None,
        admin_trusted_proxy_cidrs="127.0.0.0/8",
        dagster_url="http://dagster.example:12502",
        dagster_public_url="https://geo-dagster.digitie.mywire.org/",
        dagster_allowed_hosts=("dagster.example",),
        dagster_request_timeout_seconds=1.0,
        geoip_gate_mode="off",
    )

    async def _raise_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        assert client
        assert graphql_url == "http://dagster.example:12502/graphql"
        assert variables
        assert query
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(dagster_mod, "_post_graphql", _raise_post_graphql)

    transport = httpx.ASGITransport(app=_app(settings), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "unavailable"
    # Outage summaries reuse the validated/normalized browser-facing URL.
    assert data["dagster_url"] == "https://geo-dagster.digitie.mywire.org"
    assert data["errors"] == ["Dagster 요청 실패 (ConnectError)"]


@pytest.mark.asyncio
async def test_dagster_summary_invalid_public_url_is_not_echoed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        _env_file=None,
        admin_trusted_proxy_cidrs="127.0.0.0/8",
        dagster_url="http://dagster.example:12502",
        dagster_public_url="javascript:alert(1)",
        dagster_allowed_hosts=("dagster.example",),
        dagster_request_timeout_seconds=1.0,
        geoip_gate_mode="off",
    )

    async def _unexpected_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        assert client
        assert graphql_url
        assert variables
        assert query
        raise AssertionError("invalid public URL must fail before Dagster is requested")

    monkeypatch.setattr(dagster_mod, "_post_graphql", _unexpected_post_graphql)

    transport = httpx.ASGITransport(app=_app(settings), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "error"
    assert data["errors"] == ["dagster_public_url scheme must be http or https"]
    assert data["dagster_url"] == "http://dagster.example:12502"
    assert "javascript:alert(1)" not in str(data)


@pytest.mark.asyncio
async def test_dagster_summary_dagster_url_falls_back_to_internal_when_public_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Empty dagster_public_url -> dagster_url falls back to the internal dagster_url."""

    async def _fake_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        return _empty_summary_payload()

    monkeypatch.setattr(dagster_mod, "_post_graphql", _fake_post_graphql)

    # Default _app() settings leave dagster_public_url unset (empty).
    transport = httpx.ASGITransport(app=_app(), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "ok"
    # Falls back to the internal dagster_url.
    assert data["dagster_url"] == "http://dagster.example:12502"
    assert data["graphql_url"] == "http://dagster.example:12502/graphql"


@pytest.mark.asyncio
async def test_dagster_summary_invalid_graphql_url_is_not_echoed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A bad dagster_graphql_url makes _dagster_urls raise; the config-error summary must
    # sanitize graphql_url to "" rather than echoing the raw candidate (#443).
    settings = Settings(
        _env_file=None,
        admin_trusted_proxy_cidrs="127.0.0.0/8",
        dagster_url="http://dagster.example:12502",
        dagster_graphql_url="javascript:alert(1)",
        dagster_allowed_hosts=("dagster.example",),
        dagster_request_timeout_seconds=1.0,
        geoip_gate_mode="off",
    )

    async def _unexpected_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        raise AssertionError("invalid graphql URL must fail before Dagster is requested")

    monkeypatch.setattr(dagster_mod, "_post_graphql", _unexpected_post_graphql)

    transport = httpx.ASGITransport(app=_app(settings), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "error"
    assert data["errors"] == ["dagster_graphql_url scheme must be http or https"]
    assert data["graphql_url"] == ""
    # dagster_url still resolves (valid); the raw graphql value must not appear anywhere.
    assert data["dagster_url"] == "http://dagster.example:12502"
    assert "javascript:alert(1)" not in str(data)


@pytest.mark.asyncio
async def test_dagster_run_detail_config_error_sanitizes_urls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The run-detail config-error path echoed both dagster_url and graphql_url raw (#443).
    # Both must be sanitized — here to "" since the sole (invalid) URL is dagster_url.
    settings = Settings(
        _env_file=None,
        admin_trusted_proxy_cidrs="127.0.0.0/8",
        dagster_url="javascript:alert(1)",
        dagster_allowed_hosts=("dagster.example",),
        dagster_request_timeout_seconds=1.0,
        geoip_gate_mode="off",
    )

    async def _unexpected_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_RUN_DETAIL_QUERY,
    ) -> dict[str, Any]:
        raise AssertionError("invalid dagster_url must fail before Dagster is requested")

    monkeypatch.setattr(dagster_mod, "_post_graphql", _unexpected_post_graphql)

    transport = httpx.ASGITransport(app=_app(settings), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/runs/run-123", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "error"
    assert data["dagster_url"] == ""
    assert data["graphql_url"] == ""
    assert "javascript:alert(1)" not in str(data)


# dagster-shared stage 3: on a shared webserver the instance also holds other projects'
# code locations and runs. geo's admin API must only ever surface its own.


@pytest.mark.asyncio
async def test_dagster_summary_reports_missing_own_location_without_falling_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fake_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        return {
            "data": {
                "version": "1.13.24",
                "repositoryOrError": {
                    "__typename": "RepositoryNotFoundError",
                    "message": "Could not find a repository named __repository__",
                },
                "activeRuns": {"__typename": "Runs", "results": []},
                "runsOrError": {"__typename": "Runs", "results": []},
            }
        }

    monkeypatch.setattr(dagster_mod, "_post_graphql", _fake_post_graphql)
    transport = httpx.ASGITransport(app=_app(), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "error"
    assert data["repository_count"] == 0
    assert data["repositories"] == []
    assert data["errors"] == ["Could not find a repository named __repository__"]


def test_dagster_summary_query_is_location_scoped() -> None:
    """The query text itself must not list every repository or every run.

    ``repositoriesOrError`` and an unfiltered ``runsOrError`` would return other projects'
    data on the shared webserver; the selector/filter variables must actually be used.
    """
    query = dagster_mod._DAGSTER_SUMMARY_QUERY
    assert "repositoriesOrError" not in query
    assert "repositoryLocationName: $repositoryLocationName" in query
    assert "repositoryName: $repositoryName" in query
    assert '{ key: ".dagster/repository", value: $repositoryLabel }' in query


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "origin",
    [
        {
            "repositoryLocationName": "kortravelmap.dagster.definitions",
            "repositoryName": "__repository__",
        },
        {"repositoryLocationName": "kortravelgeo_dagster.definitions", "repositoryName": "other"},
        None,
    ],
)
async def test_dagster_run_detail_hides_runs_from_other_locations(
    monkeypatch: pytest.MonkeyPatch, origin: dict[str, str] | None
) -> None:
    client_stub = _ArtifactClient(failure_alerts={"run-x": _alert("run-x")})

    async def _fake_post_graphql(
        client: httpx.AsyncClient,
        graphql_url: str,
        variables: dict[str, object],
        query: str = dagster_mod._DAGSTER_SUMMARY_QUERY,
    ) -> dict[str, Any]:
        return {
            "data": {
                "runOrError": {
                    "__typename": "Run",
                    "runId": "run-x",
                    "jobName": "secret_other_job",
                    "status": "FAILURE",
                    "tags": [{"key": "kor_travel_geo.job_id", "value": "job-1"}],
                    "repositoryOrigin": origin,
                    "eventConnection": {
                        "cursor": "c1",
                        "hasMore": False,
                        "events": [{"__typename": "MessageEvent", "message": "other data"}],
                    },
                }
            }
        }

    monkeypatch.setattr(dagster_mod, "_post_graphql", _fake_post_graphql)
    transport = httpx.ASGITransport(
        app=_app(artifact_client=client_stub), client=("127.0.0.1", 12345)
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/runs/run-x", headers=_HEADERS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "not_found"
    assert data["run"] is None
    assert data["events"] == []
    assert data["failure_alert"] is None
    assert data["backup_artifact"] is None
    assert "secret_other_job" not in response.text
    assert "other data" not in response.text
    # geo's own DB is not consulted for a run that is not geo's.
    assert client_stub.calls == []


@pytest.mark.asyncio
async def test_summary_includes_old_active_runs_and_deduplicates_recent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake(**kwargs: Any) -> dict[str, Any]:
        assert "activeRuns: runsOrError" in dagster_mod._DAGSTER_SUMMARY_QUERY
        assert (
            "statuses: [NOT_STARTED, QUEUED, STARTING, STARTED, CANCELING]"
            in dagster_mod._DAGSTER_SUMMARY_QUERY
        )
        return {
            "data": {
                "repositoryOrError": {
                    "__typename": "Repository",
                    "name": "__repository__",
                    "location": {"name": "kortravelgeo_dagster.definitions"},
                },
                "runsOrError": {
                    "__typename": "Runs",
                    "results": [
                        {"runId": "recent", "status": "STARTED"},
                        {"runId": "done", "status": "SUCCESS"},
                    ],
                },
                "activeRuns": {
                    "__typename": "Runs",
                    "results": [
                        {"runId": "old-active", "status": "STARTED", "startTime": 1},
                        {"runId": "recent", "status": "STARTED"},
                    ],
                },
            }
        }

    monkeypatch.setattr(dagster_mod, "_post_graphql", fake)
    transport = httpx.ASGITransport(app=_app(), client=("127.0.0.1", 12345))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/ops/legacy-dagster/summary", headers=_HEADERS)
    data = response.json()["data"]
    assert data["status"] == "ok"
    assert [run["run_id"] for run in data["recent_runs"]] == ["old-active", "recent", "done"]
    assert data["run_counts"] == {"STARTED": 2, "SUCCESS": 1}


@pytest.mark.asyncio
async def test_graphql_response_limit_stops_reading_before_unbounded_payload() -> None:
    consumed: list[int] = []

    class Chunks(httpx.AsyncByteStream):
        async def __aiter__(self):
            for index in range(3):
                consumed.append(index)
                yield b" " * (3 * 1024 * 1024)

    transport = httpx.MockTransport(lambda request: httpx.Response(200, stream=Chunks()))
    async with httpx.AsyncClient(transport=transport) as client:
        with pytest.raises(ValueError, match="4 MiB"):
            await dagster_mod._post_graphql(client, "http://dagster.example/graphql", {})
    assert consumed == [0, 1]


@pytest.mark.asyncio
async def test_slow_graphql_chunks_cannot_extend_total_deadline() -> None:
    import asyncio
    from time import monotonic

    class Chunks(httpx.AsyncByteStream):
        async def __aiter__(self):
            while True:
                await asyncio.sleep(0.005)
                yield b" "

    transport = httpx.MockTransport(lambda request: httpx.Response(200, stream=Chunks()))
    async with httpx.AsyncClient(transport=transport, timeout=0.03) as client:
        started = monotonic()
        with pytest.raises(httpx.ReadTimeout, match="전체 응답 시간 상한"):
            await dagster_mod._post_graphql(client, "http://dagster.example/graphql", {})
        assert monotonic() - started < 0.2


def test_tick_history_uses_limited_queries_without_full_history_batch_rank() -> None:
    assert (
        dagster_mod._DAGSTER_SUMMARY_QUERY.count(
            "ticks(limit: 3, statuses: [STARTED, SKIPPED, SUCCESS, FAILURE])"
        )
        == 2
    )


@pytest.mark.asyncio
async def test_dagster_run_action_requires_destructive_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from uuid import UUID

    run_id = "b44ad60d-63bc-41fe-a516-4e75679321c7"
    calls: list[dict[str, Any]] = []

    async def execute(_graphql: Any, **kwargs: Any) -> UUID:
        calls.append(kwargs)
        return kwargs["run_id"]

    monkeypatch.setattr(dagster_mod, "execute_run_action", execute)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=_app()),
        base_url="http://testserver",
    ) as client:
        url = f"/v1/ops/legacy-dagster/runs/{run_id}/action"
        denied = await client.post(url, json={"action": "force-cancel"}, headers=_HEADERS)
        assert denied.status_code == 403
        assert not calls
        allowed = await client.post(
            url,
            json={"action": "force-cancel"},
            headers={**_HEADERS, "X-KTG-Roles": "destructive_admin"},
        )
    assert allowed.status_code == 200
    assert allowed.json() == {"action": "force-cancel", "run_id": run_id}
    assert len(calls) == 1
    assert calls[0]["run_id"] == UUID(run_id)
    assert calls[0]["location_name"] == "kortravelgeo_dagster.definitions"
