"""공용 운영 콘솔(T-329) — 요청 ID·system 로그·요청 로그·호출 로그·보존 삭제 연결.

정본 설계: kor-travel-common `docs/architecture/ops-console.md` §9(로그·요청 타임라인·호출 로그)·
§10(가림)·§11(보존), ADR-023. 로깅 **설정**은 계속 geo 소유이고, 여기서는 common 훅을 붙이기만 한다.

- `RequestIdMiddleware`(가장 바깥): 신뢰 프록시(관리자 프록시 CIDR)에서 온 `X-Request-ID`만
  재사용하고 아니면 서버가 발급한다(브라우저가 고른 값으로 남의 타임라인을 섞지 못하게, §9.1).
- `RequestLogMiddleware`(그 안쪽): `ops.ops_request_log` 표본(오류·1초 이상·쓰기는 전부, GET 10%).
- `OpsLogHandler`: root·`uvicorn.error` logger의 WARNING 이상을 `ops.ops_log`에 넣고 같은
  transaction에서 원장 `log.tail` 이벤트를 낸다.
- 호출 로그: `infra.ops_calllog`의 프로세스 전역 싱크(→ `ops.ops_call_log`).
- 보존 삭제(§11): 원장 24시간(seq 기준)·`ops_log` 14일·`ops_request_log` 7일·`ops_call_log` 30일·
  `ops_action` 400일. API lifespan task가 1시간마다 짧은 transaction으로 나눠 지운다.

실시간 채널(§5, ADR-022): `WS /v1/ops/live`·`POST /v1/ops/live/ticket`·
`GET /v1/ops/live/events`는 common `build_live_router`가 만들고, geo는 인증(관리자 신뢰 프록시 →
`Principal`)·scope 정책·`Origin` 허용 목록(`KT_OPS_LIVE_ALLOWED_ORIGINS`)·ticket 키(`KTG_OPS_SECRET`
파생)만 준다. 브라우저는 geo API origin에 직접 붙는다(Q1). ticket은 세션을 가진 관리 UI(Next) 서버가
신뢰 프록시 헤더와 브라우저 `Origin`을 실어 이 API에서 받아 간다. `GET /v1/ops/capabilities`는 제공
화면·topic·동작 목록이다.

기록 경로는 모두 손실 허용 큐다 — 넘치거나 DB가 실패하면 버리고 센다. 업무 요청·호출을 느리게
하거나 실패시키지 않는다.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import secrets
import time
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from kortravelcommon.ops.action_handler import ActionAccess
from kortravelcommon.ops.calllog import QueueCallSink
from kortravelcommon.ops.context import actor_var
from kortravelcommon.ops.dagster_actions import DAGSTER_TARGETS
from kortravelcommon.ops.events import LedgerConfig, purge_ledger
from kortravelcommon.ops.failure_actions import FAILURE_TARGETS
from kortravelcommon.ops.live import (
    DEFAULT_TOPICS,
    LiveHub,
    LiveLimits,
    Principal,
    build_live_router,
    can_read_audit,
)
from kortravelcommon.ops.log_handler import OpsLogHandler, ops_log_writer
from kortravelcommon.ops.models import OpsCapabilities, OpsEnvelope, OpsProblem
from kortravelcommon.ops.purge import purge_older_than
from kortravelcommon.ops.request_id import RequestIdMiddleware
from kortravelcommon.ops.request_log import RequestLogMiddleware, request_log_writer
from kortravelcommon.ops.resource_router import can_read_resources
from kortravelcommon.ops.store import call_log_writer
from sqlalchemy import text

from kortravelgeo.api.log_redaction import redact_geo_log
from kortravelgeo.api.security import (
    ROLE_DESTRUCTIVE_ADMIN,
    ROLE_REBUILD_OPERATOR,
    ROLE_SOURCE_FILE_MANAGER,
    ROLE_SOURCE_FILE_VIEWER,
    resolve_request_context,
)
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.geoip import _in_networks, _parse_ip
from kortravelgeo.infra.ops_calllog import set_call_sink
from kortravelgeo.infra.ops_console import (
    OPS_CONSOLE_BRIDGE_KEY,
    OPS_CONSOLE_LEDGER_KEY,
    OPS_CONSOLE_LOCK_TIMEOUT,
    OPS_CONSOLE_MAINTENANCE_ROLES,
    OPS_CONSOLE_NAMESPACE,
    OPS_CONSOLE_RUNTIME_ROLES,
    OPS_CONSOLE_SCHEMA,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, MutableMapping

    from fastapi import FastAPI
    from sqlalchemy.ext.asyncio import AsyncEngine

    from kortravelgeo.settings import Settings

__all__ = [
    "GEO_ACTIONS",
    "LEDGER",
    "OPS_PREFIX",
    "GeoActionAccess",
    "GeoOpsLogHandler",
    "GeoRequestLogMiddleware",
    "OpsLive",
    "OpsTelemetry",
    "derive_ops_key",
    "install_ops_live",
    "install_ops_telemetry",
    "ops_access",
    "ops_engine",
    "ops_scopes",
    "ops_subject",
    "purge_ops_tables",
]

_LOGGER = logging.getLogger(__name__)

LEDGER = LedgerConfig(
    namespace_key=OPS_CONSOLE_NAMESPACE,
    schema=OPS_CONSOLE_SCHEMA,
    ledger_key=OPS_CONSOLE_LEDGER_KEY,
    bridge_key=OPS_CONSOLE_BRIDGE_KEY,
    runtime_roles=OPS_CONSOLE_RUNTIME_ROLES,
    maintenance_roles=OPS_CONSOLE_MAINTENANCE_ROLES,
    lock_timeout=OPS_CONSOLE_LOCK_TIMEOUT,
)

#: 보존(설계 §11 기본값). 원장은 seq 기준 삭제만 쓴다.
LEDGER_RETENTION = timedelta(hours=24)
TABLE_RETENTION: tuple[tuple[str, str, timedelta], ...] = (
    ("ops.ops_log", "at", timedelta(days=14)),
    ("ops.ops_request_log", "at", timedelta(days=7)),
    ("ops.ops_call_log", "started_at", timedelta(days=30)),
    ("ops.ops_run_summary", "recorded_at", timedelta(days=90)),
    ("ops.ops_failure_occurrence", "at", timedelta(days=90)),
    ("ops.ops_alert_delivery", "created_at", timedelta(days=90)),
    # 서명은 마지막 발생 뒤 180일(지우면 남은 발생·전달 행도 CASCADE).
    ("ops.ops_failure_signature", "last_seen_at", timedelta(days=180)),
)
#: 감사 행은 완료(`done`)된 것만 지운다 — guard trigger는 lease가 끝난 진행 중 행 삭제를 거부하므로
#: 한 행이 묶음 전체를 매번 rollback시키지 않게 한다.
ACTION_RETENTION = timedelta(days=400)
PURGE_INTERVAL_SECONDS = 3600.0
PURGE_BUDGET_SECONDS = 30.0
PURGE_BATCH = 5000
#: OpsLogHandler를 붙이는 logger. uvicorn.error는 root로 전파되지 않는다(uvicorn 기본 설정).
_LOG_HANDLER_LOGGERS = ("", "uvicorn.error")
#: 기록 전용 작은 pool(telemetry writer·보존 정리·Dagster 브리지) — 조회 pool과 따로 둬 관리 화면
#: 폭주가 브리지·기록을 굶기지 않게 한다. 대기는 서빙과 같은 1초(막히면 기록은 버린다 — 손실 허용).
_OPS_WRITER_POOL_SIZE = 2
_OPS_WRITER_MAX_OVERFLOW = 1
#: 종료 때 남은 기록을 비우는 상한(싱크마다). DB가 멈췄으면 버리고 끝낸다.
_STOP_TIMEOUT_SECONDS = 10.0


def derive_ops_key(settings: Settings, label: str) -> bytes:
    """`KTG_OPS_SECRET` 하나에서 용도별 32바이트 키를 파생한다(HMAC-SHA256(secret, label)).

    비밀이 없으면 프로세스마다 새 무작위 키다 — 재시작하면 바뀐다(요청 로그 client 해시는 그
    프로세스 수명 안에서만 같은 값이 된다). ticket·cursor처럼 프로세스 간·재시작 간 같아야 하는
    용도는 호출자가 비밀을 필수로 요구한다.
    """
    secret = settings.ops_secret
    if secret is None:
        return secrets.token_bytes(32)
    raw = secret.get_secret_value().encode("utf-8")
    return hmac.new(raw, f"kor-travel-geo/ops/{label}".encode(), hashlib.sha256).digest()


def ops_writer_engine(settings: Settings) -> AsyncEngine:
    """운영 기록 전용 작은 엔진(2+1) — telemetry writer·보존 정리·Dagster 브리지."""
    return make_async_engine(
        settings.model_copy(
            update={
                "pg_pool_size": _OPS_WRITER_POOL_SIZE,
                "pg_max_overflow": _OPS_WRITER_MAX_OVERFLOW,
            }
        )
    )


def ops_engine(settings: Settings) -> AsyncEngine:
    """운영 콘솔 조회 엔진 — `{ops}` REST·동작과 실시간 채널이 함께 쓴다(서빙 pool과 분리).

    크기는 `KTG_OPS_PG_POOL_SIZE + KTG_OPS_PG_MAX_OVERFLOW`(기본 3+2), 연결은 처음 쓸 때 연다.
    예산은 `docs/architecture/architecture.md` "DB 연결 예산".
    """
    return make_async_engine(
        settings.model_copy(
            update={
                "pg_pool_size": settings.ops_pg_pool_size,
                "pg_max_overflow": settings.ops_pg_max_overflow,
                "pg_pool_timeout_ms": settings.ops_pg_pool_timeout_ms,
            }
        ),
        pg_dsn=settings.ops_pg_dsn.get_secret_value() if settings.ops_pg_dsn else None,
    )


def _class_name(value: object) -> str:
    kind = type(value)
    return f"{kind.__module__}.{kind.__qualname__}"


class GeoOpsLogHandler(OpsLogHandler):
    """common handler + geo 가림 규칙.

    - SQLAlchemy `StatementError`의 `str()`은 `[SQL: …] [parameters: (…)]`를 담는다 — 주소·좌표
      같은 bind 값이 그대로 들어간다(T-158 "원문 SQL·파라미터·주소 문자열은 저장하지 않는다").
      그 예외는 형식 이름(과 원인 형식)만 남긴다.
    - common 규칙 뒤에 geo 접근 로그 규칙(`…key`·`…token`·`…secret` 이름의 query 값)을 한 번 더
      적용한다(앱은 규칙을 더할 수만 있다, 설계 §10).
    """

    def build_record(self, record: logging.LogRecord) -> dict[str, Any]:
        exc = record.exc_info[1] if record.exc_info else None
        if exc is not None and _is_statement_error(exc):
            clone = logging.makeLogRecord(record.__dict__)
            clone.exc_info = None
            clone.exc_text = None
            built = super().build_record(clone)
            orig = getattr(exc, "orig", None)
            built["message"] = (
                f"{built['message']} | {_class_name(exc)}"
                f"{f' (orig {_class_name(orig)})' if orig is not None else ''}"
                " — SQL·parameters omitted"
            )
        else:
            built = super().build_record(record)
        built["message"] = redact_geo_log(built["message"])
        return built


def _is_statement_error(exc: BaseException) -> bool:
    from sqlalchemy.exc import StatementError

    return isinstance(exc, StatementError)


class _QueryStrippedSink:
    """호출 로그 URL의 query를 통째로 지운다. 외부 지오코딩 호출은 주소를 query에 싣고(VWorld
    `address`, juso `keyword`·`admCd`·`rnMgtSn`·`buldMnnm`) common 가림 규칙은 그 이름을 모른다 —
    T-158 규칙상 주소를 저장하지 않는다. 경로·host·status·지연만으로 호출 분석은 충분하다."""

    def __init__(self, inner: QueueCallSink) -> None:
        self.inner = inner

    def submit(self, record: dict[str, Any]) -> None:
        url = str(record.get("url") or "")
        head, sep, _ = url.partition("?")
        record["url"] = head.partition("#")[0] + ("?[REDACTED]" if sep else "")
        self.inner.submit(record)


class GeoRequestLogMiddleware(RequestLogMiddleware):
    """응답 없이 끝난 요청을 500이 아니라 499(클라이언트 종료)로 남긴다.

    geo의 `ClientDisconnectCancellationMiddleware`는 클라이언트가 끊으면 처리를 취소하고 응답을
    보내지 않은 채 돌아온다. common 미들웨어는 응답 시작을 못 보면 500으로 기록한다 — 호출자
    timeout이 전부 서버 오류로 보인다. 예외로 끝났으면 500이다.
    """

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        started = time.monotonic()
        wall = time.time()
        status: int | None = None
        bytes_out = 0
        failed = False

        async def capture(message: dict[str, Any]) -> None:
            nonlocal status, bytes_out
            if message.get("type") == "http.response.start":
                status = int(message.get("status", 500))
            elif message.get("type") == "http.response.body":
                bytes_out += len(message.get("body") or b"")
            await send(message)

        try:
            await self.app(scope, receive, capture)
        except BaseException:
            failed = True
            raise
        finally:
            final = status if status is not None else (500 if failed else 499)
            with suppress(Exception):  # 기록 실패가 응답을 바꾸지 않는다
                self._record(scope, final, bytes_out, started, wall)


class _EngineWriter:
    """lifespan에서 엔진이 생기기 전에 만든 싱크가 쓸 writer(엔진을 나중에 묶는다)."""

    def __init__(
        self,
        build: Callable[[AsyncEngine], Callable[[list[dict[str, Any]]], Awaitable[None]]],
    ) -> None:
        self._build = build
        self._write: Callable[[list[dict[str, Any]]], Awaitable[None]] | None = None

    def bind(self, engine: AsyncEngine) -> None:
        self._write = self._build(engine)

    async def __call__(self, records: list[dict[str, Any]]) -> None:
        if self._write is None:
            raise RuntimeError("ops writer is not bound to an engine yet")
        await self._write(records)


@dataclass
class OpsTelemetry:
    """create_app에서 만들고(미들웨어가 싱크를 쥔다) lifespan에서 시작·정지한다."""

    settings: Settings
    request_writer: _EngineWriter
    call_writer: _EngineWriter
    request_sink: QueueCallSink
    call_sink: QueueCallSink
    log_handler: GeoOpsLogHandler | None = None
    engine: AsyncEngine | None = None
    purge_task: asyncio.Task[None] | None = None
    _attached: list[tuple[logging.Logger, logging.Handler]] = field(default_factory=list)

    async def start(self) -> None:
        """두 번째 lifespan에서도 다시 시작할 수 있다(handler·엔진을 매번 새로 만든다)."""
        engine = self.engine = ops_writer_engine(self.settings)
        self.request_writer.bind(engine)
        self.call_writer.bind(engine)
        self.request_sink.start()
        self.call_sink.start()
        set_call_sink(_QueryStrippedSink(self.call_sink))
        handler = self.log_handler = GeoOpsLogHandler(logging.WARNING)
        handler.start(ops_log_writer(engine, LEDGER))
        root = logging.getLogger()
        if not root.handlers and logging.lastResort is not None:
            # geo는 root에 handler를 두지 않아 WARNING 이상은 Python의 last-resort stderr로 나간다.
            # root에 ops handler를 붙이면 그 대체 경로가 꺼지므로 같은 handler를 명시로 붙여 docker
            # logs를 지킨다(ops 기록은 손실 허용이라 유일한 기록이면 안 된다).
            root.addHandler(logging.lastResort)
            self._attached.append((root, logging.lastResort))
        for name in _LOG_HANDLER_LOGGERS:
            logger = logging.getLogger(name)
            logger.addHandler(handler)
            self._attached.append((logger, handler))
        self.purge_task = asyncio.create_task(_run_purge_scheduler(engine), name="ktg-ops-purge")

    async def stop(self) -> None:
        if self.purge_task is not None:
            self.purge_task.cancel()
            with suppress(asyncio.CancelledError):
                await self.purge_task
            self.purge_task = None
        for logger, handler in self._attached:
            logger.removeHandler(handler)
        self._attached.clear()
        set_call_sink(None)
        # 남은 기록을 비운다(싱크마다 상한). 정지 뒤 제출은 dropped로 센다.
        stops: list[Callable[[], Awaitable[None]]] = [self.call_sink.stop, self.request_sink.stop]
        if self.log_handler is not None:
            stops.insert(0, self.log_handler.stop)
        for stop in stops:
            try:
                async with asyncio.timeout(_STOP_TIMEOUT_SECONDS):
                    await stop()
            except TimeoutError:
                _LOGGER.warning("ops sink flush timed out; remaining records dropped")
        self.log_handler = None
        if self.engine is not None:
            await self.engine.dispose()
            self.engine = None


def _trusted_peer(settings: Settings) -> Callable[[MutableMapping[str, Any]], bool]:
    """`X-Request-ID`를 믿을 peer — 관리자 신뢰 프록시 CIDR만(§9.1). 공개 경로의 GeoIP 신뢰
    프록시로 넓히지 않는다(그러면 공개 요청이 자기 요청 ID를 고른다)."""
    proxies = settings.admin_trusted_proxy_cidrs

    def trusted(scope: MutableMapping[str, Any]) -> bool:
        client = scope.get("client")
        if not proxies or not client:
            return False
        ip = _parse_ip(str(client[0]))
        return ip is not None and _in_networks(ip, proxies)

    return trusted


def install_ops_telemetry(app: FastAPI, settings: Settings) -> OpsTelemetry:
    """요청 로그 미들웨어를 붙이고 요청 ID 미들웨어로 **전체 스택**(ServerErrorMiddleware 포함)을
    감싼다 — 처리되지 않은 예외의 500에도 `X-Request-ID`가 붙는다. 다른 미들웨어보다 마지막에
    부른다.
    """
    request_writer = _EngineWriter(lambda engine: request_log_writer(engine, LEDGER))
    call_writer = _EngineWriter(lambda engine: call_log_writer(engine, LEDGER))
    telemetry = OpsTelemetry(
        settings=settings,
        request_writer=request_writer,
        call_writer=call_writer,
        request_sink=QueueCallSink(request_writer),
        call_sink=QueueCallSink(call_writer),
    )
    app.add_middleware(
        GeoRequestLogMiddleware,
        sink=telemetry.request_sink,
        client_key=derive_ops_key(settings, "request-log-client"),
    )
    build_stack = app.build_middleware_stack
    trust = _trusted_peer(settings)

    def build_with_request_id() -> Any:
        return RequestIdMiddleware(build_stack(), trust_incoming=trust)

    app.build_middleware_stack = build_with_request_id  # type: ignore[method-assign]
    return telemetry


async def _purge_done_actions(engine: AsyncEngine) -> int:
    deadline = time.monotonic() + PURGE_BUDGET_SECONDS
    total = 0
    sql = text(
        "DELETE FROM ops.ops_action WHERE ctid = ANY(ARRAY(SELECT ctid FROM ops.ops_action "
        "WHERE state = 'done' AND created_at < now() - make_interval(secs => :k) LIMIT :b))"
    )
    while time.monotonic() < deadline:
        async with engine.begin() as conn:
            n = (
                await conn.execute(sql, {"k": ACTION_RETENTION.total_seconds(), "b": PURGE_BATCH})
            ).rowcount
        total += n
        if n < PURGE_BATCH:
            break
    return total


async def purge_ops_tables(engine: AsyncEngine) -> dict[str, int]:
    """보존 기간이 지난 운영 행을 지운다.

    표마다 30초 예산이고 한 표의 실패가 다른 표를 막지 않는다.
    """
    counts: dict[str, int] = {}

    async def ledger() -> int:
        _, deleted = await purge_ledger(
            engine, OPS_CONSOLE_SCHEMA, keep=LEDGER_RETENTION, budget_seconds=PURGE_BUDGET_SECONDS
        )
        return deleted

    def older_than(table: str, column: str, keep: timedelta) -> Callable[[], Awaitable[int]]:
        async def run() -> int:
            return await purge_older_than(
                engine, table, column, keep, budget_seconds=PURGE_BUDGET_SECONDS
            )

        return run

    async def actions() -> int:
        return await _purge_done_actions(engine)

    jobs: list[tuple[str, Callable[[], Awaitable[int]]]] = [("ops.ops_event", ledger)]
    jobs += [(table, older_than(table, column, keep)) for table, column, keep in TABLE_RETENTION]
    jobs.append(("ops.ops_action", actions))
    for table, job in jobs:
        try:
            counts[table] = await job()
        except asyncio.CancelledError:
            raise
        except Exception:
            counts[table] = -1
            _LOGGER.warning("ops purge failed for %s", table, exc_info=True)
    _LOGGER.info("ops purge done counts=%s", counts)
    return counts


async def _run_purge_scheduler(engine: AsyncEngine) -> None:
    while True:
        await asyncio.sleep(PURGE_INTERVAL_SECONDS)
        await purge_ops_tables(engine)


# 실시간 채널·capabilities -------------------------------------------------------
OPS_PREFIX = "/v1/ops"
SCOPE_READ = "ops:read"
SCOPE_LOGS = "ops:logs"
SCOPE_METRICS = "ops:metrics"
_READ_ROLES = frozenset(
    {
        ROLE_SOURCE_FILE_VIEWER,
        ROLE_SOURCE_FILE_MANAGER,
        ROLE_REBUILD_OPERATOR,
        ROLE_DESTRUCTIVE_ADMIN,
    }
)
_LOG_ROLES = frozenset({ROLE_SOURCE_FILE_MANAGER, ROLE_REBUILD_OPERATOR, ROLE_DESTRUCTIVE_ADMIN})
# Common에 동작이 추가되어도 Geo가 명시한 범위 밖의 권한을 자동으로 주지 않는다.
_DAGSTER = {
    name: DAGSTER_TARGETS[name] for name in (
        "run.cancel", "run.force_terminate", "run.reexecute",
        "schedule.start", "schedule.stop", "sensor.start", "sensor.stop",
    )
}
_FAILURES = {
    name: FAILURE_TARGETS[name] for name in ("failure.ack", "failure.mute", "failure.unmute")
}
GEO_ACTIONS = {**_DAGSTER, **_FAILURES}
#: geo가 실제로 내는 원장·휘발 topic(capabilities와 구독 허용 목록이 같다 — 내지 않는 topic을
#: 광고하지 않는다). 생산자가 붙을 때마다 여기에 더한다: `log.tail`(OpsLogHandler),
#: `dagster.run`·`dagster.step`·`dagster.run_log`·`failure.signature`(Dagster 브리지).
GEO_TOPIC_NAMES: tuple[str, ...] = (
    "dagster.run",
    "dagster.run_log",
    "dagster.step",
    "failure.signature",
    "log.tail",
)
#: 재전송 동시 실행 2 — 조회 pool(기본 3+2)을 재전송이 다 잡지 않게 한다.
_LIVE_LIMITS = LiveLimits(replay_concurrency=2)
#: 복원·hot-swap으로 원장이 바뀌었는지(ledger_id) 보는 주기 — 연결이 있을 때만 읽는다.
_LEDGER_WATCH_SECONDS = 5.0


class OpsProblemError(Exception):
    """`{ops}` 경로의 problem+json 오류(M3 — geo 공개 API envelope가 아니다)."""

    def __init__(self, status: int, code: str, title: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.title = title


def _ops_problem_response(request: Request, exc: OpsProblemError) -> Response:
    rid = getattr(request.state, "request_id", None) or ""
    return JSONResponse(
        {"type": "about:blank", "title": exc.title, "status": exc.status, "code": exc.code,
         "request_id": rid, "errors": []},
        status_code=exc.status,
        media_type="application/problem+json",
    )


def ops_scopes(roles: frozenset[str]) -> frozenset[str]:
    """geo 관리자 역할 → 운영 scope(설계 §10.1 — 앱 역할 정책). scheduler(시스템 on-ramp)는 없다.

    가린 자유 텍스트(로그 원문)는 `ops:logs`, 자원 지표는 `ops:metrics`다. 읽기 전용 viewer는
    `ops:read`만.
    """
    if not roles & _READ_ROLES:
        return frozenset()
    scopes = {SCOPE_READ}
    if roles & _LOG_ROLES:
        scopes |= {SCOPE_LOGS, SCOPE_METRICS}
    return frozenset(scopes)


class GeoActionAccess(ActionAccess):
    @property
    def logs(self) -> bool:
        return can_read_audit(self.scopes)


def ops_access(actor: str, roles: frozenset[str]) -> GeoActionAccess:
    """인증된 현재 역할로 조회 범위와 동작을 함께 정한다."""
    actions: set[str] = set()
    if roles & {ROLE_SOURCE_FILE_MANAGER, ROLE_REBUILD_OPERATOR, ROLE_DESTRUCTIVE_ADMIN}:
        actions.update(_FAILURES)
    if ROLE_DESTRUCTIVE_ADMIN in roles:
        actions.update(_DAGSTER)
    return GeoActionAccess(actor=actor, scopes=ops_scopes(roles), actions=frozenset(actions))


def ops_subject(settings: Settings, actor: str) -> str:
    """ticket·연결 상한의 주체 — 관리자 로그인 이름이 아니라 앱 비밀 HMAC(설계 §10 불투명 id).

    ticket payload는 base64(암호화 아님)라 `Sec-WebSocket-Protocol`을 남기는 proxy 로그에 보인다.
    """
    digest = hmac.new(derive_ops_key(settings, "subject"), actor.encode("utf-8"), hashlib.sha256)
    return "u_" + digest.hexdigest()[:24]


def _principal_dependency(
    settings: Settings, *, live_enabled: bool
) -> Callable[..., Awaitable[Principal]]:
    async def ops_principal(request: Request) -> Principal:
        """운영 REST·ticket·polling 공통 인증 — 관리자 신뢰 프록시 헤더 → `Principal`.

        인증 실패는 problem+json으로 응답한다. 허용 origin이 없어도 인증된 HTTP 폴링은
        사용할 수 있다. WebSocket용 ticket은 실시간 채널이 켜져 있을 때만 발급한다.
        """
        if not live_enabled and request.url.path == f"{OPS_PREFIX}/live/ticket":
            raise OpsProblemError(404, "NOT_FOUND", "Not Found")
        context = resolve_request_context(request, settings)
        if context is None:
            raise OpsProblemError(403, "FORBIDDEN", "Forbidden")
        access = ops_access(context.actor, context.roles)
        if not access.scopes:
            raise OpsProblemError(403, "FORBIDDEN", "Forbidden")
        request.state.ops_access = access
        request.state.actor = context.actor
        actor_var.set(context.actor)
        return Principal(sub=ops_subject(settings, context.actor), scopes=access.scopes)

    return ops_principal


@dataclass
class OpsLive:
    hub: LiveHub
    engine: AsyncEngine
    #: 엔진을 직접 만들었을 때만(단독 시험) 정지 때 닫는다 — 앱은 조회 엔진을 REST와 나눠 쓴다.
    owns_engine: bool = False
    _watch: asyncio.Task[None] | None = None

    def start(self) -> None:
        self._watch = asyncio.create_task(self._watch_ledger(), name="ktg-ops-ledger-watch")

    async def _watch_ledger(self) -> None:
        """복원·hot-swap으로 원장이 바뀌면(ledger_id) 열린 연결을 모두 닫는다.

        common hub는 ledger_id를 hello에서만 알리고 tailer high_water를 구독이 있는 동안 다시
        읽지 않는다 — 복원 뒤 seq가 뒤로 가면 새 이벤트가 옛 high_water에 걸려 조용히 버려진다.
        연결을 닫으면 구독이 모두 끝나 tailer가 멈추고, 클라이언트는 재연결해 새 `ledger_id`의
        hello를 받고 스냅샷부터 다시 읽는다(설계 §5.3).
        """
        known: str | None = None
        while True:
            await asyncio.sleep(_LEDGER_WATCH_SECONDS)
            if not self.hub.connections:
                continue
            try:
                async with self.engine.connect() as conn:
                    current = await conn.scalar(
                        text("SELECT ledger_id::text FROM ops.ops_event_watermark WHERE id = 1")
                    )
            except asyncio.CancelledError:
                raise
            except Exception:
                _LOGGER.warning("ops ledger watch failed", exc_info=True)
                continue
            if known is not None and current != known:
                _LOGGER.warning("ops ledger replaced (restore/hot-swap) — closing live connections")
                for live_conn in list(self.hub.connections):
                    live_conn.close(4000, "ledger_changed")
            known = str(current) if current is not None else None

    async def stop(self) -> None:
        if self._watch is not None:
            self._watch.cancel()
            with suppress(asyncio.CancelledError):
                await self._watch
            self._watch = None
        await self.hub.shutdown()
        if self.owns_engine:
            await self.engine.dispose()


def install_ops_live(
    app: FastAPI,
    settings: Settings,
    *,
    engine: AsyncEngine | None = None,
    capabilities: tuple[str, ...] = (),
    actions: tuple[str, ...] = (),
) -> OpsLive:
    """`{ops}` 라우터(실시간 채널·capabilities)를 붙인다. 경로는 설정과 무관하게 늘 있다(OpenAPI가
    환경마다 달라지지 않게).

    - 허용 origin이 비면 ticket은 404, WS는 403이고 capabilities에서 live가 빠진다.
      인증된 HTTP 폴링 경로는 계속 제공한다.
    - ticket 키는 `KTG_OPS_SECRET`에서 파생한다. 비밀이 없으면 프로세스 무작위 키라 재시작 직전에
      받은 ticket(30초)만 무효가 된다 — 단일 프로세스 API에서는 동작한다. API를 여러 프로세스로
      늘리면 비밀이 필수다.
    """
    live_enabled = bool(settings.ops_live_allowed_origins)
    owns_engine = engine is None
    if engine is None:  # 단독 시험 — 앱은 조회 엔진을 넘긴다
        engine = ops_engine(settings)
    topics = [spec for spec in DEFAULT_TOPICS if spec.name in GEO_TOPIC_NAMES]
    hub = LiveHub(
        engine,
        LEDGER.schema,
        audience=f"{settings.ops_app}-ops-live",
        ticket_keys=derive_ops_key(settings, "live-ticket"),
        allowed_origins=settings.ops_live_allowed_origins,
        topics=topics,
        limits=_LIVE_LIMITS,
    )
    principal = _principal_dependency(settings, live_enabled=live_enabled)
    app.add_exception_handler(OpsProblemError, _ops_problem_response)  # type: ignore[arg-type]
    app.include_router(build_live_router(hub, authenticate=principal), prefix=OPS_PREFIX)
    offered = OpsCapabilities(
        capabilities=sorted({*capabilities, *(("live",) if live_enabled else ())}),
        topics=sorted(t.name for t in topics) if live_enabled else [],
        actions=sorted(actions),
    )
    router = APIRouter()

    @router.get(
        "/capabilities",
        summary="운영 콘솔 제공 화면·topic·동작",
        response_model=OpsEnvelope[OpsCapabilities],
        responses={403: {"model": OpsProblem, "content": {"application/problem+json": {}}}},
    )
    async def ops_capabilities(
        request: Request, _principal: Principal = Depends(principal)
    ) -> dict[str, Any]:
        data = offered.model_dump()
        access: GeoActionAccess = request.state.ops_access
        data["actions"] = access.visible(offered.actions)
        data["topics"] = (
            sorted(t.name for t in topics if t.permits(_principal.scopes)) if live_enabled else []
        )
        if SCOPE_LOGS not in _principal.scopes:
            data["capabilities"] = [name for name in data["capabilities"] if name != "logs"]
        if not can_read_resources(_principal.scopes):
            data["capabilities"] = [name for name in data["capabilities"] if name != "resources"]
        return {
            "data": data,
            "meta": {"request_id": getattr(request.state, "request_id", ""), "duration_ms": 0},
        }

    app.include_router(router, prefix=OPS_PREFIX)
    return OpsLive(hub=hub, engine=engine, owns_engine=owns_engine)
