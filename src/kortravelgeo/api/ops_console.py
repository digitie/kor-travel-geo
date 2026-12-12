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

from kortravelcommon.ops.calllog import QueueCallSink
from kortravelcommon.ops.events import LedgerConfig, purge_ledger
from kortravelcommon.ops.log_handler import OpsLogHandler, ops_log_writer
from kortravelcommon.ops.purge import purge_older_than
from kortravelcommon.ops.request_id import RequestIdMiddleware
from kortravelcommon.ops.request_log import RequestLogMiddleware, request_log_writer
from kortravelcommon.ops.store import call_log_writer
from sqlalchemy import text

from kortravelgeo.api.log_redaction import redact_secret_query_params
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
    "LEDGER",
    "GeoOpsLogHandler",
    "GeoRequestLogMiddleware",
    "OpsTelemetry",
    "derive_ops_key",
    "install_ops_telemetry",
    "ops_engine",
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
)
#: 감사 행은 완료(`done`)된 것만 지운다 — guard trigger는 lease가 끝난 진행 중 행 삭제를 거부하므로
#: 한 행이 묶음 전체를 매번 rollback시키지 않게 한다.
ACTION_RETENTION = timedelta(days=400)
PURGE_INTERVAL_SECONDS = 3600.0
PURGE_BUDGET_SECONDS = 30.0
PURGE_BATCH = 5000
#: OpsLogHandler를 붙이는 logger. uvicorn.error는 root로 전파되지 않는다(uvicorn 기본 설정).
_LOG_HANDLER_LOGGERS = ("", "uvicorn.error")
#: 기록 전용 작은 pool — 요청 pool(admission 밖)과 다투지 않는다.
_OPS_POOL_SIZE = 2
_OPS_MAX_OVERFLOW = 1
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


def ops_engine(settings: Settings) -> AsyncEngine:
    """운영 기록·실시간 채널 전용 작은 엔진(요청 pool과 분리)."""
    return make_async_engine(
        settings.model_copy(
            update={"pg_pool_size": _OPS_POOL_SIZE, "pg_max_overflow": _OPS_MAX_OVERFLOW}
        )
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
        built["message"] = redact_secret_query_params(built["message"])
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
        engine = self.engine = ops_engine(self.settings)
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
