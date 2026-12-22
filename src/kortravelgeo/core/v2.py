"""V2 response conversion helpers built on the stable v1 core responses."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from kortravelgeo.dto.address import AddressStructure
from kortravelgeo.dto.common import AddressType, Point, ResultSource, Status
from kortravelgeo.dto.geocode import (
    GeocodeAlternative,
    GeocodeExtension,
    GeocodeResponse,
    SppnMakareaContext,
)
from kortravelgeo.dto.reverse import ReverseResponse, ReverseResultItem
from kortravelgeo.dto.search import SearchResponse, SearchResultItem
from kortravelgeo.dto.v2 import (
    AddressV2,
    CandidateV2,
    GeocodeV2Input,
    GeocodeV2Response,
    PlaceV2,
    PointV2,
    RegionV2,
    ReverseV2Input,
    ReverseV2Response,
    SearchV2Input,
    SearchV2Response,
    V2MatchKind,
    V2PointPrecision,
    V2Source,
)

from .confidence import (
    REGION_AMBIGUOUS_CONFIDENCE_CAP,
    geometry_confidence,
    reverse_distance_confidence,
    search_confidence,
    sppn_reverse_confidence,
)
from .protocols import GeometryLookup


def geocode_v2_from_v1(inp: GeocodeV2Input, response: GeocodeResponse) -> GeocodeV2Response:
    candidates: list[CandidateV2] = []
    extension = response.x_extension
    if response.refined is not None:
        source = extension.source if extension else "local"
        candidates.append(
            CandidateV2(
                confidence=extension.confidence if extension else 0.0,
                match_kind=_geocode_match_kind(inp, response),
                address=_address_from_v1(
                    full=response.refined.text,
                    address_type=response.input.type,
                    structure=response.refined.structure,
                    metadata=_geocode_metadata(response),
                ),
                point=_to_point_v2(response.result.point if response.result else None),
                point_precision=_geocode_point_precision(response),
                region=_region_from_structure(response.refined.structure),
                source=_source_from_v1(source),
                metadata=_geocode_metadata(response),
            )
        )
        if extension is not None:
            candidates.extend(
                _candidate_from_alternative(inp, response, extension, alternative)
                for alternative in extension.alternatives or ()
            )
    return GeocodeV2Response(
        status=response.status,
        input=inp,
        candidates=tuple(candidates[: inp.limit]),
        region_hint_applied=inp.region_hint,
        ambiguous=extension is not None and extension.region_match == "ambiguous",
    )


def _candidate_from_alternative(
    inp: GeocodeV2Input,
    response: GeocodeResponse,
    extension: GeocodeExtension,
    alternative: GeocodeAlternative,
) -> CandidateV2:
    metadata = {
        "bd_mgt_sn": alternative.bd_mgt_sn,
        "rncode_full": alternative.rncode_full,
        "bjd_cd": alternative.bjd_cd,
        "zip_no": alternative.zip_no,
        "buld_nm": alternative.buld_nm,
        "region_match": extension.region_match,
    }
    return CandidateV2(
        confidence=alternative.confidence,
        match_kind=_geocode_match_kind(inp, response),
        address=_address_from_v1(
            full=alternative.refined.text,
            address_type=response.input.type,
            structure=alternative.refined.structure,
            metadata=metadata,
        ),
        point=_to_point_v2(alternative.point),
        region=_region_from_structure(alternative.refined.structure),
        source=_source_from_v1(extension.source),
        metadata=metadata,
    )


def reverse_v2_from_v1(inp: ReverseV2Input, response: ReverseResponse) -> ReverseV2Response:
    candidates = [*(_candidate_from_reverse_item(inp, item) for item in response.result)]
    if response.x_extension is not None:
        national_point_number = response.x_extension.national_point_number
        candidates.extend(
            _candidate_from_sppn_area(inp, area, national_point_number=national_point_number)
            for area in response.x_extension.sppn_makarea
        )
        if national_point_number and not response.x_extension.sppn_makarea:
            candidates.append(_candidate_from_sppn_number(inp, national_point_number))
    return ReverseV2Response(
        status=response.status,
        input=inp,
        candidates=dedupe_candidates(candidates, split_building_by_match_kind=True),
        region_hint_applied=inp.region_hint,
    )


def search_v2_from_v1(inp: SearchV2Input, response: SearchResponse) -> SearchV2Response:
    return SearchV2Response(
        status=response.status,
        input=inp,
        candidates=dedupe_candidates(_candidate_from_search_item(item) for item in response.result),
        total=response.total,
        region_hint_applied=inp.region_hint,
    )


def geocode_v2_from_search(inp: GeocodeV2Input, response: SearchV2Response) -> GeocodeV2Response:
    candidates = dedupe_candidates(response.candidates, limit=inp.limit)
    return GeocodeV2Response(
        status="OK" if candidates else response.status,
        input=inp,
        candidates=candidates,
        region_hint_applied=inp.region_hint,
    )


def geocode_v2_from_region_search(
    inp: GeocodeV2Input, response: SearchV2Response
) -> GeocodeV2Response:
    """행정구역 이름 검색 결과. 같은 점수의 다른 구역이 있으면 모호하다고 알린다.

    ``response``에는 ``inp.limit``보다 많은 후보를 넣어도 된다. 잘려 나갈 동점 후보도 본다.
    """
    converted = geocode_v2_from_search(inp, response)
    if not _regions_tie(response.candidates):
        return converted
    cap = REGION_AMBIGUOUS_CONFIDENCE_CAP
    return converted.model_copy(
        update={
            "ambiguous": True,
            "candidates": tuple(
                c.model_copy(update={"confidence": min(c.confidence, cap)})
                for c in converted.candidates
            ),
        }
    )


def _regions_tie(candidates: Sequence[CandidateV2]) -> bool:
    """가장 높은 점수의 구역이 둘 이상이고, 하나가 나머지를 모두 품지 않는가.

    ``평창군 대관``은 대관령면과 그 안의 리가 같은 점수다. 이때는 대관령면 하나로 본다.
    """
    top = max((c.confidence for c in candidates), default=0.0)
    codes = [
        c.region.bjd_cd or c.region.sig_cd or ""
        for c in candidates
        if c.confidence == top and c.region is not None
    ]
    if len(codes) < 2:
        return False
    widest = min(codes, key=len)
    return not all(code.startswith(widest) for code in codes)


def geocode_v2_from_geometry_lookups(
    inp: GeocodeV2Input,
    rows: list[GeometryLookup],
) -> GeocodeV2Response:
    candidates = dedupe_candidates(
        (_candidate_from_geometry_lookup(inp, row) for row in rows),
        limit=inp.limit,
    )
    return GeocodeV2Response(
        status="OK" if candidates else "NOT_FOUND",
        input=inp,
        candidates=candidates,
        region_hint_applied=inp.region_hint,
    )


def merge_geocode_v2_responses(
    inp: GeocodeV2Input,
    *responses: GeocodeV2Response,
) -> GeocodeV2Response:
    """Merge producer paths while preserving first-candidate priority."""
    candidates = dedupe_candidates(
        (candidate for response in responses for candidate in response.candidates),
        limit=inp.limit,
    )
    status: Status = "OK" if candidates else _merged_geocode_status(responses)
    return GeocodeV2Response(
        status=status,
        input=inp,
        candidates=candidates,
        region_hint_applied=inp.region_hint,
        ambiguous=any(response.ambiguous for response in responses),
    )


def dedupe_candidates(
    candidates: Iterable[CandidateV2],
    *,
    limit: int | None = None,
    split_building_by_match_kind: bool = False,
) -> tuple[CandidateV2, ...]:
    seen: set[tuple[object, ...]] = set()
    deduped: list[CandidateV2] = []
    for candidate in candidates:
        key = _candidate_dedupe_key(
            candidate, split_building_by_match_kind=split_building_by_match_kind
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(candidate)
        if limit is not None and len(deduped) >= limit:
            break
    return tuple(deduped)


def with_candidate_geometry(
    candidate: CandidateV2,
    geometry: GeometryLookup | None,
    *,
    include_geometry: bool,
) -> CandidateV2:
    if geometry is None:
        return candidate
    point_precision = candidate.point_precision
    if point_precision is None and geometry.kind == "region":
        point_precision = "centroid"
    return candidate.model_copy(
        update={
            "bbox": geometry.bbox if include_geometry else candidate.bbox,
            "geometry": geometry.geometry if include_geometry else None,
            "point_precision": point_precision,
        }
    )


def _geocode_match_kind(inp: GeocodeV2Input, response: GeocodeResponse) -> V2MatchKind:
    if response.x_extension and response.x_extension.national_point_number:
        return "sppn"
    if inp.keyword:
        return "keyword"
    return response.input.type


def _merged_geocode_status(responses: tuple[GeocodeV2Response, ...]) -> Status:
    for response in responses:
        if response.status == "ERROR":
            return "ERROR"
    return "NOT_FOUND"


def _candidate_dedupe_key(
    candidate: CandidateV2, *, split_building_by_match_kind: bool = False
) -> tuple[object, ...]:
    national_point_number = _as_str(candidate.metadata.get("national_point_number"))
    if national_point_number:
        return ("sppn", national_point_number)

    bd_mgt_sn = _as_str(candidate.metadata.get("bd_mgt_sn"))
    if bd_mgt_sn:
        # split_building_by_match_kind is reverse-geocode-only (see reverse_v2_from_v1): reverse
        # legitimately emits a "road" and a "parcel" candidate for the same building (same
        # bd_mgt_sn) and they must not collapse into one. Forward-geocode merge paths
        # (merge_geocode_v2_responses) must NOT split on match_kind here — a primary candidate's
        # match_kind can be "keyword" (whenever GeocodeV2Input.keyword is set, regardless of the
        # actual lookup surface) while a supplemental same-building candidate is "road"; splitting
        # there would let a duplicate for one physical building leak into the response.
        if split_building_by_match_kind:
            return ("building", bd_mgt_sn, candidate.match_kind)
        return ("building", bd_mgt_sn)

    rncode_full = _as_str(
        candidate.metadata.get("rncode_full")
        or (candidate.address.road_name_code if candidate.address else None)
    )
    if rncode_full and candidate.match_kind == "road":
        return ("road", rncode_full, _address_full(candidate), _point_key(candidate.point))

    region_code = (
        candidate.region.bjd_cd or candidate.region.sig_cd if candidate.region is not None else None
    )
    if region_code and candidate.match_kind == "region":
        return ("region", region_code)

    if candidate.place is not None:
        return (
            "place",
            candidate.place.name,
            candidate.place.category_code,
            _point_key(candidate.point),
        )

    if candidate.address is not None:
        return (
            "address",
            candidate.match_kind,
            candidate.address.full,
            _point_key(candidate.point),
        )

    return (
        "candidate",
        candidate.match_kind,
        candidate.source,
        _point_key(candidate.point),
        tuple(sorted((key, repr(value)) for key, value in candidate.metadata.items())),
    )


def _candidate_from_reverse_item(inp: ReverseV2Input, item: ReverseResultItem) -> CandidateV2:
    metadata = {
        "distance_m": item.distance_m,
        "zip_source": item.zip_source,
        "bd_mgt_sn": item.bd_mgt_sn,
        "rncode_full": item.rncode_full,
    }
    return CandidateV2(
        confidence=reverse_distance_confidence(item.distance_m, inp.radius_m),
        match_kind=item.type,
        address=_address_from_v1(
            full=item.text,
            address_type=item.type,
            structure=item.structure,
            metadata=metadata,
            postal_code=item.zipcode,
        ),
        point=_to_point_v2(item.point),
        distance_m=item.distance_m,
        region=_region_from_structure(item.structure),
        source=_source_from_v1(item.source),
        metadata=metadata,
    )


def _candidate_from_sppn_area(
    inp: ReverseV2Input,
    area: SppnMakareaContext,
    *,
    national_point_number: str | None = None,
) -> CandidateV2:
    metadata = {
        "national_point_number": national_point_number,
        "sig_cd": area.sig_cd,
        "makarea_id": area.makarea_id,
        "makarea_nm": area.makarea_nm,
        "ntfc_yn": area.ntfc_yn,
        "ntfc_de": area.ntfc_de,
        "mvm_res_cd": area.mvm_res_cd,
        "source_file": area.source_file,
        "source_yyyymm": area.source_yyyymm,
        "area_m2": area.area_m2,
    }
    return CandidateV2(
        confidence=sppn_reverse_confidence(),
        match_kind="sppn",
        point=PointV2(lon=inp.lon, lat=inp.lat),
        point_precision="grid_cell",
        region=RegionV2(sig_cd=area.sig_cd),
        source="local",
        metadata={key: value for key, value in metadata.items() if value is not None},
    )


def _candidate_from_sppn_number(inp: ReverseV2Input, national_point_number: str) -> CandidateV2:
    return CandidateV2(
        confidence=sppn_reverse_confidence(),
        match_kind="sppn",
        point=PointV2(lon=inp.lon, lat=inp.lat),
        point_precision="grid_cell",
        source="local",
        metadata={"national_point_number": national_point_number},
    )


def _candidate_from_search_item(item: SearchResultItem) -> CandidateV2:
    match_kind = _search_match_kind(item)
    address = (
        _address_from_v1(
            full=item.address or item.title,
            address_type="road" if item.type == "road" else None,
            structure=item.structure,
            metadata={},
        )
        if item.address or item.structure
        else None
    )
    place = PlaceV2(name=item.title) if item.type == "place" else None
    return CandidateV2(
        confidence=search_confidence(item.score),
        match_kind=match_kind,
        address=address,
        point=_to_point_v2(item.point),
        point_precision="centroid" if match_kind == "region" and item.point else None,
        region=_region_from_structure(item.structure),
        place=place,
        source=_source_from_v1(item.source),
        metadata={"score": item.score},
    )


def _candidate_from_geometry_lookup(inp: GeocodeV2Input, row: GeometryLookup) -> CandidateV2:
    match_kind: V2MatchKind = "region" if row.kind == "region" else "road"
    metadata = {
        "score": row.score,
        "geometry_kind": row.kind,
        "geometry_source_table": row.geometry.source_table,
        "rncode_full": row.rncode_full,
        "bd_mgt_sn": row.bd_mgt_sn,
    }
    return CandidateV2(
        confidence=geometry_confidence(row.score),
        match_kind=match_kind,
        address=_address_from_geometry_lookup(row),
        point=_to_point_v2(row.point),
        point_precision="centroid" if row.point else None,
        bbox=row.bbox if inp.include_geometry else None,
        geometry=row.geometry if inp.include_geometry else None,
        region=_region_from_geometry_lookup(row),
        source="local",
        metadata={key: value for key, value in metadata.items() if value is not None},
    )


def _address_from_geometry_lookup(row: GeometryLookup) -> AddressV2 | None:
    if row.title is None:
        return None
    return AddressV2(
        type="road" if row.kind in {"building", "road"} else None,
        full=row.title,
        road_address=row.title if row.kind in {"building", "road"} else None,
        road_name=row.road_name,
        road_name_code=row.rncode_full,
        building_management_number=row.bd_mgt_sn,
    )


def _region_from_geometry_lookup(row: GeometryLookup) -> RegionV2 | None:
    if not any((row.sig_cd, row.bjd_cd, row.sido, row.sigungu, row.eup_myeon_dong, row.li)):
        return None
    return RegionV2(
        sig_cd=row.sig_cd,
        bjd_cd=row.bjd_cd,
        sido=row.sido,
        sigungu=row.sigungu,
        legal_dong=row.eup_myeon_dong,
    )


def _geocode_point_precision(response: GeocodeResponse) -> V2PointPrecision | None:
    if response.x_extension and response.x_extension.national_point_number:
        return "grid_cell"
    return None


def _address_from_v1(
    *,
    full: str,
    address_type: AddressType | None,
    structure: AddressStructure | None,
    metadata: dict[str, Any],
    postal_code: str | None = None,
) -> AddressV2:
    return AddressV2(
        type=address_type,
        full=full,
        road_address=full if address_type == "road" else None,
        parcel_address=full if address_type == "parcel" else None,
        postal_code=postal_code or _as_str(metadata.get("zip_no")),
        legal_dong_code=(
            structure.level4LC if structure and len(structure.level4LC or "") >= 8 else None
        ),
        admin_dong_code=structure.level4AC if structure else None,
        road_name=structure.level5 if structure else None,
        road_name_code=_as_str(metadata.get("rncode_full")),
        building_management_number=_as_str(metadata.get("bd_mgt_sn")),
    )


def _region_from_structure(structure: AddressStructure | None) -> RegionV2 | None:
    if structure is None:
        return None
    if not any(
        (
            structure.level1,
            structure.level2,
            structure.level4L,
            structure.level4LC,
            structure.level4A,
            structure.level4AC,
        )
    ):
        return None
    code = structure.level4LC
    # level4LC carries the resolved region code: 2-digit 시도(ctprvn), 5-digit 시군구,
    # 8/10-digit 법정동. Preserve the 2-digit 시도 code as sig_cd too — region_geometry()
    # resolves a 2-digit sig_cd via the ctprvn query, so 시도-level district candidates can
    # still be enriched (T-266 review #317). sig_cd's contract already allows 2 or 5 digits.
    if code and len(code) >= 5:
        sig_cd: str | None = code[:5]
    elif code and len(code) == 2:
        sig_cd = code
    else:
        sig_cd = None
    bjd_cd = code if code and len(code) >= 8 else None
    return RegionV2(
        sig_cd=sig_cd,
        bjd_cd=bjd_cd,
        sido=structure.level1,
        sigungu=structure.level2,
        legal_dong=structure.level4L,
        admin_dong=structure.level4A,
    )


def _search_match_kind(item: SearchResultItem) -> V2MatchKind:
    if item.type == "place":
        return "poi"
    if item.type == "district":
        return "region"
    return "road"


def _geocode_metadata(response: GeocodeResponse) -> dict[str, Any]:
    if response.x_extension is None:
        return {}
    return {
        "bd_mgt_sn": response.x_extension.bd_mgt_sn,
        "rncode_full": response.x_extension.rncode_full,
        "bjd_cd": response.x_extension.bjd_cd,
        "zip_no": response.x_extension.zip_no,
        "zip_source": response.x_extension.zip_source,
        "buld_nm": response.x_extension.buld_nm,
        "detail": response.refined.structure.detail if response.refined else None,
        "national_point_number": response.x_extension.national_point_number,
        "region_match": response.x_extension.region_match,
    }


def _source_from_v1(source: ResultSource) -> V2Source:
    if source == "api_vworld":
        return "vworld"
    if source == "api_juso":
        return "juso"
    return "local"


def _as_str(value: object | None) -> str | None:
    if value is None:
        return None
    return str(value)


def _address_full(candidate: CandidateV2) -> str | None:
    return candidate.address.full if candidate.address is not None else None


def _point_key(point: PointV2 | None) -> tuple[float, float] | None:
    if point is None:
        return None
    return (round(point.lon, 7), round(point.lat, 7))


def _to_point_v2(point: Point | None) -> PointV2 | None:
    """Convert internal v1 ``Point{x, y}`` to external v2 ``PointV2{lon, lat}`` (ADR-060 §6)."""
    return None if point is None else PointV2(lon=point.x, lat=point.y)
