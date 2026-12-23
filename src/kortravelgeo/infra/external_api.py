"""로컬에서 찾지 못한 주소를 외부 주소 API에 묻는 adapter.

입력 원문은 보내지 않는다. 파싱한 행정구역·도로명·번호만으로 만든 주소를 보낸다.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import httpx
from kortravelcommon.backoff import backoff_seconds
from pydantic import SecretStr

from kortravelgeo.core.address import address_code_set_from_mapping
from kortravelgeo.core.confidence import external_geocode_confidence
from kortravelgeo.core.former_dongs import Region, is_same_legal_dong, is_same_road_area
from kortravelgeo.core.normalize import (
    AddrParts,
    compact,
    current_sido,
    joined_road_name,
    within_former_sido,
)
from kortravelgeo.dto.address import AddressStructure, RefinedAddress
from kortravelgeo.dto.common import Point, ServiceMeta
from kortravelgeo.dto.geocode import GeocodeExtension, GeocodeInput, GeocodeResponse, GeocodeResult
from kortravelgeo.exceptions import ConfigError, ExternalApiError
from kortravelgeo.infra.metrics import record_external_api_call
from kortravelgeo.infra.ops_calllog import call_log_client_kwargs
from kortravelgeo.infra.provider_keys import unreadable_provider_keys_error
from kortravelgeo.settings import Settings

# 시도 3회. 재시도 사이 대기는 Common `backoff_seconds`(0.2초부터 두 배, 상한 2초, equal jitter).
_MAX_ATTEMPTS = 3
_RETRY_BASE_SECONDS = 0.2
_RETRY_CAP_SECONDS = 2.0


class VWorldResponseError(ExternalApiError):
    """VWorld가 오류 상태로 답했다. ``provider_code``는 VWorld 오류 코드다."""

    def __init__(self, message: str, *, provider_code: str, hint: str | None = None) -> None:
        super().__init__(message, hint=hint)
        self.provider_code = provider_code


def _retryable(exc: httpx.HTTPError) -> bool:
    """시간 초과·전송 오류·5xx만 다시 시도한다. 4xx(키·입력 오류)는 즉시 실패한다."""
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code >= 500
    return isinstance(exc, (httpx.TimeoutException, httpx.TransportError))


class ExternalGeocodeClient:
    """승인된 주소 API 호출. 공급자마다 HTTP client 하나를 만들어 계속 쓴다.

    HTTP client를 만들면 인증서 묶음을 읽느라 이벤트 루프가 멈춘다(운영에서 80~230ms). 그래서
    기동할 때 ``prepare``로 미리 만들고, 만들지 않았으면 첫 호출이 만든다.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        #: 저장한 값을 읽지 못해 비워 둔 키 이름(``provider_keys.ProviderKeyStore.withheld``).
        self.withheld: frozenset[str] = frozenset()
        self._http_client = http_client
        self._http_clients: dict[str, httpx.AsyncClient] = {}

    def prepare(self) -> None:
        """공급자의 HTTP client를 미리 만든다. 호출 로그 싱크를 건 뒤에 부른다.

        키는 나중에 관리 화면에서 넣을 수도 있으므로 지금 키가 있는지는 보지 않는다.
        """
        self._http(_provider_from_url(self.settings.vworld_url))
        self._http(_provider_from_url(self.settings.juso_search_url))

    async def aclose(self) -> None:
        clients = list(self._http_clients.values())
        self._http_clients.clear()
        for client in clients:
            await client.aclose()

    def _http(self, provider: str) -> httpx.AsyncClient:
        if self._http_client is not None:
            return self._http_client
        client = self._http_clients.get(provider)
        if client is None:
            client = httpx.AsyncClient(timeout=5.0, **call_log_client_kwargs(provider))
            self._http_clients[provider] = client
        return client

    def require_provider(self) -> None:
        """공급자 키가 하나도 없으면 ``ConfigError``다."""
        if self.settings.vworld_api_key is None and self.settings.juso_api_key is None:
            if self.withheld - {"epost_api_key"}:
                raise unreadable_provider_keys_error()
            msg = "external API fallback is enabled but no provider API key is configured"
            raise ConfigError(
                msg,
                hint=(
                    "Save a VWorld or Juso key in the admin settings page, or set "
                    "KTG_VWORLD_API_KEY or KTG_JUSO_API_KEY, for fallback='api'. "
                    "NEXT_PUBLIC_VWORLD_API_KEY is only for the UI map."
                ),
            )

    async def geocode(
        self, inp: GeocodeInput, parts: AddrParts, address: str
    ) -> GeocodeResponse | None:
        """승인된 공급자에 차례로 묻는다. ``address``는 ``provider_address``가 만든 주소다.

        호출자는 먼저 ``GeocodeRepository.count_named_areas``로 실제로 있는 행정구역인지 본다.
        """
        self.require_provider()
        # VWorld는 주소 종류를 정해 묻는다. 종류와 다른 주소는 찾지 못하므로 묻지 않는다.
        if self.settings.vworld_api_key is not None and parts.is_road == (inp.type == "road"):
            response = await self.vworld_geocode(inp, parts, address)
            if response is not None:
                return response
        if self.settings.juso_api_key is not None:
            return await self._juso_coord_geocode(inp, parts, address)
        return None

    async def vworld_geocode(
        self,
        inp: GeocodeInput,
        parts: AddrParts,
        address: str,
        *,
        max_attempts: int = _MAX_ATTEMPTS,
    ) -> GeocodeResponse | None:
        """VWorld 주소 좌표 조회 한 건. 찾지 못하면 None이다. VWorld 키가 있어야 한다.

        ``address``는 ``provider_address``가 만든, 밖으로 보낼 주소다.
        """
        assert self.settings.vworld_api_key is not None
        payload = await self._get_json(
            self.settings.vworld_url,
            params={
                "service": "address",
                "request": "getcoord",
                "version": "2.0",
                "crs": inp.crs,
                "address": address,
                "type": "road" if inp.type == "road" else "parcel",
                "format": "json",
                "errorformat": "json",
                "key": self.settings.vworld_api_key.get_secret_value(),
            },
            max_attempts=max_attempts,
        )
        _raise_for_vworld_error(payload)
        return _vworld_response(inp, parts, address, payload)

    async def _juso_coord_geocode(
        self, inp: GeocodeInput, parts: AddrParts, address: str
    ) -> GeocodeResponse | None:
        # 검색과 좌표 조회 사이에 키가 바뀌어도 한 조회는 같은 키를 쓴다.
        search_key = self.settings.juso_api_key
        assert search_key is not None
        coord_key = self.settings.juso_coord_api_key or search_key
        search_payload = await self._get_json(
            self.settings.juso_search_url,
            params={
                "confmKey": search_key.get_secret_value(),
                "currentPage": 1,
                "countPerPage": 1,
                "keyword": address,
                "resultType": "json",
            },
        )
        _raise_for_juso_error(search_payload, provider="juso search")
        item = _first_juso_item(search_payload)
        if item is None or not _is_requested_juso_number(parts, item) or not _is_requested_region(
            parts,
            si=_str_or_none(item.get("siNm")),
            sgg=_str_or_none(item.get("sggNm")),
            emd=_str_or_none(item.get("emdNm")),
            li=_str_or_none(item.get("liNm")),
        ):
            return None
        try:
            codes = address_code_set_from_mapping(item)
        except ValueError:
            return None
        if codes.legal_dong_code is None or codes.road_name_address_code is None:
            return None
        road_address = codes.road_name_address_code
        coord_payload = await self._get_json(
            self.settings.juso_coord_url,
            params={
                "confmKey": coord_key.get_secret_value(),
                "admCd": codes.legal_dong_code.code,
                "rnMgtSn": road_address.road_name_code.code,
                "udrtYn": road_address.underground_flag,
                "buldMnnm": str(road_address.building_main_number),
                "buldSlno": str(road_address.building_sub_number),
                "resultType": "json",
            },
        )
        _raise_for_juso_error(coord_payload, provider="juso coord")
        coord_item = _first_juso_item(coord_payload)
        if coord_item is None:
            return None
        return _juso_response(inp, address, item, coord_item)

    async def _get_json(
        self, url: str, *, params: Mapping[str, Any], max_attempts: int = _MAX_ATTEMPTS
    ) -> dict[str, Any]:
        provider = _provider_from_url(url)

        async def fetch(client: httpx.AsyncClient) -> dict[str, Any]:
            for attempt in range(1, max_attempts + 1):
                try:
                    response = await client.get(url, params=params)
                    response.raise_for_status()
                except httpx.HTTPError as exc:
                    if attempt == max_attempts or not _retryable(exc):
                        raise
                    await asyncio.sleep(
                        backoff_seconds(
                            attempt,
                            base_seconds=_RETRY_BASE_SECONDS,
                            cap_seconds=_RETRY_CAP_SECONDS,
                        )
                    )
                    continue
                data = response.json()
                if not isinstance(data, dict):
                    msg = f"external API returned non-object JSON: {url}"
                    raise ExternalApiError(msg)
                record_external_api_call(provider, "success")
                return data
            msg = f"external API retry loop did not return: {url}"
            raise ExternalApiError(msg)

        try:
            return await fetch(self._http(provider))
        except httpx.HTTPError as exc:
            record_external_api_call(provider, "failure")
            # httpx 예외 문구에는 키가 든 요청 URL이 들어 있어 원인 예외를 잇지 않는다.
            reason = (
                f"HTTP {exc.response.status_code}"
                if isinstance(exc, httpx.HTTPStatusError)
                else type(exc).__name__
            )
            msg = f"external API request failed ({reason}): {url}"
            raise ExternalApiError(msg) from None


def _provider_from_url(url: str) -> str:
    lowered = url.lower()
    if "vworld" in lowered:
        return "vworld"
    if "juso" in lowered:
        return "juso"
    if "epost" in lowered:
        return "epost"
    return "unknown"


def _vworld_response(
    inp: GeocodeInput, parts: AddrParts, address: str, payload: Mapping[str, Any]
) -> GeocodeResponse | None:
    response = _mapping(payload.get("response"))
    if str(response.get("status", "")).upper() != "OK":
        return None
    result = response.get("result")
    if isinstance(result, list):
        result = result[0] if result else None
    result_map = _mapping(result)
    point = _point(_mapping(result_map.get("point")))
    if point is None:
        return None
    # 정제된 주소는 응답 바로 아래 ``refined``에 있다(result 안에는 좌표만 있다).
    refined = _mapping(response.get("refined")) or result_map
    answered = str(refined.get("text") or "")
    raw_structure = _mapping(refined.get("structure"))
    received = _structure(raw_structure)
    if not _is_requested_number(parts, received) or not _is_requested_region(
        parts,
        si=received.level1,
        sgg=received.level2,
        # 지번 답의 level4L은 읍면이나 법정동, 도로명 답의 level3은 읍면이다. 행정동(level4A)은 같은
        # 시군구의 다른 법정동과 이름이 겹칠 수 있어 보지 않는다. VWorld도 행정동 이름으로는 지번을
        # 찾지 않는다.
        emd=received.level3 if parts.is_road else received.level4L,
        # 리 이름은 구조에 없고 정제 주소에만 있다. 정제 주소가 비면 리를 확인하지 못한 것이다.
        li=next((token for token in answered.split() if token.endswith("리")), None),
    ):
        return None
    structure = _vworld_structure(raw_structure)
    return GeocodeResponse(
        service=_service(inp),
        status="OK",
        input=inp,
        refined=RefinedAddress(text=answered or address, structure=structure),
        result=GeocodeResult(crs=inp.crs, point=point),
        x_extension=GeocodeExtension(
            source="api_vworld",
            confidence=external_geocode_confidence("api_vworld"),
        ),
    )


def _is_requested_number(parts: AddrParts, structure: AddressStructure) -> bool:
    """답이 물어본 그 번지·건물번호인가.

    VWorld는 모르는 번호를 같은 길의 다른 번호로 답할 때가 있다("경열로 지하 87" → "경열로 1").
    지번은 필지 고유번호로 산 여부·본번·부번을 함께 본다(11번째 자리가 2면 산).
    """
    if parts.is_road:
        number = f"{parts.mnnm}-{parts.slno}" if parts.slno else str(parts.mnnm)
        return structure.level5 == number and compact(structure.level4L) == compact(
            joined_road_name(parts)
        )
    lot = f"{'2' if parts.mt else '1'}{parts.mnnm:04d}{parts.slno:04d}"
    code = structure.level4LC or ""
    return len(code) == 19 and code[10:] == lot


def _is_requested_juso_number(parts: AddrParts, item: Mapping[str, Any]) -> bool:
    """Juso 답이 물어본 그 번지·건물번호인가. 검색어와 가장 비슷한 다른 주소가 올 수 있다."""
    if parts.is_road:
        names = ("udrtYn", "buldMnnm", "buldSlno")
        flag = parts.buld_se_cd
        if compact(_str_or_none(item.get("rn"))) != compact(joined_road_name(parts)):
            return False
    else:
        names = ("mtYn", "lnbrMnnm", "lnbrSlno")
        flag = parts.mntn_yn
    received = [str(item.get(name) or "0") for name in names]
    return received == [flag, str(parts.mnnm), str(parts.slno)]


def _is_requested_region(
    parts: AddrParts, *, si: str | None, sgg: str | None, emd: str | None, li: str | None
) -> bool:
    """답이 입력한 시도·시군구·읍면·리 안에 있는가. 이름만 비슷한 다른 지역의 답을 버린다.

    입력에 없는 단계는 비교하지 않는다. 입력과 공급자 자료 어느 쪽이 옛 이름을 써도 같은 곳으로
    본다(``core.former_dongs``).
    """
    if parts.sgg is None and not within_former_sido(parts.former_sido, sgg):
        return False
    answered = Region(current_sido(si, sgg), sgg, emd or None, li or None)
    if parts.is_road:
        # 도로명 주소의 "…동"은 주소 요소가 아니므로 읍·면만 비교한다.
        return is_same_road_area(
            Region(parts.si, parts.sgg, _eup_myeon(parts.emd), None),
            answered._replace(emd=_eup_myeon(emd), li=None),
        )
    return is_same_legal_dong(Region(parts.si, parts.sgg, parts.emd, parts.li), answered)


def _eup_myeon(name: str | None) -> str | None:
    return name if name is not None and name.endswith(("읍", "면")) else None


def _raise_for_vworld_error(payload: Mapping[str, Any]) -> None:
    response = _mapping(payload.get("response"))
    if str(response.get("status", "")).upper() != "ERROR":
        return
    error = _mapping(response.get("error"))
    code = str(error.get("code") or "UNKNOWN")
    text = str(error.get("text") or "VWorld API request failed")
    if code.upper() in {"INVALID_KEY", "INVALIDKEY", "AUTH_ERROR"}:
        msg = "VWorld API authentication failed"
        raise VWorldResponseError(msg, provider_code=code.upper(), hint=f"{code}: {text}")
    msg = "VWorld API returned an error"
    raise VWorldResponseError(msg, provider_code=code.upper(), hint=f"{code}: {text}")


def _raise_for_juso_error(payload: Mapping[str, Any], *, provider: str) -> None:
    common = _mapping(_mapping(payload.get("results")).get("common"))
    code = str(common.get("errorCode") or "0")
    if code in {"0", "00"}:
        return
    message = str(common.get("errorMessage") or "Juso API request failed")
    if code in {"E0001", "E0005"} or "KEY" in message.upper():
        msg = f"{provider} API authentication failed"
        raise ExternalApiError(msg, hint=f"{code}: {message}")
    msg = f"{provider} API returned an error"
    raise ExternalApiError(msg, hint=f"{code}: {message}")


def _juso_response(
    inp: GeocodeInput,
    address: str,
    search_item: Mapping[str, Any],
    coord_item: Mapping[str, Any],
) -> GeocodeResponse | None:
    point = _point_from_keys(coord_item, x_keys=("entX", "x", "X"), y_keys=("entY", "y", "Y"))
    if point is None:
        return None
    text = str(search_item.get("roadAddr") or search_item.get("jibunAddr") or address)
    return GeocodeResponse(
        service=_service(inp),
        status="OK",
        input=inp,
        refined=RefinedAddress(
            text=text,
            structure=AddressStructure(
                level4AC=_str_or_none(search_item.get("admCd")),
                level5=_str_or_none(search_item.get("rn")),
                detail=_str_or_none(search_item.get("buldMnnm")),
            ),
        ),
        result=GeocodeResult(crs="EPSG:4326", point=point),
        x_extension=GeocodeExtension(
            source="api_juso",
            confidence=external_geocode_confidence("api_juso"),
            bd_mgt_sn=_str_or_none(search_item.get("bdMgtSn")),
            rncode_full=_str_or_none(search_item.get("rnMgtSn")),
            zip_no=_str_or_none(search_item.get("zipNo")),
            zip_source="building_bsi_zon_no" if search_item.get("zipNo") else None,
            buld_nm=_str_or_none(search_item.get("bdNm")),
        ),
    )


def _service(_inp: GeocodeInput) -> ServiceMeta:
    return ServiceMeta(
        name="kor-travel-geo",
        operation="geocode",
        time=datetime.now(UTC).isoformat(),
    )


def _first_juso_item(payload: Mapping[str, Any]) -> Mapping[str, Any] | None:
    results = _mapping(payload.get("results"))
    items = results.get("juso")
    if not isinstance(items, list) or not items:
        return None
    first = items[0]
    return first if isinstance(first, Mapping) else None


def _point(raw: Mapping[str, Any]) -> Point | None:
    return _point_from_keys(raw, x_keys=("x", "X"), y_keys=("y", "Y"))


def _point_from_keys(
    raw: Mapping[str, Any],
    *,
    x_keys: tuple[str, ...],
    y_keys: tuple[str, ...],
) -> Point | None:
    x = next((raw[key] for key in x_keys if raw.get(key) not in (None, "")), None)
    y = next((raw[key] for key in y_keys if raw.get(key) not in (None, "")), None)
    if x is None or y is None:
        return None
    return Point(x=float(x), y=float(y))


def _structure(raw: Mapping[str, Any]) -> AddressStructure:
    return AddressStructure(
        level1=_str_or_none(raw.get("level1")),
        level2=_str_or_none(raw.get("level2")),
        level3=_str_or_none(raw.get("level3")),
        level4L=_str_or_none(raw.get("level4L")),
        level4LC=_str_or_none(raw.get("level4LC")),
        level4A=_str_or_none(raw.get("level4A")),
        level4AC=_str_or_none(raw.get("level4AC")),
        level5=_str_or_none(raw.get("level5")),
        detail=_str_or_none(raw.get("detail")),
    )


def _vworld_structure(raw: Mapping[str, Any]) -> AddressStructure:
    structure = _structure(raw)
    # 지번 답의 level4LC는 필지 고유번호 19자리다. 앞 10자리가 법정동코드다.
    code = structure.level4LC
    if code is None or len(code) <= 10:
        return structure
    return structure.model_copy(update={"level4LC": code[:10]})


def _mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _str_or_none(value: object) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, SecretStr):
        return value.get_secret_value()
    return str(value)
