"""Bounded process-local response cache; keys include the serving release and query options.

The cache itself is Common's ``kortravelcommon.web.result_cache.ResultCache`` (byte-budgeted
LRU, coalesced identical loads, cancellation when every waiter is gone, decode-per-caller).
Geo supplies orjson bytes, the "do not cache degraded answers" rule and the per-service
``ktg_memory_result_cache_lookups_total`` metric.

Common loads in a fresh ``contextvars`` context (a coalesced load must not inherit the
first caller's request context). Callers that want the first request's observability
context on slow-query samples re-enter it inside the loader (see ``client._memory_response``).
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from typing import Any, Literal

import orjson
from kortravelcommon.web.result_cache import CacheOutcome, ResultCache

from .metrics import record_memory_result_cache

CacheService = Literal["geocode", "reverse", "search"]
PayloadLoader = Callable[[], Awaitable[dict[str, Any]]]
_TTL_SECONDS = 300.0
_MAX_IN_FLIGHT = 128

# Common emits the outcome synchronously in the caller's task, before any await, so the
# caller's service label is visible here.
_SERVICE: ContextVar[CacheService | None] = ContextVar("ktg_result_cache_service", default=None)


def _cacheable(payload: dict[str, Any]) -> bool:
    if payload.get("status") != "OK":
        return False
    # 외부에 물어본 답은 저장하지 않는다. 확인하지 못한 결과가 굳어지면 안 되고, 외부 답은
    # fallback='api'와 같이 cache에 두지 않는다.
    if payload.get("external_lookup") is not None:
        return False
    # A transient optional-geometry timeout must not become a cached degraded answer.
    return not any(
        isinstance(candidate, dict) and candidate.get("geometry_error") is not None
        for candidate in payload.get("candidates", ())
    )


def _decode(payload: bytes) -> dict[str, Any]:
    value: dict[str, Any] = orjson.loads(payload)
    return value


def _record(outcome: CacheOutcome) -> None:
    record_memory_result_cache(_SERVICE.get() or "unknown", outcome)


class MemoryResultCache:
    """Geo's settings of Common ``ResultCache`` with a per-call service label."""

    def __init__(
        self,
        max_bytes: int,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._cache: ResultCache[dict[str, Any]] = ResultCache(
            max_bytes,
            ttl_seconds=_TTL_SECONDS,
            max_in_flight=_MAX_IN_FLIGHT,
            encode=orjson.dumps,
            decode=_decode,
            cacheable=_cacheable,
            on_outcome=_record,
            clock=clock,
        )

    @property
    def size_bytes(self) -> int:
        return self._cache.size_bytes

    def clear(self) -> None:
        self._cache.clear()

    async def aclose(self) -> None:
        await self._cache.aclose()

    async def get_or_load(
        self,
        key: str,
        loader: PayloadLoader,
        *,
        service: CacheService,
    ) -> tuple[dict[str, Any], bool]:
        token = _SERVICE.set(service)
        try:
            return await self._cache.get_or_load(key, loader)
        finally:
            _SERVICE.reset(token)
