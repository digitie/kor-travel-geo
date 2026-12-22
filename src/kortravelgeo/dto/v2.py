"""Version 2 API DTOs with provider-neutral candidate responses."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Literal
from uuid import uuid4

from kortravelcommon.geo_data_version import DATA_TOKEN_PATTERN
from pydantic import Field, FiniteFloat, field_validator, model_validator
from pydantic_core import PydanticCustomError

from kortravelgeo.dto.common import (
    CRS,
    KOREA_LON_LAT_BOUNDS_MESSAGE,
    AddressType,
    FrozenModel,
    Page,
    Status,
    is_korea_lon_lat,
    reject_control_characters,
)
from kortravelgeo.dto.region import RegionHint, validate_region_hint_consistency

V2Source = Literal["local", "vworld", "juso"]
# Published v2 enums carry only values the server actually emits (ADR-060 §2). Reserved/planned
# values are documented in docs/api-reference/v2/conventions.md §2 "예약 목록" and added back to
# the Literal (with typegen) only when a producer exists:
#   match_kind: "detail" (typed 상세주소) — reserved, no producer.
#   point_precision: "exact"/"interpolated"/"approximate" — reserved, no producer.
V2MatchKind = Literal["road", "parcel", "keyword", "region", "sppn", "poi"]
V2FallbackMode = Literal["none", "auto", "api"]
ExternalUnavailableReason = Literal[
    "not_configured", "busy", "quota_exceeded", "timeout", "provider_error"
]
V2PointPrecision = Literal["centroid", "grid_cell"]
V2GeometryKind = Literal["building", "region", "road"]
RegionWithinRadiusLevel = Literal["sido", "sigungu", "emd"]
RegionWithinRadiusRelation = Literal["contains", "overlaps"]


#: dv1- + 32 lowercase hex chars (kortravelgeo.core.dataset_version.VERSION_TOKEN_RE) — dto
#: cannot import core (layered architecture), so the pattern is duplicated here deliberately.
_VERSION_TOKEN_PATTERN = r"^dv1-[0-9a-f]{32}$"


class DatasetRef(FrozenModel):
    """The local dataset an answer was computed from (ADR-069 D7).

    ``data_token`` is the change signal — compare it for equality; when it is absent the
    consumer cannot judge whether data changed. ``version_token`` identifies the release and
    is for observation only. Even when a candidate came from an external provider
    (``candidates[].source`` is ``vworld``/``juso``), this is the version of the local dataset.
    """

    version_token: str = Field(pattern=_VERSION_TOKEN_PATTERN)
    data_token: str | None = Field(default=None, pattern=DATA_TOKEN_PATTERN)


class BBoxV2(FrozenModel):
    """EPSG:4326 bounding box in external `(lon, lat)` order."""

    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float

    @model_validator(mode="after")
    def validate_order(self) -> BBoxV2:
        if self.min_lon >= self.max_lon or self.min_lat >= self.max_lat:
            msg = "bbox minimum coordinates must be less than maximum coordinates"
            raise ValueError(msg)
        return self


class PointV2(FrozenModel):
    """External v2 candidate coordinate in ``(lon, lat)`` order (ADR-060 §6).

    v1 vworld exposes ``Point{x, y}``; v2 uses ``lon``/``lat`` to match its input naming.
    """

    lon: FiniteFloat
    lat: FiniteFloat


class AddressV2(FrozenModel):
    """Provider-neutral address projection."""

    type: AddressType | None = None
    full: str
    road_address: str | None = None
    parcel_address: str | None = None
    postal_code: str | None = None
    legal_dong_code: str | None = None
    admin_dong_code: str | None = None
    road_name: str | None = None
    road_name_code: str | None = None
    building_management_number: str | None = None


class RegionV2(FrozenModel):
    sig_cd: str | None = None
    bjd_cd: str | None = None
    sido: str | None = None
    sigungu: str | None = None
    eup_myeon_dong: str | None = None
    legal_dong: str | None = None
    admin_dong: str | None = None


class PlaceV2(FrozenModel):
    name: str
    category_code: str | None = None
    category_name: str | None = None
    phone: str | None = None
    url: str | None = None


class GeometryV2(FrozenModel):
    kind: V2GeometryKind
    crs: CRS = "EPSG:4326"
    geojson: dict[str, Any]
    source_table: str | None = None


class GeometryErrorV2(FrozenModel):
    """좌표는 확보했지만 보조 geometry SQL이 제한 시간에 끝나지 않은 부분 실패."""

    code: Literal["statement_timeout"] = "statement_timeout"
    retryable: Literal[True] = True


class CandidateV2(FrozenModel):
    confidence: float = Field(ge=0.0, le=1.0)
    match_kind: V2MatchKind
    address: AddressV2 | None = None
    point: PointV2 | None = None
    point_precision: V2PointPrecision | None = None
    distance_m: float | None = Field(default=None, ge=0.0)
    bbox: BBoxV2 | None = None
    geometry: GeometryV2 | None = None
    geometry_error: GeometryErrorV2 | None = None
    region: RegionV2 | None = None
    place: PlaceV2 | None = None
    source: V2Source = Field(
        default="local",
        description=(
            "후보 출처. vworld는 fallback='auto'(옛 시도 이름 주소)와 'api', juso는 'api'에서만 "
            "발신한다(ADR-060 §2)."
        ),
    )
    metadata: dict[str, Any] = Field(default_factory=dict)


class GeocodeV2Input(FrozenModel):
    key: Any = Field(default=None, exclude=True)
    query: str | None = Field(default=None, min_length=1, max_length=200)
    road_address: str | None = Field(default=None, min_length=1, max_length=200)
    jibun_address: str | None = Field(default=None, min_length=1, max_length=200)
    keyword: str | None = Field(default=None, min_length=1, max_length=200)
    sig_cd: str | None = Field(default=None, pattern=r"^(\d{2}|\d{5})$")
    bjd_cd: str | None = Field(default=None, pattern=r"^(\d{8}|\d{10})$")
    bbox: BBoxV2 | None = None
    limit: int = Field(default=10, ge=1, le=100)
    fallback: V2FallbackMode = Field(
        default="auto",
        description=(
            "none: 외부에 묻지 않는다. auto: 지금은 없는 시도 이름(강원도·전라북도·전라남도·"
            "광주광역시 등)이 적힌 주소를 로컬에서 찾지 못했을 때만 VWorld에 묻는다. "
            "api: 로컬에서 찾지 못하면 항상 VWorld·Juso에 묻는다. "
            "sig_cd·bjd_cd를 함께 주면 외부에 묻지 않는다."
        ),
    )
    include_geometry: bool = False

    @field_validator("query", "road_address", "jibun_address", "keyword")
    @classmethod
    def reject_text_control_characters(cls, value: str | None) -> str | None:
        return reject_control_characters(value)

    @model_validator(mode="after")
    def require_query_surface(self) -> GeocodeV2Input:
        if not any((self.query, self.road_address, self.jibun_address, self.keyword)):
            msg = "one of query, road_address, jibun_address, or keyword is required"
            raise ValueError(msg)
        validate_region_hint_consistency(self.sig_cd, self.bjd_cd)
        return self

    @property
    def region_hint(self) -> RegionHint | None:
        if self.sig_cd is None and self.bjd_cd is None:
            return None
        return RegionHint(sig_cd=self.sig_cd, bjd_cd=self.bjd_cd)


class ExternalLookupV2(FrozenModel):
    """``fallback='auto'``가 외부에 물어본 결과. 묻지 않았으면 응답에 없다."""

    provider: Literal["vworld"] = "vworld"
    status: Literal["found", "not_found", "unavailable"] = Field(
        description=(
            "found: 외부 답을 후보로 썼다. not_found: 외부에도 없다. unavailable: 확인하지 "
            "못했다. 이때 status=NOT_FOUND는 주소가 없다는 뜻이 아니다."
        )
    )
    reason: ExternalUnavailableReason | None = None
    retryable: bool = False


class GeocodeV2Response(FrozenModel):
    status: Status
    query_id: str = Field(default_factory=lambda: uuid4().hex)
    input: GeocodeV2Input
    candidates: tuple[CandidateV2, ...] = ()
    region_hint_applied: RegionHint | None = None
    ambiguous: bool = Field(
        default=False,
        description=(
            "입력한 주소나 행정구역 이름만으로 위치를 하나로 정할 수 없으면 true. 첫 후보를 "
            "정답으로 쓰지 말고 상위 행정구역을 더해 다시 묻거나 사용자가 고르게 한다. 후보의 "
            "confidence는 0.5를 넘지 않는다. 시도나 시군구가 없는 주소의 외부 답은 후보가 하나여도 "
            "true일 수 있다."
        ),
    )
    external_lookup: ExternalLookupV2 | None = None
    # ADR-069 D7: the local dataset behind this answer; omitted when no release is active.
    dataset: DatasetRef | None = None


class ReverseV2Input(FrozenModel):
    key: Any = Field(default=None, exclude=True)
    lon: FiniteFloat
    lat: FiniteFloat
    crs: CRS = "EPSG:4326"
    include_region: bool = True
    include_zipcode: bool = True
    radius_m: int = Field(default=200, ge=1, le=2_000)
    sig_cd: str | None = Field(default=None, pattern=r"^(\d{2}|\d{5})$")
    bjd_cd: str | None = Field(default=None, pattern=r"^(\d{8}|\d{10})$")
    include_geometry: bool = False

    @model_validator(mode="after")
    def validate_korea_lon_lat(self) -> ReverseV2Input:
        if not is_korea_lon_lat(self.lon, self.lat):
            raise PydanticCustomError(
                "kor_travel_geo.coordinate_bounds",
                KOREA_LON_LAT_BOUNDS_MESSAGE,
            )
        validate_region_hint_consistency(self.sig_cd, self.bjd_cd)
        return self

    @property
    def region_hint(self) -> RegionHint | None:
        if self.sig_cd is None and self.bjd_cd is None:
            return None
        return RegionHint(sig_cd=self.sig_cd, bjd_cd=self.bjd_cd)


class ReverseV2Response(FrozenModel):
    status: Status
    query_id: str = Field(default_factory=lambda: uuid4().hex)
    input: ReverseV2Input
    candidates: tuple[CandidateV2, ...] = ()
    region_hint_applied: RegionHint | None = None
    # ADR-069 D7: the local dataset behind this answer; omitted when no release is active.
    dataset: DatasetRef | None = None


class SearchV2Input(Page):
    key: Any = Field(default=None, exclude=True)
    query: str = Field(min_length=1, max_length=200)
    type: Literal["address", "place", "district", "road", "category"] = "address"
    category_group_code: str | None = Field(default=None, min_length=1, max_length=20)
    sig_cd: str | None = Field(default=None, pattern=r"^(\d{2}|\d{5})$")
    bjd_cd: str | None = Field(default=None, pattern=r"^(\d{8}|\d{10})$")
    bbox: BBoxV2 | None = None
    include_geometry: bool = False

    @model_validator(mode="after")
    def validate_region_hint(self) -> SearchV2Input:
        validate_region_hint_consistency(self.sig_cd, self.bjd_cd)
        return self

    @property
    def region_hint(self) -> RegionHint | None:
        if self.sig_cd is None and self.bjd_cd is None:
            return None
        return RegionHint(sig_cd=self.sig_cd, bjd_cd=self.bjd_cd)


class SearchV2Response(FrozenModel):
    status: Status
    query_id: str = Field(default_factory=lambda: uuid4().hex)
    input: SearchV2Input
    candidates: tuple[CandidateV2, ...] = ()
    total: int = Field(default=0, ge=0)
    region_hint_applied: RegionHint | None = None
    # ADR-069 D7: the local dataset behind this answer; omitted when no release is active.
    dataset: DatasetRef | None = None


class RegionWithinRadiusCenter(FrozenModel):
    """Query center in external `(lon, lat)` order."""

    lon: float = Field(ge=-180.0, le=180.0)
    lat: float = Field(ge=-90.0, le=90.0)


class RegionWithinRadiusItem(FrozenModel):
    """Administrative region intersecting a POI radius."""

    code: str = Field(min_length=2, max_length=8)
    name: str | None = None
    relation: RegionWithinRadiusRelation


class RegionsWithinRadiusInput(FrozenModel):
    key: Any = Field(default=None, exclude=True)
    lon: float = Field(ge=-180.0, le=180.0)
    lat: float = Field(ge=-90.0, le=90.0)
    radius_km: float = Field(default=3.0, gt=0.0, le=500.0)
    levels: tuple[RegionWithinRadiusLevel, ...] = ("sigungu", "emd")

    @field_validator("levels", mode="before")
    @classmethod
    def dedupe_levels(cls, value: object) -> object:
        if value is None:
            return ("sigungu", "emd")
        if isinstance(value, str):
            values: Sequence[object] = (value,)
        elif isinstance(value, Sequence):
            values = value
        else:
            return value
        return tuple(dict.fromkeys(values))

    @model_validator(mode="after")
    def require_levels(self) -> RegionsWithinRadiusInput:
        if not self.levels:
            msg = "levels must include at least one of sido, sigungu, or emd"
            raise ValueError(msg)
        return self

    @property
    def center(self) -> RegionWithinRadiusCenter:
        return RegionWithinRadiusCenter(lon=self.lon, lat=self.lat)


class RegionsWithinRadiusResponse(FrozenModel):
    status: Status
    query_id: str = Field(default_factory=lambda: uuid4().hex)
    input: RegionsWithinRadiusInput
    center: RegionWithinRadiusCenter
    radius_km: float = Field(gt=0.0, le=500.0)
    sido: tuple[RegionWithinRadiusItem, ...] = ()
    sigungu: tuple[RegionWithinRadiusItem, ...] = ()
    emd: tuple[RegionWithinRadiusItem, ...] = ()
    # ADR-069 D7: the local dataset behind this answer; omitted when no release is active.
    dataset: DatasetRef | None = None


class DatasetVersionEntry(FrozenModel):
    """One serving release, projected to the external dataset-version contract (ADR-067 D2).

    ``reference_months``/``reference_months_mixed`` are omitted from the wire response when
    normalization fails entirely (``response_model_exclude_none``) — the version_token
    remains the only trustworthy change signal in that case (design doc §1.1).
    """

    version_token: str
    activated_at: datetime
    change_type: Literal["full", "delta"]
    reference_months: dict[str, str] | None = None
    # bool | None (not bool = False): reference_months_mixed must be omitted alongside
    # reference_months on the wire, not survive as a literal `false` — exclude_none only
    # strips None, so the caller passes None explicitly whenever reference_months is absent
    # (admin_repo._dataset_version_entry), never a default here.
    reference_months_mixed: bool | None = None
    # T-325a (ADR-069 D8): serving-content token. Equal ⇒ same data; omitted for a release
    # without a fingerprint, which a consumer reads as "cannot judge" (not "changed").
    data_token: str | None = Field(default=None, pattern=DATA_TOKEN_PATTERN)


class DatasetVersionInput(FrozenModel):
    known_version: str | None = Field(default=None, pattern=_VERSION_TOKEN_PATTERN)


class DatasetVersionResponse(FrozenModel):
    status: Status
    query_id: str = Field(default_factory=lambda: uuid4().hex)
    input: DatasetVersionInput
    available: bool
    changed: bool | None = None
    known_version_found: bool | None = None
    current: DatasetVersionEntry | None = None


class DatasetHistoryInput(FrozenModel):
    since_version: str | None = Field(default=None, pattern=_VERSION_TOKEN_PATTERN)
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, min_length=1, max_length=512)


class DatasetHistoryResponse(FrozenModel):
    status: Status
    query_id: str = Field(default_factory=lambda: uuid4().hex)
    input: DatasetHistoryInput
    since_found: bool | None = None
    entries: tuple[DatasetVersionEntry, ...] = ()
    next_cursor: str | None = None


class V2ErrorDetail(FrozenModel):
    """Structured v2 error detail (ADR-060 §4)."""

    code: str
    message: str
    hint: str | None = None
    field: str | None = None


class V2ErrorEnvelope(FrozenModel):
    """v2 4xx/5xx error envelope sharing the success trace key ``query_id`` (ADR-060 §4).

    Replaces the legacy ``{response:{errorCode,...}}`` shape for v2 API validation/domain errors.
    Cross-cutting infra gates (GeoIP 403) keep the shared legacy shape across all surfaces.
    """

    status: Literal["ERROR"]
    # always emitted by the error builder (responses.py `_v2_error_payload`), so required in
    # the published schema — a stable trace key for generated clients (#319 review).
    query_id: str
    error: V2ErrorDetail
