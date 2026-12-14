"""Geo에 기록된 외부 호출의 24시간 집계와 인바운드 요청 표본 조회."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from kortravelcommon.ops.cursor import CursorTampered, query_fingerprint
from kortravelcommon.ops.log_query import LogSearchLimitError
from kortravelcommon.ops.models import OpsOutboundCallsData, OpsOutboundTargetStats
from kortravelcommon.ops.redaction import redact_text
from kortravelcommon.ops.request_id import is_valid_request_id
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import text

from kortravelgeo.api.ops_logs import REQUEST_ROUTE_SQL, redact_geo_log
from kortravelgeo.api.ops_models import GeoInboundRequest, GeoInboundRequestList

if TYPE_CHECKING:
    from kortravelcommon.ops.cursor import CursorCodec
    from sqlalchemy.ext.asyncio import AsyncEngine

# 호출 대상은 Geo가 지정한 서비스 식별자다. 과거에 URL 등이 들어간 행은 한 그룹으로 합친다.
# HTTP 200 이후 본문을 읽다가 실패해도 error_class가 기록된다. 일반 4xx는 제외한다.
_OUTBOUND = text("""
SELECT CASE WHEN target ~ '^[a-zA-Z][a-zA-Z0-9_-]{0,63}$' THEN target ELSE 'unknown' END AS target,
       count(*) AS calls,
       count(*) FILTER (WHERE status IS NULL OR status >= 500 OR error_class IS NOT NULL) AS errors,
       percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms) AS p95_ms,
       max(started_at) AS last_call_at
FROM ops.ops_call_log
WHERE direction = 'outbound' AND started_at >= :start AND started_at < :end
GROUP BY 1 ORDER BY 1
""")


async def read_outbound(engine: AsyncEngine) -> OpsOutboundCallsData:
    end = datetime.now(UTC)
    start = end - timedelta(hours=24)
    async with engine.connect() as conn:
        rows = (await conn.execute(_OUTBOUND, {"start": start, "end": end})).all()
    return OpsOutboundCallsData(
        window_from=start,
        window_to=end,
        targets=[
            OpsOutboundTargetStats(
                target=row.target,
                calls=row.calls,
                errors=row.errors,
                p95_ms=round(row.p95_ms),
                last_call_at=row.last_call_at,
            )
            for row in rows
        ],
    )


class InboundQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: str | None = Field(default=None, pattern=r"^[A-Za-z]{1,10}$")
    route: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        pattern=r"^[^\x00-\x1f\x7f]+$",
        description="가린 요청 경로의 부분 문자열(대소문자 무시)",
    )
    min_status: int | None = Field(default=None, ge=100, le=599)
    request_id: str | None = None
    page_size: int = Field(default=50, ge=1, le=200)
    cursor: str | None = None

    @field_validator("request_id")
    @classmethod
    def check_request_id(cls, value: str | None) -> str | None:
        if value is not None and not is_valid_request_id(value):
            raise ValueError("요청 ID가 올바르지 않습니다.")
        return value


class _Position(BaseModel):
    model_config = ConfigDict(extra="forbid")
    at: AwareDatetime
    request_log_id: str = Field(min_length=1, max_length=256)


_KIND = "ops.calls.inbound"
_ROUTE_WINDOW = 10_000


async def read_inbound(
    engine: AsyncEngine,
    codec: CursorCodec,
    query: InboundQuery,
) -> tuple[GeoInboundRequestList, dict[str, Any]]:
    fp = query_fingerprint("at_request_log_id_desc", query.model_dump(exclude={"cursor"}))
    conditions = ["at <= :now"]
    params: dict[str, Any] = {"now": datetime.now(UTC)}
    if query.method is not None:
        conditions.append("method = :method")
        params["method"] = query.method.upper()
    if query.min_status is not None:
        conditions.append("status >= :min_status")
        params["min_status"] = query.min_status
    if query.request_id is not None:
        conditions.append("request_id = :request_id")
        params["request_id"] = query.request_id
    if query.cursor is not None:
        key = codec.decode(query.cursor, kind=_KIND, fingerprint=fp)
        try:
            position = _Position.model_validate(key)
        except ValidationError as exc:
            raise CursorTampered("잘못된 요청 표본 위치") from exc
        conditions.append("(at, request_log_id) < (:at, :request_log_id)")
        params.update(position.model_dump())

    # 필터와 다음 쪽 유무로 가린 문자열의 존재를 추론할 수 없도록 표시값만 검색한다.
    route = query.route.lower() if query.route else None
    params["limit"] = (_ROUTE_WINDOW if route else query.page_size) + 1
    sql = text(f"""
        SELECT request_log_id, request_id, at, method, {REQUEST_ROUTE_SQL} AS route,
               status, duration_ms, error_code
        FROM ops.ops_request_log WHERE {" AND ".join(conditions)}
        ORDER BY at DESC, request_log_id DESC LIMIT :limit
    """)
    items: list[GeoInboundRequest] = []
    async with engine.connect() as conn, conn.stream(sql, params) as result:
        scanned = 0
        async for row in result:
            scanned += 1
            if scanned > _ROUTE_WINDOW:
                raise LogSearchLimitError
            path = redact_geo_log(redact_text(row.route))
            if route and route not in path.lower():
                continue
            items.append(
                GeoInboundRequest(
                    request_log_id=row.request_log_id,
                    request_id=row.request_id,
                    at=row.at,
                    method=redact_geo_log(redact_text(row.method)),
                    route=path,
                    status=row.status,
                    duration_ms=row.duration_ms,
                    error_code=row.error_code,
                )
            )
            if len(items) > query.page_size:
                break
    next_cursor = None
    if len(items) > query.page_size:
        items.pop()
        last = items[-1]
        position = _Position(at=last.at, request_log_id=last.request_log_id)
        next_cursor = codec.encode(kind=_KIND, fingerprint=fp, key=position.model_dump(mode="json"))
    return GeoInboundRequestList(items=items), {
        "page_size": query.page_size,
        "next_cursor": next_cursor,
    }
