"""Geo 로컬 원장의 로그 목록과 요청 타임라인. 외부 앱·Dagster로 재조회하지 않는다."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, get_args

from kortravelcommon.ops.cursor import CursorCodec, CursorTampered, query_fingerprint
from kortravelcommon.ops.models import LogLevel, OpsLogRecord, OpsTimelineItem
from kortravelcommon.ops.redaction import redact_text
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncEngine

from kortravelgeo.api.log_redaction import redact_secret_query_params
from kortravelgeo.api.ops_models import (
    GeoLogListData,
    GeoTimelineData,
    OpsLogCounts,
    OpsTimelineHttp,
)

# 읽는 열을 제한한다. 동작의 행 번호는 멱등 키(action_id)와 무관하다.
_LOG = """
SELECT log_id, at, CASE WHEN run_id IS NULL THEN 'system' ELSE 'run' END AS source,
       level, logger, event, message, request_id, run_id
FROM ops.ops_log
"""
_REQUEST_LEVEL = """CASE WHEN status >= 500 THEN 'ERROR'
    WHEN status >= 400 OR duration_ms >= 1000 THEN 'WARNING' ELSE 'INFO' END"""
_ROUTE = "split_part(split_part(route, '?', 1), '#', 1)"
_REQUEST_MESSAGE = f"""method || ' ' || {_ROUTE} || ' ' || CAST(status AS text)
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

# 별도 count 쿼리와 페이지 조회 사이에 표본이 추가돼도 두 결과의 스냅샷이 같다.
# NOT MATERIALIZED로 페이지와 집계가 필요한 열만 읽고 시각 조건을 색인에 밀어 넣는다.
_ROWS = _STRUCTURED + " UNION ALL " + _LOG
_FILTERS = "at >= :start AND at <= :anchor AND level IN :levels"
_PAGE = f"""
WITH filtered AS NOT MATERIALIZED (
    SELECT * FROM ({_ROWS}) AS records WHERE {_FILTERS}
), totals AS (
    SELECT count(*) FILTER (WHERE source = 'system') AS system,
           count(*) FILTER (WHERE source = 'run') AS run,
           count(*) FILTER (WHERE source = 'request') AS request,
           count(*) FILTER (WHERE source = 'audit') AS audit
    FROM filtered
), page AS (
    SELECT * FROM filtered WHERE {{seek}} ORDER BY at DESC, log_id DESC LIMIT :limit
)
SELECT totals.*, page.* FROM totals LEFT JOIN page ON true ORDER BY at DESC, log_id DESC
"""

# 검색어와 무관하게 원천·기간·수준·커서로 조회량을 제한한다. 가리기 전
# 일치 건수에 따라 한도 초과가 달라지면 가려진 값의 존재가 드러난다.
_CANDIDATES = f"""
WITH window_rows AS (
    SELECT * FROM ({_ROWS}) AS records
    WHERE {_FILTERS} AND {{seek}}
    ORDER BY at DESC, log_id DESC LIMIT :budget
), numbered AS (
    SELECT *, row_number() OVER (ORDER BY at DESC, log_id DESC) AS position
    FROM window_rows
)
SELECT * FROM numbered
WHERE position = :budget
    OR lower(message) LIKE :pattern ESCAPE '!' OR lower(event) LIKE :pattern ESCAPE '!'
    OR lower(logger) LIKE :pattern ESCAPE '!' OR lower(request_id) LIKE :pattern ESCAPE '!'
    OR lower(run_id) LIKE :pattern ESCAPE '!'
ORDER BY position
"""

_TIMELINE = f"""
SELECT at, 'request' AS kind, request_log_id AS ref, {_REQUEST_LEVEL} AS level,
       {_REQUEST_MESSAGE} AS summary, method, {_ROUTE} AS route, status, duration_ms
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
ORDER BY at, kind, ref LIMIT 501
"""


class LogQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["all", "system", "run", "audit", "request"] = "all"
    minutes: int = Field(default=60, json_schema_extra={"enum": [15, 60, 1440]})
    min_level: LogLevel = "DEBUG"
    q: str = Field(default="", max_length=200, pattern=r"^[^\x00-\x1f\x7f]*$")
    page_size: int = Field(default=9, ge=1, le=200)
    cursor: str | None = None


_SEARCH_WINDOW = 10_000


class LogSearchLimitError(Exception):
    """조회 범위가 너무 넓어 검색 결과를 확정할 수 없다."""


class _Anchor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    anchor: AwareDatetime


class _Key(_Anchor):
    at: AwareDatetime
    log_id: str = Field(min_length=1, max_length=256)


_CURSOR = TypeAdapter(_Key | _Anchor)


# 풀 대기 초과 등의 기존 메시지에 경로 또는 키로 남은 멱등 UUID도 가린다.
_ACTION_KEY = re.compile(
    r"""(?i)(/ops/actions/|(?:action_id|idempotency-key)["']?\s*[:=]\s*["']?)[0-9a-f-]{36}"""
)


def _safe(value: str) -> str:
    masked = _ACTION_KEY.sub(r"\1[REDACTED]", value)
    return redact_secret_query_params(redact_text(masked))


def _record(row: Any, app: str) -> OpsLogRecord:
    return OpsLogRecord(
        log_id=row.log_id,
        at=row.at,
        source=row.source,
        level=row.level,
        app=app,
        logger=_safe(row.logger),
        event=_safe(row.event) if row.event else None,
        message=_safe(row.message),
        request_id=row.request_id,
        run_id=row.run_id,
    )


def _matches(item: OpsLogRecord, q: str) -> bool:
    return any(
        q in (s or "").lower()
        for s in (item.message, item.event, item.logger, item.request_id, item.run_id)
    )


async def read_logs(
    engine: AsyncEngine,
    app: str,
    codec: CursorCodec,
    query: LogQuery,
) -> tuple[GeoLogListData, dict[str, Any]]:
    fp = query_fingerprint("at_log_id_desc", query.model_dump(exclude={"cursor"}))
    position = _Anchor(anchor=datetime.now(UTC))
    if query.cursor is not None:
        try:
            position = _CURSOR.validate_python(
                codec.decode(query.cursor, kind="ops.logs", fingerprint=fp)
            )
        except ValidationError as exc:
            raise CursorTampered("잘못된 로그 위치") from exc
    anchor = position.anchor
    first_cursor = codec.encode(
        kind="ops.logs", fingerprint=fp, key=_Anchor(anchor=anchor).model_dump(mode="json")
    )

    limit = query.page_size + 1
    levels = get_args(LogLevel)
    params: dict[str, Any] = {
        "start": anchor - timedelta(minutes=query.minutes),
        "anchor": anchor,
        "limit": limit,
        "levels": levels[levels.index(query.min_level) :],
    }
    seek = "true"
    if query.source != "all":
        seek += " AND source = :source"
        params["source"] = query.source
    if isinstance(position, _Key):
        seek += " AND (at, log_id) < (:at, :log_id)"
        params.update(at=position.at, log_id=position.log_id)
    q = query.q.strip().lower()
    sql = text((_CANDIDATES if q else _PAGE).format(seek=seek)).bindparams(
        bindparam("levels", expanding=True)
    )
    meta: dict[str, Any] = {"page_size": query.page_size, "next_cursor": None}
    data = GeoLogListData(items=[], first_cursor=first_cursor)
    async with engine.connect() as conn:
        if not q:
            page = (await conn.execute(sql, params)).all()
            counts = {key: page[0]._mapping[key] for key in ("system", "run", "audit", "request")}
            counts["all"] = sum(counts.values())
            meta["total"] = counts[query.source]
            data.counts = OpsLogCounts(**counts)
            data.items = [_record(row, app) for row in page if row.log_id is not None]
        else:
            # SQL은 후보만 좁힌다. 가린 값으로 다시 검사하기 전에 집계·쪽 처리를 하면
            # 비밀 문자열의 존재가 건수나 다음 쪽 유무로 드러난다.
            params["pattern"] = (
                "%" + q.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
            )
            params["budget"] = _SEARCH_WINDOW + 1
            async with conn.stream(sql, params) as result:
                async for row in result:
                    if row.position > _SEARCH_WINDOW:
                        raise LogSearchLimitError
                    item = _record(row, app)
                    if not _matches(item, q):
                        continue
                    data.items.append(item)
                    if len(data.items) == limit:
                        break
    if len(data.items) > query.page_size:
        data.items.pop()
        last = data.items[-1]
        key = _Key(anchor=anchor, at=last.at, log_id=last.log_id)
        meta["next_cursor"] = codec.encode(
            kind="ops.logs", fingerprint=fp, key=key.model_dump(mode="json")
        )
    return data, meta


async def read_timeline(
    engine: AsyncEngine,
    app: str,
    request_id: str,
) -> tuple[GeoTimelineData, bool]:
    async with engine.connect() as conn:
        rows = (await conn.execute(text(_TIMELINE), {"rid": request_id})).all()
    truncated = len(rows) > 500
    requests = [row for row in rows if row.kind == "request"]
    http = None
    if len(requests) == 1 and not truncated:
        r = requests[0]
        http = OpsTimelineHttp(
            method=_safe(r.method), route=_safe(r.route), status=r.status, duration_ms=r.duration_ms
        )
    items = [
        OpsTimelineItem(
            at=r.at,
            app=app,
            kind=r.kind,
            ref=request_id if r.kind == "request" else r.ref,
            summary=_safe(r.summary),
            level=r.level,
        )
        for r in rows[:500]
    ]
    return GeoTimelineData(request_id=request_id, items=items, http=http), truncated
