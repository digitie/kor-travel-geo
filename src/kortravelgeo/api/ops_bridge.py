"""공용 운영 콘솔 Dagster 브리지(T-329) — run·step 원장 이벤트, run 요약, 실패 서명, 경보.

정본 설계: kor-travel-common `docs/architecture/ops-console.md` §6.1(브리지)·§8(실패 서명)·
§11(보존), ADR-022 결정 7. common `DagsterBridge`가 leader 선출(전용 NullPool 연결의 두 정수
advisory 잠금)·epoch fencing·겹쳐 읽기·`dagster.run`/`dagster.step` 이벤트를 맡고, geo는
`on_run_finished` 콜백으로 같은 fenced transaction 안에서 다음을 쓴다.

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
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import httpx
from kortravelcommon.http import bounded_request
from kortravelcommon.ops.dagster_bridge import (
    OPERATIONS,
    BridgeRun,
    DagsterBridge,
    DagsterUnavailable,
    _overlap_cursor,
)
from kortravelcommon.ops.events import emit_event
from kortravelcommon.ops.redaction import redact_text
from kortravelcommon.ops.signature import (
    FailureComponents,
    classify_signature,
    failure_components,
)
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
      repositoryOrigin { repositoryLocationName }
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
                total_timeout_seconds=10.0,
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
        return data


def run_trigger(tags: Mapping[str, str]) -> tuple[str, str | None]:
    """run tag → (트리거 종류, 이름)."""
    if tags.get("dagster/schedule_name"):
        return "schedule", tags["dagster/schedule_name"]
    if tags.get("dagster/sensor_name"):
        return "sensor", tags["dagster/sensor_name"]
    if tags.get("kortravel/action_id"):
        return "action", None  # actor는 화면 머리에 싣지 않는다(감사는 ops_action에)
    if tags.get("dagster/parent_run_id"):
        return "reexecution", tags["dagster/parent_run_id"]
    return "manual", None


def _ts(seconds: float | None) -> datetime | None:
    return None if seconds is None else datetime.fromtimestamp(float(seconds), UTC)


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


@dataclass(frozen=True)
class RunFacts:
    run_id: str
    location: str
    job_name: str
    status: str
    tags: dict[str, str]
    started_at: datetime | None
    ended_at: datetime | None
    parent_run_id: str | None
    step_failure: dict[str, Any] | None
    run_failure: dict[str, Any] | None

    @property
    def job_key(self) -> str:
        return f"{self.location}:{self.job_name}"

    @property
    def duration_ms(self) -> int | None:
        if self.started_at is None or self.ended_at is None:
            return None
        return max(0, int((self.ended_at - self.started_at).total_seconds() * 1000))


def _facts(run: BridgeRun, data: Mapping[str, Any]) -> RunFacts:
    node = data.get("runOrError") or {}
    tags: dict[str, str] = {}
    step_failure = run_failure = None
    parent = None
    started, ended, status = run.start_time, run.end_time, run.status
    if node.get("__typename") == "Run":
        tags = {str(t["key"]): str(t["value"]) for t in node.get("tags") or [] if "key" in t}
        parent = node.get("parentRunId")
        started = node.get("startTime", started)
        ended = node.get("endTime", ended)
        status = str(node.get("status") or status)
        for event in (node.get("eventConnection") or {}).get("events") or []:
            kind = event.get("__typename")
            if kind == "ExecutionStepFailureEvent" and step_failure is None:
                step_failure = event
            elif kind == "RunFailureEvent":
                run_failure = event
    return RunFacts(
        run_id=run.run_id,
        location=run.location,
        job_name=run.job_name,
        status=status,
        tags=tags,
        started_at=_ts(started),
        ended_at=_ts(ended),
        parent_run_id=parent,
        step_failure=step_failure,
        run_failure=run_failure,
    )


def _components(facts: RunFacts) -> FailureComponents:
    step = facts.step_failure or {}
    error = step.get("error") if step else (facts.run_failure or {}).get("error")
    reason = facts.tags.get("dagster/failure_reason") or (
        "STEP_FAILURE" if facts.step_failure else "RUN_FAILURE"
    )
    if facts.status == "CANCELED":
        reason = "CANCELED"
    if isinstance(error, Mapping):
        # Dagster wrapper의 stack에는 앱 frame이 없다 — 원인 사슬의 stack을 모두 이어 가장 깊은 앱
        # frame을 찾게 한다(바깥 → 안 순서라 마지막 일치가 가장 깊다).
        error = {**error, "stack": _chain_stack(error)}
    return failure_components(
        code_location=facts.location,
        job_name=facts.job_name,
        failure_reason=reason,
        step_key=step.get("stepKey"),
        error=error if isinstance(error, Mapping) else None,
        sqlstate=_sqlstate(error if isinstance(error, Mapping) else None),
        app_prefixes=APP_PREFIXES,
    )


def _chain_stack(error: Mapping[str, Any]) -> list[str]:
    lines: list[str] = []
    current: Any = error
    for _ in range(9):
        if not isinstance(current, Mapping):
            break
        lines.extend(str(line) for line in current.get("stack") or [])
        current = current.get("cause")
    return lines


def _canceled_by_max_runtime(facts: RunFacts) -> bool:
    raw = facts.tags.get("dagster/max_runtime")
    if not raw or facts.duration_ms is None:
        return False
    try:
        return facts.duration_ms >= float(raw) * 1000
    except ValueError:
        return False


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


class FailureRecorder:
    """`on_run_finished` 콜백 — 브리지의 fenced transaction 안에서 요약·서명·경보 행을 쓴다."""

    def __init__(self, graphql: GeoDagsterGraphQL, *, telegram_enabled: bool) -> None:
        self.graphql = graphql
        self.telegram_enabled = telegram_enabled
        self._unavailable: dict[str, int] = {}
        self._retry_metadata: dict[str, dict[str, Any]] = {}

    def batch_committed(self) -> None:
        """한 주기의 모든 종료 콜백이 커밋된 뒤에만 재시도 예산을 초기화한다."""
        self._unavailable.clear()
        self._retry_metadata.clear()

    async def _fetch(
        self, conn: AsyncConnection, run: BridgeRun, facts: dict[str, Any]
    ) -> None:
        cursor = await conn.scalar(
            text("SELECT log_cursor FROM ops.ops_bridge_run WHERE run_id = :r"), {"r": run.run_id}
        )
        data = await self.graphql.execute("KtOpsGeoRunFinished", {"runId": run.run_id})
        node = data.get("runOrError")
        if not isinstance(node, dict) or node.get("__typename") != "Run":
            raise DagsterUnavailable("RUN_DETAILS_UNAVAILABLE")
        # 종료 이벤트만 실패해도 시간 제한·예약·위치 태그를 보존한다.
        facts["runOrError"] = node
        # 다음 실행의 오류로 전체 주기가 취소될 수 있다. 이벤트 본문은 캐시하지 않는다.
        if run.run_id in self._unavailable:
            self._retry_metadata[run.run_id] = dict(node)
        tail = await self.graphql.execute(
            "KtOpsGeoRunTail",
            {"runId": run.run_id, "afterCursor": _overlap_cursor(cursor, TAIL_EVENTS),
             "limit": TAIL_EVENTS},
        )
        connection = tail.get("logsForRun")
        if (not isinstance(connection, dict) or connection.get("__typename") != "EventConnection"
                or not isinstance(connection.get("events"), list)):
            raise DagsterUnavailable("RUN_TAIL_UNAVAILABLE")
        node["eventConnection"] = {"events": connection["events"]}

    async def __call__(self, conn: AsyncConnection, run: BridgeRun) -> None:
        # Dagster를 못 읽으면 이 주기 전체를 되돌려 다음 주기가 다시 처리하게 한다(형식 없는 서명
        # 으로 잘못 경보하고 occurrence가 남아 고쳐지지 않는 것보다 낫다). 같은 run이 3번 연속
        # 실패하면 사실 없이라도 기록하고 넘어간다 — 한 run이 브리지 전체를 멈추지 않게. 그 밖의
        # 오류는 이 run만 savepoint로 되돌리고 ERROR로 남긴다(ops_log·log.tail로 보인다).
        data: dict[str, Any] = {}
        try:
            await self._fetch(conn, run, data)
        except DagsterUnavailable:
            if "runOrError" in data:
                self._retry_metadata[run.run_id] = data["runOrError"]
            elif run.run_id in self._retry_metadata:
                data["runOrError"] = self._retry_metadata[run.run_id]
            tries = self._unavailable.get(run.run_id, 0) + 1
            if tries < UNAVAILABLE_RETRIES:
                self._unavailable[run.run_id] = tries
                raise
            _LOGGER.error("ops bridge: run %s incomplete — recording available facts", run.run_id)
        node = data.get("runOrError") or {}
        origin = (node.get("repositoryOrigin") or {}).get("repositoryLocationName")
        if origin is not None and origin != run.location:
            return  # 공용 instance의 다른 코드 위치 run은 기록하지 않는다(scope)
        try:
            async with conn.begin_nested():
                await self._record(conn, run, data)
        except Exception:
            _LOGGER.error("ops bridge: run %s finish record failed", run.run_id, exc_info=True)

    async def _record(self, conn: AsyncConnection, run: BridgeRun, data: Mapping[str, Any]) -> None:
        facts = _facts(run, data)
        signature: str | None = None
        if facts.status in ("FAILURE", "CANCELED"):
            components = _components(facts)
            by_max_runtime = _canceled_by_max_runtime(facts)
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
        due = (
            state != "acked"
            and not muted
            and not signature.startswith("CANCELED:manual:")
            and (prev is None or prev[2] is None or prev[2] < now - ALERT_COALESCE
                 or prev[0] == "resolved")
        )
        # infra(worker·launch 장애)는 결정적 오류가 아니라 경보 등급을 낮춘다(§8) — 보내지 않고
        # `suppressed`로 남긴다.
        infra = signature.startswith("infra:")
        alert = due and not infra
        delivery = "suppressed" if due and infra else "disabled"
        if due and infra:
            await conn.execute(
                text(
                    "INSERT INTO ops.ops_alert_delivery (signature, run_id, channel, status) "
                    "VALUES (:s, :r, :c, 'suppressed') ON CONFLICT DO NOTHING"
                ),
                {"s": signature, "r": facts.run_id, "c": TELEGRAM_CHANNEL},
            )
        if alert:
            delivery = "pending" if self.telegram_enabled else "disabled"
            if self.telegram_enabled:
                await conn.execute(
                    text(
                        "INSERT INTO ops.ops_alert_delivery (signature, run_id, channel, status, "
                        "next_attempt_at) VALUES (:s, :r, :c, 'pending', now() + :ttl) "
                        "ON CONFLICT (signature, run_id, channel) DO NOTHING"
                    ),
                    {"s": signature, "r": facts.run_id, "c": TELEGRAM_CHANNEL, "ttl": DELIVERY_TTL},
                )
            await conn.execute(
                text("UPDATE ops.ops_failure_signature SET last_alerted_at = now() "
                     "WHERE signature = :s"),
                {"s": signature},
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
        if not self.enabled:
            return 0
        async with engine.begin() as conn:
            rows = (
                await conn.execute(
                    text(
                        "SELECT d.delivery_id, d.signature, d.run_id, d.attempts, s.job_keys, "
                        "s.components, s.count_total FROM ops.ops_alert_delivery d "
                        "JOIN ops.ops_failure_signature s USING (signature) "
                        "WHERE d.channel = :c AND d.status IN ('pending', 'failed') "
                        "AND d.attempts < :max AND (d.attempts = 0 OR d.next_attempt_at <= now()) "
                        "ORDER BY d.delivery_id LIMIT :limit FOR UPDATE OF d SKIP LOCKED"
                    ),
                    {"c": TELEGRAM_CHANNEL, "max": DELIVERY_MAX_ATTEMPTS, "limit": limit},
                )
            ).all()
            # 보내기 전에 시도 횟수·다음 시각을 먼저 올린다 — 전송 중 죽어도 같은 행을 즉시 다시
            # 집지 않는다(at-least-once: 전송과 상태 갱신 사이에 죽으면 한 번 더 갈 수 있다).
            for row in rows:
                backoff = min(DELIVERY_BACKOFF_BASE * (2 ** int(row[3])), DELIVERY_BACKOFF_MAX)
                await conn.execute(
                    text(
                        "UPDATE ops.ops_alert_delivery SET attempts = attempts + 1, "
                        "next_attempt_at = now() + :b WHERE delivery_id = :i"
                    ),
                    {"b": backoff, "i": row[0]},
                )
        sent = 0
        kwargs: dict[str, Any] = (
            {"transport": self._transport}
            if self._transport is not None
            else call_log_client_kwargs(TELEGRAM_CHANNEL)
        )
        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0), **kwargs) as client:
            for row in rows:
                error = await self._send(client, row)
                async with engine.begin() as conn:
                    await conn.execute(
                        text(
                            "UPDATE ops.ops_alert_delivery SET status = :st, error_code = :e, "
                            "sent_at = CASE WHEN :st = 'sent' THEN now() ELSE sent_at END "
                            "WHERE delivery_id = :i"
                        ),
                        {"st": "sent" if error is None else "failed", "e": error, "i": row[0]},
                    )
                sent += error is None
        return sent

    def _message(self, row: Sequence[Any]) -> str:
        components = row[5] if isinstance(row[5], Mapping) else json.loads(row[5] or "{}")
        jobs = ", ".join(str(j).partition(":")[2] or str(j) for j in row[4] or [])
        detail = " · ".join(
            v for v in (components.get("failure_reason"), components.get("step_key_normalized"),
                        components.get("root_error_class")) if v
        )
        return redact_text(
            f"[{self.app}] {jobs} · {row[1]}\n{detail}\nrun {row[2]} · 누적 {row[6]}회"
        )

    async def _send(self, client: httpx.AsyncClient, row: Sequence[Any]) -> str | None:
        try:
            response = await client.post(
                f"https://api.telegram.org/bot{self.token}/sendMessage",
                json={"chat_id": self.chat_id, "text": self._message(row),
                      "disable_web_page_preview": True},
            )
        except httpx.HTTPError as exc:
            return type(exc).__name__.upper()[:64]
        if response.status_code != 200:
            return f"HTTP_{response.status_code}"
        return None


class OpsBridge:
    """API lifespan task — common 브리지의 leader 루프 + 경보 sweeper."""

    def __init__(
        self, settings: Settings, *, engine: AsyncEngine, hub: LiveHub | None = None
    ) -> None:
        """`engine`은 운영 기록 전용 작은 엔진(telemetry와 같은 것)을 함께 쓴다."""
        self.settings = settings
        self.engine = engine
        urls = _dagster_urls(settings)
        self.http = httpx.AsyncClient(follow_redirects=False)
        self.graphql = GeoDagsterGraphQL(self.http, urls.graphql_url)
        self.sender = TelegramAlertSender(settings)
        self.leader_engine = create_async_engine(
            settings.pg_dsn,
            poolclass=NullPool,
            # pooler를 거치지 않는 전용 세션. 죽은 TCP를 빨리 끊어 advisory 잠금이 풀리게 한다.
            connect_args={"keepalives": 1, "keepalives_idle": 10, "keepalives_interval": 5,
                          "keepalives_count": 3, "application_name": "kor-travel-geo-ops-bridge"},
        )
        self.recorder = FailureRecorder(self.graphql, telegram_enabled=self.sender.enabled)
        self.bridge = DagsterBridge(
            engine=engine,
            leader_engine=self.leader_engine,
            cfg=LEDGER,
            graphql=self.graphql,
            code_locations=[settings.dagster_repository_location_name],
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
                interval, backoff = backoff, min(backoff * 2, 60.0)
            except Exception:
                _LOGGER.warning("ops bridge cycle failed", exc_info=True)
                interval, backoff = backoff, min(backoff * 2, 60.0)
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
