from __future__ import annotations

import httpx
import pytest
from pydantic import SecretStr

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
                        "structure": {"level1": "서울특별시", "level2": "강남구"},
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
            await client.geocode(GeocodeInput(address="없는 주소"))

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
            await client.geocode(GeocodeInput(address="없는 주소"))

    assert exc_info.value.code == "E0501"
    assert exc_info.value.message == "juso search API authentication failed"
    assert "E0001" in (exc_info.value.hint or "")


def _vworld_ok() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "response": {
                "status": "OK",
                "result": {"text": "서울특별시", "point": {"x": "127.0", "y": "37.5"}},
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
        return await client.geocode(GeocodeInput(address="서울특별시"))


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
