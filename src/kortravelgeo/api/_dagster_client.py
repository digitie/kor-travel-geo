"""Backend Dagster GraphQL client — SSRF-guarded URL resolution + launchRun trigger.

Shared by the ops console REST/bridge (:mod:`kortravelgeo.api.ops_rest`,
:mod:`kortravelgeo.api.ops_bridge`, T-329) and the API→Dagster launch adapter
(T-290g, dagster-boundary §7). Every backend call targets the **internal**
``dagster_url`` on the ``dagster_allowed_hosts`` SSRF allowlist; the browser-facing public
URL is resolved separately (:attr:`_DagsterUrls.public_url`) and is never fetched here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID

import httpx
from kortravelcommon.dagster_ops import RunAction, RunControlError, execute_run_action

from kortravelgeo.core.job_recovery import OrchestratorRunState
from kortravelgeo.infra.ops_calllog import call_log_client_kwargs
from kortravelgeo.settings import Settings

_ALLOWED_DAGSTER_SCHEMES = {"http", "https"}


class DagsterUrlConfigurationError(ValueError):
    """Dagster URL settings failed the backend SSRF allowlist."""


class DagsterLaunchError(RuntimeError):
    """A Dagster ``launchRun`` mutation did not return a run id (config-invalid, not
    found, unauthorized, ...)."""


class DagsterTerminateError(RuntimeError):
    """A graceful terminate was refused or failed for a reason other than the run being
    already gone (RunNotFound is treated as success — no live run of ours is left)."""


@dataclass(frozen=True)
class _DagsterUrls:
    dagster_url: str
    graphql_url: str
    # Browser-facing URL echoed to the admin UI (iframe/links). Validated as http/https
    # with a host, but NOT restricted to ``dagster_allowed_hosts`` (that allowlist guards
    # backend GraphQL calls only; the public URL is never fetched server-side).
    public_url: str


def _candidate_graphql_url(settings: Settings) -> str:
    if settings.dagster_graphql_url:
        return settings.dagster_graphql_url
    return f"{settings.dagster_url.rstrip('/')}/graphql"


def _normalised_allowed_hosts(settings: Settings) -> set[str]:
    return {
        host.strip().lower().rstrip(".")
        for host in settings.dagster_allowed_hosts
        if host.strip()
    }


def _validated_http_url(
    raw_url: str,
    *,
    setting_name: str,
    allowed_hosts: set[str] | None,
    require_graphql_path: bool = False,
) -> str:
    # ``allowed_hosts=None`` skips the SSRF host allowlist (used for the browser-facing
    # public URL, which is only echoed to the client and never fetched server-side).
    value = raw_url.strip()
    parsed = urlsplit(value)
    scheme = parsed.scheme.lower()
    if scheme not in _ALLOWED_DAGSTER_SCHEMES:
        raise DagsterUrlConfigurationError(f"{setting_name} scheme must be http or https")
    if parsed.username is not None or parsed.password is not None:
        raise DagsterUrlConfigurationError(f"{setting_name} must not include userinfo")
    hostname = parsed.hostname
    if hostname is None:
        raise DagsterUrlConfigurationError(f"{setting_name} host is required")
    if allowed_hosts is not None and hostname.lower().rstrip(".") not in allowed_hosts:
        raise DagsterUrlConfigurationError(
            f"{setting_name} host is not in dagster_allowed_hosts"
        )
    if parsed.query or parsed.fragment:
        raise DagsterUrlConfigurationError(
            f"{setting_name} must not include query or fragment"
        )
    if require_graphql_path and not parsed.path.rstrip("/").endswith("/graphql"):
        raise DagsterUrlConfigurationError(f"{setting_name} path must end with /graphql")
    return urlunsplit((scheme, parsed.netloc, parsed.path, "", ""))


def _dagster_urls(settings: Settings) -> _DagsterUrls:
    allowed_hosts = _normalised_allowed_hosts(settings)
    dagster_url = _validated_http_url(
        settings.dagster_url,
        setting_name="dagster_url",
        allowed_hosts=allowed_hosts,
    )
    graphql_url = _validated_http_url(
        _candidate_graphql_url(settings),
        setting_name="dagster_graphql_url",
        allowed_hosts=allowed_hosts,
        require_graphql_path=True,
    )
    # Browser-facing URL: public domain if set, else fall back to the internal
    # dagster_url. Not allowlist-checked (allowed_hosts=None) — it is only echoed to
    # the admin UI, never used for a backend request.
    public_url = _validated_http_url(
        settings.dagster_public_url or settings.dagster_url,
        setting_name="dagster_public_url",
        allowed_hosts=None,
    )
    return _DagsterUrls(
        dagster_url=dagster_url.rstrip("/"),
        graphql_url=graphql_url,
        public_url=public_url.rstrip("/"),
    )


_LAUNCH_RUN_MUTATION = """
mutation LaunchRun($executionParams: ExecutionParams!) {
  launchRun(executionParams: $executionParams) {
    __typename
    ... on LaunchRunSuccess { run { runId } }
    ... on RunConfigValidationInvalid { errors { message } }
    ... on PythonError { message }
    ... on PipelineNotFoundError { message }
    ... on InvalidSubsetError { message }
    ... on UnauthorizedError { message }
  }
}
"""


async def launch_dagster_run(
    settings: Settings,
    *,
    job_name: str,
    run_config: dict[str, Any],
    tags: dict[str, str] | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> str:
    """Launch a Dagster job run via the GraphQL ``launchRun`` mutation; return the run id.

    The mutation goes to the SSRF-validated **internal** GraphQL URL. Raises
    :class:`DagsterUrlConfigurationError` when the backend URL fails the allowlist, and
    :class:`DagsterLaunchError` when ``launchRun`` does not yield a run (config invalid,
    job not found, unauthorized, ...) or times out. Other transport failures surface as
    ``httpx.HTTPError``. ``http_client`` is injectable for tests; production leaves it ``None``.

    A timeout is ambiguous — Dagster may still create and start the run after we give up.
    Callers fail the load_jobs row only while it is still ``queued``
    (``LoadJobExecutor.mark_launch_failed``): a late run then finds a terminal row and
    ``adopt_dagster`` rejects it, while a run that adopted first keeps its row (T-318).
    """

    urls = _dagster_urls(settings)
    execution_params: dict[str, Any] = {
        "selector": {
            "repositoryName": settings.dagster_repository_name,
            "repositoryLocationName": settings.dagster_repository_location_name,
            "jobName": job_name,
        },
        "runConfigData": run_config,
        "mode": "default",
    }
    if tags:
        execution_params["executionMetadata"] = {
            "tags": [{"key": key, "value": value} for key, value in tags.items()]
        }
    request_json = {
        "query": _LAUNCH_RUN_MUTATION,
        "variables": {"executionParams": execution_params},
    }

    async def _post(client: httpx.AsyncClient) -> str:
        try:
            response = await client.post(urls.graphql_url, json=request_json)
        except httpx.TimeoutException as exc:
            # str(ReadTimeout) is empty, which left "Dagster launch failed: " with no reason.
            raise DagsterLaunchError(
                f"launchRun timed out after {settings.dagster_launch_timeout_seconds:g}s "
                f"({type(exc).__name__}); the run may still start"
            ) from exc
        response.raise_for_status()
        return _parse_launch_run(response.json())

    if http_client is not None:
        return await _post(http_client)
    async with httpx.AsyncClient(
        timeout=settings.dagster_launch_timeout_seconds, **call_log_client_kwargs("dagster")
    ) as client:
        return await _post(client)


def _parse_launch_run(payload: object) -> str:
    data = payload.get("data") if isinstance(payload, dict) else None
    result = data.get("launchRun") if isinstance(data, dict) else None
    if not isinstance(result, dict):
        raise DagsterLaunchError("launchRun returned no result")
    typename = result.get("__typename")
    if typename == "LaunchRunSuccess":
        run = result.get("run")
        run_id = run.get("runId") if isinstance(run, dict) else None
        if isinstance(run_id, str) and run_id:
            return run_id
        raise DagsterLaunchError("LaunchRunSuccess did not include a run id")
    raise DagsterLaunchError(f"launchRun failed ({typename}): {_launch_error_message(result)}")


def _launch_error_message(result: dict[str, Any]) -> str:
    message = result.get("message")
    if isinstance(message, str) and message:
        return message
    errors = result.get("errors")
    if isinstance(errors, list):
        messages = [
            error["message"]
            for error in errors
            if isinstance(error, dict) and isinstance(error.get("message"), str)
        ]
        if messages:
            return "; ".join(messages)
    return "unknown launchRun error"


async def terminate_run(
    settings: Settings,
    *,
    run_id: str,
    http_client: httpx.AsyncClient | None = None,
) -> None:
    """Gracefully terminate a Dagster run (T-290k §2g) through Common ``dagster_ops``.

    Closes the app→Dagster side of a cancel so ``load_jobs`` and the Dagster run never end
    up one-sided (dagster-boundary §6 "한쪽만 취소된 상태를 만들지 않는다"). The mutation is
    Common's :func:`~kortravelcommon.dagster_ops.execute_run_action` ``CANCEL`` (Dagster
    ``SAFE_TERMINATE``): it re-reads the run first and only touches a run of *this* code
    location/repository, then checks Dagster echoed the same run id. Every request still goes to
    the SSRF-validated internal GraphQL URL (:func:`_dagster_urls`).

    A run Dagster no longer knows (or that belongs to another code location, or whose id is not a
    Dagster UUID) is treated as success — there is no live run of ours to stop. Raises
    :class:`DagsterTerminateError` when Dagster refuses (already finished, ``CANCELING``, not
    terminable, GraphQL error) and ``httpx.HTTPError`` on transport errors; the caller (cancel
    hook / reconciler) treats those as best-effort and lets the reconciler converge any residual
    divergence.
    """

    urls = _dagster_urls(settings)
    try:
        dagster_run_id = UUID(run_id)
    except ValueError:
        return

    async def _run(client: httpx.AsyncClient) -> None:
        async def graphql(document: str, variables: dict[str, object]) -> dict[str, Any]:
            response = await client.post(
                urls.graphql_url, json={"query": document, "variables": variables}
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise DagsterTerminateError("terminateRun returned a non-object response")
            return payload

        try:
            await execute_run_action(
                graphql,
                run_id=dagster_run_id,
                action=RunAction.CANCEL,
                location_name=settings.dagster_repository_location_name,
                repository_name=settings.dagster_repository_name,
            )
        except RunControlError as exc:
            if exc.code == "run_not_found":
                return
            raise DagsterTerminateError(f"terminateRun failed ({exc.code})") from exc

    if http_client is not None:
        await _run(http_client)
        return
    async with httpx.AsyncClient(
        timeout=settings.dagster_request_timeout_seconds, **call_log_client_kwargs("dagster")
    ) as client:
        await _run(client)


#: Dagster ``RunStatus`` → normalized :class:`OrchestratorRunState`. Any transient/in-flight
#: status (queued, starting, canceling, ...) maps to RUNNING so the reconciler keeps the job.
_RUN_STATUS_MAP: dict[str, OrchestratorRunState] = {
    "SUCCESS": OrchestratorRunState.SUCCESS,
    "FAILURE": OrchestratorRunState.FAILED,
    "CANCELED": OrchestratorRunState.CANCELLED,
    "QUEUED": OrchestratorRunState.RUNNING,
    "NOT_STARTED": OrchestratorRunState.RUNNING,
    "MANAGED": OrchestratorRunState.RUNNING,
    "STARTING": OrchestratorRunState.RUNNING,
    "STARTED": OrchestratorRunState.RUNNING,
    "CANCELING": OrchestratorRunState.RUNNING,
    "SUSPENDED": OrchestratorRunState.RUNNING,
}

_RUN_STATUSES_QUERY = """
query RunStatuses($filter: RunsFilter!, $limit: Int) {
  runsOrError(filter: $filter, limit: $limit) {
    __typename
    ... on Runs { results { runId status } }
  }
}
"""


async def fetch_run_states(
    settings: Settings,
    *,
    run_ids: Sequence[str],
    http_client: httpx.AsyncClient | None = None,
) -> dict[str, OrchestratorRunState]:
    """여러 Dagster run의 상태를 GraphQL 요청 **한 번**으로 조회한다.

    run마다 한 번씩 물으면 기록 수에 비례해 느려진다(운영 93건, 건마다 0.1~0.2초). 결과는 넘긴
    모든 id를 담는다. 정상 응답에 없는 run(기록 삭제·잘못된 id)은 ``MISSING``이고, 응답이
    오류이거나 형식이 다르면 부재의 증거가 아니므로 전부 ``UNKNOWN``이다. 전송 실패는
    ``httpx.HTTPError``로 올라간다.
    """

    if not run_ids:
        return {}
    urls = _dagster_urls(settings)
    request_json = {
        "query": _RUN_STATUSES_QUERY,
        "variables": {"filter": {"runIds": list(run_ids)}, "limit": len(run_ids)},
    }

    async def _post(client: httpx.AsyncClient) -> dict[str, OrchestratorRunState]:
        response = await client.post(urls.graphql_url, json=request_json)
        response.raise_for_status()
        return _parse_run_states(response.json(), run_ids)

    if http_client is not None:
        return await _post(http_client)
    async with httpx.AsyncClient(
        timeout=settings.dagster_request_timeout_seconds, **call_log_client_kwargs("dagster")
    ) as client:
        return await _post(client)


def _parse_run_states(payload: object, run_ids: Sequence[str]) -> dict[str, OrchestratorRunState]:
    unknown = dict.fromkeys(run_ids, OrchestratorRunState.UNKNOWN)
    if not isinstance(payload, dict) or payload.get("errors"):
        return unknown
    data = payload.get("data")
    result = data.get("runsOrError") if isinstance(data, dict) else None
    if not isinstance(result, dict) or result.get("__typename") != "Runs":
        return unknown
    runs = result.get("results")
    if not isinstance(runs, list):
        return unknown
    states = dict.fromkeys(run_ids, OrchestratorRunState.MISSING)
    for run in runs:
        run_id = run.get("runId") if isinstance(run, dict) else None
        if not isinstance(run_id, str):
            return unknown
        if run_id in states:
            states[run_id] = _RUN_STATUS_MAP.get(
                str(run.get("status")), OrchestratorRunState.UNKNOWN
            )
    return states
