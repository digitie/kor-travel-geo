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
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from kortravelcommon.circuit import TransportCircuit
from kortravelcommon.outbound_rate import RateLimits, RateWindow, admit

from kortravelgeo.core.normalize import AddrParts, within_former_sido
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
        self._circuit = TransportCircuit(clock=clock, open_seconds=_CIRCUIT_OPEN_SECONDS)
        self._blocked: tuple[float, ExternalUnavailableReason] | None = None
        self._active = 0
        self._window = RateWindow(minute_start=now())
        self._remembered: OrderedDict[tuple[str, str, str], tuple[float, FormerSidoAnswer]] = (
            OrderedDict()
        )

    async def lookup(
        self, inp: GeocodeInput, parts: AddrParts, address: str
    ) -> FormerSidoAnswer:
        """``address``(밖으로 보낼 주소)를 VWorld에 묻는다."""
        daily_limit = self._settings.vworld_auto_daily_limit
        if self._settings.vworld_api_key is None or daily_limit == 0:
            return _unavailable("not_configured")
        key = (address, inp.type, inp.crs)
        remembered = self._recall(key)
        if remembered is not None:
            record_former_sido_lookup(remembered.lookup.status, "remembered")
            if remembered.response is None:
                return remembered
            return replace(
                remembered, response=remembered.response.model_copy(update={"input": inp})
            )
        if self._blocked is not None:
            until, reason = self._blocked
            if self._clock() < until:
                return _unavailable(reason, cause="provider_blocked")
            self._blocked = None
        if self._active >= _MAX_CONCURRENT:
            return _unavailable("busy")
        permit = self._circuit.acquire()
        if permit is None:
            return _unavailable("provider_error", cause="circuit_open")
        # 호출 수만 센다(토큰 한도는 쓰지 않는다). 하루는 VWorld 기준인 한국 시각 자정에 바뀐다.
        limits = RateLimits(
            rpm=_PER_MINUTE, tpm=1, rpd=daily_limit, day_tz=ZoneInfo("Asia/Seoul")
        )
        admission = admit(self._window, now=self._now(), tokens=0, limits=limits)
        self._window = admission.window
        if not admission.admitted:
            self._circuit.release(permit)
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
            self._failed(self._circuit.failure(permit), "timeout")
            return _unavailable("timeout")
        except VWorldResponseError as exc:
            if exc.provider_code in _OUTAGE_CODES:
                self._failed(self._circuit.failure(permit), exc.provider_code)
                return _unavailable("provider_error")
            # 응답은 왔으므로 회로는 닫아 둔다. 외부 문구는 남기지 않고 코드만 남긴다.
            self._circuit.success(permit)
            blocking = _BLOCKING_CODES.get(exc.provider_code)
            _LOGGER.warning("VWorld가 옛 시도 주소 조회를 거절했습니다: %s", exc.provider_code)
            if blocking is None:
                return _unavailable("provider_error")
            reason = "quota_exceeded" if blocking == "quota_exceeded" else "provider_error"
            self._blocked = (self._clock() + _BLOCK_SECONDS, reason)
            return _unavailable(
                reason, cause="provider_quota" if reason == "quota_exceeded" else None
            )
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
        answer = _NOT_FOUND
        if response is not None and _in_requested_region(response, parts):
            answer = FormerSidoAnswer(ExternalLookupV2(status="found"), response)
        self._remember(key, answer)
        record_former_sido_lookup(answer.lookup.status, "asked")
        return answer

    def _recall(self, key: tuple[str, str, str]) -> FormerSidoAnswer | None:
        entry = self._remembered.get(key)
        if entry is None:
            return None
        until, answer = entry
        if self._clock() >= until:
            del self._remembered[key]
            return None
        return answer

    def _remember(self, key: tuple[str, str, str], answer: FormerSidoAnswer) -> None:
        self._remembered[key] = (self._clock() + _REMEMBER_SECONDS, answer)
        self._remembered.move_to_end(key)
        if len(self._remembered) > _REMEMBER_MAX:
            self._remembered.popitem(last=False)

    @staticmethod
    def _failed(opened: bool, reason: str) -> None:
        _LOGGER.warning(
            "VWorld 옛 시도 주소 조회 실패(%s)%s",
            reason,
            f": {_CIRCUIT_OPEN_SECONDS:.0f}초 동안 부르지 않습니다." if opened else "",
        )


def _in_requested_region(response: GeocodeResponse, parts: AddrParts) -> bool:
    """답이 입력한 시도·시군구·읍면·리 안에 있는가. 이름만 비슷한 다른 지역의 답을 버린다."""
    if response.refined is None:
        return False
    if not parts.is_road and parts.li is not None and (
        parts.li not in response.refined.text.split()
    ):
        return False
    structure = response.refined.structure
    if structure is None or structure.level1 != parts.si:
        return False
    # 지번 답의 level4L은 읍면이나 법정동, 도로명 답의 level3은 읍면이다. 행정동(level4A)은 같은
    # 시군구의 다른 법정동과 이름이 겹칠 수 있어 보지 않는다. VWorld도 행정동 이름으로는 지번을
    # 찾지 않는다.
    emd = (structure.level3 if parts.is_road else structure.level4L) or ""
    if parts.emd is not None and parts.emd.endswith(("읍", "면")):
        # 면이 읍으로 바뀐 것(문막면 → 문막읍)만 같은 곳으로 본다. 다른 새 이름은 잘못 적은 것과
        # 가를 수 없어 받지 않는다.
        if not emd.endswith(("읍", "면")) or emd[:-1] != parts.emd[:-1]:
            return False
    elif not parts.is_road and emd != parts.emd:
        return False
    sgg = structure.level2
    if parts.sgg is None:
        return within_former_sido(parts.former_sido, sgg)
    return sgg is not None and (sgg == parts.sgg or sgg.endswith(f" {parts.sgg}"))
