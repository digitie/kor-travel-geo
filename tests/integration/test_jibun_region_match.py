"""지번 조회의 읍면 비교와 모호한 답 표시를 독립된 PostGIS schema에서 검증한다."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import text

from kortravelgeo.core.geocoder import geocode
from kortravelgeo.core.v2 import geocode_v2_from_v1
from kortravelgeo.dto.geocode import GeocodeInput, GeocodeResponse
from kortravelgeo.dto.region import RegionHint
from kortravelgeo.dto.v2 import GeocodeV2Input
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.geocode_repo import GeocodeRepository
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database

_SIDO = [("43", "충청북도"), ("36", "세종특별자치시")]
_SIG = [("43130", "충주시"), ("36110", "세종특별자치시")]
_EMD = [
    ("43130310", "중앙탑면"),
    ("43130320", "앙성면"),
    ("43130330", "노은면"),
    ("43130340", "대소원면"),
    ("43130350", "오포읍"),
    ("43130101", "성내동"),
    ("36110250", "조치원읍"),
    ("36110370", "전의면"),
]
_LI = [
    ("4313031021", "탑평리"),
    ("4313031022", "용전리"),
    ("4313032021", "용대리"),
    # 용전리·신흥리·매산리는 한 시군구의 두 면에 있다.
    ("4313033021", "용전리"),
    ("4313033022", "매산리"),
    ("4313034021", "신흥리"),
    ("4313032022", "신흥리"),
    ("4313035021", "매산리"),
    ("3611025032", "신흥리"),
    ("3611037028", "신흥리"),
]
# (관리번호, 시도, 시군구, 읍면동, 리, 법정동코드, 본번, 좌표 출처)
_LOTS = [
    ("b01", "충청북도", "충주시", "중앙탑면", "탑평리", "4313031021", 100, "entrance"),
    # 관리번호와 출입구 좌표가 모두 앞서, 읍면을 비교하지 않으면 늘 이 건물이 나온다.
    ("b02", "충청북도", "충주시", "중앙탑면", "용전리", "4313031022", 100, "entrance"),
    ("b03", "충청북도", "충주시", "노은면", "용전리", "4313033021", 100, "centroid"),
    ("b04", "충청북도", "충주시", "노은면", "용전리", "4313033021", 100, "entrance"),
    # 신흥리는 두 면에 있지만 77번지 건물은 한쪽에만 있다.
    ("b05", "충청북도", "충주시", "대소원면", "신흥리", "4313034021", 77, "entrance"),
    ("b06", "충청북도", "충주시", "성내동", None, "4313010100", 100, "entrance"),
    ("b07", "충청북도", "충주시", "오포읍", "매산리", "4313035021", 5, "entrance"),
    ("b08", "충청북도", "충주시", "노은면", "매산리", "4313033022", 5, "entrance"),
    ("b09", "세종특별자치시", None, "조치원읍", "신흥리", "3611025032", 123, "entrance"),
    ("b10", "세종특별자치시", None, "전의면", "신흥리", "3611037028", 123, "entrance"),
]


@pytest_asyncio.fixture
async def repository():
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostGIS database")
    admin = make_async_engine(Settings(pg_dsn=dsn))
    schema = "jibun_region_" + uuid4().hex
    engine = None
    created = False
    try:
        await require_disposable_database(admin)
        async with admin.begin() as conn:
            await conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        created = True
        engine = make_async_engine(
            Settings(pg_dsn=dsn, pg_search_path=f"{schema},x_extension,public")
        )
        async with engine.begin() as conn:
            for ddl in (
                "CREATE TABLE tl_scco_ctprvn (ctprvn_cd text PRIMARY KEY, ctp_kor_nm text)",
                "CREATE TABLE tl_scco_sig (sig_cd text PRIMARY KEY, sig_kor_nm text)",
                "CREATE TABLE tl_scco_emd (emd_cd text PRIMARY KEY, emd_kor_nm text)",
                "CREATE TABLE tl_scco_li (li_cd text PRIMARY KEY, li_kor_nm text)",
                """
CREATE TABLE mv_geocode_target (
 bd_mgt_sn text, rncode_full text, rn text, buld_mnnm integer, buld_slno integer,
 buld_se_cd text, buld_nm text, bjd_cd text, adm_cd text, adm_kor_nm text, mntn_yn text,
 lnbr_mnnm integer, lnbr_slno integer, zip_no text, si_nm text, sgg_nm text, emd_nm text,
 li_nm text, pnu text, pt_source text, pt_4326 geometry(Point,4326)
)""",
            ):
                await conn.execute(text(ddl))
            for table, columns, rows in (
                ("tl_scco_ctprvn", "ctprvn_cd, ctp_kor_nm", _SIDO),
                ("tl_scco_sig", "sig_cd, sig_kor_nm", _SIG),
                ("tl_scco_emd", "emd_cd, emd_kor_nm", _EMD),
                ("tl_scco_li", "li_cd, li_kor_nm", _LI),
            ):
                await conn.execute(
                    text(f"INSERT INTO {table} ({columns}) VALUES (:code, :name)"),
                    [{"code": code, "name": name} for code, name in rows],
                )
            await conn.execute(
                text("""
INSERT INTO mv_geocode_target
 (bd_mgt_sn, si_nm, sgg_nm, emd_nm, li_nm, bjd_cd, mntn_yn, lnbr_mnnm, lnbr_slno,
  pt_source, pt_4326)
VALUES (:key, :si, :sgg, :emd, :li, :bjd, '0', :main, 0, :source,
        ST_SetSRID(ST_MakePoint(127.8, 36.9), 4326))
"""),
                [
                    dict(
                        zip(
                            ("key", "si", "sgg", "emd", "li", "bjd", "main", "source"),
                            lot,
                            strict=True,
                        )
                    )
                    for lot in _LOTS
                ],
            )
        yield GeocodeRepository(engine)
    finally:
        if engine is not None:
            await engine.dispose()
        if created:
            async with admin.begin() as conn:
                await conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        await admin.dispose()


async def _find(
    repository: GeocodeRepository, address: str, hint: RegionHint | None = None
) -> tuple[str | None, str | None, list[str | None], float | None]:
    """(첫 후보 관리번호, 행정구역 판정, 나머지 후보, 신뢰도)."""
    response: GeocodeResponse = await geocode(
        repository, GeocodeInput(address=address, type="parcel"), region_hint=hint
    )
    extension = response.x_extension
    if extension is None:
        assert response.status == "NOT_FOUND"
        return None, None, [], None
    others = [other.bd_mgt_sn for other in extension.alternatives or ()]
    return extension.bd_mgt_sn, extension.region_match, others, extension.confidence


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "expected"),
    [
        # 같은 이름의 리는 입력한 읍면의 것만 준다.
        ("충청북도 충주시 노은면 용전리 100", ("b04", "exact", [], 1.0)),
        ("충청북도 충주시 중앙탑면 용전리 100", ("b02", "exact", [], 1.0)),
        ("세종특별자치시 전의면 신흥리 123", ("b10", "exact", [], 1.0)),
        ("충청북도 충주시 성내동 100", ("b06", "exact", [], 1.0)),
        # 입력한 면에 그 번지가 없으면 다른 면의 답으로 바꾸지 않는다.
        ("충청북도 충주시 앙성면 신흥리 77", (None, None, [], None)),
        ("충청북도 충주시 앙성면 탑평리 100", (None, None, [], None)),
        # 읍면이 없으면: 하나뿐인 리는 찾고, 둘 이상이면 모호하다고 알린다.
        ("충청북도 충주시 탑평리 100", ("b01", "exact", [], 1.0)),
        ("충청북도 충주시 용전리 100", ("b02", "ambiguous", ["b04"], 0.5)),
        ("세종특별자치시 신흥리 123", ("b09", "ambiguous", ["b10"], 0.5)),
        # 번지가 한쪽에만 있어도 어느 신흥리인지는 정할 수 없다.
        ("충청북도 충주시 신흥리 77", ("b05", "ambiguous", [], 0.5)),
        # 면까지만 적으면 그 면의 여러 리 가운데 하나를 정할 수 없다.
        ("충청북도 충주시 중앙탑면 100", ("b01", "ambiguous", ["b02"], 0.5)),
        # 이름이 바뀐 읍면: 그 리가 한 곳뿐이면 찾고, 둘 이상이면 모호하다고 알린다.
        ("충청북도 충주시 가금면 탑평리 100", ("b01", "eup_myeon_changed", [], 0.9)),
        ("충청북도 충주시 가금면 용전리 100", ("b02", "ambiguous", ["b04"], 0.5)),
        # 면이 읍으로 바뀐 곳은 같은 이름의 리가 다른 면에 있어도 정해진다.
        ("충청북도 충주시 오포면 매산리 5", ("b07", "eup_myeon_changed", [], 0.9)),
    ],
)
async def test_jibun_lookup_compares_eup_myeon(repository, address, expected) -> None:
    assert await _find(repository, address) == expected


@pytest.mark.asyncio
async def test_legal_dong_hint_resolves_ambiguous_ri(repository) -> None:
    hint = RegionHint(bjd_cd="4313033021")
    assert await _find(repository, "충청북도 충주시 용전리 100", hint) == ("b04", "exact", [], 1.0)
    assert await _find(repository, "용전리 100", hint) == ("b04", "exact", [], 1.0)


@pytest.mark.asyncio
async def test_v2_marks_ambiguous_answer_and_lists_every_candidate(repository) -> None:
    address = "충청북도 충주시 용전리 100"
    response = await geocode(repository, GeocodeInput(address=address, type="parcel"))

    v2 = geocode_v2_from_v1(GeocodeV2Input(query=address), response)
    assert v2.status == "OK"
    assert v2.ambiguous is True
    assert [(c.metadata["bd_mgt_sn"], c.confidence) for c in v2.candidates] == [
        ("b02", 0.5),
        ("b04", 0.5),
    ]
    assert [c.address.full for c in v2.candidates if c.address] == [
        "충청북도 충주시 중앙탑면 용전리 100",
        "충청북도 충주시 노은면 용전리 100",
    ]
    # 후보 수를 줄여도 모호하다는 표시는 남는다.
    limited = geocode_v2_from_v1(GeocodeV2Input(query=address, limit=1), response)
    assert len(limited.candidates) == 1
    assert limited.ambiguous is True

    exact = await geocode(
        repository, GeocodeInput(address="충청북도 충주시 노은면 용전리 100", type="parcel")
    )
    assert geocode_v2_from_v1(GeocodeV2Input(query=address), exact).ambiguous is False
