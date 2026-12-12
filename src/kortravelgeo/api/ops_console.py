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
    "OpsTelemetry",
    "derive_ops_key",
    "install_ops_telemetry",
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
    ("ops.ops_action", "created_at", timedelta(days=400)),
)
PURGE_INTERVAL_SECONDS = 3600.0
PURGE_BUDGET_SECONDS = 30.0
#: OpsLogHandler를 붙이는 logger. uvicorn.error는 root로 전파되지 않는다(uvicorn 기본 설정).
_LOG_HANDLER_LOGGERS = ("", "uvicorn.error")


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


class _EngineWriter:
    """lifespan에서 엔진이 생기기 전에 만든 싱크가 쓸 writer(엔진을 나중에 묶는다)."""

    def __init__(self, build: Callable[[AsyncEngine], Callable[[list[dict[str, Any]]], Awaitable[None]]]) -> None:  # noqa: E501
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

    request_writer: _EngineWriter
    call_writer: _EngineWriter
    request_sink: QueueCallSink
    call_sink: QueueCallSink
    log_handler: OpsLogHandler
    purge_task: asyncio.Task[None] | None = None
    _attached: list[logging.Logger] = field(default_factory=list)

    async def start(self, engine: AsyncEngine) -> None:
        self.request_writer.bind(engine)
        self.call_writer.bind(engine)
        self.request_sink.start()
        self.call_sink.start()
        set_call_sink(self.call_sink)
        self.log_handler.start(ops_log_writer(engine, LEDGER))
        for name in _LOG_HANDLER_LOGGERS:
            logger = logging.getLogger(name)
            logger.addHandler(self.log_handler)
            self._attached.append(logger)
        self.purge_task = asyncio.create_task(_run_purge_scheduler(engine), name="ktg-ops-purge")

    async def stop(self) -> None:
        if self.purge_task is not None:
            self.purge_task.cancel()
            with suppress(asyncio.CancelledError):
                await self.purge_task
            self.purge_task = None
        for logger in self._attached:
            logger.removeHandler(self.log_handler)
        self._attached.clear()
        set_call_sink(None)
        # 남은 기록을 비운다(각 5초 상한). 정지 뒤 제출은 dropped로 센다.
        await self.log_handler.stop()
        await self.call_sink.stop()
        await self.request_sink.stop()


def _trusted_peer(settings: Settings) -> Callable[[MutableMapping[str, Any]], bool]:
    proxies = settings.admin_trusted_proxy_cidrs or settings.geoip_trusted_proxies

    def trusted(scope: MutableMapping[str, Any]) -> bool:
        client = scope.get("client")
        if not proxies or not client:
            return False
        ip = _parse_ip(str(client[0]))
        return ip is not None and _in_networks(ip, proxies)

    return trusted


def install_ops_telemetry(app: FastAPI, settings: Settings) -> OpsTelemetry:
    """미들웨어를 붙이고 `OpsTelemetry`를 돌려준다. 다른 미들웨어보다 **마지막에** 부른다 —
    Starlette는 마지막에 붙인 미들웨어가 가장 바깥이다(요청 ID가 모든 처리보다 먼저 정해진다)."""
    request_writer = _EngineWriter(lambda engine: request_log_writer(engine, LEDGER))
    call_writer = _EngineWriter(lambda engine: call_log_writer(engine, LEDGER))
    telemetry = OpsTelemetry(
        request_writer=request_writer,
        call_writer=call_writer,
        request_sink=QueueCallSink(request_writer),
        call_sink=QueueCallSink(call_writer),
        log_handler=OpsLogHandler(logging.WARNING),
    )
    app.add_middleware(
        RequestLogMiddleware,
        sink=telemetry.request_sink,
        client_key=derive_ops_key(settings, "request-log-client"),
    )
    app.add_middleware(
        RequestIdMiddleware,
        trust_incoming=_trusted_peer(settings),
    )
    return telemetry


async def purge_ops_tables(engine: AsyncEngine) -> dict[str, int]:
    """보존 기간이 지난 운영 행을 지운다(각 표 30초 예산 — 남으면 다음 주기가 잇는다)."""
    purged_through, deleted = await purge_ledger(
        engine, OPS_CONSOLE_SCHEMA, keep=LEDGER_RETENTION, budget_seconds=PURGE_BUDGET_SECONDS
    )
    counts = {"ops.ops_event": deleted}
    for table, column, keep in TABLE_RETENTION:
        counts[table] = await purge_older_than(
            engine, table, column, keep, budget_seconds=PURGE_BUDGET_SECONDS
        )
    _LOGGER.info("ops purge done purged_through=%s counts=%s", purged_through, counts)
    return counts


async def _run_purge_scheduler(engine: AsyncEngine) -> None:
    while True:
        await asyncio.sleep(PURGE_INTERVAL_SECONDS)
        try:
            await purge_ops_tables(engine)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.warning("ops purge failed", exc_info=True)
