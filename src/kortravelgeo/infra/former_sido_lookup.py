"""옛 시도 이름 주소를 VWorld에 한 번 물어보는 좁은 조회(``fallback='auto'``).

사용자가 기다리는 요청 안에서 부르므로 실패해도 예외를 올리지 않는다. VWorld가 느리거나 막혔으면
``unavailable``을 돌려주고, 호출자는 로컬 답과 함께 "확인하지 못함"을 응답에 싣는다.

``fallback='api'``와 다른 점: 재시도하지 않고, 짧은 시간 상한·동시 호출 수·분당/하루 한도·회로
차단을 둔다. 상태는 프로세스마다 따로 갖는다.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import httpx
from kortravelcommon.circuit import TransportCircuit
from kortravelcommon.outbound_rate import RateLimits, RateWindow, admit

from kortravelgeo.core.normalize import AddrParts, modernize_sido, within_former_sido
from kortravelgeo.dto.geocode import GeocodeInput, GeocodeResponse
from kortravelgeo.dto.v2 import ExternalLookupV2, ExternalUnavailableReason
from kortravelgeo.exceptions import ExternalApiError
from kortravelgeo.settings import Settings

from .external_api import ExternalGeocodeClient, VWorldResponseError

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


@dataclass(frozen=True, slots=True)
class FormerSidoAnswer:
    lookup: ExternalLookupV2
    response: GeocodeResponse | None = None


def _unavailable(reason: ExternalUnavailableReason) -> FormerSidoAnswer:
    return FormerSidoAnswer(
        ExternalLookupV2(
            status="unavailable", reason=reason, retryable=reason != "not_configured"
        )
    )


_NOT_FOUND = FormerSidoAnswer(ExternalLookupV2(status="not_found"))


class FormerSidoLookup:
    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._settings = settings
        self._client = ExternalGeocodeClient(settings, http_client=http_client, max_attempts=1)
        self._clock = clock
        self._now = now
        self._circuit = TransportCircuit(clock=clock, open_seconds=_CIRCUIT_OPEN_SECONDS)
        self._blocked: tuple[float, ExternalUnavailableReason] | None = None
        self._active = 0
        self._window = RateWindow(minute_start=now())
        # 호출 수만 센다(토큰 한도는 쓰지 않는다). 하루는 VWorld 기준인 한국 시각 자정에 바뀐다.
        self._limits = RateLimits(
            rpm=_PER_MINUTE,
            tpm=1,
            rpd=max(settings.vworld_auto_daily_limit, 1),
            day_tz=ZoneInfo("Asia/Seoul"),
        )

    async def lookup(self, inp: GeocodeInput, parts: AddrParts) -> FormerSidoAnswer:
        if self._settings.vworld_api_key is None or self._settings.vworld_auto_daily_limit == 0:
            return _unavailable("not_configured")
        if self._blocked is not None:
            until, reason = self._blocked
            if self._clock() < until:
                return _unavailable(reason)
            self._blocked = None
        if self._active >= _MAX_CONCURRENT:
            return _unavailable("busy")
        permit = self._circuit.acquire()
        if permit is None:
            return _unavailable("provider_error")
        admission = admit(self._window, now=self._now(), tokens=0, limits=self._limits)
        self._window = admission.window
        if not admission.admitted:
            self._circuit.release(permit)
            return _unavailable("quota_exceeded" if admission.exhausted else "busy")

        self._active += 1
        try:
            async with asyncio.timeout(self._settings.vworld_auto_timeout_seconds):
                response = await self._client.vworld_geocode(_vworld_input(inp, parts))
        except TimeoutError:
            self._failed(self._circuit.failure(permit), "timeout")
            return _unavailable("timeout")
        except VWorldResponseError as exc:
            # 응답은 왔으므로 회로는 닫아 둔다. 외부 문구는 남기지 않고 코드만 남긴다.
            self._circuit.success(permit)
            blocking = _BLOCKING_CODES.get(exc.provider_code)
            _LOGGER.warning("VWorld가 옛 시도 주소 조회를 거절했습니다: %s", exc.provider_code)
            if blocking is None:
                return _unavailable("provider_error")
            reason = "quota_exceeded" if blocking == "quota_exceeded" else "provider_error"
            self._blocked = (self._clock() + _BLOCK_SECONDS, reason)
            return _unavailable(reason)
        except (ExternalApiError, ValueError) as exc:
            # 예외 문구에는 요청 URL이 들어갈 수 있어 종류만 남긴다.
            self._failed(self._circuit.failure(permit), type(exc).__name__)
            return _unavailable("provider_error")
        except BaseException:
            self._circuit.release(permit)
            raise
        finally:
            self._active -= 1
        self._circuit.success(permit)
        if response is None or not _in_requested_region(response, parts):
            return _NOT_FOUND
        return FormerSidoAnswer(ExternalLookupV2(status="found"), response)

    @staticmethod
    def _failed(opened: bool, reason: str) -> None:
        _LOGGER.warning(
            "VWorld 옛 시도 주소 조회 실패(%s)%s",
            reason,
            f": {_CIRCUIT_OPEN_SECONDS:.0f}초 동안 부르지 않습니다." if opened else "",
        )


def _vworld_input(inp: GeocodeInput, parts: AddrParts) -> GeocodeInput:
    # VWorld는 옛 시도 이름을 새 이름으로 풀어 준다. 시도를 옮긴 군위군만 옛 이름으로 찾지 못한다.
    if parts.former_sido == "경상북도":
        return inp.model_copy(update={"address": modernize_sido(inp.address)})
    return inp


def _in_requested_region(response: GeocodeResponse, parts: AddrParts) -> bool:
    """답이 입력한 시도·시군구 안에 있는가. 이름만 비슷한 다른 지역의 답을 버린다."""
    if response.refined is None:
        return False
    structure = response.refined.structure
    if structure is None or structure.level1 != parts.si:
        return False
    sgg = structure.level2
    if parts.sgg is None:
        return within_former_sido(parts.former_sido, sgg)
    return sgg is not None and (sgg == parts.sgg or sgg.endswith(f" {parts.sgg}"))
