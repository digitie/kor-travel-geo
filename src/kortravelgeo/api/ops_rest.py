"""공용 운영 콘솔 `{ops}` REST와 동작(T-329, common ops-console §4).

`/v1/ops` 아래에 운영 개요·Dagster 카탈로그·job 상세·실행 목록/상세/이벤트 로그·스케줄·센서·
실패 서명·데이터셋 신선도 조회와 `POST /v1/ops/actions`(멱등 동작, common `ActionStore`)를 둔다.
기존 `/v1/ops/dagster/*`(관리 UI가 아직 쓴다)는 그대로 두고, UI가 옮길 때 함께 지운다.

- **Dagster**: 브라우저는 GraphQL을 보내지 않는다. 서버 상수 문서(`KtOpsGeo*`)만 geo SSRF 허용
  목록의 내부 `dagster_url`로 보내고, 모든 조회·동작을 geo 코드 위치로 한정한다(§4.10). 응답의
  코드 위치가 다르면 결과에서 빼고, 동작은 common `execute_run_action`이 저장소를 다시 확인한다.
- **envelope**: S1 `{data, meta}` + 운영 확장(`generated_at`·`live_cursor`·`ledger_id`·`sources`).
  원장과 엮인 스냅샷은 `live_cursor`를 외부 원천보다 **먼저** 읽는다(§5.6). 목록은 서명한 keyset
  cursor(S3).
- **scope**(§10.1): 조회는 `ops:read`, 이벤트 로그와 가린 자유 텍스트(표본 message·ack 메모·
  실패 message)는 `ops:logs`.
- **동작**(§4.9): 헤더 `Idempotency-Key` = `action_id`, 결과 5종, tier 0~3 확인은 서버가 판정한다.
  역할: run·schedule·sensor 조작은 `destructive_admin`, 실패 서명 ack·mute는 manager·
  rebuild_operator·destructive_admin.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import time
from collections import Counter, OrderedDict
from collections.abc import AsyncIterator, Callable, Coroutine, Mapping
from contextlib import asynccontextmanager, suppress
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.routing import APIRoute
from kortravelcommon.dagster_diagnostics import (
    ACTIVE_RUN_STATUSES,
    TERMINAL_RUN_STATUSES,
    TICK_STATUSES,
    UNFINISHED_RUN_STATUSES,
    step_status,
)
from kortravelcommon.dagster_ops import RunControlError
from kortravelcommon.dagster_run_scope import matches_run, matches_run_events
from kortravelcommon.http import bounded_request
from kortravelcommon.ops.action_handler import shown_effect
from kortravelcommon.ops.action_store import (
    ACTION_VISIBLE_SQL,
    REPLAY_HEADERS,
    ActionRecord,
    ActionStore,
    params_need_operator,
)
from kortravelcommon.ops.actions import (
    DEFAULT_ACTION_TIERS,
    IDEMPOTENCY_IN_PROGRESS,
    IDEMPOTENCY_KEY_MISMATCH,
    check_confirmation,
    force_terminate_phrase,
    parse_idempotency_key,
    result_http_status,
)
from kortravelcommon.ops.context import actor_var
from kortravelcommon.ops.cursor import CursorCodec, CursorTampered, query_fingerprint
from kortravelcommon.ops.dagster_actions import (
    DagsterActions,
    switch_allowed_actions,
    validate_dagster_action,
)
from kortravelcommon.ops.dagster_bridge import DagsterUnavailable
from kortravelcommon.ops.dagster_events import matches_event, next_event_cursor
from kortravelcommon.ops.events import emit_event, read_live_position
from kortravelcommon.ops.failure_actions import (
    FAILURE_TARGETS,
    failure_allowed_actions,
    validate_failure_action,
)
from kortravelcommon.ops.log_query import timeline_source
from kortravelcommon.ops.models import (
    OpsActionOutcome,
    OpsActionRequest,
    OpsActionTarget,
    OpsAllowedAction,
    OpsEnvelope,
    OpsOutboundCallsData,
    OpsProblem,
    OpsResources,
    StepStatus,
    to_kst_iso,
)
from kortravelcommon.ops.redaction import redact_text, redact_value
from kortravelcommon.ops.request_id import is_valid_request_id
from kortravelcommon.ops.resource_reader import ResourceReader
from kortravelcommon.ops.resource_reader import resource_client as make_resource_client
from kortravelcommon.ops.resource_router import can_read_resources
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from kortravelgeo.api._dagster_client import _dagster_urls
from kortravelgeo.api.ops_bridge import (
    DAGSTER_HTTP_TIMEOUT,
    DAGSTER_TIMEOUT_SECONDS,
    GeoDagsterGraphQL,
    run_trigger,
)
from kortravelgeo.api.ops_calls import InboundQuery, read_inbound, read_outbound
from kortravelgeo.api.ops_collections import collection_console, collection_router
from kortravelgeo.api.ops_console import (
    GEO_ACTIONS,
    LEDGER,
    OPS_PREFIX,
    SCOPE_READ,
    derive_ops_key,
    ops_access,
)
from kortravelgeo.api.ops_console import GeoActionAccess as Caller
from kortravelgeo.api.ops_logs import LogQuery, LogSearchLimitError, read_logs, read_timeline
from kortravelgeo.api.ops_models import (
    GeoInboundRequestList,
    GeoLogListData,
    GeoTimelineData,
    OpsBackupArtifact,
    OpsCatalogJob,
    OpsCodeLocation,
    OpsDagsterCatalog,
    OpsDatasetItem,
    OpsDatasetList,
    OpsDependencyHealth,
    OpsFailureDetail,
    OpsFailureList,
    OpsFailureOccurrence,
    OpsFailureSignature,
    OpsJobDetail,
    OpsJobStats7d,
    OpsOverviewAction,
    OpsOverviewData,
    OpsOverviewRun,
    OpsRun,
    OpsRunDetail,
    OpsRunEvent,
    OpsRunEventList,
    OpsRunFailure,
    OpsRunList,
    OpsRunListItem,
    OpsRunStallSummary,
    OpsRunStripItem,
    OpsRunTrigger,
    OpsScheduleItem,
    OpsScheduleList,
    OpsStep,
    OpsStepAttempt,
)
from kortravelgeo.api.security import resolve_request_context
from kortravelgeo.infra.backup_schedule import backup_stale_after
from kortravelgeo.infra.ops_calllog import call_log_client_kwargs
from kortravelgeo.settings import Settings

__all__ = [
    "GEO_ACTIONS",
    "GEO_REST_OPERATIONS",
    "OPS_REST_CAPABILITIES",
    "install_ops_rest",
]

_LOGGER = logging.getLogger(__name__)

OPS_REST_CAPABILITIES = (
    "calls", "collections", "dagster", "datasets", "failures", "logs", "overview", "resources",
)

# 네 상태를 모두 지정해야 Dagster가 전체 이력 순위 계산 대신 대상별 최신 한 건을 읽는다.
GEO_REST_OPERATIONS: Mapping[str, str] = {
    "KtOpsGeoRepository": """
query KtOpsGeoRepository($location: String!, $repository: String!) {
  workspaceLocationEntryOrError(name: $location) {
    __typename
    ... on WorkspaceLocationEntry { name loadStatus }
  }
  repositoryOrError(
    repositorySelector: { repositoryLocationName: $location, repositoryName: $repository }
  ) {
    __typename
    ... on Repository {
      pipelines { name isJob description tags { key value } }
      assetNodes { id assetKey { path } jobNames }
      schedules {
        name
        pipelineName
        cronSchedule
        executionTimezone
        defaultStatus
        scheduleState {
          id
          status
          ticks(limit: 1, statuses: [TICK_STATUSES]) {
            status timestamp runIds error { className }
          }
        }
        futureTicks(limit: 1) { results { timestamp } }
      }
      sensors {
        name
        defaultStatus
        targets { pipelineName }
        sensorState {
          id
          status
          ticks(limit: 1, statuses: [TICK_STATUSES]) {
            status timestamp runIds error { className }
          }
          nextTick { timestamp }
        }
      }
    }
    ... on RepositoryNotFoundError { message }
    ... on PythonError { message }
  }
}
""".replace("TICK_STATUSES", ", ".join(TICK_STATUSES)),
    "KtOpsGeoRuns": """
query KtOpsGeoRuns($filter: RunsFilter!, $cursor: String, $limit: Int!) {
  runsOrError(filter: $filter, cursor: $cursor, limit: $limit) {
    __typename
    ... on Runs {
      results {
        runId
        jobName
        status
        startTime
        endTime
        updateTime
        creationTime
        tags { key value }
        repositoryOrigin { repositoryLocationName repositoryName }
      }
    }
    ... on InvalidPipelineRunsFilterError { message }
    ... on PythonError { message }
  }
}
""",
    "KtOpsGeoRunDetail": """
query KtOpsGeoRunDetail($runId: ID!) {
  runOrError(runId: $runId) {
    __typename
    ... on Run {
      runId
      jobName
      status
      startTime
      endTime
      updateTime
      canTerminate
      parentRunId
      mode solidSelection stepKeysToExecute assetSelectionCount assetCheckSelectionCount
      tags { key value }
      repositoryOrigin { repositoryLocationName repositoryName }
      stepStats { stepKey status startTime endTime attempts { startTime endTime } }
    }
    ... on RunNotFoundError { message }
    ... on PythonError { message }
  }
}
""",
    "KtOpsGeoRunLogs": """
query KtOpsGeoRunLogs($runId: ID!, $afterCursor: String, $limit: Int!) {
  logsForRun(runId: $runId, afterCursor: $afterCursor, limit: $limit) {
    __typename
    ... on EventConnection {
      cursor
      hasMore
      events {
        __typename
        ... on MessageEvent { runId message timestamp level stepKey eventType }
      }
    }
    ... on RunNotFoundError { message }
    ... on PythonError { message }
  }
}
""",
}

_JOB_ID_TAG = "kor_travel_geo.job_id"
_TERMINAL = TERMINAL_RUN_STATUSES
_ACTIVE = ACTIVE_RUN_STATUSES
_STALL_SECONDS = 600
_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
_ACTION_DEADLINE_SECONDS = 40.0
_ACTION_TOTAL_SECONDS = 50.0
_RUN_STATUSES = UNFINISHED_RUN_STATUSES | _TERMINAL
_MEMO_LIMIT = 500
#: common `execute_run_action`이 대체 run에 다는 원본 run tag(원본 run당 재실행 1회 고정 키).
_SOURCE_RUN_TAG = "kortravel/operator-source-run"
#: `GET /actions/{id}`가 `unknown`을 Dagster에 다시 물을 때의 상한 — 한 번에 걸리는 시간과
#: 같은 동작을 다시 묻는 간격(UI polling이 Dagster를 두드리지 않게).
_PROBE_TIMEOUT_SECONDS = 3.0
_PROBE_MIN_INTERVAL_SECONDS = 5.0
_PROBE_MEMO_LIMIT = 1024
#: 재확인 간격 시계(시험이 바꿔 끼운다 — `time.monotonic` 자체를 바꾸면 asyncio 시계도 바뀐다).
_probe_clock = time.monotonic
#: `unknown`의 분류 코드. 앞의 것은 Dagster에 **보내기 전**(사전 조회)에 막힌 것 — 아무 일도
#: 없었으니 재확인으로 확정하지 않는다(recover 대상). 뒤의 것은 보낸 뒤 답을 못 받은 것 —
#: 재확인 대상이다.
_PREFLIGHT_UNAVAILABLE = "DAGSTER_UNAVAILABLE"
_SENT_UNKNOWN = "DAGSTER_UNKNOWN"
#: Dagster run 생성 시각과 원장 시각(DB now())의 시계 차 허용.
_CLOCK_SLACK_SECONDS = 2.0


class OpsHttpError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        title: str,
        *,
        result: str | None = None,
        action_id: str | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.title = title
        self.result = result
        self.action_id = action_id
        self.headers = dict(headers or {})


def _problem(request: Request, exc: OpsHttpError) -> JSONResponse:
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": exc.title,
        "status": exc.status,
        "code": exc.code,
        "request_id": getattr(request.state, "request_id", "") or "",
        "errors": [],
    }
    if exc.result is not None:
        body["result"] = exc.result
        body["action_id"] = exc.action_id
    return JSONResponse(
        body, status_code=exc.status, media_type="application/problem+json", headers=exc.headers
    )


def _ts(value: Any) -> datetime | None:
    if value is None:
        return None
    try:
        return datetime.fromtimestamp(float(value), UTC)
    except (TypeError, ValueError):
        return None


def _iso(value: datetime | None) -> str | None:
    return None if value is None else to_kst_iso(value)


def _tags(node: Mapping[str, Any]) -> dict[str, str]:
    return {
        str(t["key"]): str(t.get("value", ""))
        for t in node.get("tags") or []
        if isinstance(t, Mapping) and "key" in t
    }


class _StaleObservationError(Exception):
    """Dagster 재조회가 관찰한 동작 시도가 이미 바뀌었다."""


_requery_observation: ContextVar[ActionRecord | None] = ContextVar(
    "geo_requery_observation", default=None
)


class GeoActionStore(ActionStore):
    """common dev10의 재조회 확정을 관찰한 시도에만 적용한다."""

    async def resolve_observed(
        self, record: ActionRecord, *, result: str, http_status: int,
        effect: dict[str, Any] | None, request_id: str | None,
    ) -> ActionRecord | None:
        token = _requery_observation.set(record)
        try:
            return await self.resolve_unknown(
                record.actor, record.action_id, result=result, http_status=http_status,
                effect=effect, request_id=request_id,
            )
        except _StaleObservationError:
            return None
        finally:
            _requery_observation.reset(token)

    @asynccontextmanager
    async def _tx(self) -> AsyncIterator[AsyncConnection]:
        async with super()._tx() as conn:
            record = _requery_observation.get()
            if record is not None:
                # common dev10은 action_id만 비교한다. 같은 transaction에서 대상 행을 잠가
                # 관찰 이후 recover로 시도가 바뀐 경우에만 원장 확정을 건너뛴다.
                observed_attempt = await conn.scalar(
                    text(f"SELECT attempt FROM {self.table} WHERE actor = :actor "
                         "AND action_id = CAST(:aid AS uuid) "
                         "AND state = 'done' AND result = 'unknown' FOR UPDATE"),
                    {"actor": record.actor, "aid": record.action_id},
                )
                if observed_attempt != record.attempt:
                    raise _StaleObservationError
            yield conn


class OpsRest:
    """요청마다 쓰는 의존성 묶음(설정·엔진·cursor 코덱·동작 저장소)."""

    def __init__(self, settings: Settings, engine: AsyncEngine) -> None:
        self.settings = settings
        self.engine = engine
        self.location = settings.dagster_repository_location_name
        self.repository = settings.dagster_repository_name
        self.controls = DagsterActions(
            location=self.location, repository=self.repository,
            app_state_tags=frozenset({_JOB_ID_TAG}),
        )
        self.cursor = CursorCodec({"k1": derive_ops_key(settings, "cursor")}, "k1")
        self.actions = GeoActionStore(
            engine, LEDGER, fingerprint_key=derive_ops_key(settings, "action-fingerprint")
        )
        self._resource_http: httpx.AsyncClient | None = None
        self._resource_reader: ResourceReader | None = None
        self._http: httpx.AsyncClient | None = None
        #: `unknown` 재확인 간격 기록(actor:action_id → monotonic) — 크기 상한 있는 LRU.
        self.probe_memo: OrderedDict[str, float] = OrderedDict()
        self.mask_key = derive_ops_key(settings, "action-mask")

    # Dagster -------------------------------------------------------------------
    def _client(self) -> httpx.AsyncClient:
        # 프로세스 수명 client(§4.10). 호출 로그 싱크는 lifespan에서 걸리므로 처음 쓸 때 만든다.
        if self._http is None:
            self._http = httpx.AsyncClient(
                follow_redirects=False, timeout=DAGSTER_HTTP_TIMEOUT,
                **call_log_client_kwargs("dagster"),
            )
        return self._http

    async def gql(self, operation: str, variables: Mapping[str, Any]) -> dict[str, Any]:
        graphql = GeoDagsterGraphQL(self._client(), _dagster_urls(self.settings).graphql_url)
        graphql._documents.update(GEO_REST_OPERATIONS)
        return await graphql.execute(operation, variables)

    async def raw_gql(self, query: str, variables: Mapping[str, Any]) -> dict[str, Any]:
        """common `DagsterActions`가 보내는 문서용 — 같은 상한(4 MiB·10초, redirect 금지)."""
        response = await bounded_request(
            self._client(), "POST", _dagster_urls(self.settings).graphql_url,
            json={"query": query, "variables": dict(variables)},
            max_response_bytes=4 * 1024 * 1024, total_timeout_seconds=DAGSTER_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return cast("dict[str, Any]", response.json())

    def resource_client(self) -> httpx.AsyncClient:
        if self._resource_http is None:
            self._resource_http = make_resource_client()
        return self._resource_http

    def resource_reader(self) -> ResourceReader:
        """자원 화면과 수집 화면이 함께 쓴다."""
        if self._resource_reader is None:
            targets = tuple(
                ("odroid", name.strip())
                for name in self.settings.ops_resource_containers.split(",")
                if name.strip()
            )
            try:
                dagster = _dagster_urls(self.settings).graphql_url.removesuffix("/graphql")
            except ValueError:
                dagster = ""
            self._resource_reader = ResourceReader(
                lambda: self.engine, client=self.resource_client(),
                prometheus_url=self.settings.ops_prometheus_url, dagster_url=dagster,
                container_targets=targets,
                shared_network_targets=targets if self.settings.ops_host_network else (),
                mount_targets=(("n150", "/"), ("odroid", "/"), ("odroid", "/mnt/media")),
                psi_unsupported_hosts=("odroid",),
            )
        return self._resource_reader

    async def aclose(self) -> None:
        if self._resource_http is not None:
            await self._resource_http.aclose()
            self._resource_http = None
            self._resource_reader = None
        if self._http is not None:
            await self._http.aclose()
            self._http = None
        # 엔진은 앱이 실시간 채널과 나눠 쓰는 것이라 여기서 닫지 않는다(lifespan이 마지막에 닫는다).

    def owns_run(self, node: object, run_id: str | None = None) -> bool:
        return matches_run(
            node, location=self.location, repository=self.repository, expected_run_id=run_id,
        )

    @property
    def repository_tag(self) -> dict[str, str]:
        # Dagster가 모든 run에 붙이는 저장소 tag — coordinator 밖 run(CLI 복구 등)도 잡힌다.
        return {"key": ".dagster/repository", "value": f"{self.repository}@{self.location}"}

    def public_url(self) -> str | None:
        try:
            return _dagster_urls(self.settings).public_url
        except Exception:
            return None

    def job_key(self, job_name: str) -> str:
        return f"{self.location}:{job_name}"

    def job_name(self, job_key: str) -> str:
        location, sep, name = job_key.partition(":")
        if not sep or location != self.location or not name:
            raise OpsHttpError(404, "JOB_NOT_FOUND", "Not Found")
        return name

    # meta ----------------------------------------------------------------------
    async def snapshot_meta(self) -> dict[str, Any]:
        async with self.engine.connect() as conn:
            live_cursor, ledger_id = await read_live_position(conn, LEDGER.schema)
        return {"live_cursor": live_cursor, "ledger_id": ledger_id}


def _meta(
    request: Request,
    started: float,
    *,
    extra: Mapping[str, Any] | None = None,
    sources: list[dict[str, Any]] | None = None,
    page: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "request_id": getattr(request.state, "request_id", "") or "",
        "duration_ms": int((time.monotonic() - started) * 1000),
        "generated_at": to_kst_iso(datetime.now(UTC)),
    }
    if extra:
        meta.update(extra)
    if sources is not None:
        meta["sources"] = sources
    if page is not None:
        meta["page"] = dict(page)
    return meta


def _source(name: str, ok: bool, reason: str | None = None) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "name": name,
        "status": "ok" if ok else "unavailable",
        "checked_at": to_kst_iso(datetime.now(UTC)),
    }
    if not ok and reason:
        entry["reason"] = reason
    return entry


def _trigger(tags: Mapping[str, str]) -> OpsRunTrigger:
    kind, name = run_trigger(tags)
    return OpsRunTrigger(kind=kind, name=name)


def _run_list_item(node: Mapping[str, Any], location: str, signature: str | None = None
                   ) -> OpsRunListItem:
    started, ended = _ts(node.get("startTime")), _ts(node.get("endTime"))
    duration = int((ended - started).total_seconds() * 1000) if started and ended else None
    return OpsRunListItem(
        run_id=str(node["runId"]),
        job_key=f"{location}:{node.get('jobName')}",
        status=_status(node.get("status")),
        started_at=started,
        ended_at=ended,
        duration_ms=duration,
        trigger=_trigger(_tags(node)),
        signature=signature,
    )


def _status(value: Any) -> Any:
    """계약에 없는 run 상태(`MANAGED` 등)는 `NOT_STARTED`로 — 한 행이 목록 전체를 깨지 않게."""
    text_value = str(value or "")
    return text_value if text_value in _RUN_STATUSES else "NOT_STARTED"


def _stall(status: Any, started: datetime | None, tags: Mapping[str, str], now: datetime
           ) -> OpsRunStallSummary:
    """정체 요약(§7.3) — 개요·실행 상세가 같은 판정을 쓴다. STARTED이고 경과가 job `max_runtime`
    (없으면 600초)을 넘을 때만. 활동 증거 기반 판정(무이벤트 10분)은 지표 원천이 생기면 더한다."""
    max_runtime_ms = _seconds_ms(tags.get("dagster/max_runtime"))
    threshold = max_runtime_ms or _STALL_SECONDS * 1000
    elapsed = int((now - started).total_seconds() * 1000) if started else None
    return OpsRunStallSummary(
        suspected=bool(status == "STARTED" and elapsed is not None and elapsed > threshold),
        basis="max_runtime" if max_runtime_ms else "default_threshold",
        threshold_ms=threshold)


def _step(stat: Mapping[str, Any]) -> OpsStep:
    status: StepStatus = step_status(stat.get("status")) or "PENDING"
    attempts = stat.get("attempts") or []
    if status == "RUNNING" and attempts and attempts[-1].get("endTime") is not None:
        status = "RETRYING"  # 마지막 시도가 끝났는데 step이 진행 중 — 재시도 대기(§2.3)
    rows = [
        OpsStepAttempt(
            n=i + 1, started_at=_ts(a.get("startTime")), ended_at=_ts(a.get("endTime")),
            # 마지막 시도만 step 최종 상태를 갖는다 — 앞 시도는 재시도로 끝났다.
            status=status if i == len(attempts) - 1 else "FAILED",
        )
        for i, a in enumerate(attempts)
    ]
    return OpsStep(step_key=str(stat.get("stepKey")), status=status,
                   started_at=_ts(stat.get("startTime")), ended_at=_ts(stat.get("endTime")),
                   attempts=rows)


def _run_actions(
    rest: OpsRest, node: Mapping[str, Any], caller: Caller,
) -> list[OpsAllowedAction]:
    # 공용 판정 중 재실행 제한은 Geo의 작업 화면과 같은 사유 코드로 구분한다.
    actions = rest.controls.run_allowed(caller, dict(node))
    for item in actions:
        if item.action == "run.reexecute" and item.disabled_reason:
            if node.get("status") != "FAILURE":
                item.disabled_reason = "RUN_NOT_FAILED"
            elif _JOB_ID_TAG in _tags(node):
                item.disabled_reason = "APP_STATE_RUN"
            else:
                item.disabled_reason = "PARTIAL_SELECTION"
    return actions


def _failure_actions(caller: Caller, state: str, muted: bool) -> list[OpsAllowedAction]:
    # Geo는 확인 상태와 음소거 기한이 독립이다. 확인한 서명도 음소거·해제할 수 있다.
    actions = failure_allowed_actions(caller, "muted" if muted else "open")
    for item in actions:
        if item.action == "failure.ack" and state == "acked":
            item.disabled_reason = "ALREADY_ACKED"
    return actions


def _signature(row: Mapping[str, Any], caller: Caller, count_24h: int,
               delivery: Mapping[str, Any] | None) -> OpsFailureSignature:
    now = datetime.now(UTC)
    muted = row["mute_until"] is not None and row["mute_until"] > now
    state = "muted" if muted and row["state"] != "resolved" else row["state"]
    components = row["components"] if isinstance(row["components"], Mapping) else {}
    ack = None
    if caller.logs and row["ack_at"] is not None:
        ack = {"by": row["ack_by"], "at": to_kst_iso(row["ack_at"]),
               "memo": row["ack_memo"]}
    return OpsFailureSignature(
        signature=row["signature"],
        state=state,
        job_keys=list(row["job_keys"] or []),
        reason=str(components.get("failure_reason") or ""),
        step_key=components.get("step_key_normalized") or None,
        error_class=components.get("root_error_class") or None,
        sqlstate=components.get("sqlstate") or None,
        upstream=components.get("upstream") or None,
        first_seen_at=row["first_seen_at"],
        last_seen_at=row["last_seen_at"],
        count_24h=count_24h,
        count_total=int(row["count_total"]),
        last_run_id=row["last_run_id"],
        sample_message=row["sample_message"] if caller.logs else None,
        ack=ack,
        mute_until=row["mute_until"] if muted else None,
        delivery=dict(delivery) if delivery else None,
        allowed_actions=_failure_actions(caller, row["state"], muted),
    )


_SIGNATURE_COLUMNS = (
    "signature, components, job_keys, first_seen_at, last_seen_at, count_total, last_run_id, "
    "sample_message, state, ack_by, ack_at, ack_memo, mute_until"
)


async def _signature_extras(conn: Any, signatures: list[str]
                            ) -> tuple[dict[str, int], dict[str, dict[str, Any]]]:
    if not signatures:
        return {}, {}
    counts = {
        r[0]: int(r[1])
        for r in await conn.execute(
            text(
                "SELECT signature, count(*) FROM ops.ops_failure_occurrence WHERE signature = "
                "ANY(:s) AND at > now() - interval '24 hours' GROUP BY signature"
            ),
            {"s": signatures},
        )
    }
    deliveries: dict[str, dict[str, Any]] = {}
    for r in await conn.execute(
        text(
            "SELECT DISTINCT ON (signature) signature, channel, status, created_at, sent_at, "
            "error_code FROM ops.ops_alert_delivery WHERE signature = ANY(:s) "
            "ORDER BY signature, created_at DESC"
        ),
        {"s": signatures},
    ):
        deliveries[r[0]] = {"channel": r[1], "status": r[2],
                            "at": to_kst_iso(r[4] or r[3]), "error_code": r[5]}
    return counts, deliveries


# 동작 처리기 ----------------------------------------------------------------------


async def _replacement_run(rest: OpsRest, run_id: str) -> tuple[str, float | None] | None:
    """콘솔이 이 실패 run을 이미 재실행한 대체 run(상태 무관)과 그 생성 시각(epoch 초).

    common 고정 키 재실행(`execute_run_action`)이 다는 tag로 찾는다 — Dagster UI에서 직접 다시
    실행한 run은 이 tag가 없어 여기 잡히지 않는다(그 경우는 common 고정 키도 막지 않는다).
    """
    data = await rest.gql("KtOpsGeoRuns", {
        "filter": {"tags": [{"key": _SOURCE_RUN_TAG, "value": run_id}, rest.repository_tag]},
        "cursor": None, "limit": 2,
    })
    runs = data.get("runsOrError") or {}
    rows = runs.get("results") if isinstance(runs, dict) else None
    if not isinstance(rows, list) or runs.get("__typename") != "Runs":
        raise DagsterUnavailable("runs query failed")
    if not rows:
        return None
    # 모호한 대체 실행을 미실행으로 취급하면 복구 과정에서 다시 전송할 수 있다.
    if len(rows) != 1 or not rest.owns_run(rows[0]):
        raise DagsterUnavailable("ambiguous replacement")
    node = rows[0]
    tags = node.get("tags")
    if not isinstance(tags, list) or not all(isinstance(tag, dict) for tag in tags):
        raise DagsterUnavailable("invalid replacement tags")
    parents = [tag.get("value") for tag in tags if tag.get("key") == _SOURCE_RUN_TAG]
    try:
        replacement = str(UUID(node["runId"]))
        if replacement == str(UUID(run_id)) or parents != [run_id]:
            raise DagsterUnavailable("invalid replacement")
        created = node.get("creationTime")
        return replacement, float(created) if created is not None else None
    except (TypeError, ValueError) as exc:
        raise DagsterUnavailable("invalid replacement") from exc


async def _attributable(rest: OpsRest, origin: ActionRecord, replacement: str,
                        created: float | None) -> bool:
    """대체 run을 이 동작(`origin`)이 만들었다고 볼 수 있는가.

    고정 키라 같은 원본의 재실행은 어느 action_id로 보내도 같은 run이 된다 — 그래서 (1) run이 이
    동작보다 나중에 만들어졌고 (2) 다른 동작이 이미 그 run을 자기 결과로 확정하지 않았을 때만
    이 동작의 것이다. 아니면 다른 동작·사람이 만든 것이다.
    """
    if created is None or created < origin.created_at.timestamp() - _CLOCK_SLACK_SECONDS:
        return False
    async with rest.engine.connect() as conn:
        claimed = await conn.scalar(text(
            f"SELECT 1 FROM {rest.actions.table} WHERE action = 'run.reexecute' "
            "AND result = 'accepted' AND effect->>'run_id' = :r "
            "AND NOT (actor = :a AND action_id = CAST(:k AS uuid)) LIMIT 1"),
            {"r": replacement, "a": origin.actor, "k": origin.action_id})
    return claimed is None


async def _run_preflight(
    rest: OpsRest, caller: Caller, req: OpsActionRequest, origin: ActionRecord | None,
) -> tuple[str, int, dict[str, Any] | None, str | None] | None:
    run_id = req.target.id
    # 막힘 이유는 `allowed_actions.disabled_reason`과 같은 코드로 돌려준다(§4.9).
    try:
        node = (await rest.gql("KtOpsGeoRunDetail", {"runId": str(run_id)})).get("runOrError") or {}
    except DagsterUnavailable:
        return "blocked", 409, None, _PREFLIGHT_UNAVAILABLE
    if not rest.owns_run(node, run_id) or node.get("__typename") != "Run":
        raise OpsHttpError(404, "RUN_NOT_FOUND", "Not Found", result="rejected")
    actions = _run_actions(rest, node, caller)
    reason = next((a.disabled_reason for a in actions if a.action == req.action), "FORBIDDEN")
    if reason is not None:
        return "blocked", 409, None, reason
    if req.action == "run.reexecute":
        # 원본 run당 재실행은 한 번이다(common 고정 키). 다른 action_id로 다시 눌러도 새 run을
        # 만들지 않고 이미 있는 대체 run을 가리키는 `unchanged`로 답한다(§4.9).
        # recover(`origin`이 있다)는 첫 시도가 만든 run을 찾은 것일 수 있다 — 이 동작의 것이면
        # `accepted`(§4.9 상태 확인·복구), 아니면 `unchanged`.
        try:
            existing = await _replacement_run(rest, str(run_id))
            mine = existing is not None and origin is not None and await _attributable(
                rest, origin, existing[0], existing[1])
        except DagsterUnavailable:
            return "blocked", 409, None, _PREFLIGHT_UNAVAILABLE
        if existing is not None:
            if mine:
                return "accepted", 202, {"run_id": existing[0]}, None
            return "unchanged", 200, {"run_id": existing[0]}, None
    return None


async def _failure(rest: OpsRest, caller: Caller, req: OpsActionRequest
                   ) -> tuple[str, int, dict[str, Any] | None, str | None]:
    signature = req.target.id
    async with rest.engine.begin() as conn:
        row = (await conn.execute(
            text("SELECT state, mute_until FROM ops.ops_failure_signature WHERE signature = :s "
                 "FOR UPDATE"), {"s": signature})).first()
        if row is None:
            raise OpsHttpError(404, "SIGNATURE_NOT_FOUND", "Not Found", result="rejected")
        now = datetime.now(UTC)
        if req.action == "failure.ack":
            if row[0] == "acked":
                return "unchanged", 200, None, None
            memo = req.params.get("memo")
            memo_text = redact_text(str(memo))[:_MEMO_LIMIT] if memo else None
            await conn.execute(
                text("UPDATE ops.ops_failure_signature SET state = 'acked', ack_by = :a, "
                     "ack_at = now(), ack_memo = :m WHERE signature = :s"),
                {"a": caller.actor, "m": memo_text, "s": signature})
            state = "acked"
        elif req.action == "failure.mute":
            hours = req.params.get("hours", 24)
            await conn.execute(
                text("UPDATE ops.ops_failure_signature SET mute_until = now() + "
                     "make_interval(hours => :h) WHERE signature = :s"),
                {"h": hours, "s": signature})
            state = "muted"
        else:
            if row[1] is None or row[1] <= now:
                return "unchanged", 200, None, None
            await conn.execute(
                text("UPDATE ops.ops_failure_signature SET mute_until = NULL "
                     "WHERE signature = :s"), {"s": signature})
            state = str(row[0])
        await emit_event(conn, LEDGER.schema, topic="failure.signature", key=signature,
                         kind=f"signature.{req.action.split('.')[1]}",
                         data={"signature": signature, "state": state})
    return "accepted", 200, None, None


async def _execute(rest: OpsRest, caller: Caller, req: OpsActionRequest,
                   origin: ActionRecord | None = None
                   ) -> tuple[str, int, dict[str, Any] | None, str | None]:
    if req.action in FAILURE_TARGETS:
        # 확인 상태와 mute_until을 서로 덮어쓰지 않는 Geo 원장에 같은 트랜잭션으로 기록한다.
        return await _failure(rest, caller, req)
    if req.target.kind == "run":
        previous = await _run_preflight(rest, caller, req, origin)
        if previous is not None:
            return previous

    # 공용 실행기가 변경 요청 전후의 실패를 구별하도록 제한 시간도 전송 함수에 둔다.
    deadline = asyncio.get_running_loop().time() + _ACTION_DEADLINE_SECONDS

    async def graphql(document: str, variables: dict[str, object]) -> dict[str, Any]:
        async with asyncio.timeout_at(deadline):
            return await rest.raw_gql(document, variables)

    decision = await rest.controls.execute(graphql, caller, req)
    if decision.result == "rejected":
        raise OpsHttpError(decision.rejected_status, decision.code or "BAD_REQUEST",
                           "Action rejected", result="rejected")
    # 기존 Geo 계약에서 실행 동작은 모두 202이고 재실행만 대체 run ID를 반환한다.
    effect = decision.effect if req.action == "run.reexecute" else None
    status = result_http_status(
        decision.result, asynchronous=req.target.kind == "run",
    )
    return decision.result, status, effect, decision.code


async def _probe_unknown(rest: OpsRest, record: ActionRecord
                         ) -> tuple[str, int, dict[str, Any] | None] | None:
    """`unknown` 동작이 Dagster에서 실제로 일어났는지 읽기만으로 확인한다. 확인되면 결과, 아니면
    None(그대로 `unknown` — 다시 보내기는 `recover`). 쓰기는 하지 않는다."""
    if record.reason_code != _SENT_UNKNOWN and not (
        record.action == "run.reexecute" and record.reason_code == "ACTION_FAILED"
    ):
        # 보내기 전에 막힌 것(사전 조회 실패)·lease 만료(첫 시도가 아직 돌 수 있다)는 확정하지
        # 않는다 — 다른 동작이 만든 변화를 이 동작의 것으로 잘못 돌리게 된다. recover 대상.
        return None
    target = record.target_id
    if record.target_kind == "run":
        try:
            target = str(UUID(target))  # common이 tag에 다는 형태와 맞춘다
        except ValueError:
            return None
    if record.action == "run.reexecute":
        existing = await _replacement_run(rest, target)
        if existing is None or not await _attributable(rest, record, *existing):
            return None
        return "accepted", 202, {"run_id": existing[0]}
    # 아래 둘은 보내기 직전에 "원하는 상태가 아님"을 확인하고 보냈으니(아니면 blocked·unchanged로
    # 끝났다) 지금 원하는 상태면 이 동작이 한 것으로 본다. 같은 순간 다른 손이 같은 일을 했을
    # 가능성은 남는다(감사 기록에 재조회 확정임이 resolved_by·resolved_request_id로 남는다).
    if record.action in {"run.cancel", "run.force_terminate"}:
        node = (await rest.gql("KtOpsGeoRunDetail", {"runId": target})).get("runOrError") or {}
        if (rest.owns_run(node, target) and node.get("__typename") == "Run"
                and node.get("status") == "CANCELED"):
            return "accepted", 202, None
        return None
    if record.action.startswith(("schedule.", "sensor.")):
        observed = await rest.controls.observe(rest.raw_gql, record)
        if observed and observed.result == "unchanged":
            return "accepted", 200, None
    return None  # 실패 서명 동작은 DB 한 transaction이라 Dagster에 물을 것이 없다


def _outcome(record: ActionRecord) -> dict[str, Any]:
    return OpsActionOutcome(
        action_id=record.action_id,
        action=record.action,
        target=OpsActionTarget(kind=record.target_kind, id=record.target_id),
        result=cast("Any", record.result),
        effect=shown_effect(record),
        reason_code=record.reason_code,
    ).model_dump()


def _record_response(request: Request, started: float, record: ActionRecord,
                     headers: Mapping[str, str] | None = None) -> JSONResponse:
    status = record.http_status or 200
    if record.result == "blocked":
        raise OpsHttpError(409, record.reason_code or "ACTION_BLOCKED", "Conflict",
                           result="blocked", action_id=record.action_id, headers=headers)
    return JSONResponse({"data": _outcome(record), "meta": _meta(request, started)},
                        status_code=status, headers=dict(headers or {}))


# 라우터 --------------------------------------------------------------------------
class _OpsRoute(APIRoute):
    """입력 오류와 조회 pool 대기 초과를 `{ops}` problem+json으로 돌려준다.

    앱 공통 처리로 가면 입력 오류는 공개 API 모양의 400이 되고, pool 초과는 `KTG_PG_POOL_SIZE`를
    늘리라고 잘못 안내한다.
    """

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def guarded(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError as exc:
                code = "BAD_FILTER" if request.method == "GET" else "VALIDATION_ERROR"
                raise OpsHttpError(422, code, "Unprocessable Entity") from exc
            except PoolTimeoutError as exc:
                _LOGGER.warning("ops db pool busy: %s %s", request.method, request.url.path)
                raise OpsHttpError(503, "OPS_DB_BUSY", "Service Unavailable") from exc

        return guarded


def install_ops_rest(app: FastAPI, settings: Settings, engine: AsyncEngine) -> OpsRest:
    """`{ops}` REST·동작 라우터를 붙인다(인증 실패·오류는 problem+json)."""
    rest = OpsRest(settings, engine)
    app.add_exception_handler(OpsHttpError, _problem)  # type: ignore[arg-type]
    router = APIRouter(route_class=_OpsRoute)
    problem = {"model": OpsProblem, "content": {"application/problem+json": {}}}

    async def caller_dep(request: Request) -> Caller:
        context = resolve_request_context(request, settings)
        if context is None:
            raise OpsHttpError(403, "FORBIDDEN", "Forbidden")
        # 신뢰한 프록시가 관리 화면 이름을 한 번만 보냈고 인증한 계정과 일치할 때만 쓴다.
        # 이전 프록시나 식별자만 있는 호출의 이름을 추정하지 않는다.
        names = request.headers.getlist("x-ktg-actor-name")
        caller = ops_access(
            context.actor, context.roles,
            actor_name=names[0] if names == [context.actor] else None,
        )
        if SCOPE_READ not in caller.scopes:
            raise OpsHttpError(403, "FORBIDDEN", "Forbidden")
        request.state.actor = caller.actor
        actor_var.set(caller.actor)
        return caller

    async def logs_dep(caller: Caller = Depends(caller_dep)) -> None:
        if not caller.logs:
            raise OpsHttpError(403, "SCOPE_DENIED", "Forbidden")

    logs = APIRouter(route_class=_OpsRoute, dependencies=[Depends(logs_dep)])

    @logs.get("/logs", response_model=OpsEnvelope[GeoLogListData],
              response_model_exclude_unset=True, responses={403: problem, 422: problem})
    async def ops_logs(
        request: Request, response: Response, query: LogQuery = Query(),
        caller: Caller = Depends(caller_dep),
    ) -> Any:
        """최근 Geo 로그. 검색어가 있으면 counts와 total을 생략한다.

        동작 기록은 관리자가 아니면 자기 것만 싣는다.
        선택한 범위에서 1만 건을 읽어도 한 쪽을 확정할 수 없으면 422 LOG_SEARCH_LIMIT을 반환한다.
        """
        started = time.monotonic()
        response.headers["Cache-Control"] = "no-store"
        # 목록을 읽는 도중 기록된 이벤트는 같은 log_id로 중복 제거한다.
        position = (
            await rest.snapshot_meta() if query.source == "system" and not query.cursor else None
        )
        try:
            payload, page = await read_logs(
                rest.engine, settings.ops_app, rest.cursor, query, audit_actor=caller.audit_actor)
        except LogSearchLimitError as exc:
            raise OpsHttpError(422, "LOG_SEARCH_LIMIT", "Unprocessable Entity") from exc
        except CursorTampered as exc:
            raise OpsHttpError(422, exc.code, "Unprocessable Entity") from exc
        return {"data": payload, "meta": _meta(request, started, page=page, extra=position)}

    @logs.get("/timeline/{request_id}", response_model=OpsEnvelope[GeoTimelineData],
              responses={403: problem, 422: problem})
    async def ops_timeline(
        request_id: str, request: Request, response: Response,
        caller: Caller = Depends(caller_dep),
    ) -> Any:
        """Geo에 기록된 요청·호출·로그·동작 최대 500개. HTTP 표본이 하나일 때만 요약한다.

        동작 기록은 관리자가 아니면 자기 것만 싣는다.
        """
        started = time.monotonic()
        response.headers["Cache-Control"] = "no-store"
        if not is_valid_request_id(request_id):
            raise OpsHttpError(422, "BAD_REQUEST_ID", "Unprocessable Entity")
        payload, truncated = await read_timeline(
            rest.engine, settings.ops_app, request_id, audit_actor=caller.audit_actor)
        source = timeline_source(settings.ops_app, truncated).model_dump(exclude_none=True)
        return {"data": payload, "meta": _meta(request, started, sources=[source])}

    @logs.get("/calls/outbound", response_model=OpsEnvelope[OpsOutboundCallsData],
              response_model_exclude_unset=True, responses={403: problem, 422: problem})
    async def ops_calls_outbound(request: Request, response: Response) -> Any:
        """최근 24시간 동안 Geo API가 기록한 대상별 호출 수·오류 수·p95·마지막 시각."""
        started = time.monotonic()
        response.headers["Cache-Control"] = "no-store"
        if request.query_params:
            raise OpsHttpError(422, "BAD_FILTER", "Unprocessable Entity")
        payload = await read_outbound(rest.engine)
        return {"data": payload, "meta": _meta(request, started)}

    @logs.get("/calls/inbound", response_model=OpsEnvelope[GeoInboundRequestList],
              response_model_exclude_unset=True, responses={403: problem, 422: problem})
    async def ops_calls_inbound(
        request: Request, response: Response, query: InboundQuery = Query(),
    ) -> Any:
        """요청 표본을 최신순으로 조회한다. 일반 조회 10%, 오류·1초 이상·쓰기 요청 전부.

        경로 검색은 1만 건 안에 다음 쪽 유무를 확정하지 못하면 422 LOG_SEARCH_LIMIT을 반환한다.
        """
        started = time.monotonic()
        response.headers["Cache-Control"] = "no-store"
        try:
            payload, page = await read_inbound(rest.engine, rest.cursor, query)
        except LogSearchLimitError as exc:
            raise OpsHttpError(422, "LOG_SEARCH_LIMIT", "Unprocessable Entity") from exc
        except CursorTampered as exc:
            raise OpsHttpError(422, exc.code, "Unprocessable Entity") from exc
        return {"data": payload, "meta": _meta(request, started, page=page)}

    router.include_router(logs)

    @router.get(
        "/resources", response_model=OpsEnvelope[OpsResources],
        responses={403: problem, 503: problem},
    )
    async def ops_resources(
        request: Request, response: Response, caller: Caller = Depends(caller_dep),
    ) -> Any:
        if not can_read_resources(caller.scopes):
            raise OpsHttpError(403, "METRICS_DENIED", "Forbidden")
        started = time.monotonic()
        response.headers["Cache-Control"] = "no-store"
        try:
            payload, sources, generated_at = await rest.resource_reader().read()
        except TimeoutError as exc:
            raise OpsHttpError(503, "RESOURCES_TIMEOUT", "Service Unavailable") from exc
        return {"data": payload, "meta": _meta(
            request, started, sources=[source.model_dump() for source in sources],
            extra={"generated_at": to_kst_iso(generated_at)},
        )}

    @router.get("/overview", response_model=OpsEnvelope[OpsOverviewData], responses={403: problem})
    async def ops_overview(request: Request, caller: Caller = Depends(caller_dep)) -> Any:
        started = time.monotonic()
        extra = await rest.snapshot_meta()
        sources = []
        running: list[OpsOverviewRun] | None = None
        stalled: list[OpsOverviewRun] | None = None
        try:
            data = await rest.gql("KtOpsGeoRuns", {
                "filter": {"statuses": sorted(_ACTIVE), "tags": [rest.repository_tag]},
                "limit": 500})
            result = data.get("runsOrError") or {}
            if (not isinstance(result, dict) or result.get("__typename") != "Runs"
                    or not isinstance(result.get("results"), list)):
                raise DagsterUnavailable("runs query failed")
            now = time.time()
            running, stalled = [], []
            for node in result["results"]:
                if not rest.owns_run(node):
                    continue
                begin = node.get("startTime")
                item = OpsOverviewRun(
                    run_id=str(node["runId"]), job_key=rest.job_key(str(node.get("jobName"))),
                    status=_status(node.get("status")), started_at=_ts(begin),
                    elapsed_ms=int((now - float(begin)) * 1000) if begin else None)
                running.append(item)
                if _stall(item.status, _ts(begin), _tags(node),
                          datetime.fromtimestamp(now, UTC)).suspected:
                    stalled.append(item)
            sources.append(_source("dagster", True))
        except DagsterUnavailable:
            sources.append(_source("dagster", False, "DAGSTER_UNAVAILABLE"))
        async with engine.connect() as conn:
            open_rows = [dict(r._mapping) for r in await conn.execute(text(
                "SELECT signature, job_keys, last_seen_at, state FROM ops.ops_failure_signature "
                "WHERE state = 'open' AND (mute_until IS NULL OR mute_until < now()) "
                "AND signature NOT LIKE 'CANCELED:manual:%' ORDER BY last_seen_at DESC"))]
            counts, _ = await _signature_extras(conn, [r["signature"] for r in open_rows[:5]])
            actions = [
                OpsOverviewAction(
                    # 다른 actor의 action_id는 보이지 않는다(§4.9) — 화면 key용 대체 id만 준다.
                    action_id=str(r[0]) if r[5] == caller.actor else _masked_id(rest, str(r[0])),
                    action=r[1], target=OpsActionTarget(kind=r[2], id=r[3]),
                    result=cast("Any", r[4]), actor=r[5], at=r[6])
                for r in await conn.execute(text(
                    "SELECT action_id, action, target_kind, target_id, "
                    "coalesce(result, 'unknown'), actor, created_at "
                    # 처리할 시간이 지나도록 결과를 적지 못한 동작은 결과를 모르는 것이다.
                    "FROM ops.ops_action WHERE (state = 'done' OR lease_until < now()) "
                    f"AND {ACTION_VISIBLE_SQL} ORDER BY created_at DESC LIMIT 10"),
                    {"audit_actor": caller.audit_actor})
            ] if caller.logs else None
        datasets = await _datasets(rest)
        late = [d for d in datasets if d.state in ("stale", "failing")]
        dagster_ok = running is not None
        payload = OpsOverviewData(
            provided=["open_signatures", "running_runs", "stalled_runs",
                      "sla_exceeded_datasets", "dependencies",
                      *(["recent_actions"] if caller.logs else [])],
            open_signatures={"count": len(open_rows), "items": [
                {"signature": r["signature"], "job_keys": list(r["job_keys"] or []),
                 "count_24h": counts.get(r["signature"], 0),
                 "last_seen_at": to_kst_iso(r["last_seen_at"]), "state": r["state"]}
                for r in open_rows[:5]]},
            running_runs=({"count": len(running), "items": [i.model_dump(mode="json")
                                                            for i in running[:5]]}
                          if running is not None else None),
            stalled_runs=({"count": len(stalled), "items": [i.model_dump(mode="json")
                                                            for i in stalled[:5]]}
                          if stalled is not None else None),
            sla_exceeded_datasets={"count": len(late), "items": [
                {"dataset_key": d.dataset_key, "label": d.label, "state": d.state}
                for d in late]},
            dependencies=[OpsDependencyHealth(
                name="dagster", status="ok" if dagster_ok else "unavailable",
                checked_at=datetime.now(UTC),
                reason=None if dagster_ok else "DAGSTER_UNAVAILABLE")],
            recent_actions=actions,
        )
        return {"data": payload.model_dump(mode="json"),
                "meta": _meta(request, started, extra=extra, sources=sources)}

    @router.get("/dagster/catalog", response_model=OpsEnvelope[OpsDagsterCatalog],
                responses={403: problem})
    async def ops_catalog(request: Request, caller: Caller = Depends(caller_dep)) -> Any:
        started = time.monotonic()
        extra = await rest.snapshot_meta()  # 외부 원천보다 먼저(§5.6)
        try:
            data = await rest.gql("KtOpsGeoRepository",
                                  {"location": rest.location, "repository": rest.repository})
        except DagsterUnavailable as exc:
            raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable") from exc
        location = await _catalog_location(rest, data)
        payload = OpsDagsterCatalog(locations=[location], dagster_url=rest.public_url())
        return {"data": payload.model_dump(mode="json"),
                "meta": _meta(request, started, extra=extra, sources=[_source("dagster", True)])}

    @router.get("/dagster/jobs/{job_key}", response_model=OpsEnvelope[OpsJobDetail],
                responses={403: problem, 404: problem, 422: problem})
    async def ops_job(job_key: str, request: Request, caller: Caller = Depends(caller_dep)) -> Any:
        started = time.monotonic()
        name = rest.job_name(job_key)
        extra = await rest.snapshot_meta()
        try:
            data = await rest.gql("KtOpsGeoRepository",
                                  {"location": rest.location, "repository": rest.repository})
        except DagsterUnavailable as exc:
            raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable") from exc
        location = await _catalog_location(rest, data)
        job = next((j for j in location.jobs if j.name == name), None)
        if job is None:
            raise OpsHttpError(404, "JOB_NOT_FOUND", "Not Found")
        repo = data.get("repositoryOrError") or {}
        pipeline: dict[str, Any] = next(
            (p for p in repo.get("pipelines") or [] if p.get("name") == name), {}
        )
        job_tags = _tags(pipeline)
        async with engine.connect() as conn:
            triggers = [{"kind": r[0], "count": int(r[1])} for r in await conn.execute(text(
                "SELECT trigger_kind, count(*) FROM ops.ops_run_summary WHERE job_key = :j "
                "AND ended_at > now() - interval '30 days' GROUP BY trigger_kind "
                "ORDER BY count(*) DESC"), {"j": job_key})]
            causes = [
                {"signature": r[0], "count": int(r[1]), "state": r[2], "error_class": r[3],
                 "step_key": r[4], "last_seen_at": to_kst_iso(r[5])}
                for r in await conn.execute(text(
                    "SELECT o.signature, count(*), s.state, s.components ->> 'root_error_class', "
                    "s.components ->> 'step_key_normalized', max(o.at) "
                    "FROM ops.ops_failure_occurrence o JOIN ops.ops_failure_signature s "
                    "USING (signature) WHERE o.job_key = :j AND o.at > now() - interval '30 days' "
                    "AND o.signature NOT LIKE 'CANCELED:manual:%' "
                    "GROUP BY o.signature, s.state, s.components ORDER BY count(*) DESC LIMIT 10"),
                    {"j": job_key})
            ]
            total = int(await conn.scalar(text(
                "SELECT count(*) FROM ops.ops_failure_occurrence WHERE job_key = :j "
                "AND at > now() - interval '30 days' AND signature NOT LIKE 'CANCELED:manual:%'"),
                {"j": job_key}) or 0)
            trend = [
                {"run_id": r[0], "started_at": _iso(r[1]), "duration_ms": r[2], "status": r[3]}
                for r in await conn.execute(text(
                    "SELECT run_id, started_at, duration_ms, status FROM ops.ops_run_summary "
                    "WHERE job_key = :j ORDER BY ended_at DESC NULLS LAST LIMIT 50"),
                    {"j": job_key})
            ][::-1]
        max_runtime = job_tags.get("dagster/max_runtime")
        schedules = [
            {"name": s.name, "cron": s.cron, "timezone": s.timezone, "status": s.status}
            for s in _schedules(rest, data, caller) if s.kind == "schedule" and s.job_key == job_key
        ]
        payload = OpsJobDetail(
            job_key=job_key, name=name, description=pipeline.get("description"),
            location=rest.location,
            policy={"concurrency_key": job_tags.get("dagster/concurrency_key"),
                    "tags": redact_value(job_tags),
                    "max_runtime_ms": _seconds_ms(max_runtime), "retry": _job_retry(job_tags),
                    "schedules": schedules},
            stats_7d=job.stats_7d, duration_trend=trend, failure_causes=causes,
            failure_total=total, trigger_distribution=triggers,
            assets=[{"asset_key": "/".join((a.get("assetKey") or {}).get("path") or [])}
                    for a in repo.get("assetNodes") or [] if name in (a.get("jobNames") or [])],
            allowed_actions=[],
        )
        return {"data": payload.model_dump(mode="json"),
                "meta": _meta(request, started, extra=extra)}

    @router.get("/dagster/runs", response_model=OpsEnvelope[OpsRunList],
                responses={403: problem, 422: problem})
    async def ops_runs(
        request: Request,
        caller: Caller = Depends(caller_dep),
        job_key: str | None = None,
        status: str | None = None,
        cursor: str | None = None,
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> Any:
        started = time.monotonic()
        fp = query_fingerprint("run_id_desc", {"job_key": job_key, "status": status})
        after = None
        if cursor:
            try:
                after = rest.cursor.decode(cursor, kind="ops.runs", fingerprint=fp)
            except CursorTampered as exc:
                raise OpsHttpError(422, exc.code, "Unprocessable Entity") from exc
        if status is not None and status.upper() not in _RUN_STATUSES:
            raise OpsHttpError(422, "BAD_FILTER", "Unprocessable Entity")
        flt: dict[str, Any] = {"tags": [rest.repository_tag]}
        if job_key:
            flt["pipelineName"] = rest.job_name(job_key)
        if status:
            flt["statuses"] = [status.upper()]
        extra = await rest.snapshot_meta()
        try:
            data = await rest.gql("KtOpsGeoRuns", {"filter": flt, "cursor": after,
                                                   "limit": page_size})
        except DagsterUnavailable as exc:
            raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable") from exc
        result = data.get("runsOrError") or {}
        if (isinstance(result, dict)
                and result.get("__typename") == "InvalidPipelineRunsFilterError"):
            raise OpsHttpError(422, "BAD_FILTER", "Unprocessable Entity")
        raw = result.get("results") if isinstance(result, dict) else None
        if not isinstance(raw, list) or result.get("__typename") != "Runs":
            raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable")
        next_cursor = None
        if len(raw) == page_size:
            # 마지막 행이 다른 저장소여도 원본 페이지의 경계를 유지한다.
            last = raw[-1].get("runId") if isinstance(raw[-1], dict) else None
            if not isinstance(last, str) or not last.strip() or last == after:
                raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable")
            next_cursor = rest.cursor.encode(kind="ops.runs", fingerprint=fp, key=last)
        nodes = [n for n in raw if rest.owns_run(n)]
        async with engine.connect() as conn:
            sigs = {r[0]: r[1] for r in await conn.execute(text(
                "SELECT run_id, signature FROM ops.ops_failure_occurrence WHERE run_id = ANY(:r)"),
                {"r": [str(n["runId"]) for n in nodes]})} if nodes else {}
        items = [_run_list_item(n, rest.location, sigs.get(str(n["runId"]))) for n in nodes]
        return {"data": OpsRunList(items=items).model_dump(mode="json"),
                "meta": _meta(request, started, extra=extra,
                              page={"page_size": page_size, "next_cursor": next_cursor})}

    async def _run_node(run_id: str) -> dict[str, Any]:
        try:
            UUID(run_id)
        except ValueError as exc:
            raise OpsHttpError(404, "RUN_NOT_FOUND", "Not Found") from exc
        try:
            data = await rest.gql("KtOpsGeoRunDetail", {"runId": run_id})
        except DagsterUnavailable as exc:
            raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable") from exc
        node = data.get("runOrError") or {}
        if not rest.owns_run(node, run_id) or node.get("__typename") != "Run":
            raise OpsHttpError(404, "RUN_NOT_FOUND", "Not Found")
        return cast("dict[str, Any]", node)

    @router.get("/dagster/runs/{run_id}", response_model=OpsEnvelope[OpsRunDetail],
                responses={403: problem, 404: problem, 422: problem})
    async def ops_run(run_id: str, request: Request, caller: Caller = Depends(caller_dep)) -> Any:
        started = time.monotonic()
        extra = await rest.snapshot_meta()
        node = await _run_node(run_id)
        tags = _tags(node)
        steps = [_step(s) for s in node.get("stepStats") or []]
        signature = None
        same_30d = None
        failure = None
        async with engine.connect() as conn:
            row = (await conn.execute(text(
                "SELECT o.signature, s.sample_message, s.components, o.at, s.last_run_id "
                "FROM ops.ops_failure_occurrence o JOIN ops.ops_failure_signature s "
                "USING (signature) WHERE o.run_id = :r"), {"r": run_id})).first()
            if row is not None:
                signature = row[0]
                same_30d = int(await conn.scalar(text(
                    "SELECT count(*) FROM ops.ops_failure_occurrence WHERE signature = :s "
                    "AND at > now() - interval '30 days'"), {"s": signature}) or 0)
                # 표본 message는 서명의 마지막 발생 것이다 — 이 run이 그 발생일 때만 싣는다.
                own_message = row[1] if caller.logs and row[4] == run_id else None
                failure = _failure_chain(row[2] if isinstance(row[2], Mapping) else {},
                                         own_message, row[3])
        started_at, ended_at = _ts(node.get("startTime")), _ts(node.get("endTime"))
        end = ended_at or datetime.now(UTC)
        elapsed = int((end - started_at).total_seconds() * 1000) if started_at else None
        max_runtime_ms = _seconds_ms(tags.get("dagster/max_runtime"))
        stall = _stall(_status(node.get("status")), started_at, tags, end)
        artifact = await _backup_artifact(rest, tags.get(_JOB_ID_TAG))
        public = rest.public_url()
        actions = _run_actions(rest, node, caller)
        for allowed in actions:
            if allowed.action == "run.reexecute" and allowed.disabled_reason is None:
                # 원본 run당 재실행은 한 번 — 대체 run이 있으면 버튼을 막는다(눌러도 unchanged).
                with suppress(DagsterUnavailable, httpx.HTTPError):
                    if await _replacement_run(rest, run_id) is not None:
                        allowed.disabled_reason = "ALREADY_REEXECUTED"
        payload = OpsRunDetail(
            run=OpsRun(
                run_id=run_id, job_key=rest.job_key(str(node.get("jobName"))),
                status=_status(node.get("status")), started_at=started_at,
                ended_at=ended_at, elapsed_ms=elapsed, max_runtime_ms=max_runtime_ms,
                trigger=_trigger(tags), parent_run_id=node.get("parentRunId"),
                root_run_id=tags.get("dagster/root_run_id"),
                tags=redact_value({
                    key: value for key, value in tags.items()
                    if key not in {"kortravel/actor", "kortravel/action_id"}
                    or caller.all_actors
                    or (caller.logs and tags.get("kortravel/actor") == caller.actor)
                }),
                src_ver=f"{float(node['updateTime']):.3f}" if node.get("updateTime") else None),
            steps=steps, stall=stall, failure=failure, signature=signature,
            same_signature_count_30d=same_30d, allowed_actions=actions,
            backup_artifact=artifact,
            dagster_run_url=f"{public}/runs/{run_id}" if public else None,
        )
        return {"data": payload.model_dump(mode="json"),
                "meta": _meta(request, started, extra=extra)}

    @router.get("/dagster/runs/{run_id}/events", response_model=OpsEnvelope[OpsRunEventList],
                responses={403: problem, 404: problem, 422: problem})
    async def ops_run_events(
        run_id: str,
        request: Request,
        caller: Caller = Depends(caller_dep),
        min_level: str | None = None,
        step_key: str | None = None,
        errors_only: bool = False,
        cursor: str | None = None,
        page_size: int = Query(default=200, ge=1, le=200),
    ) -> Any:
        started = time.monotonic()
        if not caller.logs:
            raise OpsHttpError(403, "SCOPE_DENIED", "Forbidden")
        if min_level is not None and min_level not in _LOG_LEVELS:
            raise OpsHttpError(422, "BAD_FILTER", "Unprocessable Entity")
        await _run_node(run_id)  # 저장소와 요청한 실행 ID까지 확인한다.
        fp = query_fingerprint("seq", {"run_id": run_id, "min_level": min_level,
                                       "step_key": step_key, "errors_only": errors_only})
        after = None
        if cursor:
            try:
                after = rest.cursor.decode(cursor, kind="ops.run_events", fingerprint=fp)
            except CursorTampered as exc:
                raise OpsHttpError(422, exc.code, "Unprocessable Entity") from exc
        try:
            data = await rest.gql("KtOpsGeoRunLogs", {"runId": run_id, "afterCursor": after,
                                                      "limit": page_size})
        except DagsterUnavailable as exc:
            raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable") from exc
        conn_data = data.get("logsForRun")
        if not isinstance(conn_data, dict) or conn_data.get("__typename") != "EventConnection":
            raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable")
        floor = _LOG_LEVELS.index("ERROR" if errors_only else (min_level or "DEBUG"))
        items: list[OpsRunEvent] = []
        steps: Counter[str] = Counter()
        errors: Counter[str] = Counter()
        try:
            # 필터에 가려지는 행까지 출처를 확인한 뒤에만 다음 커서를 계산한다.
            if not matches_run_events(conn_data.get("events"), run_id):
                raise ValueError("이벤트 실행 ID 불일치")
            position = next_event_cursor(
                after=after, has_more=conn_data.get("hasMore"), cursor=conn_data.get("cursor"),
            )
            for index, event in enumerate(conn_data["events"]):
                if any(event.get(field) is not None and not isinstance(event[field], str)
                       for field in ("level", "stepKey", "eventType", "message")):
                    raise ValueError("이벤트 필드 오류")
                level = (event.get("level") or "INFO").upper()
                level = level if level in _LOG_LEVELS else "INFO"
                key = event.get("stepKey")
                if not matches_event(
                    level=level, allowed_levels=_LOG_LEVELS[floor:], step=key,
                    steps=(step_key,) if step_key else (),
                ):
                    continue
                group = key or "(run)"
                steps[group] += 1
                if level in ("ERROR", "CRITICAL"):
                    errors[group] += 1
                ts = event.get("timestamp")
                if ts is None or ts == "":
                    continue
                if type(ts) not in (str, int, float):
                    raise ValueError("이벤트 시각 오류")
                at = datetime.fromtimestamp(int(ts) / 1000, UTC)
                items.append(OpsRunEvent(
                    log_id=f"{run_id}:{ts}:{after or ''}:{index}",
                    at=at, level=cast("Any", level), step_key=key,
                    event=event.get("eventType") or "LOG_MESSAGE",
                    message=redact_text(event.get("message") or "")[:2048],
                ))
        except (ValueError, OverflowError, OSError) as exc:
            raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable") from exc
        next_cursor = (
            rest.cursor.encode(kind="ops.run_events", fingerprint=fp, key=position)
            if position is not None else None
        )
        if next_cursor is not None and len(next_cursor) > 2048:
            raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable")
        payload = OpsRunEventList(items=items, step_counts=dict(steps),
                                  error_counts=dict(errors))
        return {"data": payload.model_dump(mode="json"),
                "meta": _meta(request, started,
                              page={"page_size": page_size, "next_cursor": next_cursor})}

    @router.get("/dagster/schedules", response_model=OpsEnvelope[OpsScheduleList],
                responses={403: problem})
    async def ops_schedules(request: Request, caller: Caller = Depends(caller_dep)) -> Any:
        started = time.monotonic()
        extra = await rest.snapshot_meta()
        try:
            data = await rest.gql("KtOpsGeoRepository",
                                  {"location": rest.location, "repository": rest.repository})
        except DagsterUnavailable as exc:
            raise OpsHttpError(503, "DAGSTER_UNAVAILABLE", "Service Unavailable") from exc
        items = _schedules(rest, data, caller)
        return {"data": OpsScheduleList(items=items).model_dump(mode="json"),
                "meta": _meta(request, started, extra=extra, sources=[_source("dagster", True)])}

    @router.get("/failures", response_model=OpsEnvelope[OpsFailureList],
                responses={403: problem, 422: problem})
    async def ops_failures(
        request: Request,
        caller: Caller = Depends(caller_dep),
        state: str | None = Query(default=None, pattern="^(open|acked|muted|resolved)$"),
        include_canceled: bool = False,
        cursor: str | None = None,
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> Any:
        started = time.monotonic()
        fp = query_fingerprint("last_seen_desc", {"state": state,
                                                  "include_canceled": include_canceled})
        key: list[str] | None = None
        if cursor:
            try:
                key = rest.cursor.decode(cursor, kind="ops.failures", fingerprint=fp)
            except CursorTampered as exc:
                raise OpsHttpError(422, exc.code, "Unprocessable Entity") from exc
        clauses = ["TRUE"]
        params: dict[str, Any] = {"n": page_size}
        if state == "muted":  # 표시 상태(§2.3 alert) — 음소거 중이고 해소되지 않음
            clauses.append("mute_until > now() AND state <> 'resolved'")
        elif state == "resolved":
            clauses.append("state = 'resolved'")
        elif state:
            clauses.append("state = :state AND (mute_until IS NULL OR mute_until <= now())")
            params["state"] = state
        if not include_canceled:
            clauses.append("signature NOT LIKE 'CANCELED:manual:%'")
        if key:
            clauses.append("(last_seen_at, signature) < (CAST(:k0 AS timestamptz), :k1)")
            params.update(k0=key[0], k1=key[1])
        async with engine.connect() as conn:
            live, ledger_id = await read_live_position(conn, LEDGER.schema)
            rows = [dict(r._mapping) for r in await conn.execute(text(
                f"SELECT {_SIGNATURE_COLUMNS} FROM ops.ops_failure_signature WHERE "
                + " AND ".join(clauses) + " ORDER BY last_seen_at DESC, signature DESC LIMIT :n"),
                params)]
            counts, deliveries = await _signature_extras(conn, [r["signature"] for r in rows])
        items = [
            _signature(r, caller, counts.get(r["signature"], 0), deliveries.get(r["signature"]))
            for r in rows
        ]
        next_cursor = (rest.cursor.encode(kind="ops.failures", fingerprint=fp,
                                          key=[rows[-1]["last_seen_at"].isoformat(),
                                               rows[-1]["signature"]])
                       if len(rows) == page_size else None)
        return {"data": OpsFailureList(items=items).model_dump(mode="json"),
                "meta": _meta(request, started, extra={"live_cursor": live, "ledger_id": ledger_id},
                              page={"page_size": page_size, "next_cursor": next_cursor})}

    @router.get("/failures/{signature}", response_model=OpsEnvelope[OpsFailureDetail],
                responses={403: problem, 404: problem, 422: problem})
    async def ops_failure(signature: str, request: Request, caller: Caller = Depends(caller_dep)
                          ) -> Any:
        started = time.monotonic()
        async with engine.connect() as conn:
            live, ledger_id = await read_live_position(conn, LEDGER.schema)
            row = (await conn.execute(text(
                f"SELECT {_SIGNATURE_COLUMNS} FROM ops.ops_failure_signature WHERE signature = :s"),
                {"s": signature})).first()
            if row is None:
                raise OpsHttpError(404, "SIGNATURE_NOT_FOUND", "Not Found")
            counts, deliveries = await _signature_extras(conn, [signature])
            occurrences = [
                OpsFailureOccurrence(run_id=r[0], job_key=r[1], at=r[2])
                for r in await conn.execute(text(
                    "SELECT run_id, job_key, at FROM ops.ops_failure_occurrence "
                    "WHERE signature = :s ORDER BY at DESC LIMIT 100"), {"s": signature})
            ]
        payload = OpsFailureDetail(
            signature=_signature(dict(row._mapping), caller, counts.get(signature, 0),
                                 deliveries.get(signature)),
            occurrences=occurrences)
        return {"data": payload.model_dump(mode="json"),
                "meta": _meta(request, started,
                              extra={"live_cursor": live, "ledger_id": ledger_id})}

    @router.get("/datasets", response_model=OpsEnvelope[OpsDatasetList], responses={403: problem})
    async def ops_datasets(request: Request, caller: Caller = Depends(caller_dep)) -> Any:
        started = time.monotonic()
        items = await _datasets(rest)
        return {"data": OpsDatasetList(items=items).model_dump(mode="json"),
                "meta": _meta(request, started)}

    @router.post("/actions", response_model=OpsEnvelope[OpsActionOutcome],
                 responses={202: {"model": OpsEnvelope[OpsActionOutcome]}, 403: problem,
                            404: problem, 409: problem, 422: problem})
    async def ops_action(
        request: Request,
        caller: Caller = Depends(caller_dep),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ) -> Any:
        started = time.monotonic()
        try:
            action_id = parse_idempotency_key(idempotency_key)
        except ValueError as exc:
            raise OpsHttpError(422, "IDEMPOTENCY_KEY_INVALID", "Unprocessable Entity",
                               result="rejected") from exc
        try:
            body = await request.json()
            req = OpsActionRequest.model_validate(body)
        except (ValueError, ValidationError) as exc:
            raise OpsHttpError(422, "BAD_REQUEST", "Unprocessable Entity", result="rejected",
                               action_id=action_id) from exc
        return await _submit(request, started, caller, action_id, req)

    def _checked_record(caller: Caller, key: str, record: ActionRecord | None) -> ActionRecord:
        if (record is None or record.action_id != key or not caller.can_read(record)
                or GEO_ACTIONS.get(record.action) != record.target_kind):
            raise OpsHttpError(404, "NOT_FOUND", "Not Found")
        if record.state != "done":
            raise OpsHttpError(409, IDEMPOTENCY_IN_PROGRESS, "Conflict", result="blocked",
                               action_id=key)
        return record

    async def _lookup(caller: Caller, key: str) -> ActionRecord:
        allowed = frozenset(caller.visible(GEO_ACTIONS))
        if not allowed:
            raise OpsHttpError(403, "FORBIDDEN", "Forbidden")
        # 만료된 lease는 조회 중에 결과가 바뀌므로 저장소에서 먼저 권한을 제한한다.
        record = await rest.actions.get(caller.actor, key, allowed_actions=allowed)
        return _checked_record(caller, key, record)

    async def _submit(request: Request, started: float, caller: Caller, action_id: str,
                      req: OpsActionRequest, *, origin: ActionRecord | None = None) -> Any:
        if GEO_ACTIONS.get(req.action) != req.target.kind:
            raise OpsHttpError(422, "UNKNOWN_ACTION", "Unprocessable Entity", result="rejected",
                               action_id=action_id)
        if not caller.permits(req.action):
            raise OpsHttpError(403, "FORBIDDEN", "Forbidden", result="rejected",
                               action_id=action_id)
        tier = DEFAULT_ACTION_TIERS[req.action]
        validate = (
            validate_failure_action if req.action in FAILURE_TARGETS else validate_dagster_action
        )
        code = validate(req) or check_confirmation(
            tier, reason=req.reason, confirm_text=req.confirm_text, dry_run=req.dry_run,
            confirm_phrase=force_terminate_phrase(req.target.id) if tier == 3 else None,
        )
        if code is not None:
            raise OpsHttpError(422, code, "Unprocessable Entity", result="rejected",
                               action_id=action_id)
        if origin is not None:
            token = await rest.actions.reopen_for_recover(
                caller.actor, action_id, request_id=getattr(request.state, "request_id", None))
            if token is None:
                raise OpsHttpError(409, "NOT_UNKNOWN", "Conflict", result="blocked",
                                   action_id=action_id)
        else:
            begun = await rest.actions.begin(
                actor=caller.actor, actor_name=caller.actor_name, action_id=action_id,
                body=req.model_dump(), tier=tier,
                request_id=getattr(request.state, "request_id", None))
            if begun.kind == "replay":
                replay = _checked_record(caller, action_id, begun.record)
                return _record_response(request, started, replay, REPLAY_HEADERS)
            if begun.kind == "in_progress":
                raise OpsHttpError(409, IDEMPOTENCY_IN_PROGRESS, "Conflict", result="blocked",
                                   action_id=action_id)
            if begun.kind == "mismatch":
                raise OpsHttpError(409, IDEMPOTENCY_KEY_MISMATCH, "Conflict", result="blocked",
                                   action_id=action_id)
            assert begun.token is not None
            token = begun.token
        try:
            # 전체 상한 — 사전 조회·대체 run 확인·common 호출(40초)을 합쳐도 lease(60초) 안.
            async with asyncio.timeout(_ACTION_TOTAL_SECONDS):
                result, status, effect, reason_code = await _execute(rest, caller, req, origin)
        except OpsHttpError as exc:
            with suppress(LookupError):  # 다른 시도가 이미 열었다 — 그쪽 기록이 남는다
                await rest.actions.complete(actor=caller.actor, action_id=action_id,
                                            token=token, result="rejected",
                                            http_status=exc.status)
            exc.action_id = action_id
            raise
        except Exception:
            result, status, effect, reason_code = "unknown", 202, None, "ACTION_FAILED"
        try:
            record = await rest.actions.complete(
                actor=caller.actor, action_id=action_id, token=token, result=result,
                http_status=status, effect=effect, reason_code=reason_code)
        except LookupError:
            # lease를 넘겨 다른 시도(recover)가 토큰을 가져갔다 — 지금 기록을 돌려준다.
            record = await rest.actions.get(
                caller.actor, action_id, allowed_actions=frozenset({req.action}),
            )
            if record is None or record.action != req.action or record.state != "done":
                raise OpsHttpError(409, IDEMPOTENCY_IN_PROGRESS, "Conflict", result="blocked",
                                   action_id=action_id) from None
        return _record_response(request, started, _checked_record(caller, action_id, record))

    @router.get("/actions/{action_id}", response_model=OpsEnvelope[OpsActionOutcome],
                responses={403: problem, 404: problem, 409: problem, 422: problem})
    async def ops_action_status(action_id: str, request: Request,
                                caller: Caller = Depends(caller_dep)) -> Any:
        started = time.monotonic()
        try:
            key = parse_idempotency_key(action_id)
        except ValueError as exc:
            raise OpsHttpError(404, "NOT_FOUND", "Not Found") from exc
        record = await _lookup(caller, key)
        if record.result == "unknown":
            record = _checked_record(caller, key, await _resolve_unknown(request, caller, record))
        return JSONResponse({"data": _outcome(record), "meta": _meta(request, started)})

    async def _resolve_unknown(request: Request, caller: Caller, record: ActionRecord
                               ) -> ActionRecord:
        """`unknown`을 Dagster에 다시 물어(읽기만, 상한 있음) 일어난 것이 확인되면 확정한다.

        - 같은 동작은 프로세스당 `_PROBE_MIN_INTERVAL_SECONDS`에 한 번만 묻고, 한 번은
          `_PROBE_TIMEOUT_SECONDS` 안에 끝난다. Dagster가 답하지 않으면 그대로 `unknown`이다.
        - 확인된 결과는 시도 횟수를 유지한 채 저장하고 원장 `action` 이벤트를 남긴다.
        - 일어나지 않은 것은 확정하지 않는다 — 다시 보낼지는 운영자가 `recover`로 정한다.
        """
        if record.tier != DEFAULT_ACTION_TIERS[record.action]:
            return record
        memo_key = f"{record.actor}:{record.action_id}:{record.attempt}"
        now = _probe_clock()
        last = rest.probe_memo.get(memo_key)
        if last is not None and now - last < _PROBE_MIN_INTERVAL_SECONDS:
            return record
        rest.probe_memo[memo_key] = now
        rest.probe_memo.move_to_end(memo_key)
        while len(rest.probe_memo) > _PROBE_MEMO_LIMIT:
            rest.probe_memo.popitem(last=False)
        try:
            async with asyncio.timeout(_PROBE_TIMEOUT_SECONDS):
                resolved = await _probe_unknown(rest, record)
        except (DagsterUnavailable, RunControlError, httpx.HTTPError, TimeoutError,
                ValueError, KeyError, TypeError):
            return record
        if resolved is None:
            return record
        result, status, effect = resolved
        done = await rest.actions.resolve_observed(
            record, result=result, http_status=status, effect=effect,
            request_id=getattr(request.state, "request_id", None),
        )
        if done is not None:
            return done
        # 다른 시도(recover·다른 프로세스 재확인)가 먼저 열었다 — 끝났으면 그 결과, 아니면 지금 것.
        current = await rest.actions.get(
            caller.actor, record.action_id, allowed_actions=frozenset({record.action}),
        )
        if current is None or current.action != record.action:
            raise OpsHttpError(404, "NOT_FOUND", "Not Found")
        return current if current.state == "done" else record

    @router.post("/actions/{action_id}/recover", response_model=OpsEnvelope[OpsActionOutcome],
                 responses={403: problem, 404: problem, 409: problem, 422: problem})
    async def ops_action_recover(action_id: str, request: Request,
                                 caller: Caller = Depends(caller_dep)) -> Any:
        started = time.monotonic()
        try:
            key = parse_idempotency_key(action_id)
        except ValueError as exc:
            raise OpsHttpError(404, "NOT_FOUND", "Not Found") from exc
        record = await _lookup(caller, key)
        if record.result != "unknown":
            return _record_response(request, started, record)
        if record.tier != DEFAULT_ACTION_TIERS[record.action] or params_need_operator(record):
            raise OpsHttpError(409, "RECOVERY_NEEDS_OPERATOR", "Conflict", result="blocked",
                               action_id=key)
        req = OpsActionRequest(action=record.action,
                            target=OpsActionTarget(kind=record.target_kind, id=record.target_id),
                            reason=record.reason, params=record.params, dry_run=record.dry_run,
                            confirm_text=None)
        # 최초 요청의 강제 종료 확인 문구는 저장하거나 복구에 재사용하지 않는다.
        return await _submit(request, started, caller, key, req, origin=record)

    app.include_router(router, prefix=OPS_PREFIX)
    app.state.ops_collections = console = collection_console(rest)
    app.include_router(collection_router(console, caller_dep), prefix=OPS_PREFIX)
    return rest


async def _catalog_location(rest: OpsRest, data: Mapping[str, Any]) -> OpsCodeLocation:
    entry = data.get("workspaceLocationEntryOrError") or {}
    repo = data.get("repositoryOrError") or {}
    if repo.get("__typename") != "Repository":
        raise OpsHttpError(503, "DAGSTER_REPOSITORY_UNAVAILABLE", "Service Unavailable")
    jobs = [p["name"] for p in repo.get("pipelines") or []
            if p.get("isJob") and not str(p.get("name", "")).startswith("__")]
    schedules: dict[str, list[tuple[str, datetime | None]]] = {}
    for s in repo.get("schedules") or []:
        ticks = ((s.get("futureTicks") or {}).get("results") or [])
        next_at = _ts(ticks[0].get("timestamp")) if ticks else None
        running = (s.get("scheduleState") or {}).get("status") == "RUNNING"
        schedules.setdefault(str(s.get("pipelineName")), []).append(
            (str(s.get("name")), next_at if running else None))
    keys = [rest.job_key(j) for j in jobs]
    async with rest.engine.connect() as conn:
        recent: dict[str, list[OpsRunStripItem]] = {}
        for r in await conn.execute(text(
            "SELECT job_key, run_id, status, started_at, ended_at, duration_ms FROM "
            "(SELECT *, row_number() OVER (PARTITION BY job_key ORDER BY "
            "ended_at DESC NULLS LAST) AS n FROM ops.ops_run_summary WHERE job_key = ANY(:k)) q "
            "WHERE n <= 20 ORDER BY job_key, ended_at"), {"k": keys}):
            recent.setdefault(r[0], []).append(OpsRunStripItem(
                run_id=r[1], status=r[2], started_at=r[3], duration_ms=r[5]))
        stats = {r[0]: OpsJobStats7d(runs=int(r[1]), success_rate=r[2],
                                   avg_ms=int(r[3]) if r[3] is not None else None,
                                   p95_ms=int(r[4]) if r[4] is not None else None)
                 for r in await conn.execute(text(
                     "SELECT job_key, count(*), avg((status = 'SUCCESS')::int)::float, "
                     "avg(duration_ms), percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms) "
                     "FROM ops.ops_run_summary WHERE job_key = ANY(:k) "
                     "AND ended_at > now() - interval '7 days' GROUP BY job_key"), {"k": keys})}
        open_sigs: Counter[str] = Counter()
        for r in await conn.execute(text(
            "SELECT unnest(job_keys) FROM ops.ops_failure_signature WHERE state = 'open' "
            "AND (mute_until IS NULL OR mute_until <= now()) "
            "AND signature NOT LIKE 'CANCELED:manual:%'")):
            open_sigs[r[0]] += 1
    catalog_jobs = []
    for name, key in zip(jobs, keys, strict=True):
        own = schedules.get(name, [])
        nexts = [n for _, n in own if n is not None]
        catalog_jobs.append(OpsCatalogJob(
            job_key=key, name=name, last_runs=recent.get(key, []),
            stats_7d=stats.get(key, OpsJobStats7d(runs=0)),
            next_run_at=min(nexts) if nexts else None,
            schedule_names=[n for n, _ in own], open_signatures=open_sigs.get(key, 0)))
    return OpsCodeLocation(
        name=rest.location, load_status=str(entry.get("loadStatus") or "UNKNOWN"),
        jobs=catalog_jobs, schedule_count=len(repo.get("schedules") or []),
        sensor_count=len(repo.get("sensors") or []),
        asset_count=len(repo.get("assetNodes") or []))


def _tick(state: Mapping[str, Any]) -> dict[str, Any] | None:
    ticks = state.get("ticks") or []
    if not ticks:
        return None
    t = ticks[0]
    error = t.get("error") or {}
    at = _ts(t.get("timestamp"))
    return {"status": t.get("status"), "at": _iso(at), "run_id": (t.get("runIds") or [None])[0],
            "error_code": error.get("className")}


def _instigation_status(value: Any) -> Any:
    return None if value is None else ("RUNNING" if value == "RUNNING" else "STOPPED")


def _tick_ver(state: Mapping[str, Any]) -> str:
    """원천 버전(§5.5) — 마지막 tick 시각. tick이 없으면 "0"."""
    ticks = state.get("ticks") or []
    return f"{float(ticks[0].get('timestamp') or 0):.3f}" if ticks else "0"


def _job_retry(tags: Mapping[str, str]) -> dict[str, Any] | None:
    """작업에 명시한 Dagster 실행 재시도 한도만 표시한다. 미설정은 0회와 다르다."""
    value = tags.get("dagster/max_retries", "").strip()
    if not (value.isascii() and value.isdecimal() and len(value) <= 9):
        return None
    return {"max_retries": int(value), "delay_ms": None, "backoff": None}


def _seconds_ms(value: Any) -> int | None:
    try:
        return int(float(value) * 1000) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _masked_id(rest: OpsRest, action_id: str) -> str:
    """남의 action_id 대신 화면 key로만 쓸 안정 대체 id(되돌릴 수 없음)."""
    digest = hmac.new(rest.mask_key, action_id.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"masked-{digest[:24]}"


def _failure_chain(components: Mapping[str, Any], message: str | None, at: datetime
                   ) -> OpsRunFailure:
    """원인 사슬(§4.5) — run → step → exception. upstream 고리는 호출 로그 상관이 생기면 더한다."""
    reason = str(components.get("failure_reason") or "RUN_FAILURE")
    chain: list[dict[str, Any]] = [{"level": "run", "code": reason, "at": to_kst_iso(at)}]
    if components.get("step_key_normalized"):
        chain.append({"level": "step", "step_key": components["step_key_normalized"],
                      "attempt": None, "at": to_kst_iso(at)})
    if components.get("root_error_class"):
        chain.append({"level": "exception", "class": components["root_error_class"],
                      "message": message, "app_frame": components.get("app_frame") or None,
                      "sqlstate": components.get("sqlstate") or None})
    return OpsRunFailure(reason=reason, chain=chain)


def _schedules(rest: OpsRest, data: Mapping[str, Any], caller: Caller) -> list[OpsScheduleItem]:
    repo = data.get("repositoryOrError") or {}
    grace = rest.settings.dagster_schedule_overdue_grace_seconds
    now = datetime.now(UTC)
    items: list[OpsScheduleItem] = []
    for s in repo.get("schedules") or []:
        state = s.get("scheduleState") or {}
        status = "RUNNING" if state.get("status") == "RUNNING" else "STOPPED"
        last = _tick(state)
        ticks = ((s.get("futureTicks") or {}).get("results") or [])
        next_at = _ts(ticks[0].get("timestamp")) if ticks and status == "RUNNING" else None
        last_at = _ts((state.get("ticks") or [{}])[0].get("timestamp")) if last else None
        # 예정 시각이 지났는데 tick이 없으면 지연(§4.8a overdue) — daemon이 멈춘 신호다.
        overdue = bool(status == "RUNNING" and next_at is None and last_at is not None
                       and (now - last_at).total_seconds() > 86400 + grace)
        items.append(OpsScheduleItem(
            name=str(s.get("name")), kind="schedule", code_location=rest.location,
            repository=rest.repository,
            job_key=rest.job_key(str(s.get("pipelineName"))), status=status,
            default_status=_instigation_status(s.get("defaultStatus")), cron=s.get("cronSchedule"),
            src_ver=_tick_ver(state),
            timezone=s.get("executionTimezone"),
            flags={"override": bool(s.get("defaultStatus")) and s.get("defaultStatus") != status,
                   "overdue": overdue},
            last_tick=last, next_tick_at=next_at,
            allowed_actions=switch_allowed_actions(caller, "schedule", state.get("status") or ""),
        ))
    for s in repo.get("sensors") or []:
        state = s.get("sensorState") or {}
        status = "RUNNING" if state.get("status") == "RUNNING" else "STOPPED"
        targets = s.get("targets") or []
        nxt = _ts((state.get("nextTick") or {}).get("timestamp"))
        overdue = bool(status == "RUNNING" and nxt is not None
                       and (now - nxt).total_seconds() > grace)
        items.append(OpsScheduleItem(
            name=str(s.get("name")), kind="sensor", code_location=rest.location,
            repository=rest.repository,
            src_ver=_tick_ver(state),
            job_key=rest.job_key(str(targets[0]["pipelineName"])) if targets else None,
            status=status, default_status=_instigation_status(s.get("defaultStatus")),
            flags={"override": bool(s.get("defaultStatus")) and s.get("defaultStatus") != status,
                   "overdue": overdue},
            last_tick=_tick(state), next_tick_at=nxt,
            allowed_actions=switch_allowed_actions(caller, "sensor", state.get("status") or ""),
        ))
    return items


async def _backup_artifact(rest: OpsRest, job_id: str | None) -> OpsBackupArtifact | None:
    if not job_id:
        return None
    from kortravelgeo.client import AsyncAddressClient
    from kortravelgeo.infra.backup import BACKUP_ARTIFACT_TYPE, backup_download_url

    client = AsyncAddressClient(rest.settings, engine=rest.engine)
    artifact = await client.get_artifact_by_job_id(job_id, artifact_type=BACKUP_ARTIFACT_TYPE)
    if artifact is None:
        return None
    # 다운로드 URL은 sha256이 확정된 available 산출물에만 발급한다.
    download_url = None
    if artifact.state == "available" and artifact.sha256:
        download_url = backup_download_url(artifact, rest.settings)
    return OpsBackupArtifact(
        artifact_id=artifact.artifact_id,
        state=artifact.state,
        display_name=artifact.display_name,
        size_bytes=artifact.size_bytes,
        download_url=download_url,
    )


_NO_FLAGS = {"quarantined": False, "cooldown": False, "quota_exhausted": False}


async def _datasets(rest: OpsRest) -> list[OpsDatasetItem]:
    """geo 데이터셋 신선도(§4.8a, 앱 소유): 서빙 release와 DB 백업."""
    interval = timedelta(hours=rest.settings.backup_schedule_interval_hours)
    stale_after = backup_stale_after(interval)
    now = datetime.now(UTC)
    async with rest.engine.connect() as conn:
        serving = (await conn.execute(text(
            "SELECT activated_at, release_kind FROM ops.serving_releases WHERE state = 'active' "
            "ORDER BY activated_at DESC NULLS LAST LIMIT 1"))).first()
        last_ok = await conn.scalar(text(
            "SELECT max(created_at) FROM ops.artifacts WHERE artifact_type = 'db_backup' "
            "AND state = 'available'"))
        last_attempt = await conn.scalar(text(
            "SELECT max(created_at) FROM ops.artifacts WHERE artifact_type = 'db_backup'"))
        failures = int(await conn.scalar(text(
            "SELECT count(*) FROM ops.artifacts WHERE artifact_type = 'db_backup' "
            "AND state = 'failed' AND created_at > COALESCE(:t, '-infinity'::timestamptz)"),
            {"t": last_ok}) or 0)
    if not rest.settings.backup_schedule_enabled:
        backup_state = "unknown"
    elif last_ok is None:
        backup_state = "failing" if failures else "unknown"
    elif failures >= 2:
        backup_state = "failing"
    elif now - last_ok > stale_after:
        backup_state = "stale"
    elif now - last_ok > interval:
        backup_state = "due"
    else:
        backup_state = "fresh"
    return [
        OpsDatasetItem(
            dataset_key="geo.serving", label="서빙 주소 데이터",
            state="fresh" if serving is not None else "unknown", flags=dict(_NO_FLAGS),
            policy={"revision": 1, "expected_interval_ms": None, "sla_ms": None},
            actual={"last_success_at": _iso(serving[0]) if serving else None,
                    "last_attempt_at": None, "observed_interval_p50_ms": None}),
        OpsDatasetItem(
            dataset_key="geo.db_backup", label="DB 백업", state=cast("Any", backup_state),
            flags=dict(_NO_FLAGS),
            policy={"revision": 1, "expected_interval_ms": int(interval.total_seconds() * 1000),
                    "sla_ms": int(stale_after.total_seconds() * 1000)},
            actual={"last_success_at": _iso(last_ok), "last_attempt_at": _iso(last_attempt),
                    "observed_interval_p50_ms": None},
            consecutive_failures=failures),
    ]
