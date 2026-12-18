"""Bounded process-local response cache; keys include the serving release and query options.

The cache itself is Common's ``kortravelcommon.web.result_cache.ResultCache`` (byte-budgeted
LRU, coalesced identical loads, cancellation when every waiter is gone, decode-per-caller).
Geo supplies orjson bytes, the "do not cache degraded answers" rule and the per-service
``ktg_memory_result_cache_lookups_total`` metric.

Common loads in an empty ``contextvars`` context (a coalesced load must not inherit the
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
#: Common request-timing counter set when this request's answer came from a load that ran in
#: Common's detached (empty-context) task — a miss that started it or a request coalesced onto it.
#: The load's SQL·pool time is then not in the request's ``RequestTiming``; the slow-request sample
#: reads this counter to flag its SQL fields as the request's own work only.
DETACHED_LOAD_COUNTER = "result_cache_load"

# Common emits the outcome synchronously in the caller's task, before any await, so the
# caller's service label is visible here.
_SERVICE: ContextVar[CacheService | None] = ContextVar("ktg_result_cache_service", default=None)


def _cacheable(payload: dict[str, Any]) -> bool:
    if payload.get("status") != "OK":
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
    if outcome in ("miss", "coalesced"):
        # Runs in the caller's task (see ``_SERVICE``), so it lands on the caller's request timing.
        # Imported here: ``web.timing`` pulls in Starlette, which library users of the client
        # (Dagster resources, scripts) must not need.
        from kortravelcommon.web.timing import count

        count(DETACHED_LOAD_COUNTER)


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
