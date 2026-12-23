"""공용 운영 콘솔 Dagster 브리지(T-329) — run·step 원장 이벤트, run 요약, 실패 서명, 경보.

정본 설계: kor-travel-common `docs/architecture/ops-console.md` §6.1(브리지)·§8(실패 서명)·
§11(보존), ADR-022 결정 7. common `DagsterBridge`가 leader 선출(전용 NullPool 연결의 두 정수
advisory 잠금)·epoch fencing·겹쳐 읽기·`dagster.run`/`dagster.step` 이벤트를 맡고, geo는
`prepare_finished`에서 종료 상세와 로그 끝을 검증한 뒤 `on_run_finished`에서 같은 fenced
transaction 안에 다음을 쓴다.

- `ops.ops_run_summary`: 끝난 run 한 행(카탈로그 통계·job 상세의 원천). 트리거는 run tag로
  판정한다(schedule·sensor·action·reexecution, 그 밖 manual).
- 실패(`FAILURE`, 상한 초과 자동 취소 포함)면 §8 서명을 계산해 `ops.ops_failure_signature`·
  `ops_failure_occurrence`를 갱신하고, 경보 규칙에 맞으면 `ops.ops_alert_delivery`에 `pending`
  행을 넣는다. 원장 `failure.signature` 이벤트에는 식별자·상태만 싣는다(자유 텍스트 없음, §10).
- 성공(`SUCCESS`)이면 그 job이 걸린 열린 서명을 `resolved`로 바꾼다(재발하면 다시 경보).

경보 전송(Telegram, 다섯 앱 공용 운영 bot — Manager가 `KT_OPS_TELEGRAM_BOT_TOKEN`·
`KT_OPS_TELEGRAM_CHAT_ID`로 주입)은 commit 뒤 leader의 sweeper가 한다: 5분이 지난 `pending`과
`failed`를 지수 backoff(5분 → 최대 1시간)로 다시 보내고 5회 실패하면 멈춘다(at-least-once).

옛 Dagster 실패 sensor와 그 표(`ops.run_failure_alerts`)·옛 observe 라우터는 이 경로로
대체되어 제거됐다(alembic `0035_drop_run_failure_alerts`).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Mapping
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import httpx
from kortravelcommon.backoff import bridge_backoff
from kortravelcommon.dagster_monitoring import (
    RunFacts,
    TerminalRunMonitor,
    canceled_by_max_runtime,
    run_facts,
    run_failure_components,
    run_trigger,
)
from kortravelcommon.dagster_run_scope import matches_run, matches_run_events
from kortravelcommon.http import bounded_request
from kortravelcommon.ops.alert_delivery import TelegramPolicy, telegram_request
from kortravelcommon.ops.dagster_bridge import (
    OPERATIONS,
    BridgeRun,
    DagsterBridge,
    DagsterUnavailable,
    DeferBridgeRun,
)
from kortravelcommon.ops.events import emit_event
from kortravelcommon.ops.grouped_alerts import GroupAlert, queue_group_alert, sweep_groups
from kortravelcommon.ops.redaction import redact_text
from kortravelcommon.ops.signature import FailureComponents, classify_signature
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from kortravelgeo.api._dagster_client import _dagster_urls
from kortravelgeo.api.ops_console import LEDGER
from kortravelgeo.infra.ops_calllog import call_log_client_kwargs

if TYPE_CHECKING:
    from kortravelcommon.ops.live import LiveHub
    from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

    from kortravelgeo.settings import Settings

__all__ = [
    "GEO_OPERATIONS",
    "FailureRecorder",
    "GeoDagsterGraphQL",
    "OpsBridge",
    "TelegramAlertSender",
    "run_trigger",
]

_LOGGER = logging.getLogger(__name__)

APP_PREFIXES = ("kortravelgeo", "kortravelgeo_dagster")
MESSAGE_LIMIT = 300
ALERT_COALESCE = timedelta(hours=1)
DELIVERY_TTL = timedelta(minutes=5)
DELIVERY_MAX_ATTEMPTS = 5
DELIVERY_BACKOFF_BASE = timedelta(minutes=5)
DELIVERY_BACKOFF_MAX = timedelta(hours=1)
TELEGRAM_CHANNEL = "telegram"
#: 끝난 run의 마지막 이벤트 몇 개를 읽는다(실패 이벤트는 끝에 있다). 다른 이벤트는
#: `__typename`만이라 응답이 작다.
TAIL_EVENTS = 1000  # Dagster logsForRun 요청당 상한. 커서 되감기 폭도 함께 맞춘다.
UNAVAILABLE_RETRIES = 3

GEO_OPERATIONS: Mapping[str, str] = {
    "KtOpsGeoRunFinished": """
query KtOpsGeoRunFinished($runId: ID!) {
  runOrError(runId: $runId) {
    __typename
    ... on Run {
      runId
      jobName
      status
      startTime
      endTime
      parentRunId
      tags { key value }
      repositoryOrigin { repositoryLocationName repositoryName }
    }
    ... on RunNotFoundError { message }
    ... on PythonError { message }
  }
}
""",
    # run 이벤트 끝부분만 — 실패 이벤트는 run 끝에 있다(eventConnection은 오래된 것부터라 긴 run이면
    # 앞쪽만 읽힌다). afterCursor는 브리지가 아는 마지막 storage id에서 되감은 값이다.
    "KtOpsGeoRunTail": """
query KtOpsGeoRunTail($runId: ID!, $afterCursor: String, $limit: Int!) {
  logsForRun(runId: $runId, afterCursor: $afterCursor, limit: $limit) {
    __typename
    ... on EventConnection {
      events {
        __typename
          ... on MessageEvent { runId }
          ... on ExecutionStepFailureEvent {
            stepKey
            timestamp
            message
            error {
              className
              message
              stack
              cause { className message stack cause { className message stack } }
            }
          }
          ... on RunFailureEvent {
            timestamp
            message
            error { className message stack cause { className message stack } }
          }
      }
    }
    ... on PythonError { message }
    ... on RunNotFoundError { message }
  }
}
""",
}


#: Dagster 응답을 기다리는 전체 시간. httpx는 따로 정하지 않으면 5초 무응답에 먼저 끊으므로
#: client에도 `DAGSTER_HTTP_TIMEOUT`을 준다.
DAGSTER_TIMEOUT_SECONDS = 10.0
DAGSTER_HTTP_TIMEOUT = httpx.Timeout(DAGSTER_TIMEOUT_SECONDS, connect=5.0)


class GeoDagsterGraphQL:
    """common 명명 operation 레지스트리 + geo operation만 보내는 GraphQL 클라이언트.

    common `DagsterGraphQL`은 모듈 레지스트리만 받으므로 같은 계약(`bounded_request`, 4 MiB·
    10초, redirect 금지, `DagsterUnavailable`)으로 geo operation을 더한다. URL은 geo SSRF 허용
    목록을 통과한 내부 `dagster_url`이다.
    """

    def __init__(self, client: httpx.AsyncClient, url: str) -> None:
        self._client = client
        self._url = url
        self._documents = {**OPERATIONS, **GEO_OPERATIONS}

    async def execute(self, operation: str, variables: Mapping[str, Any]) -> dict[str, Any]:
        document = self._documents.get(operation)
        if document is None:
            raise ValueError(f"unregistered operation: {operation}")
        try:
            response = await bounded_request(
                self._client,
                "POST",
                self._url,
                json={"query": document, "variables": dict(variables), "operationName": operation},
                max_response_bytes=4 * 1024 * 1024,
                total_timeout_seconds=DAGSTER_TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            raise DagsterUnavailable(type(exc).__name__) from exc
        if response.status_code != 200:
            raise DagsterUnavailable(f"HTTP_{response.status_code}")
        try:
            body = response.json()
        except ValueError as exc:
            raise DagsterUnavailable("BAD_JSON") from exc
        data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(data, dict) or body.get("errors"):
            raise DagsterUnavailable("GRAPHQL_ERROR")
        if operation in ("KtOpsRunEvents", "KtOpsGeoRunTail"):
            # 일부 행만 버리고 커서를 전진시키면 올바른 로그가 돌아와도 복구할 수 없다.
            result = data.get("logsForRun")
            if isinstance(result, dict) and result.get("__typename") == "RunNotFoundError":
                raise DeferBridgeRun
            if (
                isinstance(result, dict)
                and result.get("__typename") == "EventConnection"
                and not matches_run_events(result.get("events"), variables.get("runId", ""))
            ):
                raise DeferBridgeRun
        return data


def _one_line(value: str | None) -> str | None:
    if not value:
        return None
    first = redact_text(str(value)).strip().splitlines()
    return first[0][:MESSAGE_LIMIT] if first else None


_PSYCOPG_ERROR = re.compile(r"^psycopg\d?\.errors\.([A-Za-z]+)$")


def _sqlstate(error: Mapping[str, Any] | None) -> str:
    """원인 사슬에서 psycopg 오류 형식을 찾아 SQLSTATE로(`psycopg.errors.QueryCanceled` → 57014)."""
    current = error
    for _ in range(9):
        if not isinstance(current, Mapping):
            return ""
        match = _PSYCOPG_ERROR.match(str(current.get("className") or ""))
        if match:
            with suppress(Exception):
                import psycopg.errors

                code = getattr(getattr(psycopg.errors, match.group(1), None), "sqlstate", None)
                if isinstance(code, str):
                    return code
        current = current.get("cause")
    return ""


_HANGUL = re.compile(r"[\uac00-\ud7a3]")


def _sample_message(facts: RunFacts) -> str | None:
    """대표 message 한 줄(가림, 300자). 한글이 섞인 message는 저장하지 않고 형식 이름만 둔다 —
    geo 예외 message에는 주소 원문이 섞일 수 있고 common 가림 규칙은 주소를 모른다(T-158)."""
    step = facts.step_failure or {}
    error = step.get("error") or (facts.run_failure or {}).get("error") or {}
    if not isinstance(error, Mapping):
        error = {}
    line = _one_line(error.get("message")) or _one_line(
        step.get("message") or (facts.run_failure or {}).get("message")
    )
    if line is not None and _HANGUL.search(line):
        return str(error.get("className") or "") or None
    return line


class FailureRecorder(TerminalRunMonitor):
    """`on_run_finished` 콜백 — 브리지의 fenced transaction 안에서 요약·서명·경보 행을 쓴다."""

    def __init__(
        self, graphql: GeoDagsterGraphQL, *, location: str, repository: str, telegram_enabled: bool,
    ) -> None:
        super().__init__(unavailable_retries=UNAVAILABLE_RETRIES)
        self.graphql = graphql
        self.location = location
        self.repository = repository
        self.telegram_enabled = telegram_enabled

    async def prepare_finished(
        self, run: BridgeRun, cursor: str | None,
    ) -> Mapping[str, Any] | None:
        """이번 주기의 마지막 커서로 꼬리를 읽는다. 소유 범위 불일치는 해당 실행만 보류한다."""
        if run.location != self.location or not run.run_id or not run.job_name:
            return None
        try:
            data = await self.graphql.execute("KtOpsGeoRunFinished", {"runId": run.run_id})
            node = data.get("runOrError")
            if isinstance(node, dict) and node.get("__typename") == "PythonError":
                raise DagsterUnavailable("RUN_DETAILS_UNAVAILABLE")
            if (
                not isinstance(node, dict)
                or node.get("__typename") != "Run"
                or node.get("jobName") != run.job_name
                or not matches_run(
                    node, location=self.location, repository=self.repository,
                    expected_run_id=run.run_id,
                )
            ):
                return None
            await self.load_tail(
                self.graphql, "KtOpsGeoRunTail", run_id=run.run_id, node=node,
                cursor=cursor, limit=TAIL_EVENTS,
            )
            if not matches_run_events(node["eventConnection"]["events"], run.run_id):
                raise DeferBridgeRun
            return data
        except DagsterUnavailable:
            # 통신 장애만 횟수에 넣는다. 세 번째에는 확보한 실행 정보로 진행한다.
            available = self.fallback(run.run_id)
            if available is None:
                raise
            _LOGGER.error("ops bridge: run %s incomplete — recording available facts", run.run_id)
            return available

    async def __call__(self, conn: AsyncConnection, run: BridgeRun) -> None:
        data = run.terminal_payload
        if data is None:
            raise RuntimeError("종료 정보가 준비되지 않은 실행입니다.")
        try:
            facts = run_facts(run, data)
        except (TypeError, ValueError, OverflowError, OSError):
            _LOGGER.error("ops bridge: run %s invalid terminal facts", run.run_id)
            return
        # 쓰기 실패는 finished·커서·경보를 같은 트랜잭션에서 모두 되돌려야 한다.
        signature: str | None = None
        if facts.status in ("FAILURE", "CANCELED"):
            components = run_failure_components(
                facts, app_prefixes=APP_PREFIXES, sqlstate=_sqlstate
            )
            by_max_runtime = canceled_by_max_runtime(facts)
            signature = classify_signature(
                components, canceled=facts.status == "CANCELED", by_max_runtime=by_max_runtime
            )
            await self._record_failure(conn, facts, components, signature)
        elif facts.status == "SUCCESS":
            await self._resolve(conn, facts)
        await self._summary(conn, facts, signature)

    async def _summary(
        self, conn: AsyncConnection, facts: RunFacts, signature: str | None
    ) -> None:
        kind, name = run_trigger(facts.tags)
        await conn.execute(
            text(
                "INSERT INTO ops.ops_run_summary (run_id, job_key, status, trigger_kind, "
                "trigger_name, parent_run_id, started_at, ended_at, duration_ms, signature) "
                "VALUES (:run_id, :job_key, :status, :kind, :name, :parent, :started, :ended, "
                ":duration, :signature) ON CONFLICT (run_id) DO UPDATE SET status = "
                "EXCLUDED.status, ended_at = EXCLUDED.ended_at, "
                "duration_ms = EXCLUDED.duration_ms, "
                "signature = EXCLUDED.signature, recorded_at = now()"
            ),
            {
                "run_id": facts.run_id,
                "job_key": facts.job_key,
                "status": facts.status,
                "kind": kind,
                "name": name,
                "parent": facts.parent_run_id,
                "started": facts.started_at,
                "ended": facts.ended_at,
                "duration": facts.duration_ms,
                "signature": signature,
            },
        )

    async def _record_failure(
        self,
        conn: AsyncConnection,
        facts: RunFacts,
        components: FailureComponents,
        signature: str,
    ) -> None:
        at = facts.ended_at or datetime.now(UTC)
        seen = (
            await conn.execute(
                text("SELECT 1 FROM ops.ops_failure_occurrence WHERE run_id = :r"),
                {"r": facts.run_id},
            )
        ).first()
        if seen is not None:
            return  # 같은 run을 다시 처리(겹쳐 읽기·재시작) — 횟수를 두 번 세지 않는다
        prev = (
            await conn.execute(
                text(
                    "SELECT state, mute_until, last_alerted_at FROM ops.ops_failure_signature "
                    "WHERE signature = :s FOR UPDATE"
                ),
                {"s": signature},
            )
        ).first()
        row = (
            await conn.execute(
                text(
                    "INSERT INTO ops.ops_failure_signature (signature, components, job_keys, "
                    "first_seen_at, last_seen_at, count_total, last_run_id, sample_message, state) "
                    "VALUES (:s, CAST(:components AS jsonb), ARRAY[CAST(:job AS text)], :at, :at, "
                    "1, :run_id, :sample, 'open') ON CONFLICT (signature) DO UPDATE SET "
                    "last_seen_at = GREATEST(ops.ops_failure_signature.last_seen_at, EXCLUDED.last_seen_at), "  # noqa: E501
                    "count_total = ops.ops_failure_signature.count_total + 1, "
                    "last_run_id = EXCLUDED.last_run_id, sample_message = EXCLUDED.sample_message, "
                    "job_keys = CASE WHEN "
                    "CAST(:job AS text) = ANY(ops.ops_failure_signature.job_keys) "
                    "THEN ops.ops_failure_signature.job_keys "
                    "ELSE ops.ops_failure_signature.job_keys || CAST(:job AS text) END, "
                    "state = CASE WHEN ops.ops_failure_signature.state = 'resolved' THEN 'open' "
                    "ELSE ops.ops_failure_signature.state END "
                    "RETURNING state, (xmax = 0) AS created"
                ),
                {
                    "s": signature,
                    "components": json.dumps(components.__dict__, ensure_ascii=False),
                    "job": facts.job_key,
                    "at": at,
                    "run_id": facts.run_id,
                    "sample": _sample_message(facts),
                },
            )
        ).one()
        # occurrence의 FK가 서명 행을 요구하므로 서명 upsert 뒤에 넣는다.
        await conn.execute(
            text(
                "INSERT INTO ops.ops_failure_occurrence (run_id, signature, job_key, at) "
                "VALUES (:run_id, :signature, :job_key, :at) ON CONFLICT (run_id) DO NOTHING"
            ),
            {"run_id": facts.run_id, "signature": signature, "job_key": facts.job_key, "at": at},
        )
        state = str(row[0])
        now = datetime.now(UTC)
        muted = prev is not None and prev[1] is not None and prev[1] > now
        delivery = await queue_group_alert(
            conn, LEDGER, signature=signature, run_id=facts.run_id, now=now,
            muted=muted, acked=state == "acked",
            reopened=prev is not None and prev[0] == "resolved",
            last_alert=prev[2] if prev is not None else None, enabled=self.telegram_enabled,
            coalesce=ALERT_COALESCE, ttl=DELIVERY_TTL,
        )
        await emit_event(
            conn,
            LEDGER.schema,
            topic="failure.signature",
            key=signature,
            kind="signature.created" if row[1] else "signature.recurred",
            data={
                "signature": signature,
                "state": "muted" if muted else state,
                "job_key": facts.job_key,
                "run_id": facts.run_id,
                "last_seen_at": at.isoformat(),
                "delivery": delivery,
            },
        )

    async def _resolve(self, conn: AsyncConnection, facts: RunFacts) -> None:
        ended = facts.ended_at or datetime.now(UTC)
        rows = (
            await conn.execute(
                text(
                    "UPDATE ops.ops_failure_signature SET state = 'resolved' "
                    "WHERE state IN ('open', 'acked') AND CAST(:job AS text) = ANY(job_keys) "
                    # infra 서명은 job을 가리지 않는다 — 한 job 성공으로 남의 것을 닫지 않게.
                    "AND signature NOT LIKE 'infra:%' "
                    "AND last_seen_at < :ended RETURNING signature"
                ),
                {"job": facts.job_key, "ended": ended},
            )
        ).all()
        for (signature,) in rows:
            await emit_event(
                conn,
                LEDGER.schema,
                topic="failure.signature",
                key=str(signature),
                kind="signature.resolved",
                data={"signature": str(signature), "state": "resolved", "job_key": facts.job_key,
                      "run_id": facts.run_id},
            )


class TelegramAlertSender:
    """`ops.ops_alert_delivery`의 보낼 행을 Telegram으로 보낸다(leader만, commit 뒤)."""

    def __init__(
        self, settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._transport = transport
        token = settings.ops_telegram_bot_token
        self.token = token.get_secret_value() if token is not None else None
        self.chat_id = settings.ops_telegram_chat_id
        self.app = settings.ops_app

    @property
    def enabled(self) -> bool:
        return bool(self.token and self.chat_id)

    async def sweep(self, engine: AsyncEngine, *, limit: int = 5) -> int:
        token, chat = self.token, self.chat_id
        if not token or not chat:
            return 0
        kwargs: dict[str, Any] = (
            {"transport": self._transport}
            if self._transport is not None
            else call_log_client_kwargs(TELEGRAM_CHANNEL)
        )
        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0), **kwargs) as client:
            async def send(alert: GroupAlert) -> str | None:
                return await telegram_request(
                    client, token=token, chat_id=chat, message=alert.message,
                    policy=TelegramPolicy(
                        timeout=5, size=16_384, network="upper", status_only=True,
                    ),
                )

            return await sweep_groups(
                engine, LEDGER, send, app=self.app, limit=limit, maximum=DELIVERY_MAX_ATTEMPTS,
                base=DELIVERY_BACKOFF_BASE, cap=DELIVERY_BACKOFF_MAX,
            )


class OpsBridge:
    """API lifespan task — common 브리지의 leader 루프 + 경보 sweeper."""

    def __init__(
        self, settings: Settings, *, engine: AsyncEngine, hub: LiveHub | None = None
    ) -> None:
        """`engine`은 운영 기록 전용 작은 엔진(telemetry와 같은 것)을 함께 쓴다."""
        self.settings = settings
        self.engine = engine
        urls = _dagster_urls(settings)
        self.http = httpx.AsyncClient(follow_redirects=False, timeout=DAGSTER_HTTP_TIMEOUT)
        self.graphql = GeoDagsterGraphQL(self.http, urls.graphql_url)
        self.sender = TelegramAlertSender(settings)
        self.leader_engine = create_async_engine(
            settings.pg_dsn,
            poolclass=NullPool,
            # pooler를 거치지 않는 전용 세션. 죽은 TCP를 빨리 끊어 advisory 잠금이 풀리게 한다.
            connect_args={"keepalives": 1, "keepalives_idle": 10, "keepalives_interval": 5,
                          "keepalives_count": 3, "application_name": "kor-travel-geo-ops-bridge"},
        )
        location = settings.dagster_repository_location_name
        repository = settings.dagster_repository_name
        self.recorder = FailureRecorder(
            self.graphql, location=location, repository=repository,
            telegram_enabled=self.sender.enabled,
        )
        self.bridge = DagsterBridge(
            engine=engine,
            leader_engine=self.leader_engine,
            cfg=LEDGER,
            graphql=self.graphql,
            code_locations=[location],
            repositories={location: repository},
            prepare_finished=self.recorder.prepare_finished,
            on_run_finished=self.recorder,
            hub=hub,  # dagster.run_log 휘발 줄은 이 프로세스의 구독자에게만
        )
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="ktg-ops-bridge")

    async def _run(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            interval = self.bridge.election_interval
            try:
                stats = await self.bridge.poll_once()
                if stats is not None:
                    self.recorder.batch_committed()
                    bridge = self.bridge
                    interval = bridge.active_interval if stats.open_runs else bridge.idle_interval
                backoff = 1.0
            except asyncio.CancelledError:
                raise
            except DagsterUnavailable as exc:
                _LOGGER.warning("ops bridge: Dagster unavailable (%s), backoff %.0fs", exc, backoff)
                interval, backoff = bridge_backoff(backoff)
            except Exception:
                _LOGGER.warning("ops bridge cycle failed", exc_info=True)
                interval, backoff = bridge_backoff(backoff)
            if self.bridge.epoch is not None:
                # 경보 전송은 Dagster 조회 성공과 무관하다(leader일 때만).
                try:
                    await self.sender.sweep(self.engine)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    _LOGGER.warning("ops alert sweep failed", exc_info=True)
            with suppress(TimeoutError):
                await asyncio.wait_for(self._stop.wait(), timeout=interval)

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
        await self.bridge.step_down()
        await self.http.aclose()
        await self.leader_engine.dispose()
