from __future__ import annotations

from typing import Any, Literal

import httpx
import pytest
from pydantic import SecretStr

from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.core.confidence import JUSO_FALLBACK_CONFIDENCE, VWORLD_FALLBACK_CONFIDENCE
from kortravelgeo.dto.geocode import GeocodeInput
from kortravelgeo.exceptions import ConfigError, ExternalApiError
from kortravelgeo.infra.external_api import ExternalGeocodeClient
from kortravelgeo.settings import Settings


@pytest.mark.asyncio
async def test_external_geocode_client_maps_vworld_response() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["request"] == "getcoord"
        return httpx.Response(
            200,
            json={
                "response": {
                    "status": "OK",
                    "result": {
                        "text": "서울특별시 강남구 테헤란로 152",
                        "point": {"x": "127.036", "y": "37.501"},
                        "structure": {
                            "level1": "서울특별시",
                            "level2": "강남구",
                            "level4L": "테헤란로",
                            "level5": "152",
                        },
                    },
                }
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ExternalGeocodeClient(
            Settings(_env_file=None, vworld_api_key=SecretStr("vworld-key")),
            http_client=http_client,
        )
        response = await client.geocode(GeocodeInput(address="서울특별시 강남구 테헤란로 152"))

    assert response is not None
    assert response.status == "OK"
    assert response.result is not None
    assert response.result.point.x == pytest.approx(127.036)
    assert response.x_extension is not None
    assert response.x_extension.source == "api_vworld"
    assert response.x_extension.confidence == pytest.approx(VWORLD_FALLBACK_CONFIDENCE)


@pytest.mark.asyncio
async def test_external_geocode_client_maps_juso_search_and_coord_response() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if "addrLinkApi" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "results": {
                        "juso": [
                            {
                                "roadAddr": "서울특별시 강남구 테헤란로 152",
                                "siNm": "서울특별시",
                                "sggNm": "강남구",
                                "emdNm": "역삼동",
                                "rn": "테헤란로",
                                "admCd": "1168010100",
                                "rnMgtSn": "116803122001",
                                "udrtYn": "0",
                                "buldMnnm": "152",
                                "buldSlno": "0",
                                "bdMgtSn": "1168010100108250000028924",
                                "zipNo": "06236",
                            }
                        ]
                    }
                },
            )
        assert request.url.params["admCd"] == "1168010100"
        assert request.url.params["rnMgtSn"] == "116803122001"
        assert request.url.params["udrtYn"] == "0"
        assert request.url.params["buldMnnm"] == "152"
        assert request.url.params["buldSlno"] == "0"
        return httpx.Response(
            200,
            json={"results": {"juso": [{"entX": "127.036", "entY": "37.501"}]}},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ExternalGeocodeClient(
            Settings(
                _env_file=None,
                juso_api_key=SecretStr("juso-key"),
                juso_search_url="https://business.juso.go.kr/addrlink/addrLinkApi.do",
                juso_coord_url="https://business.juso.go.kr/addrlink/addrCoordApi.do",
            ),
            http_client=http_client,
        )
        response = await client.geocode(GeocodeInput(address="테헤란로 152"))

    assert response is not None
    assert response.x_extension is not None
    assert response.x_extension.source == "api_juso"
    assert response.x_extension.confidence == pytest.approx(JUSO_FALLBACK_CONFIDENCE)
    assert response.x_extension.bd_mgt_sn == "1168010100108250000028924"
    assert response.x_extension.zip_no == "06236"


@pytest.mark.asyncio
async def test_external_geocode_client_skips_juso_coord_when_code_parts_are_missing() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if "addrLinkApi" not in str(request.url):
            pytest.fail("coord API must not be called without admCd/rnMgtSn code parts")
        return httpx.Response(
            200,
            json={
                "results": {
                    "juso": [
                        {
                            "roadAddr": "서울특별시 강남구 테헤란로 152",
                            "buldMnnm": "152",
                            "buldSlno": "0",
                        }
                    ]
                }
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ExternalGeocodeClient(
            Settings(
                _env_file=None,
                juso_api_key=SecretStr("juso-key"),
                juso_search_url="https://business.juso.go.kr/addrlink/addrLinkApi.do",
                juso_coord_url="https://business.juso.go.kr/addrlink/addrCoordApi.do",
            ),
            http_client=http_client,
        )
        response = await client.geocode(GeocodeInput(address="테헤란로 152"))

    assert response is None


@pytest.mark.asyncio
async def test_external_geocode_client_reports_missing_provider_keys() -> None:
    client = ExternalGeocodeClient(Settings(_env_file=None))

    with pytest.raises(ConfigError) as exc_info:
        await client.geocode(GeocodeInput(address="없는 주소"))

    assert exc_info.value.code == "E0503"
    assert "KTG_VWORLD_API_KEY" in (exc_info.value.hint or "")
    assert "NEXT_PUBLIC_VWORLD_API_KEY" in (exc_info.value.hint or "")


@pytest.mark.asyncio
async def test_external_geocode_client_reports_vworld_auth_error() -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "response": {
                    "status": "ERROR",
                    "error": {
                        "level": "2",
                        "code": "INVALID_KEY",
                        "text": "등록되지 않은 인증키입니다.",
                    },
                }
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ExternalGeocodeClient(
            Settings(_env_file=None, vworld_api_key=SecretStr("bad-key")),
            http_client=http_client,
        )
        with pytest.raises(ExternalApiError) as exc_info:
            await client.geocode(GeocodeInput(address="서울특별시 중구 세종대로 110"))

    assert exc_info.value.code == "E0501"
    assert exc_info.value.message == "VWorld API authentication failed"
    assert "INVALID_KEY" in (exc_info.value.hint or "")


@pytest.mark.asyncio
async def test_external_geocode_client_reports_juso_auth_error() -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "results": {
                    "common": {
                        "errorCode": "E0001",
                        "errorMessage": "승인되지 않은 KEY 입니다.",
                    },
                    "juso": None,
                }
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ExternalGeocodeClient(
            Settings(
                _env_file=None,
                juso_api_key=SecretStr("bad-key"),
                juso_search_url="https://business.juso.go.kr/addrlink/addrLinkApi.do",
            ),
            http_client=http_client,
        )
        with pytest.raises(ExternalApiError) as exc_info:
            await client.geocode(GeocodeInput(address="서울특별시 중구 세종대로 110"))

    assert exc_info.value.code == "E0501"
    assert exc_info.value.message == "juso search API authentication failed"
    assert "E0001" in (exc_info.value.hint or "")


def _vworld_ok() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "response": {
                "status": "OK",
                "refined": {
                    "text": "서울특별시 중구 세종대로 110",
                    "structure": {
                        "level1": "서울특별시",
                        "level2": "중구",
                        "level4L": "세종대로",
                        "level5": "110",
                    },
                },
                "result": {"point": {"x": "127.0", "y": "37.5"}},
            }
        },
    )


async def _geocode_with(handler: object) -> object:
    transport = httpx.MockTransport(handler)  # type: ignore[arg-type]
    async with httpx.AsyncClient(transport=transport) as http_client:
        client = ExternalGeocodeClient(
            Settings(_env_file=None, vworld_api_key=SecretStr("vworld-key")),
            http_client=http_client,
        )
        return await client.geocode(GeocodeInput(address="서울특별시 중구 세종대로 110"))


@pytest.mark.asyncio
async def test_external_api_retries_5xx_and_transport_errors_with_common_backoff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    waits: list[int] = []

    def fake_backoff(attempt: int, **_: object) -> float:
        waits.append(attempt)
        return 0.0

    monkeypatch.setattr("kortravelgeo.infra.external_api.backoff_seconds", fake_backoff)
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ConnectError("boom", request=request)
        if calls == 2:
            return httpx.Response(503)
        return _vworld_ok()

    response = await _geocode_with(handler)

    assert response is not None
    assert calls == 3
    assert waits == [1, 2]


@pytest.mark.asyncio
async def test_external_api_does_not_retry_4xx(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("kortravelgeo.infra.external_api.backoff_seconds", lambda *_, **__: 0.0)
    calls = 0

    async def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(401)

    with pytest.raises(ExternalApiError):
        await _geocode_with(handler)
    assert calls == 1


@pytest.mark.asyncio
async def test_external_api_gives_up_after_three_attempts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("kortravelgeo.infra.external_api.backoff_seconds", lambda *_, **__: 0.0)
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(ExternalApiError):
        await _geocode_with(handler)
    assert calls == 3


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "type_", "sent"),
    [
        (
            "서울 강남구 테헤란로 152 12층 1203호 홍길동 010-1234-5678",
            "road",
            "서울특별시 강남구 테헤란로 152",
        ),
        (
            "강남구 역삼동 737-1번지 101동 203호 (수취인 홍길동)",
            "parcel",
            "강남구 역삼동 737-1",
        ),
        # 읍면동이 없는 번호·장소 이름과 해석할 수 없는 글은 보내지 않는다.
        ("코엑스 123", "parcel", None),
        ("홍길동 010-1234-5678", "parcel", None),
        ("강남구 역삼동 스타벅스", "parcel", None),
    ],
)
async def test_api_fallback_sends_only_address_parts(
    address: str, type_: Literal["road", "parcel"], sent: str | None
) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        seen.append(params.get("address") or params["keyword"])
        return httpx.Response(200, json={"response": {"status": "NOT_FOUND"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ExternalGeocodeClient(
            Settings(
                _env_file=None,
                vworld_api_key=SecretStr("vworld-key"),
                juso_api_key=SecretStr("juso-key"),
            ),
            http_client=http_client,
        )
        assert await client.geocode(GeocodeInput(address=address, type=type_)) is None

    # VWorld와 Juso에 같은 주소를 한 번씩 묻는다.
    assert seen == ([] if sent is None else [sent, sent])


@pytest.mark.asyncio
async def test_http_client_is_created_once_and_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[httpx.AsyncClient] = []
    real = httpx.AsyncClient

    def factory(**kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = httpx.MockTransport(lambda _request: _vworld_ok())
        created.append(real(**kwargs))
        return created[-1]

    monkeypatch.setattr("kortravelgeo.infra.external_api.httpx.AsyncClient", factory)
    address_client = AsyncAddressClient(
        engine=object(),  # type: ignore[arg-type]
        settings=Settings(_env_file=None, vworld_api_key=SecretStr("vworld-key")),
    )
    address_client.prepare_external()
    assert len(created) == 1
    inp = GeocodeInput(address="서울특별시 중구 세종대로 110")
    for _ in range(2):
        assert await address_client._external.geocode(inp) is not None
    assert len(created) == 1
    assert created[0].is_closed is False

    await address_client.close()
    assert created[0].is_closed is True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "level1", "level2", "level4l", "li", "accepted"),
    [
        ("충청북도 충주시 앙성면 용대리 120", "충청북도", "충주시", "앙성면", "용대리", True),
        ("충청북도 충주시 앙성면 용대리 120", "충청북도", "음성군", "삼성면", "용대리", False),
        ("충청북도 충주시 앙성면 용대리 120", "충청북도", "충주시", "앙성면", "본평리", False),
        ("충청북도 충주시 앙성면 용대리 120", "충청북도", "충주시", "삼성면", "용대리", False),
        ("경기도 광주시 역동 120", "경기도", "광주시", "역동", "", True),
        ("경기도 광주시 역동 120", "전남광주통합특별시", "동구", "역동", "", False),
        # 입력에 시도가 없거나 시·구 가운데 하나만 적었으면 적은 것만 비교한다.
        ("수지구 성복동 120", "경기도", "용인시 수지구", "성복동", "", True),
        ("경기도 용인시 성복동 120", "경기도", "용인시 수지구", "성복동", "", True),
        ("경기도 용인시 성복동 120", "경기도", "수원시 장안구", "성복동", "", False),
        # 공급자 자료가 바뀌기 전 이름을 쓰면 같은 곳으로 본다.
        ("강원특별자치도 평창군 봉평면 창동리 120", "강원도", "평창군", "봉평면", "창동리", True),
        ("전남광주통합특별시 순천시 장천동 120", "전라남도", "순천시", "장천동", "", True),
        ("전남광주통합특별시 순천시 장천동 120", "전라남도", "여수시", "장천동", "", False),
        ("대구광역시 군위군 군위읍 동부리 120", "경상북도", "군위군", "군위읍", "동부리", True),
        ("대구광역시 군위군 군위읍 동부리 120", "경상북도", "의성군", "군위읍", "동부리", False),
        ("인천광역시 영종구 운서동 120", "인천광역시", "중구", "운서동", "", True),
        ("인천광역시 중구 운서동 120", "인천광역시", "영종구", "운서동", "", True),
        ("인천광역시 영종구 운서동 120", "인천광역시", "서구", "운서동", "", False),
        ("부산광역시 영종구 운서동 120", "부산광역시", "중구", "운서동", "", False),
        ("경기도 화성시 동탄구 반송동 120", "경기도", "화성시", "반송동", "", True),
        ("경기도 화성시 동탄구 반송동 120", "경기도", "화성시 병점구", "반송동", "", False),
        # 시군구와 읍면·리의 이름이 같아도 시도가 다르면 버린다.
        ("강원특별자치도 고성군 간성읍 상리 120", "경상남도", "고성군", "간성읍", "상리", False),
        # 붙여 적은 시군구.
        ("경기도 수원시장안구 이목동 120", "경기도", "수원시 장안구", "이목동", "", True),
        ("경기도 화성시동탄구 반송동 120", "경기도", "화성시", "반송동", "", True),
        ("경기도 수원시장안구 이목동 120", "경기도", "수원시 권선구", "이목동", "", False),
    ],
)
@pytest.mark.parametrize("provider", ["vworld", "juso"])
async def test_api_fallback_drops_answers_from_another_region(
    provider: str, address: str, level1: str, level2: str, level4l: str, li: str, accepted: bool
) -> None:
    """번지가 같아도 입력과 다른 지역의 답이면 좌표와 법정동코드를 주지 않는다."""
    text = " ".join(part for part in (level1, level2, level4l, li, "120") if part)

    def handler(request: httpx.Request) -> httpx.Response:
        if "addrCoordApi" in str(request.url):
            coord = {"entX": "127.0", "entY": "37.0"}
            return httpx.Response(200, json={"results": {"juso": [coord]}})
        if provider == "juso":
            item = {
                "roadAddr": text,
                "siNm": level1,
                "sggNm": level2,
                "emdNm": level4l,
                "liNm": li,
                "mtYn": "0",
                "lnbrMnnm": "120",
                "lnbrSlno": "0",
                "admCd": "4313032021",
                "rnMgtSn": "431303220001",
                "udrtYn": "0",
                "buldMnnm": "1",
                "buldSlno": "0",
            }
            return httpx.Response(200, json={"results": {"juso": [item]}})
        structure = {
            "level1": level1,
            "level2": level2,
            "level4L": level4l,
            "level4LC": "4313032021101200000",
            "level5": "120",
        }
        response = {
            "status": "OK",
            "refined": {"text": text, "structure": structure},
            "result": {"point": {"x": "127.0", "y": "37.0"}},
        }
        return httpx.Response(200, json={"response": response})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ExternalGeocodeClient(
            Settings(_env_file=None, **{f"{provider}_api_key": SecretStr("test-key")}),
            http_client=http_client,
        )
        response = await client.geocode(GeocodeInput(address=address, type="parcel"))

    assert (response is not None) is accepted


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "changed", "accepted"),
    [
        ("서울특별시 강남구 테헤란로 152", {}, True),
        ("서울특별시 강남구 테헤란로 152", {"buldMnnm": "154"}, False),
        ("서울특별시 강남구 테헤란로 152", {"buldSlno": "1"}, False),
        ("서울특별시 강남구 테헤란로 152", {"rn": "테헤란로1길"}, False),
        ("서울특별시 강남구 테헤란로 152", {"udrtYn": "1"}, False),
        ("서울특별시 강남구 역삼동 737", {}, True),
        ("서울특별시 강남구 역삼동 737", {"lnbrMnnm": "738"}, False),
        ("서울특별시 강남구 역삼동 737", {"lnbrSlno": "2"}, False),
        ("서울특별시 강남구 역삼동 737", {"mtYn": "1"}, False),
    ],
)
async def test_juso_answer_must_have_the_requested_number(
    address: str, changed: dict[str, str], accepted: bool
) -> None:
    item = {
        "roadAddr": "서울특별시 강남구 테헤란로 152",
        "siNm": "서울특별시",
        "sggNm": "강남구",
        "emdNm": "역삼동",
        "rn": "테헤란로",
        "admCd": "1168010100",
        "rnMgtSn": "116803122001",
        "udrtYn": "0",
        "buldMnnm": "152",
        "buldSlno": "0",
        "mtYn": "0",
        "lnbrMnnm": "737",
        "lnbrSlno": "0",
        **changed,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        coord = {"entX": "127.0", "entY": "37.0"}
        found = coord if "addrCoordApi" in str(request.url) else item
        return httpx.Response(200, json={"results": {"juso": [found]}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ExternalGeocodeClient(
            Settings(_env_file=None, juso_api_key=SecretStr("test-key")), http_client=http_client
        )
        kind = "road" if "로 " in address else "parcel"
        response = await client.geocode(GeocodeInput(address=address, type=kind))

    assert (response is not None) is accepted


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "level2", "accepted"),
    [
        ("광주광역시 중앙로 1", "동구", True),
        # 통합된 시도에는 옛 전라남도의 같은 도로명도 있다.
        ("광주광역시 중앙로 1", "순천시", False),
        ("전라남도 중앙로 1", "순천시", True),
        ("전라남도 중앙로 1", "동구", False),
    ],
)
async def test_former_sido_without_sgg_accepts_only_its_own_land(
    address: str, level2: str, accepted: bool
) -> None:
    structure = {
        "level1": "전남광주통합특별시",
        "level2": level2,
        "level4L": "중앙로",
        "level5": "1",
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        response = {
            "status": "OK",
            "refined": {"text": f"전남광주통합특별시 {level2} 중앙로 1", "structure": structure},
            "result": {"point": {"x": "127.0", "y": "35.0"}},
        }
        return httpx.Response(200, json={"response": response})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ExternalGeocodeClient(
            Settings(_env_file=None, vworld_api_key=SecretStr("test-key")), http_client=http_client
        )
        response = await client.geocode(GeocodeInput(address=address, type="road"))

    assert (response is not None) is accepted


@pytest.mark.asyncio
async def test_empty_refined_text_does_not_confirm_the_requested_li() -> None:
    """정제 주소가 비면 입력한 주소로 비교하지 않는다. 그러면 언제나 맞다고 나온다."""

    def handler(_request: httpx.Request) -> httpx.Response:
        structure = {
            "level1": "충청북도",
            "level2": "충주시",
            "level4L": "앙성면",
            "level4LC": "4313032021101200000",
            "level5": "120",
        }
        response = {
            "status": "OK",
            "refined": {"text": "", "structure": structure},
            "result": {"point": {"x": "127.0", "y": "37.0"}},
        }
        return httpx.Response(200, json={"response": response})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = ExternalGeocodeClient(
            Settings(_env_file=None, vworld_api_key=SecretStr("test-key")), http_client=http_client
        )
        address = "충청북도 충주시 앙성면 용대리 120"
        response = await client.geocode(GeocodeInput(address=address, type="parcel"))

    assert response is None
