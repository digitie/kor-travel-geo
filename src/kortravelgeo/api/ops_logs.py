"""Geo 로컬 원장의 로그 목록과 요청 타임라인. 외부 앱·Dagster로 재조회하지 않는다."""

from __future__ import annotations

import re

from kortravelcommon.ops.log_query import LogQuery, LogQueryEngine, LogSearchLimitError

from kortravelgeo.api.log_redaction import redact_secret_query_params
from kortravelgeo.api.ops_models import GeoLogListData, GeoTimelineData

__all__ = [
    "REQUEST_ROUTE_SQL", "LogQuery", "LogSearchLimitError", "read_logs", "read_timeline",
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
REQUEST_ROUTE_SQL = "split_part(split_part(route, '?', 1), '#', 1)"
_REQUEST_MESSAGE = f"""method || ' ' || {REQUEST_ROUTE_SQL} || ' ' || CAST(status AS text)
    || ' (' || CAST(duration_ms AS text) || 'ms)'"""
_ACTION_LEVEL = """CASE WHEN result IN ('blocked', 'unknown') THEN 'WARNING' ELSE 'INFO' END"""
_ACTION_MESSAGE = """action || ' → ' || coalesce(result, state)"""
_STRUCTURED = f"""
SELECT 'request:' || request_log_id AS log_id, at, 'request' AS source,
       {_REQUEST_LEVEL} AS level, 'http' AS logger, error_code AS event,
       {_REQUEST_MESSAGE} AS message, request_id, NULL AS run_id
FROM ops.ops_request_log
UNION ALL
SELECT 'audit:' || CAST(id AS text), created_at, 'audit', {_ACTION_LEVEL},
       'ops.action', action, {_ACTION_MESSAGE}, request_id, NULL
FROM ops.ops_action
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
FROM ops.ops_action WHERE request_id = :rid
UNION ALL
SELECT started_at, 'call', call_id,
       CASE WHEN status IS NULL OR status >= 500 THEN 'ERROR'
            WHEN status >= 400 THEN 'WARNING' ELSE 'INFO' END,
       method || ' ' || target || ' ' || coalesce(CAST(status AS text), 'ERROR')
           || ' (' || CAST(duration_ms AS text) || 'ms)', NULL, NULL, NULL, NULL
FROM ops.ops_call_log WHERE request_id = :rid
"""


# 풀 대기 초과 등의 기존 메시지에 경로 또는 키로 남은 멱등 UUID도 가린다.
_ACTION_KEY = re.compile(
    r"""(?i)(/ops/actions/|(?:action_id|idempotency-key)["']?\s*[:=]\s*["']?)[0-9a-f-]{36}"""
)


def redact_geo_log(value: str) -> str:
    masked = _ACTION_KEY.sub(r"\1[REDACTED]", value)
    return redact_secret_query_params(masked)


_LOGS = LogQueryEngine(
    rows_sql=_STRUCTURED + " UNION ALL " + _LOG,
    timeline_sql=_TIMELINE,
    redact_extra=redact_geo_log,
    logs_model=GeoLogListData,
    timeline_model=GeoTimelineData,
)
read_logs = _LOGS.read_logs
read_timeline = _LOGS.read_timeline
