"""T-290k §2g/§2h Dagster client recovery calls: terminate_run + fetch_run_states (mock httpx)."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from kortravelgeo.api._dagster_client import (
    DagsterTerminateError,
    fetch_run_states,
    terminate_run,
)
from kortravelgeo.core.job_recovery import OrchestratorRunState
from kortravelgeo.settings import Settings


class _FakeResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self._payload


class _FakeClient:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload
        self.calls: list[dict[str, Any]] = []

    async def post(self, url: str, json: dict[str, Any]) -> _FakeResponse:
        self.calls.append({"url": url, "json": json})
        return _FakeResponse(self._payload)


def _settings() -> Settings:
    return Settings(_env_file=None)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("SUCCESS", OrchestratorRunState.SUCCESS),
        ("FAILURE", OrchestratorRunState.FAILED),
        ("CANCELED", OrchestratorRunState.CANCELLED),
        ("STARTED", OrchestratorRunState.RUNNING),
        ("QUEUED", OrchestratorRunState.RUNNING),
        ("CANCELING", OrchestratorRunState.RUNNING),
        ("SUSPENDED", OrchestratorRunState.RUNNING),
        ("SOME_NEW_STATUS", OrchestratorRunState.UNKNOWN),
    ],
)
async def test_fetch_run_states_maps_status(
    status: str, expected: OrchestratorRunState
) -> None:
    client = _FakeClient(
        {
            "data": {
                "runsOrError": {
                    "__typename": "Runs",
                    "results": [{"runId": "r1", "status": status}],
                }
            }
        }
    )
    result = await fetch_run_states(_settings(), run_ids=["r1"], http_client=client)  # type: ignore[arg-type]
    assert result == {"r1": expected}
    assert client.calls[0]["json"]["variables"] == {"filter": {"runIds": ["r1"]}, "limit": 1}


@pytest.mark.asyncio
async def test_fetch_run_states_asks_once_and_absent_run_is_missing() -> None:
    client = _FakeClient(
        {
            "data": {
                "runsOrError": {
                    "__typename": "Runs",
                    "results": [{"runId": "r2", "status": "FAILURE"}],
                }
            }
        }
    )
    result = await fetch_run_states(_settings(), run_ids=["r1", "r2"], http_client=client)  # type: ignore[arg-type]
    assert result == {"r1": OrchestratorRunState.MISSING, "r2": OrchestratorRunState.FAILED}
    assert len(client.calls) == 1


_RUN_ID = "0b5f6c1e-3c1d-4c62-9b1a-6f1f4f0e2a11"


class _ScriptedClient:
    """준비한 응답을 차례로 돌려준다(Common `execute_run_action`은 여러 번 묻는다)."""

    def __init__(self, *payloads: dict[str, Any]) -> None:
        self._payloads = list(payloads)
        self.calls: list[dict[str, Any]] = []

    async def post(self, url: str, json: dict[str, Any]) -> _FakeResponse:
        self.calls.append({"url": url, "json": json})
        return _FakeResponse(self._payloads.pop(0))


def _run(status: str = "STARTED", *, location: str | None = None) -> dict[str, Any]:
    settings = _settings()
    return {
        "data": {
            "runOrError": {
                "__typename": "Run",
                "runId": _RUN_ID,
                "status": status,
                "canTerminate": status in {"QUEUED", "STARTING", "STARTED"},
                "jobName": "full_load",
                "mode": "default",
                "solidSelection": None,
                "stepKeysToExecute": None,
                "assetSelectionCount": 0,
                "assetCheckSelectionCount": 0,
                "repositoryOrigin": {
                    "repositoryLocationName": location
                    or settings.dagster_repository_location_name,
                    "repositoryName": settings.dagster_repository_name,
                },
                "tags": [],
            }
        }
    }


def _terminated(typename: str = "TerminateRunSuccess") -> dict[str, Any]:
    return {"data": {"terminateRun": {"__typename": typename, "run": {"runId": _RUN_ID}}}}


@pytest.mark.asyncio
async def test_terminate_run_rereads_then_safe_terminates_via_common() -> None:
    client = _ScriptedClient(_run(), _terminated())
    await terminate_run(_settings(), run_id=_RUN_ID, http_client=client)  # type: ignore[arg-type]
    assert len(client.calls) == 2
    assert {call["url"] for call in client.calls} == {"http://127.0.0.1:12502/graphql"}
    mutation = client.calls[1]["json"]
    assert "terminateRun" in mutation["query"]
    assert "SAFE_TERMINATE" in mutation["query"]
    assert mutation["variables"] == {"runId": _RUN_ID}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lookup",
    [
        {"data": {"runOrError": {"__typename": "RunNotFoundError"}}},
        _run(location="someone-elses-location"),
    ],
    ids=["gone", "other-code-location"],
)
async def test_terminate_run_gone_or_foreign_run_is_success_without_mutation(
    lookup: dict[str, Any],
) -> None:
    client = _ScriptedClient(lookup)
    await terminate_run(_settings(), run_id=_RUN_ID, http_client=client)  # type: ignore[arg-type]
    assert len(client.calls) == 1


@pytest.mark.asyncio
async def test_terminate_run_non_uuid_id_sends_nothing() -> None:
    client = _ScriptedClient()
    await terminate_run(_settings(), run_id="r1", http_client=client)  # type: ignore[arg-type]
    assert client.calls == []


@pytest.mark.asyncio
async def test_terminate_run_finished_run_raises_without_mutation() -> None:
    client = _ScriptedClient(_run("SUCCESS"))
    with pytest.raises(DagsterTerminateError, match="action_unavailable"):
        await terminate_run(_settings(), run_id=_RUN_ID, http_client=client)  # type: ignore[arg-type]
    assert len(client.calls) == 1


@pytest.mark.asyncio
async def test_terminate_run_failure_raises() -> None:
    client = _ScriptedClient(_run(), _terminated("TerminateRunFailure"))
    with pytest.raises(DagsterTerminateError, match="action_unavailable"):
        await terminate_run(_settings(), run_id=_RUN_ID, http_client=client)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_terminate_run_ssrf_guard_still_applies() -> None:
    from kortravelgeo.api._dagster_client import DagsterUrlConfigurationError

    settings = Settings(_env_file=None, dagster_url="http://evil.example:3000")
    client = _ScriptedClient(_run(), _terminated())
    with pytest.raises(DagsterUrlConfigurationError):
        await terminate_run(settings, run_id=_RUN_ID, http_client=client)  # type: ignore[arg-type]
    assert client.calls == []


@pytest.mark.asyncio
async def test_terminate_run_transport_error_propagates() -> None:
    class _BoomClient:
        async def post(self, url: str, json: dict[str, Any]) -> _FakeResponse:
            raise httpx.ConnectError("boom")

    with pytest.raises(httpx.HTTPError):
        await terminate_run(_settings(), run_id=_RUN_ID, http_client=_BoomClient())  # type: ignore[arg-type]
