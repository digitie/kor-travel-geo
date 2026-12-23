from __future__ import annotations

from typing import TYPE_CHECKING, Any

import httpx
import pytest

from kortravelgeo.api.app import create_app
from kortravelgeo.api.deps import get_client
from kortravelgeo.api.public_api_key import require_public_api_key
from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.core.confidence import SPPN_GRID_CONFIDENCE
from kortravelgeo.core.protocols import AddressLookup
from kortravelgeo.core.v2 import (
    geocode_v2_from_geometry_lookups,
    geocode_v2_from_v1,
    merge_geocode_v2_responses,
    reverse_v2_from_v1,
    search_v2_from_v1,
)
from kortravelgeo.dto.address import AddressStructure, RefinedAddress
from kortravelgeo.dto.common import Point, ServiceMeta
from kortravelgeo.dto.geocode import (
    GeocodeExtension,
    GeocodeInput,
    GeocodeResponse,
    GeocodeResult,
    SppnMakareaContext,
)
from kortravelgeo.dto.reverse import (
    ReverseExtension,
    ReverseInput,
    ReverseResponse,
    ReverseResultItem,
)
from kortravelgeo.dto.search import SearchInput, SearchResponse, SearchResultItem
from kortravelgeo.dto.v2 import (
    AddressV2,
    BBoxV2,
    CandidateV2,
    GeocodeV2Input,
    GeocodeV2Response,
    GeometryV2,
    PointV2,
    RegionsWithinRadiusInput,
    RegionsWithinRadiusResponse,
    RegionWithinRadiusItem,
    ReverseV2Input,
    SearchV2Input,
    SearchV2Response,
)
from kortravelgeo.exceptions import GeometryTimeoutError, InvalidAddressError
from kortravelgeo.settings import Settings

if TYPE_CHECKING:
    from kortravelgeo.core.normalize import AddrParts


def _v1_geocode_response(inp: GeocodeInput) -> GeocodeResponse:
    return GeocodeResponse(
        service=ServiceMeta(name="kor-travel-geo", operation="geocode"),
        status="OK",
        input=inp,
        refined=RefinedAddress(
            text="서울특별시 강남구 테헤란로 152",
            structure=AddressStructure(
                level1="서울특별시",
                level2="강남구",
                level4L="역삼동",
                level4LC="1168010100",
                level5="테헤란로",
            ),
        ),
        result=GeocodeResult(point=Point(x=127.036, y=37.501)),
        x_extension=GeocodeExtension(
            source="local",
            confidence=0.97,
            bd_mgt_sn="1168010100108250000028924",
            rncode_full="116803122001",
            bjd_cd="1168010100",
            zip_no="06236",
            zip_source="building_bsi_zon_no",
        ),
    )


@pytest.mark.asyncio
async def test_async_client_geocode_wraps_internal_v1_geocode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        return _v1_geocode_response(GeocodeInput(address=address))

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(query="서울특별시 강남구 테헤란로 152", sig_cd="11680")

    assert response.status == "OK"
    assert response.region_hint_applied is not None
    assert response.candidates[0].source == "local"
    assert response.candidates[0].address is not None
    assert response.candidates[0].address.road_name_code == "116803122001"
    assert response.candidates[0].region is not None
    assert response.candidates[0].region.sig_cd == "11680"


@pytest.mark.asyncio
async def test_async_client_geocode_can_add_geometry_without_replacing_point(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.core.protocols import GeometryLookup
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        return _v1_geocode_response(GeocodeInput(address=address))

    async def fake_building_geometry(self: GeometryRepository, **kwargs: Any) -> GeometryLookup:
        assert kwargs["bd_mgt_sn"] == "1168010100108250000028924"
        assert kwargs["rncode_full"] == "116803122001"
        return GeometryLookup(
            kind="building",
            geometry=GeometryV2(
                kind="building",
                source_table="tl_spbd_buld_polygon",
                geojson={
                    "type": "MultiPolygon",
                    "coordinates": [[[[127.0, 37.0], [127.1, 37.0], [127.1, 37.1], [127.0, 37.0]]]],
                },
            ),
            bbox=BBoxV2(min_lon=127.0, min_lat=37.0, max_lon=127.1, max_lat=37.1),
        )

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(GeometryRepository, "building_geometry", fake_building_geometry)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(
        query="서울특별시 강남구 테헤란로 152",
        include_geometry=True,
    )

    candidate = response.candidates[0]
    assert candidate.point == PointV2(lon=127.036, lat=37.501)
    assert candidate.geometry is not None
    assert candidate.geometry.kind == "building"
    assert candidate.bbox is not None


@pytest.mark.asyncio
async def test_async_client_geocode_promotes_region_only_input_to_candidates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.core.protocols import AddressLookup, SearchLookup
    from kortravelgeo.infra.geometry_repo import GeometryRepository
    from kortravelgeo.infra.search_repo import SearchRepository

    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        raise InvalidAddressError("address number could not be parsed")

    async def fake_road_geometries(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        return []

    async def fake_search(
        self: SearchRepository, query: str, *, search_type: str, **_: Any
    ) -> tuple[list[SearchLookup], int]:
        assert (query, search_type) == ("수지구", "district")
        lookup = AddressLookup(
            bd_mgt_sn="region:41465",
            text="경기도 용인시 수지구",
            address_type="road",
            point=Point(x=127.0887, y=37.3328),
            si_nm="경기도",
            sgg_nm="용인시 수지구",
            bjd_cd="41465",
        )
        return [SearchLookup(type="district", title=lookup.text, lookup=lookup, score=0.95)], 1

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(SearchRepository, "search", fake_search)
    monkeypatch.setattr(GeometryRepository, "road_geometries", fake_road_geometries)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(road_address="수지구")

    assert response.status == "OK"
    assert response.candidates[0].match_kind == "region"
    assert response.candidates[0].region is not None
    assert response.candidates[0].region.sig_cd == "41465"


@pytest.mark.asyncio
async def test_async_client_geocode_promotes_road_name_only_to_line_geometry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.core.protocols import GeometryLookup
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        raise InvalidAddressError("address number could not be parsed")

    async def fake_road_geometries(
        self: GeometryRepository,
        query: str,
        **_: Any,
    ) -> list[GeometryLookup]:
        assert query == "성복1로"
        return [
            GeometryLookup(
                kind="road",
                title="경기도 용인시 수지구 성복1로",
                road_name="성복1로",
                rncode_full="414653205009",
                sig_cd="41465",
                sido="경기도",
                sigungu="용인시 수지구",
                point=Point(x=127.0743, y=37.3134),
                score=1.0,
                geometry=GeometryV2(
                    kind="road",
                    source_table="tl_sprd_manage",
                    geojson={
                        "type": "MultiLineString",
                        "coordinates": [[[127.07, 37.31], [127.08, 37.32]]],
                    },
                ),
                bbox=BBoxV2(min_lon=127.07, min_lat=37.31, max_lon=127.08, max_lat=37.32),
            )
        ]

    async def fail_search(self: AsyncAddressClient, **_: Any) -> SearchV2Response:
        raise AssertionError("road geometry candidates should be tried before district search")

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(AsyncAddressClient, "search", fail_search)
    monkeypatch.setattr(GeometryRepository, "road_geometries", fake_road_geometries)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(road_address="성복1로", include_geometry=True)

    candidate = response.candidates[0]
    assert candidate.point == PointV2(lon=127.0743, lat=37.3134)
    assert candidate.geometry is not None
    assert candidate.geometry.kind == "road"
    assert candidate.address is not None
    assert candidate.address.road_name == "성복1로"


@pytest.mark.asyncio
async def test_async_client_geocode_merges_local_primary_and_supplemental_candidates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.core.protocols import GeometryLookup
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        assert address == "테헤란로"
        return _v1_geocode_response(GeocodeInput(address=address))

    async def fake_road_geometries(
        self: GeometryRepository,
        query: str,
        **kwargs: Any,
    ) -> list[GeometryLookup]:
        assert query == "테헤란로"
        assert kwargs["limit"] == 3
        return [
            GeometryLookup(
                kind="building",
                title="서울특별시 강남구 테헤란로 152",
                rncode_full="116803122001",
                bd_mgt_sn="1168010100108250000028924",
                point=Point(x=127.036, y=37.501),
                geometry=GeometryV2(
                    kind="building",
                    source_table="tl_spbd_buld_polygon",
                    geojson={"type": "MultiPolygon", "coordinates": []},
                ),
            ),
            GeometryLookup(
                kind="road",
                title="서울특별시 강남구 테헤란로",
                road_name="테헤란로",
                rncode_full="116803122000",
                sig_cd="11680",
                point=Point(x=127.04, y=37.5),
                score=0.91,
                geometry=GeometryV2(
                    kind="road",
                    source_table="tl_sprd_manage",
                    geojson={"type": "MultiLineString", "coordinates": []},
                ),
            ),
        ]

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(GeometryRepository, "road_geometries", fake_road_geometries)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(query="테헤란로", limit=3)

    assert response.status == "OK"
    assert [candidate.match_kind for candidate in response.candidates] == ["road", "road"]
    assert response.candidates[0].address is not None
    assert response.candidates[0].address.full == "서울특별시 강남구 테헤란로 152"
    assert response.candidates[1].address is not None
    assert response.candidates[1].address.road_name == "테헤란로"
    assert response.candidates[1].metadata["rncode_full"] == "116803122000"


def test_merge_geocode_v2_responses_dedupes_same_building_across_differing_match_kind() -> None:
    # Regression guard for the reverse-geocode dedupe fix (T-176 follow-up, road-address
    # display): dedupe_candidates() gained an opt-in split_building_by_match_kind flag so
    # reverse's legitimate road+parcel-same-building pair survives dedup. Forward-geocode
    # merge must NOT opt in — _geocode_match_kind() returns "keyword" whenever
    # GeocodeV2Input.keyword is set regardless of the actual lookup surface, so a primary
    # candidate (match_kind="keyword") and a supplemental candidate (match_kind="road") for
    # the SAME building must still collapse to one, or a duplicate leaks into the response.
    inp = GeocodeV2Input(keyword="테헤란로", road_address="테헤란로 152", limit=10)
    same_building = AddressV2(type="road", full="서울특별시 강남구 테헤란로 152")
    primary = GeocodeV2Response(
        status="OK",
        input=inp,
        candidates=(
            CandidateV2(
                confidence=1.0,
                match_kind="keyword",
                address=same_building,
                metadata={"bd_mgt_sn": "1168010100108250000028924"},
            ),
        ),
    )
    supplemental = GeocodeV2Response(
        status="OK",
        input=inp,
        candidates=(
            CandidateV2(
                confidence=0.9,
                match_kind="road",
                address=same_building,
                metadata={"bd_mgt_sn": "1168010100108250000028924"},
            ),
        ),
    )

    merged = merge_geocode_v2_responses(inp, primary, supplemental)

    assert len(merged.candidates) == 1
    assert merged.candidates[0].match_kind == "keyword"


@pytest.mark.asyncio
async def test_async_client_geocode_does_not_hide_supplemental_programming_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        assert address == "테헤란로"
        return _v1_geocode_response(GeocodeInput(address=address))

    async def fail_road_geometries(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        raise RuntimeError("geometry repository unavailable")

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(GeometryRepository, "road_geometries", fail_road_geometries)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    with pytest.raises(RuntimeError, match="geometry repository unavailable"):
        await client.geocode(query="테헤란로", limit=3)


@pytest.mark.asyncio
@pytest.mark.parametrize("primary_ok", [True, False])
async def test_supplemental_timeout_is_partial_only_with_a_primary_point(
    monkeypatch: pytest.MonkeyPatch, primary_ok: bool,
) -> None:
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def primary(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        response = _v1_geocode_response(GeocodeInput(address=address))
        return response if primary_ok else response.model_copy(update={"result": None})

    async def timeout(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        raise GeometryTimeoutError("statement timeout")

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", primary)
    monkeypatch.setattr(GeometryRepository, "road_geometries", timeout)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]
    if not primary_ok:
        with pytest.raises(GeometryTimeoutError):
            await client.geocode(query="테헤란로", limit=3)
        return
    response = await client.geocode(query="테헤란로", limit=3)
    assert response.status == "OK"
    assert response.candidates[0].point == PointV2(lon=127.036, lat=37.501)
    assert response.candidates[0].geometry_error is not None


@pytest.mark.asyncio
async def test_primary_timeout_is_not_partial_success(monkeypatch: pytest.MonkeyPatch) -> None:
    async def timeout(self: AsyncAddressClient, *_: Any, **__: Any) -> GeocodeResponse:
        raise GeometryTimeoutError("primary error")

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", timeout)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]
    with pytest.raises(GeometryTimeoutError, match="primary error"):
        await client.geocode(road_address="서울특별시 강남구 테헤란로 152", include_geometry=True)


@pytest.mark.asyncio
async def test_v2_optional_timeout_is_explicit_and_retry_can_recover(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.core.protocols import GeometryLookup
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def primary(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        return _v1_geocode_response(GeocodeInput(address=address))

    calls = 0

    async def lookup(self: GeometryRepository, **_: Any) -> GeometryLookup:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise GeometryTimeoutError("private driver/SQL detail")
        return GeometryLookup(kind="building", geometry=GeometryV2(
            kind="building", geojson={"type": "Polygon", "coordinates": []},
        ))

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", primary)
    monkeypatch.setattr(GeometryRepository, "building_geometry", lookup)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]
    app = create_app()
    app.dependency_overrides[get_client] = lambda: client
    app.dependency_overrides[require_public_api_key] = lambda: None
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        body = {"road_address": "서울특별시 강남구 테헤란로 152", "include_geometry": True}
        first = await http_client.post("/v2/geocode", json=body)
        recovered = await http_client.post("/v2/geocode", json=body)
        disabled = await http_client.post("/v2/geocode", json={**body, "include_geometry": False})
    assert first.status_code == 200
    point = first.json()["candidates"][0]
    assert point["point"] == {"lon": 127.036, "lat": 37.501}
    assert point["geometry_error"] == {"code": "statement_timeout", "retryable": True}
    assert "private" not in first.text and "geometry" not in point
    assert recovered.status_code == 200
    assert "geometry_error" not in recovered.json()["candidates"][0]
    assert recovered.json()["candidates"][0]["geometry"]["kind"] == "building"
    assert "geometry_error" not in disabled.json()["candidates"][0]
    assert calls == 2


@pytest.mark.asyncio
async def test_async_client_geocode_skips_supplements_when_limit_is_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T-170 후속(#252 M2): _should_collect_geocode_supplements의 limit<=1 분기."""
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        return _v1_geocode_response(GeocodeInput(address=address))

    supplemental_calls = 0

    async def spy_road_geometries(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        nonlocal supplemental_calls
        supplemental_calls += 1
        return []

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(GeometryRepository, "road_geometries", spy_road_geometries)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(query="테헤란로", limit=1)

    assert response.status == "OK"
    assert supplemental_calls == 0
    assert len(response.candidates) == 1


@pytest.mark.asyncio
async def test_async_client_geocode_skips_supplements_for_jibun_only_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T-170 후속(#252 M2): jibun_address만 있고 road_address/query가 없는 분기."""
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        return _v1_geocode_response(GeocodeInput(address=address))

    supplemental_calls = 0

    async def spy_road_geometries(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        nonlocal supplemental_calls
        supplemental_calls += 1
        return []

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(GeometryRepository, "road_geometries", spy_road_geometries)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(jibun_address="역삼동 823-2", limit=3)

    assert response.status == "OK"
    assert supplemental_calls == 0
    assert len(response.candidates) == 1


@pytest.mark.asyncio
async def test_async_client_geocode_skips_supplements_for_sppn_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T-170 후속(#252 M2): 국가지점번호(SPPN) 결과 분기."""
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        base = _v1_geocode_response(GeocodeInput(address=address))
        assert base.x_extension is not None
        return base.model_copy(
            update={
                "x_extension": base.x_extension.model_copy(
                    update={"national_point_number": "다바 1234 5678"}
                )
            }
        )

    supplemental_calls = 0

    async def spy_road_geometries(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        nonlocal supplemental_calls
        supplemental_calls += 1
        return []

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(GeometryRepository, "road_geometries", spy_road_geometries)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(query="테헤란로", limit=3)

    assert response.status == "OK"
    assert supplemental_calls == 0
    assert len(response.candidates) == 1


@pytest.mark.asyncio
async def test_async_client_geocode_skips_supplements_for_non_local_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T-170 후속(#252 M2): source가 local/cache가 아닌 분기(외부 provider 결과)."""
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        base = _v1_geocode_response(GeocodeInput(address=address))
        assert base.x_extension is not None
        return base.model_copy(
            update={"x_extension": base.x_extension.model_copy(update={"source": "api_juso"})}
        )

    supplemental_calls = 0

    async def spy_road_geometries(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        nonlocal supplemental_calls
        supplemental_calls += 1
        return []

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(GeometryRepository, "road_geometries", spy_road_geometries)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(query="테헤란로", limit=3)

    assert response.status == "OK"
    assert supplemental_calls == 0
    assert len(response.candidates) == 1


@pytest.mark.asyncio
async def test_async_client_geocode_skips_supplements_when_input_matches_refined_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T-170 후속(#252 M2): 입력 주소가 이미 refined.text와 동일한 분기(추가 보정 불필요)."""
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    refined_text = "서울특별시 강남구 테헤란로 152"

    async def fake_geocode(self: AsyncAddressClient, address: str, **_: Any) -> GeocodeResponse:
        return _v1_geocode_response(GeocodeInput(address=address))

    supplemental_calls = 0

    async def spy_road_geometries(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        nonlocal supplemental_calls
        supplemental_calls += 1
        return []

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(GeometryRepository, "road_geometries", spy_road_geometries)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(query=refined_text, limit=3)

    assert response.status == "OK"
    assert supplemental_calls == 0
    assert len(response.candidates) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("request_kwargs", "expected_address", "expected_type"),
    [
        # T-317: 자유 텍스트 query가 지번으로 파싱되면 parcel lookup으로 보낸다.
        ({"query": "경기도 성남시 분당구 삼평동 681"}, "경기도 성남시 분당구 삼평동 681", "parcel"),
        ({"query": "서울특별시 중구 태평로1가 31"}, "서울특별시 중구 태평로1가 31", "parcel"),
        (
            {"query": "강원특별자치도 춘천시 신북읍 산 12-3"},
            "강원특별자치도 춘천시 신북읍 산 12-3",
            "parcel",
        ),
        ({"query": "서울특별시 중구 세종대로 110"}, "서울특별시 중구 세종대로 110", "road"),
        (
            {"query": "서울특별시 중구 태평로1가 세종대로 110"},
            "서울특별시 중구 태평로1가 세종대로 110",
            "road",
        ),
        ({"query": "서울 중구 을지로2가 199-10"}, "서울 중구 을지로2가 199-10", "parcel"),
        (
            {"query": "경기도 양평군 양평읍 양근리 123"},
            "경기도 양평군 양평읍 양근리 123",
            "parcel",
        ),
        ({"query": "강남대로94길 20"}, "강남대로94길 20", "road"),
        # T-320: 번지는 읍면동 바로 다음 토큰이다(뒤의 1203호가 아니다) — parcel로 보낸다.
        (
            {"query": "서울특별시 노원구 상계동 1234 주공아파트 101동 1203호"},
            "서울특별시 노원구 상계동 1234 주공아파트 101동 1203호",
            "parcel",
        ),
        # T-320 리뷰: 번지 뒤에 붙은 문장부호도 main처럼 지번이다(파싱 불가로 road에 새지 않는다).
        (
            {"query": "서울특별시 강남구 역삼동 737."},
            "서울특별시 강남구 역삼동 737.",
            "parcel",
        ),
        # T-320: 세종특별자치시는 시군구 없이 시도+읍면동(리)로 anchor를 갖춘다.
        (
            {"query": "세종특별자치시 조치원읍 신흥리 123"},
            "세종특별자치시 조치원읍 신흥리 123",
            "parcel",
        ),
        # T-320: 동 이름 속 숫자는 번지가 아니다 — 번호 없는 주소라 road(행정구역 fallback).
        ({"query": "서울특별시 관악구 신림1동"}, "서울특별시 관악구 신림1동", "road"),
        # 국가지점번호·파싱 불가 입력은 기존 road 경로를 유지한다.
        ({"query": "다사 6925 4045"}, "다사 6925 4045", "road"),
        ({"query": "테헤란로"}, "테헤란로", "road"),
        # 지번으로 파싱돼도 시도·시군구·읍면동(리) anchor가 모자라면 road 경로를 유지한다
        # (전국 지번 index 스캔·임의 동 번지 OK 방지).
        ({"query": "코엑스 123"}, "코엑스 123", "road"),
        ({"query": "123"}, "123", "road"),
        ({"query": "롯데월드타워 123층"}, "롯데월드타워 123층", "road"),
        ({"query": "강남역 3번 출구"}, "강남역 3번 출구", "road"),
        ({"query": "테헤란 152"}, "테헤란 152", "road"),
        ({"query": "서울특별시 강남구 123"}, "서울특별시 강남구 123", "road"),
        ({"query": "삼평동 681"}, "삼평동 681", "road"),
        ({"query": "성남시 분당구 삼평동 681"}, "성남시 분당구 삼평동 681", "parcel"),
        ({"query": "서울특별시 태평로1가 31"}, "서울특별시 태평로1가 31", "road"),
        (
            {"query": "존재하지않는엉터리주소zzqqxx9999"},
            "존재하지않는엉터리주소zzqqxx9999",
            "road",
        ),
        # 명시 필드는 호출자가 고른 type을 그대로 따른다.
        (
            {"road_address": "경기도 성남시 분당구 삼평동 681"},
            "경기도 성남시 분당구 삼평동 681",
            "road",
        ),
        (
            {"jibun_address": "서울특별시 중구 세종대로 110"},
            "서울특별시 중구 세종대로 110",
            "parcel",
        ),
        (
            {"road_address": "세종대로 110", "jibun_address": "태평로1가 31"},
            "세종대로 110",
            "road",
        ),
        (
            {"jibun_address": "태평로1가 31", "query": "서울특별시 중구 세종대로 110"},
            "태평로1가 31",
            "parcel",
        ),
    ],
)
async def test_async_client_geocode_dispatches_v1_lookup_type(
    monkeypatch: pytest.MonkeyPatch,
    request_kwargs: dict[str, str],
    expected_address: str,
    expected_type: str,
) -> None:
    calls: list[tuple[str, str]] = []

    async def fake_geocode(
        self: AsyncAddressClient, address: str, **kwargs: Any
    ) -> GeocodeResponse:
        calls.append((address, kwargs["type"]))
        return _v1_geocode_response(GeocodeInput(address=address, type=kwargs["type"]))

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(**request_kwargs, limit=1)

    assert calls == [(expected_address, expected_type)]
    assert response.status == "OK"
    assert response.candidates[0].match_kind == expected_type


@pytest.mark.asyncio
async def test_async_client_geocode_skips_supplements_for_jibun_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T-317: 지번으로 dispatch된 query에는 느린 도로 geometry 보조 조회를 붙이지 않는다."""
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_geocode(
        self: AsyncAddressClient, address: str, **kwargs: Any
    ) -> GeocodeResponse:
        return _v1_geocode_response(GeocodeInput(address=address, type=kwargs["type"]))

    supplemental_calls = 0

    async def spy_road_geometries(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        nonlocal supplemental_calls
        supplemental_calls += 1
        return []

    monkeypatch.setattr(AsyncAddressClient, "_geocode_v1", fake_geocode)
    monkeypatch.setattr(GeometryRepository, "road_geometries", spy_road_geometries)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.geocode(query="경기도 성남시 분당구 삼평동 681", limit=3)

    assert response.status == "OK"
    assert supplemental_calls == 0
    assert [candidate.match_kind for candidate in response.candidates] == ["parcel"]


@pytest.mark.parametrize(
    "query",
    [
        "코엑스 123",
        "123",
        "롯데월드타워 123층",
        "강남역 3번 출구",
        "테헤란 152",
        "서울특별시 강남구 123",
        "삼평동 681",
        "서울특별시 태평로1가 31",
        "존재하지않는엉터리주소zzqqxx9999",
        # T-320: 시군구가 없는 시도는 세종특별자치시뿐이다 — 다른 시도에서 시군구를 빠뜨린
        # 입력과 세종이라도 읍면동(리)이 없는 입력은 anchor가 모자라다.
        "경기도 삼평동 681",
        "세종특별자치시 123",
    ],
)
def test_geocode_lookup_type_keeps_anchorless_jibun_query_on_road(query: str) -> None:
    """T-317 리뷰: 지번으로 파싱되지만 행정구역 anchor가 모자란 query는 parcel로 보내지 않는다."""
    from kortravelgeo.core.normalize import parse_address

    parts = parse_address(query)
    assert parts.is_road is False
    assert parts.mnnm is not None
    assert not (parts.sgg and (parts.emd or parts.li))
    assert AsyncAddressClient._geocode_lookup_type(GeocodeV2Input(query=query)) == "road"


@pytest.mark.parametrize(("region_match", "collects"), [(None, True), ("ambiguous", False)])
def test_ambiguous_road_answer_gets_no_supplements(region_match: Any, collects: bool) -> None:
    """모호한 후보는 0.5를 넘지 않는다. 신뢰도가 더 높은 도로 대표점을 섞지 않는다."""
    address = "남구 희망로 5"
    response = GeocodeResponse(
        service=ServiceMeta(name="kor-travel-geo", operation="geocode"),
        status="OK",
        input=GeocodeInput(address=address),
        x_extension=GeocodeExtension(source="local", confidence=0.5, region_match=region_match),
    )
    assert (
        AsyncAddressClient._should_collect_geocode_supplements(
            GeocodeV2Input(query=address), response, address, "road"
        )
        is collects
    )


@pytest.mark.parametrize(
    "query",
    [
        "성남시 분당구 삼평동 681",
        "중구 태평로1가 31",
        "충주시 중앙탑면 탑평리 54-1",
        "수원시 인계동 1111",
        "팔달구 인계동 1111",
    ],
)
def test_geocode_lookup_type_sends_jibun_without_sido_to_parcel(query: str) -> None:
    assert AsyncAddressClient._geocode_lookup_type(GeocodeV2Input(query=query)) == "parcel"


# T-317 2차 리뷰 입력 중 읍면동(리) 바로 다음에 번지가 없는 query. 옛 parser는 마지막 숫자(층·
# 출구·건물 번호나 동/리 이름 속 숫자)를 번지로 잡았고, T-320 parser는 번호 없는 주소로 본다 —
# 지번 lookup 없이 road 경로(행정구역 후보 fallback)로 간다.
_NO_LEADING_LOT_JIBUN_QUERIES: list[str] = [
    "서울특별시 강남구 역삼동 스타벅스 2층",
    "경기도 성남시 분당구 삼평동 판교역 1번출구",
    "서울특별시 송파구 신천동 롯데월드타워 123",
    "서울특별시 노원구 상계동 101동 1203호",
    "서울특별시 노원구 상계동 1203호",
    "서울특별시 관악구 신림1동",
    "부산광역시 강서구 대저1동",
    "서울특별시 동작구 상도1동",
    "제주특별자치도 제주시 애월읍 하귀1리",
    "경상남도 남해군 창선면 창선2리",
    "세종특별자치시 조치원읍 신흥리",
]

# T-317 2차 리뷰가 road로 막았던 query 중 읍면동 바로 다음에 번지가 있는 것. 옛 parser가 고른
# 뒤쪽 번호(주석) 대신 그 번지로 지번 lookup한다(T-320). (query, (산 여부, 본번, 부번))
_TRAILING_NUMBER_JIBUN_QUERIES: list[tuple[str, tuple[str, int, int]]] = [
    # 옛 parser 1203 — 운영에서 상계동 1203(노원검문소)으로 오답 OK
    ("서울특별시 노원구 상계동 1234 주공아파트 101동 1203호", ("0", 1234, 0)),
    ("경기도 성남시 분당구 삼평동 681 101호", ("0", 681, 0)),  # 옛 parser 101
    ("서울특별시 강남구 역삼동 737 2층", ("0", 737, 0)),  # 옛 parser 2
    ("서울특별시 송파구 신천동 29 롯데월드타워 123층", ("0", 29, 0)),  # 옛 parser 123
    ("서울특별시 강남구 역삼동 737 외 2필지", ("0", 737, 0)),  # 옛 parser 2
    ("강원특별자치도 춘천시 신북읍 12-3 산 12-3", ("0", 12, 3)),  # 옛 parser 산 12-3
]


@pytest.mark.parametrize("query", _NO_LEADING_LOT_JIBUN_QUERIES)
def test_geocode_lookup_type_keeps_query_without_leading_lot_on_road(query: str) -> None:
    from kortravelgeo.core.normalize import parse_address

    with pytest.raises(InvalidAddressError):
        parse_address(query)
    assert AsyncAddressClient._geocode_lookup_type(GeocodeV2Input(query=query)) == "road"


@pytest.mark.parametrize(("query", "lot"), _TRAILING_NUMBER_JIBUN_QUERIES)
def test_geocode_lookup_type_sends_leading_lot_query_with_trailing_number_to_parcel(
    query: str, lot: tuple[str, int, int]
) -> None:
    from kortravelgeo.core.normalize import parse_address

    parts = parse_address(query)
    assert parts.is_road is False
    assert (parts.mntn_yn, parts.mnnm, parts.slno) == lot
    assert AsyncAddressClient._geocode_lookup_type(GeocodeV2Input(query=query)) == "parcel"


@pytest.mark.parametrize(
    "query",
    [
        "세종특별자치시 조치원읍 신흥리 123",
        "세종 조치원읍 신흥리 123",
        "세종시 전의면 신흥리 123-4",
        "세종특별자치시 한솔동 123",
        "세종특별자치시 조치원읍 신흥리 산 12",
        "세종특별자치시 조치원읍 신흥리 123 101호",
    ],
)
def test_geocode_lookup_type_sends_sejong_jibun_query_to_parcel(query: str) -> None:
    """T-320: 세종특별자치시는 시군구가 없어도(MV sgg_nm NULL) 시도+읍면동(리)이면 parcel이다."""
    from kortravelgeo.core.normalize import parse_address

    parts = parse_address(query)
    assert parts.is_road is False
    assert parts.sgg is None
    assert parts.sido_without_sgg is True
    assert AsyncAddressClient._geocode_lookup_type(GeocodeV2Input(query=query)) == "parcel"


@pytest.mark.parametrize(
    "query",
    [
        "서울특별시 중구 세종대로 110",
        "세종대로 110",
        "강남대로94길 20",
        "테헤란로 152",
        "서울특별시 종로구 종로 1",
        "서울특별시 중구 세종대로 지하 2",
    ],
)
def test_geocode_lookup_type_keeps_road_query_on_road(query: str) -> None:
    from kortravelgeo.core.normalize import parse_address

    assert parse_address(query).is_road is True
    assert AsyncAddressClient._geocode_lookup_type(GeocodeV2Input(query=query)) == "road"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "query",
    [
        "코엑스 123",
        "서울특별시 강남구 123",
        "존재하지않는엉터리주소zzqqxx9999",
        "경기도 삼평동 681",
        *_NO_LEADING_LOT_JIBUN_QUERIES,
    ],
)
async def test_async_client_geocode_anchorless_jibun_query_skips_parcel_lookup(
    monkeypatch: pytest.MonkeyPatch,
    query: str,
) -> None:
    """T-317 리뷰: anchor 없는 지번 파싱이나 번지가 행정구역 바로 뒤가 아닌 query는 지번
    lookup(전국 index 스캔 또는 엉뚱한 번지 OK)으로 새지 않는다.

    core geocode는 road lookup을 SQL 없이 NOT_FOUND로 끝내거나(도로명 없음) 번호 없는 주소로
    거절하고(T-320), 이전처럼 도로 geometry/행정구역 후보 fallback으로 넘어가야 한다.
    """
    from kortravelgeo.infra.geocode_repo import GeocodeRepository

    async def fail_lookup_by_jibun(self: GeocodeRepository, *_: Any, **__: Any) -> None:
        raise AssertionError("query must not run the jibun lookup")

    fallback_addresses: list[str] = []

    async def fake_fallback(
        self: AsyncAddressClient, inp: GeocodeV2Input, address: str
    ) -> GeocodeV2Response:
        fallback_addresses.append(address)
        return geocode_v2_from_v1(
            inp,
            GeocodeResponse(
                service=ServiceMeta(name="kor-travel-geo", operation="geocode"),
                status="NOT_FOUND",
                input=GeocodeInput(address=address),
            ),
        )

    monkeypatch.setattr(GeocodeRepository, "lookup_by_jibun", fail_lookup_by_jibun)
    monkeypatch.setattr(AsyncAddressClient, "_geocode_road_or_region_candidates", fake_fallback)
    client = AsyncAddressClient(
        engine=object(),  # type: ignore[arg-type]
        settings=Settings(_env_file=None, cache_enabled=False),
    )

    response = await client.geocode(query=query, limit=3)

    assert response.status == "NOT_FOUND"
    assert fallback_addresses == [query]


def _parcel_lookup(text: str, *, emd_nm: str, bd_mgt_sn: str) -> AddressLookup:
    return AddressLookup(
        bd_mgt_sn=bd_mgt_sn,
        text=text,
        address_type="parcel",
        point=Point(x=127.1, y=37.4),
        emd_nm=emd_nm,
        pt_source="entrance",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("query", "si", "sgg", "emd", "mnnm", "bd_mgt_sn"),
    [
        (
            "경기도 성남시 분당구 삼평동 681",
            "경기도",
            "성남시 분당구",
            "삼평동",
            681,
            "41135109317902500023500000",
        ),
        (
            "서울특별시 중구 태평로1가 31",
            "서울특별시",
            "중구",
            "태평로1가",
            31,
            "11140103200500100011000000",
        ),
        # T-320: 세종특별자치시는 시군구 없이 지번 lookup한다(운영 행: 조치원읍 신흥리 123 =
        # 군청로 87-16).
        (
            "세종특별자치시 조치원읍 신흥리 123",
            "세종특별자치시",
            None,
            "조치원읍",
            123,
            "36110250325800100008700016",
        ),
    ],
)
async def test_async_client_geocode_jibun_query_reaches_parcel_lookup(
    monkeypatch: pytest.MonkeyPatch,
    query: str,
    si: str,
    sgg: str | None,
    emd: str,
    mnnm: int,
    bd_mgt_sn: str,
) -> None:
    """T-317: POST /v2/geocode {"query": 지번} 이 실제 core geocode를 거쳐 지번 lookup에 닿는다."""
    from kortravelgeo.infra.geocode_repo import GeocodeRepository
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    jibun_parts: list[AddrParts] = []

    async def fake_lookup_by_road(self: GeocodeRepository, *_: Any, **__: Any) -> None:
        raise AssertionError("jibun query must not be looked up as a road address")

    async def fake_lookup_by_jibun(
        self: GeocodeRepository, parts: AddrParts, **_: Any
    ) -> AddressLookup:
        jibun_parts.append(parts)
        return _parcel_lookup(query, emd_nm=emd, bd_mgt_sn=bd_mgt_sn)

    async def fail_road_geometries(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        raise AssertionError("parcel hit must not trigger the road geometry fallback")

    monkeypatch.setattr(GeocodeRepository, "lookup_by_road", fake_lookup_by_road)
    monkeypatch.setattr(GeocodeRepository, "lookup_by_jibun", fake_lookup_by_jibun)
    monkeypatch.setattr(GeometryRepository, "road_geometries", fail_road_geometries)
    client = AsyncAddressClient(
        engine=object(),  # type: ignore[arg-type]
        settings=Settings(_env_file=None, cache_enabled=False),
    )

    response = await client.geocode(query=query, limit=3)

    assert response.status == "OK"
    assert len(jibun_parts) == 1
    assert jibun_parts[0].si == si
    assert jibun_parts[0].sgg == sgg
    assert jibun_parts[0].emd == emd
    assert jibun_parts[0].mntn_yn == "0"
    assert jibun_parts[0].mnnm == mnnm
    assert jibun_parts[0].slno == 0
    candidate = response.candidates[0]
    assert candidate.match_kind == "parcel"
    assert candidate.address is not None
    assert candidate.address.parcel_address == query
    assert candidate.metadata["bd_mgt_sn"] == bd_mgt_sn


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("query", "emd", "mntn_yn", "mnnm", "slno"),
    [
        ("서울특별시 중구 태평로1가 31", "태평로1가", "0", 31, 0),
        ("서울 중구 을지로2가 199-40", "을지로2가", "0", 199, 40),
        ("강원특별자치도 춘천시 신북읍 산 12-3 번지", "신북읍", "1", 12, 3),
        ("경기도 양평군 양평읍 양근리 123", "양근리", "0", 123, 0),
        ("서울특별시 강남구 삼성동 159 코엑스", "삼성동", "0", 159, 0),
        ("서울특별시 중구 태평로1가 31-2번지", "태평로1가", "0", 31, 2),
        ("서울특별시 중구 을지로2가 199-40 (을지로2가)", "을지로2가", "0", 199, 40),
        # T-320: 뒤따르는 호수·층 번호가 아니라 읍면동 바로 다음 번지로 lookup한다.
        ("서울특별시 노원구 상계동 1234 주공아파트 101동 1203호", "상계동", "0", 1234, 0),
        ("경기도 성남시 분당구 삼평동 681 101호", "삼평동", "0", 681, 0),
        ("서울특별시 강남구 역삼동 737 2층", "역삼동", "0", 737, 0),
        ("서울특별시 송파구 신천동 29 롯데월드타워 123층", "신천동", "0", 29, 0),
        ("강원특별자치도 춘천시 신북읍 12-3 산 12-3", "신북읍", "0", 12, 3),
        # T-320: 세종특별자치시(시군구 없음)도 query로 지번 lookup에 닿는다.
        ("세종특별자치시 조치원읍 신흥리 123", "신흥리", "0", 123, 0),
        ("세종 한솔동 산 12-1", "한솔동", "1", 12, 1),
    ],
)
async def test_async_client_geocode_leading_lot_query_reaches_parcel_lookup_with_lot(
    monkeypatch: pytest.MonkeyPatch,
    query: str,
    emd: str,
    mntn_yn: str,
    mnnm: int,
    slno: int,
) -> None:
    """T-317 2차 리뷰: 번지가 행정구역 바로 뒤에 오는 지번 query는 그 번지로 지번 lookup한다."""
    from kortravelgeo.infra.geocode_repo import GeocodeRepository

    jibun_parts: list[AddrParts] = []

    async def fake_lookup_by_jibun(
        self: GeocodeRepository, parts: AddrParts, **_: Any
    ) -> AddressLookup:
        jibun_parts.append(parts)
        return _parcel_lookup(query, emd_nm=emd, bd_mgt_sn="1")

    async def fail_fallback(self: AsyncAddressClient, *_: Any) -> GeocodeV2Response:
        raise AssertionError("jibun query must not fall back to road/region candidates")

    monkeypatch.setattr(GeocodeRepository, "lookup_by_jibun", fake_lookup_by_jibun)
    monkeypatch.setattr(AsyncAddressClient, "_geocode_road_or_region_candidates", fail_fallback)
    client = AsyncAddressClient(
        engine=object(),  # type: ignore[arg-type]
        settings=Settings(_env_file=None, cache_enabled=False),
    )

    response = await client.geocode(query=query, limit=1)

    assert response.status == "OK"
    assert response.candidates[0].match_kind == "parcel"
    assert len(jibun_parts) == 1
    assert (jibun_parts[0].li or jibun_parts[0].emd) == emd
    assert (jibun_parts[0].mntn_yn, jibun_parts[0].mnnm, jibun_parts[0].slno) == (
        mntn_yn,
        mnnm,
        slno,
    )


@pytest.mark.asyncio
async def test_v2_geocode_route_uses_client_dependency() -> None:
    class FakeClient:
        async def geocode(self, **kwargs: Any) -> GeocodeV2Response:
            assert kwargs["bbox"] is not None
            assert kwargs["include_geometry"] is True
            inp = GeocodeV2Input(query=kwargs["query"], bbox=kwargs["bbox"])
            return GeocodeV2Response(
                status="OK",
                input=inp,
                candidates=(
                    CandidateV2(
                        confidence=0.9,
                        match_kind="road",
                        point=PointV2(lon=127.036, lat=37.501),
                    ),
                ),
            )

    app = create_app()
    app.dependency_overrides[get_client] = lambda: FakeClient()
    app.dependency_overrides[require_public_api_key] = lambda: None
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        response = await http_client.post(
            "/v2/geocode",
            json={
                "query": "테헤란로 152",
                "bbox": {
                    "min_lon": 127.0,
                    "min_lat": 37.4,
                    "max_lon": 127.1,
                    "max_lat": 37.6,
                },
                "include_geometry": True,
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "OK"
    assert body["input"]["bbox"]["min_lon"] == pytest.approx(127.0)
    assert body["candidates"][0]["match_kind"] == "road"


@pytest.mark.asyncio
async def test_async_client_regions_within_radius_wraps_geometry_repo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_regions_within_radius(
        self: GeometryRepository,
        **kwargs: Any,
    ) -> dict[str, tuple[RegionWithinRadiusItem, ...]]:
        assert kwargs == {
            "lon": 126.978,
            "lat": 37.5665,
            "radius_km": 3.0,
            "levels": ("sigungu", "emd"),
        }
        return {
            "sigungu": (
                RegionWithinRadiusItem(
                    code="11110",
                    name="종로구",
                    relation="contains",
                ),
                RegionWithinRadiusItem(
                    code="11140",
                    name="중구",
                    relation="overlaps",
                ),
            ),
            "emd": (
                RegionWithinRadiusItem(
                    code="11110119",
                    name="세종로",
                    relation="contains",
                ),
            ),
        }

    monkeypatch.setattr(GeometryRepository, "regions_within_radius", fake_regions_within_radius)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.regions_within_radius(
        lon=126.978,
        lat=37.5665,
        radius_km=3.0,
        levels=("sigungu", "emd"),
    )

    assert response.center.lon == pytest.approx(126.978)
    assert response.radius_km == pytest.approx(3.0)
    assert [item.code for item in response.sigungu] == ["11110", "11140"]
    assert response.sigungu[0].relation == "contains"
    assert response.emd[0].code == "11110119"
    assert response.sido == ()


@pytest.mark.asyncio
async def test_v2_regions_within_radius_route_uses_client_dependency() -> None:
    class FakeClient:
        async def regions_within_radius(self, **kwargs: Any) -> RegionsWithinRadiusResponse:
            assert kwargs == {
                "lon": 126.978,
                "lat": 37.5665,
                "radius_km": 3.0,
                "levels": ("sigungu",),
            }
            return RegionsWithinRadiusResponse(
                status="OK",
                input=RegionsWithinRadiusInput(
                    lon=kwargs["lon"],
                    lat=kwargs["lat"],
                    radius_km=kwargs["radius_km"],
                    levels=kwargs["levels"],
                ),
                center={"lon": kwargs["lon"], "lat": kwargs["lat"]},
                radius_km=kwargs["radius_km"],
                sigungu=(
                    RegionWithinRadiusItem(
                        code="11110",
                        name="종로구",
                        relation="contains",
                    ),
                ),
            )

    app = create_app()
    app.dependency_overrides[get_client] = lambda: FakeClient()
    app.dependency_overrides[require_public_api_key] = lambda: None
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        response = await http_client.post(
            "/v2/regions/within-radius",
            json={
                "lon": 126.978,
                "lat": 37.5665,
                "radius_km": 3.0,
                "levels": ["sigungu", "sigungu"],
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["center"] == {"lon": 126.978, "lat": 37.5665}
    assert body["radius_km"] == pytest.approx(3.0)
    assert body["sigungu"] == [
        {"code": "11110", "name": "종로구", "relation": "contains"}
    ]
    assert body["emd"] == []


def test_async_client_has_unsuffixed_v2_python_api() -> None:
    assert hasattr(AsyncAddressClient, "geocode")
    assert hasattr(AsyncAddressClient, "reverse")
    assert hasattr(AsyncAddressClient, "search")
    assert hasattr(AsyncAddressClient, "regions_within_radius")
    assert not hasattr(AsyncAddressClient, "geocode_v2")
    assert not hasattr(AsyncAddressClient, "reverse_v2")
    assert not hasattr(AsyncAddressClient, "search_v2")
    assert not hasattr(AsyncAddressClient, "regions_within_radius_v2")
    assert not hasattr(AsyncAddressClient, "reverse_geocode")


def test_geocode_v2_input_requires_query_surface() -> None:
    with pytest.raises(ValueError, match="one of query"):
        GeocodeV2Input()


def test_v2_input_preserves_bbox() -> None:
    geocode = GeocodeV2Input(
        query="테헤란로 152",
        bbox={"min_lon": 127.0, "min_lat": 37.4, "max_lon": 127.1, "max_lat": 37.6},
    )
    search = SearchV2Input(
        query="테헤란로",
        bbox={"min_lon": 127.0, "min_lat": 37.4, "max_lon": 127.1, "max_lat": 37.6},
    )

    assert geocode.bbox is not None
    assert geocode.bbox.min_lon == pytest.approx(127.0)
    assert search.bbox is not None
    assert search.bbox.max_lat == pytest.approx(37.6)


def test_geocode_v2_geometry_candidates_dedupe_before_limit() -> None:
    from kortravelgeo.core.protocols import GeometryLookup

    inp = GeocodeV2Input(query="성복1로", limit=2)
    rows = [
        GeometryLookup(
            kind="road",
            title="경기도 용인시 수지구 성복1로",
            road_name="성복1로",
            rncode_full="414653205009",
            point=Point(x=127.0743, y=37.3134),
            geometry=GeometryV2(
                kind="road",
                source_table="tl_sprd_manage",
                geojson={"type": "MultiLineString", "coordinates": []},
            ),
        ),
        GeometryLookup(
            kind="road",
            title="경기도 용인시 수지구 성복1로",
            road_name="성복1로",
            rncode_full="414653205009",
            point=Point(x=127.0743, y=37.3134),
            geometry=GeometryV2(
                kind="road",
                source_table="tl_sprd_manage",
                geojson={"type": "MultiLineString", "coordinates": []},
            ),
        ),
        GeometryLookup(
            kind="road",
            title="경기도 용인시 수지구 성복2로",
            road_name="성복2로",
            rncode_full="414653205010",
            point=Point(x=127.076, y=37.315),
            geometry=GeometryV2(
                kind="road",
                source_table="tl_sprd_manage",
                geojson={"type": "MultiLineString", "coordinates": []},
            ),
        ),
    ]

    converted = geocode_v2_from_geometry_lookups(inp, rows)

    assert converted.status == "OK"
    road_names = [
        candidate.address.road_name for candidate in converted.candidates if candidate.address
    ]
    assert road_names == [
        "성복1로",
        "성복2로",
    ]


def test_regions_within_radius_input_defaults_and_dedupes_levels() -> None:
    defaulted = RegionsWithinRadiusInput(lon=126.978, lat=37.5665)
    explicit = RegionsWithinRadiusInput(
        lon=126.978,
        lat=37.5665,
        radius_km=5.0,
        levels=["sigungu", "emd", "sigungu"],
    )

    assert defaulted.radius_km == pytest.approx(3.0)
    assert defaulted.levels == ("sigungu", "emd")
    assert explicit.levels == ("sigungu", "emd")
    assert explicit.center.lon == pytest.approx(126.978)


def test_regions_within_radius_input_rejects_empty_levels() -> None:
    with pytest.raises(ValueError, match="levels must include"):
        RegionsWithinRadiusInput(lon=126.978, lat=37.5665, levels=[])


def test_geocode_v2_maps_external_provider_sources() -> None:
    inp = GeocodeV2Input(road_address="서울특별시 중구 세종대로 110", fallback="api")
    response = _v1_geocode_response(
        GeocodeInput(address="서울특별시 중구 세종대로 110", fallback="api")
    ).model_copy(
        update={
            "x_extension": GeocodeExtension(
                source="api_vworld",
                confidence=0.7,
            )
        }
    )

    assert geocode_v2_from_v1(inp, response).candidates[0].source == "vworld"


def test_geocode_v2_marks_sppn_precision_as_grid_cell() -> None:
    inp = GeocodeV2Input(query="다사 6925 4045")
    response = GeocodeResponse(
        service=ServiceMeta(name="kor-travel-geo", operation="geocode"),
        status="OK",
        input=GeocodeInput(address="다사 6925 4045"),
        refined=RefinedAddress(text="국가지점번호 다사 6925 4045", structure=AddressStructure()),
        result=GeocodeResult(point=Point(x=127.1, y=36.6)),
        x_extension=GeocodeExtension(
            source="local",
            confidence=0.72,
            national_point_number="다사 6925 4045",
        ),
    )

    converted = geocode_v2_from_v1(inp, response)

    assert converted.candidates[0].match_kind == "sppn"
    assert converted.candidates[0].point_precision == "grid_cell"


def test_geocode_v2_collapses_v1_cache_source_to_local_source() -> None:
    inp = GeocodeV2Input(road_address="서울특별시 강남구 테헤란로 152")
    v1_response = _v1_geocode_response(GeocodeInput(address="서울특별시 강남구 테헤란로 152"))
    response = v1_response.model_copy(
        update={
            "x_extension": GeocodeExtension(
                source="cache",
                confidence=0.97,
            )
        }
    )

    assert geocode_v2_from_v1(inp, response).candidates[0].source == "local"


def test_v2_candidate_enum_accepts_only_emitted_values() -> None:
    # current emitted values are accepted.
    CandidateV2(confidence=1.0, match_kind="poi", point_precision="grid_cell")
    CandidateV2(confidence=1.0, match_kind="region", point_precision="centroid")

    # reserved/unemitted values were removed from the published enums (ADR-060 §2, T-268).
    with pytest.raises(ValueError):
        CandidateV2(confidence=1.0, match_kind="detail")
    for reserved_precision in ("exact", "interpolated", "approximate"):
        with pytest.raises(ValueError):
            CandidateV2(confidence=1.0, match_kind="poi", point_precision=reserved_precision)

    # previously-removed values stay rejected.
    with pytest.raises(ValueError):
        CandidateV2(confidence=1.0, match_kind="postal")
    with pytest.raises(ValueError):
        CandidateV2(confidence=1.0, match_kind="category")
    with pytest.raises(ValueError):
        CandidateV2(confidence=1.0, match_kind="road", source="cache")


def test_search_v2_maps_place_results_to_poi_candidates() -> None:
    inp = SearchV2Input(query="카페", type="category", category_group_code="FD6")
    response = SearchResponse(
        service=ServiceMeta(name="kor-travel-geo", operation="search"),
        status="OK",
        input=SearchInput(query="카페", type="place"),
        result=(
            SearchResultItem(
                type="place",
                title="근처 카페",
                point=Point(x=127.036, y=37.501),
                score=0.81,
            ),
        ),
        total=1,
    )

    converted = search_v2_from_v1(inp, response)

    assert converted.candidates[0].match_kind == "poi"
    assert converted.candidates[0].place is not None
    assert converted.candidates[0].place.name == "근처 카페"


def test_reverse_v2_promotes_distance_and_uses_distance_confidence() -> None:
    inp = ReverseInput(point=Point(x=127.036, y=37.501), radius_m=200)
    response = ReverseResponse(
        service=ServiceMeta(name="kor-travel-geo", operation="reverse_geocode"),
        status="OK",
        input=inp,
        result=(
            ReverseResultItem(
                type="road",
                text="서울특별시 강남구 테헤란로 152",
                structure=AddressStructure(level1="서울특별시", level2="강남구"),
                point=Point(x=127.036, y=37.501),
                distance_m=50.0,
            ),
        ),
    )

    converted_input = ReverseV2Input(
        lon=127.036,
        lat=37.501,
        radius_m=200,
    )
    converted = reverse_v2_from_v1(inp=converted_input, response=response)

    assert converted.input is converted_input
    assert converted.candidates[0].distance_m == pytest.approx(50.0)
    assert converted.candidates[0].confidence == pytest.approx(0.75)


def test_reverse_v2_promotes_sppn_extension_to_candidate() -> None:
    inp = ReverseInput(point=Point(x=127.1, y=36.6), radius_m=200)
    response = ReverseResponse(
        service=ServiceMeta(name="kor-travel-geo", operation="reverse_geocode"),
        status="OK",
        input=inp,
        x_extension=ReverseExtension(
            national_point_number="다사 6925 4045",
            sppn_makarea=(
                SppnMakareaContext(
                    sig_cd="36110",
                    makarea_id="17",
                    makarea_nm="운주산",
                    source_yyyymm="202605",
                    area_m2=10124000.0,
                ),
            )
        ),
    )

    converted = reverse_v2_from_v1(
        inp=ReverseV2Input(lon=127.1, lat=36.6, radius_m=200),
        response=response,
    )

    assert converted.status == "OK"
    assert converted.candidates[0].match_kind == "sppn"
    assert converted.candidates[0].confidence == pytest.approx(SPPN_GRID_CONFIDENCE)
    assert converted.candidates[0].region is not None
    assert converted.candidates[0].region.sig_cd == "36110"
    assert converted.candidates[0].metadata["national_point_number"] == "다사 6925 4045"
    assert converted.candidates[0].metadata["makarea_nm"] == "운주산"


def test_reverse_v2_promotes_sppn_number_without_makarea_to_candidate() -> None:
    inp = ReverseInput(point=Point(x=127.1, y=36.6), radius_m=200)
    response = ReverseResponse(
        service=ServiceMeta(name="kor-travel-geo", operation="reverse_geocode"),
        status="OK",
        input=inp,
        x_extension=ReverseExtension(national_point_number="다사 6925 4045"),
    )

    converted = reverse_v2_from_v1(
        inp=ReverseV2Input(lon=127.1, lat=36.6, radius_m=200),
        response=response,
    )

    assert converted.status == "OK"
    assert converted.candidates[0].match_kind == "sppn"
    assert converted.candidates[0].confidence == pytest.approx(SPPN_GRID_CONFIDENCE)
    assert converted.candidates[0].point == PointV2(lon=127.1, lat=36.6)
    assert converted.candidates[0].point_precision == "grid_cell"
    assert converted.candidates[0].metadata == {"national_point_number": "다사 6925 4045"}


# --- T-105/§5 (#308): include_geometry symmetry on reverse/search (ADR-060) -----------------


def _district_search_v1_response(
    query: str,
    *,
    region_code: str = "41465",
    title: str = "용인시 수지구",
) -> SearchResponse:
    # map_region_search() puts the resolved region code in level4LC (2-digit 시도, 5-digit
    # 시군구, 8/10-digit 법정동); _region_from_structure reads it into RegionV2.
    return SearchResponse(
        service=ServiceMeta(name="kor-travel-geo", operation="search"),
        status="OK",
        input=SearchInput(query=query),
        result=(
            SearchResultItem(
                type="district",
                title=title,
                structure=AddressStructure(
                    level1="경기도", level2="용인시 수지구", level4LC=region_code
                ),
                point=Point(x=127.0887, y=37.3328),
                score=0.95,
            ),
        ),
        total=1,
    )


def _fake_region_geometry_recorder(
    queried: list[dict[str, object]],
) -> Any:
    from kortravelgeo.core.protocols import GeometryLookup

    async def fake_region_geometry(self: Any, **kwargs: Any) -> GeometryLookup:
        queried.append(kwargs)
        return GeometryLookup(
            kind="region",
            geometry=GeometryV2(
                kind="region",
                source_table="tl_scco_sig",
                geojson={
                    "type": "MultiPolygon",
                    "coordinates": [[[[127.0, 37.0], [127.1, 37.0], [127.1, 37.1], [127.0, 37.0]]]],
                },
            ),
            bbox=BBoxV2(min_lon=127.0, min_lat=37.0, max_lon=127.1, max_lat=37.1),
        )

    return fake_region_geometry


@pytest.mark.asyncio
async def test_search_sigungu_district_include_geometry_enriches_with_resolved_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_search_v1(self: AsyncAddressClient, query: str, **_: Any) -> SearchResponse:
        return _district_search_v1_response(query, region_code="41465")  # 5-digit 시군구

    queried: list[dict[str, object]] = []
    monkeypatch.setattr(AsyncAddressClient, "_search_v1", fake_search_v1)
    monkeypatch.setattr(
        GeometryRepository, "region_geometry", _fake_region_geometry_recorder(queried)
    )
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.search(query="수지구", type="district", include_geometry=True)

    candidate = response.candidates[0]
    assert candidate.match_kind == "region"
    assert candidate.region is not None and candidate.region.sig_cd == "41465"
    assert candidate.geometry is not None and candidate.geometry.kind == "region"
    assert candidate.bbox is not None
    # rigorous: the lookup uses the resolved region code, not a blind call.
    assert queried == [{"sig_cd": "41465", "bjd_cd": None}]


@pytest.mark.asyncio
async def test_search_sido_district_include_geometry_resolves_via_ctprvn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 시도(2-digit ctprvn) district candidates must also enrich (#317 review): the 2-digit code
    # is preserved as sig_cd and region_geometry resolves it through the ctprvn query.
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_search_v1(self: AsyncAddressClient, query: str, **_: Any) -> SearchResponse:
        return _district_search_v1_response(query, region_code="41", title="경기도")

    queried: list[dict[str, object]] = []
    monkeypatch.setattr(AsyncAddressClient, "_search_v1", fake_search_v1)
    monkeypatch.setattr(
        GeometryRepository, "region_geometry", _fake_region_geometry_recorder(queried)
    )
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.search(query="경기도", type="district", include_geometry=True)

    candidate = response.candidates[0]
    assert candidate.region is not None and candidate.region.sig_cd == "41"
    assert candidate.geometry is not None and candidate.geometry.kind == "region"
    assert queried == [{"sig_cd": "41", "bjd_cd": None}]


@pytest.mark.asyncio
async def test_search_road_candidate_geometry_is_null_pending_key_preservation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #317 review: search road/address candidates lose bd_mgt_sn/rncode_full/bjd_cd/detail in the
    # v1->v2 conversion (metadata={"score"} only), so building_geometry short-circuits to None and
    # include_geometry yields null today. Pin that so docs and behaviour stay honest.
    async def fake_search_v1(self: AsyncAddressClient, query: str, **_: Any) -> SearchResponse:
        return SearchResponse(
            service=ServiceMeta(name="kor-travel-geo", operation="search"),
            status="OK",
            input=SearchInput(query=query),
            result=(
                SearchResultItem(
                    type="road",
                    title="테헤란로",
                    address="서울특별시 강남구 테헤란로",
                    structure=AddressStructure(level1="서울특별시", level2="강남구"),
                    point=Point(x=127.036, y=37.501),
                    score=0.9,
                ),
            ),
            total=1,
        )

    monkeypatch.setattr(AsyncAddressClient, "_search_v1", fake_search_v1)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.search(query="테헤란로", type="road", include_geometry=True)

    candidate = response.candidates[0]
    assert candidate.match_kind != "region"
    assert candidate.geometry is None


@pytest.mark.asyncio
async def test_search_without_include_geometry_does_not_query_geometry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kortravelgeo.infra.geometry_repo import GeometryRepository

    async def fake_search_v1(self: AsyncAddressClient, query: str, **_: Any) -> SearchResponse:
        return _district_search_v1_response(query)

    async def forbidden(self: GeometryRepository, **_: Any) -> None:
        raise AssertionError("geometry must not be queried when include_geometry is false")

    monkeypatch.setattr(AsyncAddressClient, "_search_v1", fake_search_v1)
    monkeypatch.setattr(GeometryRepository, "region_geometry", forbidden)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.search(query="수지구", type="district")

    assert response.input.include_geometry is False
    assert response.candidates[0].geometry is None


@pytest.mark.asyncio
async def test_reverse_accepts_include_geometry_symmetric_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_reverse_v1(
        self: AsyncAddressClient,
        lon: float,
        lat: float,
        **_: Any,
    ) -> ReverseResponse:
        return ReverseResponse(
            service=ServiceMeta(name="kor-travel-geo", operation="reverse_geocode"),
            status="OK",
            input=ReverseInput(point=Point(x=lon, y=lat), radius_m=200),
            result=(
                ReverseResultItem(
                    type="road",
                    text="서울특별시 강남구 테헤란로 152",
                    structure=AddressStructure(level1="서울특별시", level2="강남구"),
                    point=Point(x=lon, y=lat),
                    distance_m=12.0,
                ),
            ),
        )

    monkeypatch.setattr(AsyncAddressClient, "_reverse_geocode_v1", fake_reverse_v1)
    client = AsyncAddressClient(engine=object())  # type: ignore[arg-type]

    response = await client.reverse(127.036, 37.501, include_geometry=True)

    # include_geometry is accepted symmetrically (ADR-060 §5). reverse road/parcel candidates
    # carry no building keys, so geometry stays None today (documented; building_geometry
    # short-circuits before any DB access).
    assert response.input.include_geometry is True
    assert response.candidates[0].geometry is None


def test_v2_reverse_search_inputs_publish_include_geometry() -> None:
    schema = create_app().openapi()
    components = schema["components"]["schemas"]
    for path in ("/v2/reverse", "/v2/search"):
        ref = schema["paths"][path]["post"]["requestBody"]["content"]["application/json"][
            "schema"
        ]["$ref"]
        name = ref.rsplit("/", maxsplit=1)[-1]
        assert "include_geometry" in components[name]["properties"], name
        # additive optional field -> not required.
        assert "include_geometry" not in components[name].get("required", [])


@pytest.mark.asyncio
@pytest.mark.parametrize("ambiguous", [True, False])
@pytest.mark.parametrize("limit", [1, 10])
async def test_geocode_passes_on_region_ambiguity_decided_by_the_search(
    monkeypatch: pytest.MonkeyPatch, limit: int, ambiguous: bool
) -> None:
    """판정은 검색이 결과 전체로 한다. 받은 행이 하나뿐이거나 점수가 달라도 다시 정하지 않는다."""
    from kortravelgeo.core.protocols import AddressLookup, SearchLookup
    from kortravelgeo.infra.geometry_repo import GeometryRepository
    from kortravelgeo.infra.search_repo import SearchRepository

    regions = [("48250101", 0.98), ("47170", 0.85)]

    async def no_roads(self: GeometryRepository, *_: Any, **__: Any) -> list[Any]:
        return []

    async def fake_search(
        self: SearchRepository, query: str, *, search_type: str, page: int, size: int, **_: Any
    ) -> tuple[list[SearchLookup], int]:
        assert (search_type, page, size) == ("district", 1, limit)
        rows = [
            SearchLookup(
                type="district",
                title=code,
                address=code,
                lookup=AddressLookup(
                    bd_mgt_sn=f"region:{code}", text=code, address_type="road",
                    point=Point(x=127.0, y=37.0), si_nm="시도", bjd_cd=code,
                ),
                score=score,
                ambiguous=ambiguous,
            )
            for code, score in regions[:size]
        ]
        return rows, len(regions)

    monkeypatch.setattr(GeometryRepository, "road_geometries", no_roads)
    monkeypatch.setattr(SearchRepository, "search", fake_search)
    client = AsyncAddressClient(
        engine=object(),  # type: ignore[arg-type]
        settings=Settings(_env_file=None, cache_enabled=False),
    )

    response = await client.geocode(query="안동", limit=limit, fallback="none")

    assert response.ambiguous is ambiguous
    assert [c.confidence for c in response.candidates] == (
        [0.5, 0.5] if ambiguous else [0.98, 0.85]
    )[:limit]
