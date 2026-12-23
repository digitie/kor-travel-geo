"""옛 시도 이름 주소를 VWorld에 한 번 물어보는 좁은 조회(``fallback='auto'``).

사용자가 기다리는 요청 안에서 부르므로 실패해도 예외를 올리지 않는다. VWorld가 느리거나 막혔으면
``unavailable``을 돌려주고, 호출자는 로컬 답과 함께 "확인하지 못함"을 응답에 싣는다.

``fallback='api'``와 다른 점: 재시도하지 않고, 짧은 시간 상한·동시 호출 수·분당/하루 한도·회로
차단을 둔다. 상태는 프로세스마다 따로 갖고 재시작하면 처음부터 센다.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from kortravelcommon.circuit import TransportCircuit
from kortravelcommon.outbound_rate import RateLimits, RateWindow, admit

from kortravelgeo.core.normalize import AddrParts
from kortravelgeo.dto.geocode import GeocodeInput, GeocodeResponse
from kortravelgeo.dto.v2 import ExternalLookupV2, ExternalUnavailableReason
from kortravelgeo.exceptions import ExternalApiError
from kortravelgeo.settings import Settings

from .external_api import ExternalGeocodeClient, VWorldResponseError
from .metrics import record_former_sido_lookup

__all__ = ["FormerSidoLookup"]

_LOGGER = logging.getLogger(__name__)

_MAX_CONCURRENT = 4
_PER_MINUTE = 120
_CIRCUIT_OPEN_SECONDS = 60.0
# 키 오류·한도 초과는 다시 불러도 같으므로 잠시 부르지 않는다.
_BLOCK_SECONDS = 600.0
_BLOCKING_CODES = {
    "OVER_REQUEST_LIMIT": "quota_exceeded",
    "INVALID_KEY": "provider_error",
    "INCORRECT_KEY": "provider_error",
    "UNAVAILABLE_KEY": "provider_error",
}
# HTTP 200으로 오는 VWorld 자체 장애. 연결 실패처럼 연속 실패로 센다.
_OUTAGE_CODES = frozenset({"SYSTEM_ERROR", "UNKNOWN_ERROR", "UNKNOWN"})
# 같은 주소를 거듭 묻지 않게 답을 잠시 기억한다. 확인하지 못한 결과는 기억하지 않는다.
_REMEMBER_SECONDS = 300.0
_REMEMBER_MAX = 1_000


@dataclass(frozen=True, slots=True)
class FormerSidoAnswer:
    lookup: ExternalLookupV2
    response: GeocodeResponse | None = None


def _unavailable(
    reason: ExternalUnavailableReason, *, cause: str | None = None
) -> FormerSidoAnswer:
    """``cause``는 지표에만 쓰는 자세한 이유다(응답의 이유보다 잘게 나눈다)."""
    record_former_sido_lookup("unavailable", cause or reason)
    return FormerSidoAnswer(
        ExternalLookupV2(
            status="unavailable", reason=reason, retryable=reason != "not_configured"
        )
    )


_LookupKey = tuple[str, str, str]


@dataclass(slots=True)
class _KeyState:
    """VWorld 키 하나로 부르며 쌓인 상태."""

    circuit: TransportCircuit
    blocked: tuple[float, ExternalUnavailableReason] | None = None
    remembered: OrderedDict[_LookupKey, tuple[float, FormerSidoAnswer]] = field(
        default_factory=OrderedDict
    )


_NOT_FOUND = FormerSidoAnswer(ExternalLookupV2(status="not_found"))


class FormerSidoLookup:
    def __init__(
        self,
        settings: Settings,
        client: ExternalGeocodeClient,
        *,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._settings = settings
        self._client = client
        self._clock = clock
        self._now = now
        self._active = 0
        self._window = RateWindow(minute_start=now())
        self.reset()

    def reset(self) -> None:
        """기억한 답과 차단 상태를 버린다. VWorld 키가 바뀌면 부른다.

        옛 키로 부르던 조회가 나중에 끝나도 새 상태를 건드리지 않게 통째로 새로 만든다. 호출 수
        한도는 우리 쪽 상한이라 그대로 센다.
        """
        self._state = _KeyState(
            TransportCircuit(clock=self._clock, open_seconds=_CIRCUIT_OPEN_SECONDS)
        )

    async def lookup(
        self, inp: GeocodeInput, parts: AddrParts, address: str
    ) -> FormerSidoAnswer:
        """``address``(밖으로 보낼 주소)를 VWorld에 묻는다."""
        daily_limit = self._settings.vworld_auto_daily_limit
        if daily_limit == 0:
            return _unavailable("not_configured")
        if self._client.settings.vworld_api_key is None:
            if "vworld_api_key" in self._client.withheld:
                return _unavailable("provider_error", cause="key_unreadable")
            return _unavailable("not_configured")
        state = self._state
        key = (address, inp.type, inp.crs)
        remembered = self._recall(state, key)
        if remembered is not None:
            record_former_sido_lookup(remembered.lookup.status, "remembered")
            if remembered.response is None:
                return remembered
            return replace(
                remembered, response=remembered.response.model_copy(update={"input": inp})
            )
        if state.blocked is not None:
            until, reason = state.blocked
            if self._clock() < until:
                return _unavailable(reason, cause="provider_blocked")
            state.blocked = None
        if self._active >= _MAX_CONCURRENT:
            return _unavailable("busy")
        permit = state.circuit.acquire()
        if permit is None:
            return _unavailable("provider_error", cause="circuit_open")
        # 호출 수만 센다(토큰 한도는 쓰지 않는다). 하루는 VWorld 기준인 한국 시각 자정에 바뀐다.
        limits = RateLimits(
            rpm=_PER_MINUTE, tpm=1, rpd=daily_limit, day_tz=ZoneInfo("Asia/Seoul")
        )
        admission = admit(self._window, now=self._now(), tokens=0, limits=limits)
        self._window = admission.window
        if not admission.admitted:
            state.circuit.release(permit)
            if admission.exhausted:
                return _unavailable("quota_exceeded", cause="daily_limit")
            return _unavailable("busy", cause="minute_limit")

        self._active += 1
        try:
            async with asyncio.timeout(self._settings.vworld_auto_timeout_seconds):
                response = await self._client.vworld_geocode(
                    inp, parts, address, max_attempts=1
                )
        except TimeoutError:
            self._failed(state.circuit.failure(permit), "timeout")
            return _unavailable("timeout")
        except VWorldResponseError as exc:
            if exc.provider_code in _OUTAGE_CODES:
                self._failed(state.circuit.failure(permit), exc.provider_code)
                return _unavailable("provider_error")
            # 응답은 왔으므로 회로는 닫아 둔다. 외부 문구는 남기지 않고 코드만 남긴다.
            state.circuit.success(permit)
            blocking = _BLOCKING_CODES.get(exc.provider_code)
            _LOGGER.warning("VWorld가 옛 시도 주소 조회를 거절했습니다: %s", exc.provider_code)
            if blocking is None:
                return _unavailable("provider_error")
            reason = "quota_exceeded" if blocking == "quota_exceeded" else "provider_error"
            state.blocked = (self._clock() + _BLOCK_SECONDS, reason)
            return _unavailable(
                reason, cause="provider_quota" if reason == "quota_exceeded" else None
            )
        except (ExternalApiError, ValueError) as exc:
            # 예외 문구에는 요청 URL이 들어갈 수 있어 종류만 남긴다.
            self._failed(state.circuit.failure(permit), type(exc).__name__)
            return _unavailable("provider_error")
        except BaseException:
            state.circuit.release(permit)
            raise
        finally:
            self._active -= 1
        state.circuit.success(permit)
        answer = _NOT_FOUND
        if response is not None:
            answer = FormerSidoAnswer(ExternalLookupV2(status="found"), response)
        self._remember(state, key, answer)
        record_former_sido_lookup(answer.lookup.status, "asked")
        return answer

    def _recall(self, state: _KeyState, key: _LookupKey) -> FormerSidoAnswer | None:
        entry = state.remembered.get(key)
        if entry is None:
            return None
        until, answer = entry
        if self._clock() >= until:
            del state.remembered[key]
            return None
        return answer

    def _remember(self, state: _KeyState, key: _LookupKey, answer: FormerSidoAnswer) -> None:
        state.remembered[key] = (self._clock() + _REMEMBER_SECONDS, answer)
        state.remembered.move_to_end(key)
        if len(state.remembered) > _REMEMBER_MAX:
            state.remembered.popitem(last=False)

    @staticmethod
    def _failed(opened: bool, reason: str) -> None:
        _LOGGER.warning(
            "VWorld 옛 시도 주소 조회 실패(%s)%s",
            reason,
            f": {_CIRCUIT_OPEN_SECONDS:.0f}초 동안 부르지 않습니다." if opened else "",
        )
