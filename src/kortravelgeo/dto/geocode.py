"""Geocode request and response DTOs."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_serializer, field_validator

from .address import RefinedAddress
from .common import (
    CRS,
    AddressType,
    FrozenModel,
    Point,
    ResultSource,
    ServiceMeta,
    Status,
    ZipSource,
    reject_control_characters,
)

FallbackMode = Literal["off", "local_only", "api"]
# 입력한 행정구역을 어떻게 맞췄는가.
# exact: 입력으로 법정동 하나가 정해졌다. 폐지된 법정동 목록에 있는 옛 이름과, 면이 같은 이름의
#   읍으로 승격된 곳을 포함한다.
# eup_myeon_changed: 입력한 읍면이 지금도 옛 목록에도 없고, 이름이 맞는 법정동이 한 곳뿐이라
#   그곳으로 찾았다(추정).
# ambiguous: 입력에 맞는 구역이 둘 이상이라 하나로 정할 수 없다. 도로명 주소와 외부 답에도 쓴다.
JibunRegionMatch = Literal["exact", "eup_myeon_changed", "ambiguous"]
VWorldAddressType = Literal["ROAD", "PARCEL"]


class GeocodeInput(FrozenModel):
    address: str = Field(min_length=1, max_length=200)
    type: AddressType = "road"
    crs: CRS = "EPSG:4326"
    refine: bool = True
    simple: bool = False
    fallback: FallbackMode = "local_only"

    @field_validator("address")
    @classmethod
    def reject_address_control_characters(cls, value: str) -> str:
        return reject_control_characters(value) or value

    @field_serializer("type", return_type=VWorldAddressType)
    def serialize_type(self, value: AddressType) -> VWorldAddressType:
        return "ROAD" if value == "road" else "PARCEL"


class GeocodeResult(FrozenModel):
    crs: CRS = "EPSG:4326"
    point: Point


class SppnMakareaContext(FrozenModel):
    sig_cd: str
    makarea_id: str
    makarea_nm: str | None = None
    ntfc_yn: str | None = None
    ntfc_de: str | None = None
    mvm_res_cd: str | None = None
    source_file: str | None = None
    source_yyyymm: str | None = None
    area_m2: float | None = Field(default=None, ge=0.0)


class GeocodeAlternative(FrozenModel):
    """입력에 맞는 구역이 둘 이상일 때의 다른 후보."""

    # 도로명 주소와 지번이 함께 후보일 수 있다("중구 남성로 108").
    type: VWorldAddressType
    refined: RefinedAddress
    point: Point | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    bd_mgt_sn: str | None = None
    rncode_full: str | None = None
    bjd_cd: str | None = None
    zip_no: str | None = None
    buld_nm: str | None = None


class GeocodeExtension(FrozenModel):
    source: ResultSource = "local"
    confidence: float = Field(ge=0.0, le=1.0)
    bd_mgt_sn: str | None = None
    rncode_full: str | None = None
    bjd_cd: str | None = None
    zip_no: str | None = None
    zip_source: ZipSource | None = None
    buld_nm: str | None = None
    national_point_number: str | None = None
    sppn_makarea: SppnMakareaContext | None = None
    region_match: JibunRegionMatch | None = Field(
        default=None,
        description=(
            "입력한 행정구역을 맞춘 방법. ambiguous이면 입력에 맞는 구역이 둘 이상이라 답을 하나로 "
            "정할 수 없다. 로컬에서 찾은 나머지 후보는 alternatives에 있다. 외부 답(api_vworld, "
            "api_juso)은 후보 하나만 오므로 alternatives가 없어도 ambiguous일 수 있다."
        ),
    )
    alternatives: tuple[GeocodeAlternative, ...] | None = None


class GeocodeResponse(FrozenModel):
    service: ServiceMeta
    status: Status
    input: GeocodeInput
    refined: RefinedAddress | None = None
    result: GeocodeResult | None = None
    x_extension: GeocodeExtension | None = None
