"""Geocoding orchestration independent from SQLAlchemy/FastAPI."""

from __future__ import annotations

from dataclasses import replace

from kortravelgeo.dto.address import AddressStructure, RefinedAddress
from kortravelgeo.dto.common import Point
from kortravelgeo.dto.geocode import (
    GeocodeAlternative,
    GeocodeExtension,
    GeocodeInput,
    GeocodeResponse,
    GeocodeResult,
    SppnMakareaContext,
)
from kortravelgeo.dto.region import RegionHint

from .confidence import geocode_lookup_confidence, sppn_geocode_confidence
from .normalize import lot_in_road_like_dong, parse_address
from .protocols import AddressLookup, GeocodeRepo, SppnAreaLookup
from .responses import refined_from_lookup, service_meta
from .sppn import NationalPointNumber, parse_national_point_number


def _lookup_confidence(row: AddressLookup) -> float:
    return geocode_lookup_confidence(
        row.confidence, pt_source=row.pt_source, region_match=row.region_match
    )


def _alternative(row: AddressLookup) -> GeocodeAlternative:
    return GeocodeAlternative(
        type="ROAD" if row.address_type == "road" else "PARCEL",
        refined=refined_from_lookup(row),
        point=row.point,
        confidence=_lookup_confidence(row),
        bd_mgt_sn=row.bd_mgt_sn,
        rncode_full=row.rncode_full,
        bjd_cd=row.bjd_cd,
        zip_no=row.zip_no,
        buld_nm=row.buld_nm,
    )


def _response_from_row(inp: GeocodeInput, row: AddressLookup) -> GeocodeResponse:
    return GeocodeResponse(
        service=service_meta("geocode"),
        status="OK",
        input=inp,
        refined=refined_from_lookup(row),
        result=GeocodeResult(crs=inp.crs, point=row.point) if row.point else None,
        x_extension=GeocodeExtension(
            source="local",
            confidence=_lookup_confidence(row),
            bd_mgt_sn=row.bd_mgt_sn,
            rncode_full=row.rncode_full,
            bjd_cd=row.bjd_cd,
            zip_no=row.zip_no,
            zip_source="building_bsi_zon_no" if row.zip_no else None,
            buld_nm=row.buld_nm,
            region_match=row.region_match,
            alternatives=tuple(_alternative(other) for other in row.alternatives) or None,
        ),
    )


def _sppn_context(area: SppnAreaLookup) -> SppnMakareaContext:
    return SppnMakareaContext(
        sig_cd=area.sig_cd,
        makarea_id=area.makarea_id,
        makarea_nm=area.makarea_nm,
        ntfc_yn=area.ntfc_yn,
        ntfc_de=area.ntfc_de,
        mvm_res_cd=area.mvm_res_cd,
        source_file=area.source_file,
        source_yyyymm=area.source_yyyymm,
        area_m2=area.area_m2,
    )


def _response_from_sppn(
    inp: GeocodeInput,
    sppn: NationalPointNumber,
    point_4326: Point,
    area: SppnAreaLookup | None,
) -> GeocodeResponse:
    return GeocodeResponse(
        service=service_meta("geocode"),
        status="OK",
        input=inp,
        refined=RefinedAddress(
            text=f"국가지점번호 {sppn.text}",
            structure=AddressStructure(),
        ),
        result=GeocodeResult(crs="EPSG:4326", point=point_4326),
        x_extension=GeocodeExtension(
            source="local",
            confidence=sppn_geocode_confidence(),
            national_point_number=sppn.text,
            sppn_makarea=_sppn_context(area) if area is not None else None,
        ),
    )


def _ambiguous(rows: list[AddressLookup]) -> AddressLookup:
    """어느 하나로 정할 수 없는 후보들을 첫 후보와 나머지로 묶는다."""
    first, *others = (replace(row, region_match="ambiguous", alternatives=()) for row in rows)
    return replace(first, alternatives=tuple(others))


def _road_or_lot(road: AddressLookup, lot: AddressLookup) -> AddressLookup:
    """이름이 같은 도로와 법정동에서 모두 찾은 답을 합친다. 같은 건물이면 고를 것이 없다."""
    roads = [road, *road.alternatives]
    found = {row.bd_mgt_sn for row in roads}
    lots = [row for row in (lot, *lot.alternatives) if row.bd_mgt_sn not in found]
    return _ambiguous(roads + lots) if lots else road


async def geocode(
    repo: GeocodeRepo,
    inp: GeocodeInput,
    *,
    region_hint: RegionHint | None = None,
    prefer_road: bool = False,
) -> GeocodeResponse:
    """주소를 찾는다. ``prefer_road``는 묻는 쪽이 도로명 주소라고 밝힌 입력이다.

    그런 입력은 도로명 주소가 있으면 이름이 같은 법정동의 지번을 섞지 않는다.
    """
    sppn = parse_national_point_number(inp.address)
    if sppn is not None:
        area = await repo.lookup_sppn_area(sppn.point_5179)
        point_4326 = area.point if area is not None and area.point else None
        if point_4326 is None:
            point_4326 = await repo.project_sppn_point_4326(sppn.point_5179)
        if point_4326 is None:
            return GeocodeResponse(service=service_meta("geocode"), status="NOT_FOUND", input=inp)
        return _response_from_sppn(inp, sppn, point_4326, area)

    parts = parse_address(inp.address)
    row: AddressLookup | None
    lot_parts = lot_in_road_like_dong(parts)
    if inp.type == "road":
        row = await repo.lookup_by_road(parts, region_hint=region_hint)
        if lot_parts is not None and not (prefer_road and row is not None):
            lot = await repo.lookup_by_jibun(lot_parts, region_hint=region_hint)
            if lot is not None and row is None:
                return _response_from_row(inp.model_copy(update={"type": "parcel"}), lot)
            if lot is not None and row is not None:
                row = _road_or_lot(row, lot)
        if row is None and inp.fallback != "off":
            fuzzy = await repo.fuzzy_roads(parts, region_hint=region_hint)
            row = _ambiguous(fuzzy) if len(fuzzy) > 1 else next(iter(fuzzy), None)
    else:
        row = await repo.lookup_by_jibun(lot_parts or parts, region_hint=region_hint)

    if row is None:
        return GeocodeResponse(service=service_meta("geocode"), status="NOT_FOUND", input=inp)
    return _response_from_row(inp, row)
