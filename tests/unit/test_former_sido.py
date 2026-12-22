"""옛 시도 이름 주소: 로컬 이름 변환과 ``fallback='auto'``의 VWorld 조회."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from pydantic import SecretStr

from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.core.geocoder import geocode as core_geocode
from kortravelgeo.core.normalize import modernize_sido, parse_address
from kortravelgeo.core.protocols import AddressLookup, FakeGeocodeRepo
from kortravelgeo.dto.common import Point
from kortravelgeo.dto.geocode import GeocodeInput
from kortravelgeo.dto.v2 import CandidateV2, GeocodeV2Input, GeocodeV2Response
from kortravelgeo.exceptions import ExternalApiError
from kortravelgeo.infra.external_api import ExternalGeocodeClient
from kortravelgeo.infra.former_sido_lookup import FormerSidoLookup
from kortravelgeo.infra.geocode_repo import GeocodeRepository
from kortravelgeo.infra.result_cache import _cacheable
from kortravelgeo.settings import Settings

if TYPE_CHECKING:
    from collections.abc import Callable

_NEW = "전남광주통합특별시"
_KEY = "vworld-test-key"
_OLD_LOT = "전라남도 순천시 낙안면 평촌리 100"


@pytest.mark.parametrize(
    ("address", "si", "sgg", "former"),
    [
        ("강원도 춘천시 신북읍 산천리 100", "강원특별자치도", "춘천시", "강원도"),
        ("전라북도 전주시 완산구 중앙동 1", "전북특별자치도", "전주시 완산구", "전라북도"),
        ("전라남도 순천시 낙안면 평촌리 100", _NEW, "순천시", "전라남도"),
        ("전남 순천시 낙안면 평촌리 100", _NEW, "순천시", "전라남도"),
        ("광주광역시 북구 풍향동 1", _NEW, "북구", "광주광역시"),
        ("광주 북구 풍향동 1", _NEW, "북구", "광주광역시"),
        ("광주시 광산구 송정동 1", _NEW, "광산구", "광주광역시"),
        ("경상북도 군위군 군위읍 동부리 100", "대구광역시", "군위군", "경상북도"),
        # 지금 이름과 그 줄임말은 옛 이름으로 보지 않는다.
        (f"{_NEW} 순천시 낙안면 평촌리 100", _NEW, "순천시", None),
        ("강원 춘천시 신북읍 산천리 100", "강원특별자치도", "춘천시", None),
        ("경상북도 안동시 풍천면 하회리 1", "경상북도", "안동시", None),
        # 경기도 광주시는 시군구다.
        ("경기도 광주시 퇴촌면 광동리 100", "경기도", "광주시", None),
        ("경기 광주시 퇴촌면 광동리 100", "경기도", "광주시", None),
        ("광주시 퇴촌면 광동리 100", None, "광주시", None),
        ("광주시 오포읍 고산리 100", None, "광주시", None),
    ],
)
def test_parse_address_maps_former_sido_to_current_name(
    address: str, si: str | None, sgg: str, former: str | None
) -> None:
    parts = parse_address(address)
    assert (parts.si, parts.sgg, parts.former_sido) == (si, sgg, former)


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("강원도 춘천시 신북읍", "강원특별자치도 춘천시 신북읍"),
        ("전라남도", _NEW),
        ("광주 북구", f"{_NEW} 북구"),
        ("경북 군위군", "대구광역시 군위군"),
        # 어느 광주인지 알 수 없거나 경기도 광주시인 검색어는 그대로 둔다.
        ("광주", "광주"),
        ("광주시 퇴촌면", "광주시 퇴촌면"),
        ("경기도 광주시", "경기도 광주시"),
        ("제주시  애월읍", "제주시  애월읍"),
    ],
)
def test_modernize_sido_changes_only_unambiguous_former_name(query: str, expected: str) -> None:
    assert modernize_sido(query) == expected


def _road(sgg_nm: str) -> AddressLookup:
    return AddressLookup(
        bd_mgt_sn=sgg_nm,
        text=f"{_NEW} {sgg_nm} 중앙로 1",
        address_type="road",
        point=Point(x=127.0, y=35.0),
        si_nm=_NEW,
        sgg_nm=sgg_nm,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "sgg_nm", "status"),
    [
        ("광주광역시 중앙로 1", "순천시", "NOT_FOUND"),
        ("광주광역시 중앙로 1", "동구", "OK"),
        ("광주 중앙로 1", "순천시", "NOT_FOUND"),
        ("전라남도 중앙로 1", "동구", "NOT_FOUND"),
        ("전라남도 중앙로 1", "순천시", "OK"),
        (f"{_NEW} 중앙로 1", "순천시", "OK"),
    ],
)
async def test_former_sido_does_not_match_the_other_merged_province(
    address: str, sgg_nm: str, status: str
) -> None:
    for repo in (
        FakeGeocodeRepo(road_result=_road(sgg_nm)),
        FakeGeocodeRepo(fuzzy_result=[_road(sgg_nm)]),
    ):
        response = await core_geocode(repo, GeocodeInput(address=address))
        assert response.status == status


def _vworld_ok(level1: str = _NEW, level2: str = "순천시") -> httpx.Response:
    """2026-12-22에 확인한 VWorld 지번 응답 모양. 정제 주소는 ``refined``에 온다."""
    return httpx.Response(
        200,
        json={
            "response": {
                "status": "OK",
                "refined": {
                    "text": f"{level1} {level2} 낙안면 평촌리 100",
                    "structure": {
                        "level0": "대한민국",
                        "level1": level1,
                        "level2": level2,
                        "level3": "",
                        "level4L": "낙안면",
                        "level4LC": "1215038029101000000",
                        "level4A": "낙안면",
                        "level4AC": "1215038000",
                        "level5": "100",
                        "detail": "",
                    },
                },
                "result": {"crs": "EPSG:4326", "point": {"x": "127.3406", "y": "34.9026"}},
            }
        },
    )


def _vworld_status(status: str, code: str | None = None) -> httpx.Response:
    body: dict[str, Any] = {"status": status}
    if code is not None:
        body["error"] = {"level": "1", "code": code, "text": "외부 문구"}
    return httpx.Response(200, json={"response": body})


def _settings(**overrides: Any) -> Settings:
    return Settings(
        _env_file=None,
        **{"cache_enabled": False, "vworld_api_key": SecretStr(_KEY), **overrides},
    )


class _Harness:
    """로컬에는 없고 VWorld는 ``handler``가 답하는 client."""

    def __init__(
        self,
        monkeypatch: pytest.MonkeyPatch,
        handler: Callable[[httpx.Request], Any],
        settings: Settings | None = None,
        **lookup_kwargs: Any,
    ) -> None:
        self.requests: list[httpx.Request] = []
        self.fuzzy_calls = 0
        self.local: AddressLookup | None = None
        harness = self

        async def record(request: httpx.Request) -> httpx.Response:
            harness.requests.append(request)
            answer = handler(request)
            return await answer if asyncio.iscoroutine(answer) else answer

        async def local(self: GeocodeRepository, *_: Any, **__: Any) -> AddressLookup | None:
            return harness.local

        async def fuzzy(self: GeocodeRepository, *_: Any, **__: Any) -> list[AddressLookup]:
            harness.fuzzy_calls += 1
            return []

        async def no_region(
            self: AsyncAddressClient, inp: GeocodeV2Input, address: str
        ) -> GeocodeV2Response:
            return GeocodeV2Response(status="NOT_FOUND", input=inp)

        monkeypatch.setattr(GeocodeRepository, "lookup_by_road", local)
        monkeypatch.setattr(GeocodeRepository, "lookup_by_jibun", local)
        monkeypatch.setattr(GeocodeRepository, "fuzzy_roads", fuzzy)
        monkeypatch.setattr(AsyncAddressClient, "_geocode_road_or_region_candidates", no_region)
        settings = settings or _settings()
        self.client = AsyncAddressClient(
            engine=object(),  # type: ignore[arg-type]
            settings=settings,
        )
        self.client._former_sido_lookup = FormerSidoLookup(
            settings,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(record)),
            **lookup_kwargs,
        )


@pytest.mark.asyncio
async def test_former_sido_address_missing_locally_is_answered_by_vworld(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    harness = _Harness(monkeypatch, lambda _request: _vworld_ok())

    response = await harness.client.geocode(query=_OLD_LOT)

    assert response.status == "OK"
    candidate = response.candidates[0]
    assert candidate.source == "vworld"
    assert candidate.match_kind == "parcel"
    assert candidate.confidence == pytest.approx(0.7)
    assert candidate.address is not None
    assert candidate.address.full == f"{_NEW} 순천시 낙안면 평촌리 100"
    assert candidate.region is not None
    assert candidate.region.bjd_cd == "1215038029"
    assert response.external_lookup is not None
    assert response.external_lookup.model_dump() == {
        "provider": "vworld", "status": "found", "reason": None, "retryable": False,
    }
    assert [request.url.params["type"] for request in harness.requests] == ["parcel"]
    assert harness.requests[0].url.params["address"] == _OLD_LOT


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kwargs", "local"),
    [
        ({"query": _OLD_LOT, "fallback": "none"}, False),
        # 지금 이름 주소·번호 없는 주소·행정코드 hint는 auto가 외부에 묻지 않는다.
        ({"query": f"{_NEW} 순천시 낙안면 평촌리 100"}, False),
        ({"query": "경기도 광주시 퇴촌면 광동리 100"}, False),
        ({"query": "전라남도 순천시 낙안면"}, False),
        ({"query": _OLD_LOT, "sig_cd": "12150"}, False),
        # 로컬에서 찾으면 외부에 묻지 않는다.
        ({"query": _OLD_LOT}, True),
    ],
)
async def test_vworld_is_not_called_outside_former_sido_misses(
    monkeypatch: pytest.MonkeyPatch, kwargs: dict[str, Any], local: bool
) -> None:
    harness = _Harness(monkeypatch, lambda _request: _vworld_ok())
    harness.local = _road("순천시") if local else None

    response = await harness.client.geocode(**kwargs)

    assert harness.requests == []
    assert response.external_lookup is None
    assert response.status == ("OK" if local else "NOT_FOUND")


@pytest.mark.asyncio
async def test_vworld_is_asked_before_similar_road_names(monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(monkeypatch, lambda _request: _vworld_status("NOT_FOUND"))

    response = await harness.client.geocode(query="광주광역시 북구 없는로 99999")

    assert response.status == "NOT_FOUND"
    assert response.external_lookup is not None
    assert response.external_lookup.status == "not_found"
    assert harness.requests[0].url.params["type"] == "road"
    assert harness.fuzzy_calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(("level1", "level2"), [("경기도", "광주시"), (_NEW, "여수시")])
async def test_vworld_answer_from_another_region_is_dropped(
    monkeypatch: pytest.MonkeyPatch, level1: str, level2: str
) -> None:
    harness = _Harness(monkeypatch, lambda _request: _vworld_ok(level1, level2))

    response = await harness.client.geocode(query=_OLD_LOT)

    assert response.status == "NOT_FOUND"
    assert response.candidates == ()


@pytest.mark.asyncio
async def test_slow_vworld_does_not_hold_the_request(monkeypatch: pytest.MonkeyPatch) -> None:
    async def slow(_request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(30)
        raise AssertionError("취소되어야 한다")

    harness = _Harness(monkeypatch, slow, _settings(vworld_auto_timeout_seconds=0.05))

    async with asyncio.timeout(5):
        response = await harness.client.geocode(query=_OLD_LOT)

    assert response.status == "NOT_FOUND"
    assert response.external_lookup is not None
    assert response.external_lookup.status == "unavailable"
    assert response.external_lookup.reason == "timeout"
    assert response.external_lookup.retryable is True


@pytest.mark.asyncio
async def test_repeated_failures_open_the_circuit_then_recover(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    clock = [0.0]
    healthy = [False]
    harness = _Harness(
        monkeypatch,
        lambda _request: _vworld_ok() if healthy[0] else httpx.Response(503),
        clock=lambda: clock[0],
    )
    with caplog.at_level(logging.DEBUG):
        for _ in range(5):
            response = await harness.client.geocode(query=_OLD_LOT)
            assert response.external_lookup is not None
            assert response.external_lookup.reason == "provider_error"
    # 재시도하지 않고, 세 번 연속 실패하면 더 부르지 않는다.
    assert len(harness.requests) == 3
    kortravel_logs = [r for r in caplog.records if r.name.startswith("kortravelgeo")]
    assert kortravel_logs
    assert _KEY not in "\n".join(logging.Formatter().format(r) for r in kortravel_logs)

    healthy[0] = True
    clock[0] = 61.0
    assert (await harness.client.geocode(query=_OLD_LOT)).status == "OK"


@pytest.mark.asyncio
async def test_provider_quota_error_stops_calls_for_a_while(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [0.0]
    harness = _Harness(
        monkeypatch,
        lambda _request: _vworld_status("ERROR", "OVER_REQUEST_LIMIT"),
        clock=lambda: clock[0],
    )
    for _ in range(3):
        response = await harness.client.geocode(query=_OLD_LOT)
        assert response.external_lookup is not None
        assert response.external_lookup.reason == "quota_exceeded"
    assert len(harness.requests) == 1
    clock[0] = 601.0
    await harness.client.geocode(query=_OLD_LOT)
    assert len(harness.requests) == 2


@pytest.mark.asyncio
async def test_own_daily_limit_resets_at_korean_midnight(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [datetime(2026, 12, 22, 14, 0, tzinfo=UTC)]  # 한국 23시
    harness = _Harness(
        monkeypatch,
        lambda _request: _vworld_ok(),
        _settings(vworld_auto_daily_limit=2),
        now=lambda: now[0],
    )
    statuses = [(await harness.client.geocode(query=_OLD_LOT)).external_lookup for _ in range(3)]
    assert [item.status for item in statuses if item] == ["found", "found", "unavailable"]
    assert statuses[-1] is not None
    assert statuses[-1].reason == "quota_exceeded"
    now[0] += timedelta(hours=1, minutes=1)
    assert (await harness.client.geocode(query=_OLD_LOT)).status == "OK"


@pytest.mark.asyncio
@pytest.mark.parametrize("overrides", [{"vworld_api_key": None}, {"vworld_auto_daily_limit": 0}])
async def test_auto_without_key_still_answers(
    monkeypatch: pytest.MonkeyPatch, overrides: dict[str, Any]
) -> None:
    harness = _Harness(monkeypatch, lambda _request: _vworld_ok(), _settings(**overrides))

    response = await harness.client.geocode(query=_OLD_LOT)

    assert response.status == "NOT_FOUND"
    assert response.external_lookup is not None
    assert response.external_lookup.reason == "not_configured"
    assert response.external_lookup.retryable is False
    assert harness.requests == []


@pytest.mark.asyncio
async def test_gunwi_is_sent_with_its_current_sido(monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(monkeypatch, lambda _request: _vworld_ok("대구광역시", "군위군"))

    response = await harness.client.geocode(query="경상북도 군위군 군위읍 동부리 100")

    assert response.status == "OK"
    assert harness.requests[0].url.params["address"] == "대구광역시 군위군 군위읍 동부리 100"


def test_external_lookup_answers_are_never_cached() -> None:
    inp = GeocodeV2Input(query=_OLD_LOT)
    payload = GeocodeV2Response(
        status="OK", input=inp, candidates=(CandidateV2(confidence=0.9, match_kind="region"),)
    ).model_dump(mode="json")
    assert _cacheable(payload) is True
    assert _cacheable({**payload, "external_lookup": {"status": "unavailable"}}) is False
    assert _cacheable({**payload, "external_lookup": {"status": "found"}}) is False


@pytest.mark.asyncio
async def test_external_api_error_does_not_carry_the_key() -> None:
    transport = httpx.MockTransport(lambda _request: httpx.Response(403))
    async with httpx.AsyncClient(transport=transport) as http_client:
        client = ExternalGeocodeClient(_settings(), http_client=http_client)
        with pytest.raises(ExternalApiError) as exc_info:
            await client.geocode(GeocodeInput(address=_OLD_LOT))
    formatted = logging.Formatter().formatException(
        (type(exc_info.value), exc_info.value, exc_info.value.__traceback__)
    )
    assert _KEY not in formatted
    assert "HTTP 403" in formatted
