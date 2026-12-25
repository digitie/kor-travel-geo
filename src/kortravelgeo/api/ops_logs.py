"""Geo 로컬 원장의 로그 목록과 요청 타임라인. 외부 앱·Dagster로 재조회하지 않는다."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from kortravelcommon.ops.action_store import ACTION_VISIBLE_SQL
from kortravelcommon.ops.log_query import LogQuery, LogQueryEngine, LogSearchLimitError

from kortravelgeo.api.log_redaction import redact_geo_log
from kortravelgeo.api.ops_models import GeoLogListData, GeoTimelineData

if TYPE_CHECKING:
    from kortravelcommon.ops.cursor import CursorCodec
    from kortravelcommon.ops.log_models import OpsConsoleLogs, OpsConsoleTimeline
    from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = [
    "CALL_FAILED_SQL",
    "CALL_TARGET_SQL",
    "REQUEST_ROUTE_SQL",
    "LogQuery",
    "LogSearchLimitError",
    "read_logs",
    "read_timeline",
    "redact_geo_log",
]

# 읽는 열을 제한한다. 동작의 행 번호는 멱등 키(action_id)와 무관하다.
_LOG = """
SELECT log_id, at, CASE WHEN run_id IS NULL THEN 'system' ELSE 'run' END AS source,
       level, logger, event, message, request_id, run_id
FROM ops.ops_log
"""
_REQUEST_LEVEL = """CASE WHEN status >= 500 THEN 'ERROR'
    WHEN status >= 400 OR duration_ms >= 1000 THEN 'WARNING' ELSE 'INFO' END"""
# 과거 원장에 남은 절대 URL·호스트·역슬래시 등을 검색이나 요약에 노출하지 않는다.
# Geo 경로 템플릿은 /로 시작하며 각 구간은 식별자·점·붙임표·중괄호로 구성된다.
_PATH = "split_part(split_part(route, '?', 1), '#', 1)"
_ROUTE_PATTERN = r"^/([A-Za-z0-9_.{}-]+/)*[A-Za-z0-9_.{}-]*$"
REQUEST_ROUTE_SQL = (
    f"CASE WHEN regexp_like({_PATH}, '{_ROUTE_PATTERN}') THEN {_PATH} ELSE '—' END"
)
# 집계와 타임라인은 같은 대상 이름과 실패 기준을 쓴다. 응답 본문을 읽다가 실패해도
# HTTP 상태는 200일 수 있다. 오류 클래스 자체는 응답에 싣지 않는다.
CALL_TARGET_SQL = (
    "CASE WHEN regexp_like(target, '^[a-zA-Z][a-zA-Z0-9_-]{0,63}$') "
    "THEN target ELSE 'unknown' END"
)
CALL_FAILED_SQL = "status IS NULL OR status >= 500 OR error_class IS NOT NULL"
_REQUEST_MESSAGE = f"""method || ' ' || {REQUEST_ROUTE_SQL} || ' ' || CAST(status AS text)
    || ' (' || CAST(duration_ms AS text) || 'ms)'"""
# 처리할 시간이 지나도록 결과를 적지 못한 동작은 "처리 중"이 아니라 결과를 모르는 것이다.
_ACTION_RESULT = """coalesce(
    result, CASE WHEN lease_until < CURRENT_TIMESTAMP THEN 'unknown' ELSE state END)"""
_ACTION_LEVEL = f"""CASE WHEN {_ACTION_RESULT} IN ('blocked', 'unknown')
    THEN 'WARNING' ELSE 'INFO' END"""
_ACTION_MESSAGE = f"""action || ' → ' || {_ACTION_RESULT}"""
_STRUCTURED = f"""
SELECT 'request:' || request_log_id AS log_id, at, 'request' AS source,
       {_REQUEST_LEVEL} AS level, 'http' AS logger, error_code AS event,
       {_REQUEST_MESSAGE} AS message, request_id, NULL AS run_id
FROM ops.ops_request_log
UNION ALL
SELECT 'audit:' || CAST(id AS text), created_at, 'audit', {_ACTION_LEVEL},
       'ops.action', action, {_ACTION_MESSAGE}, request_id, NULL
FROM ops.ops_action WHERE {ACTION_VISIBLE_SQL}
UNION ALL
SELECT 'run:' || run_id, ended_at, 'run',
       CASE status WHEN 'FAILURE' THEN 'ERROR' WHEN 'CANCELED' THEN 'WARNING' ELSE 'INFO' END,
       'dagster', status, job_key || ' ' || status, NULL, run_id
FROM ops.ops_run_summary
"""

_TIMELINE = f"""
SELECT at, 'request' AS kind, request_log_id AS ref, {_REQUEST_LEVEL} AS level,
       {_REQUEST_MESSAGE} AS summary, method, {REQUEST_ROUTE_SQL} AS route, status, duration_ms
FROM ops.ops_request_log WHERE request_id = :rid
UNION ALL
SELECT at, 'log', log_id, level, message, NULL, NULL, NULL, NULL
FROM ops.ops_log WHERE request_id = :rid
UNION ALL
SELECT created_at, 'action', 'audit:' || CAST(id AS text), {_ACTION_LEVEL},
       {_ACTION_MESSAGE}, NULL, NULL, NULL, NULL
FROM ops.ops_action WHERE request_id = :rid AND {ACTION_VISIBLE_SQL}
UNION ALL
SELECT started_at, 'call', call_id,
       CASE WHEN {CALL_FAILED_SQL} THEN 'ERROR'
            WHEN status >= 400 THEN 'WARNING' ELSE 'INFO' END,
       method || ' ' || {CALL_TARGET_SQL} || ' ' || coalesce(CAST(status AS text), 'ERROR')
           || ' (' || CAST(duration_ms AS text) || 'ms)', NULL, NULL, NULL, NULL
FROM ops.ops_call_log WHERE request_id = :rid
"""


_LOGS = LogQueryEngine(
    rows_sql=_STRUCTURED + " UNION ALL " + _LOG,
    timeline_sql=_TIMELINE,
    redact_extra=redact_geo_log,
    logs_model=GeoLogListData,
    timeline_model=GeoTimelineData,
)


async def read_logs(
    engine: AsyncEngine, app: str, codec: CursorCodec, query: LogQuery, *, audit_actor: str | None
) -> tuple[OpsConsoleLogs, dict[str, Any]]:
    """``audit_actor``가 있으면 동작 기록은 그 계정의 것만 싣고 센다."""
    scope = {"audit_actor": audit_actor}
    return await _LOGS.read_logs(
        engine, app, codec, query, bindings=lambda: scope, scope=scope if audit_actor else None
    )


async def read_timeline(
    engine: AsyncEngine, app: str, request_id: str, *, audit_actor: str | None
) -> tuple[OpsConsoleTimeline, bool]:
    """``audit_actor``가 있으면 동작 기록은 그 계정의 것만 싣는다."""
    return await _LOGS.read_timeline(
        engine, app, request_id, bindings={"audit_actor": audit_actor}
    )
