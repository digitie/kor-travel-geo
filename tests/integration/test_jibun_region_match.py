"""지번 조회의 읍면 비교와 모호한 답 표시를 독립된 PostGIS schema에서 검증한다."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import text

from kortravelgeo.core.geocoder import geocode
from kortravelgeo.core.normalize import parse_address
from kortravelgeo.core.v2 import geocode_v2_from_v1
from kortravelgeo.dto.geocode import GeocodeInput, GeocodeResponse
from kortravelgeo.dto.region import RegionHint
from kortravelgeo.dto.v2 import GeocodeV2Input
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.geocode_repo import GeocodeRepository
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database

_SIDO = [
    ("43", "충청북도"),
    ("36", "세종특별자치시"),
    ("48", "경상남도"),
    ("41", "경기도"),
    ("12", "전남광주통합특별시"),
    ("28", "인천광역시"),
    ("26", "부산광역시"),
    ("27", "대구광역시"),
    ("52", "전북특별자치도"),
    ("47", "경상북도"),
    ("51", "강원특별자치도"),
]
_SIG = [
    ("43130", "충주시"),
    ("43770", "음성군"),
    ("36110", "세종특별자치시"),
    ("48330", "양산시"),
    ("41610", "광주시"),
    ("12150", "순천시"),
    ("12210", "동구"),
    # 옛 인천 중구는 두 구로 나뉘었다. 중구라는 이름은 이제 부산에만 있다.
    ("28125", "제물포구"),
    ("28155", "영종구"),
    ("26110", "중구"),
    ("27710", "달성군"),
    ("28200", "남동구"),
    ("26230", "부산진구"),
    ("41285", "고양시 일산동구"),
    ("41287", "고양시 일산서구"),
    ("48121", "창원시 의창구"),
    ("48123", "창원시 성산구"),
    ("48125", "창원시 마산합포구"),
    ("48129", "창원시 진해구"),
    ("41111", "수원시 장안구"),
    ("41115", "수원시 팔달구"),
    ("52111", "전주시 완산구"),
    ("52113", "전주시 덕진구"),
    ("41131", "성남시 수정구"),
    ("41135", "성남시 분당구"),
    ("41595", "화성시 병점구"),
    ("41597", "화성시 동탄구"),
    # 이름이 같은 시군구. 남구는 광역시의 구이면서 포항시의 구이기도 하다.
    ("26290", "남구"),
    ("27200", "남구"),
    ("47111", "포항시 남구"),
    ("51820", "고성군"),
    ("48820", "고성군"),
]
_EMD = [
    ("43130385", "중앙탑면"),
    ("43130320", "앙성면"),
    ("43130330", "노은면"),
    ("43130340", "대소원면"),
    ("43130350", "오포읍"),
    ("43130101", "성내동"),
    ("36110250", "조치원읍"),
    ("36110370", "전의면"),
    ("43770350", "삼성면"),
    ("48330113", "용당동"),
    ("48330114", "삼호동"),
    ("48330320", "원동면"),
    ("41610107", "삼동"),
    ("41610259", "곤지암읍"),
    ("12150101", "장천동"),
    ("12210101", "장천동"),
    ("28125108", "중앙동1가"),
    ("28155103", "운서동"),
    ("26110106", "중앙동1가"),
    ("41595101", "진안동"),
    ("41595103", "능동"),
    ("41597101", "능동"),
    ("27710256", "유가읍"),
    ("26290106", "대연동"),
    ("27200101", "상도동"),
    ("47111108", "상도동"),
    ("47111109", "대잠동"),
    ("51820250", "거진읍"),
    ("48820250", "고성읍"),
    ("48125101", "월영동"),
    ("48121103", "용호동"),
    ("48123109", "용호동"),
    ("41115141", "인계동"),
]
_LI = [
    ("4313038521", "탑평리"),
    ("4313038526", "용전리"),
    ("4313032021", "용대리"),
    # 용전리·신흥리·매산리는 한 시군구의 두 면에 있다.
    ("4313033021", "용전리"),
    ("4313033022", "매산리"),
    ("4313034021", "신흥리"),
    ("4313032022", "신흥리"),
    ("4313035021", "매산리"),
    ("3611025032", "신흥리"),
    ("3611037028", "신흥리"),
    ("4377035031", "용대리"),
    ("4833032022", "용당리"),
    ("4161025921", "삼리"),
    ("5182025021", "거진리"),
    ("4882025021", "성내리"),
]
# (관리번호, 시도, 시군구, 읍면동, 리, 법정동코드, 번지, 좌표 출처)
_LOTS = [
    ("b01", "충청북도", "충주시", "중앙탑면", "탑평리", "4313038521", 100, "entrance"),
    # 관리번호와 출입구 좌표가 모두 앞서, 읍면을 비교하지 않으면 늘 이 건물이 나온다.
    ("b02", "충청북도", "충주시", "중앙탑면", "용전리", "4313038526", 100, "entrance"),
    ("b03", "충청북도", "충주시", "노은면", "용전리", "4313033021", 100, "centroid"),
    ("b04", "충청북도", "충주시", "노은면", "용전리", "4313033021", 100, "entrance"),
    # 신흥리는 두 면에 있지만 77번지 건물은 한쪽에만 있다.
    ("b05", "충청북도", "충주시", "대소원면", "신흥리", "4313034021", 77, "entrance"),
    ("b06", "충청북도", "충주시", "성내동", None, "4313010100", 100, "entrance"),
    ("b07", "충청북도", "충주시", "오포읍", "매산리", "4313035021", 5, "entrance"),
    ("b08", "충청북도", "충주시", "노은면", "매산리", "4313033022", 5, "entrance"),
    ("b09", "세종특별자치시", None, "조치원읍", "신흥리", "3611025032", 123, "entrance"),
    ("b10", "세종특별자치시", None, "전의면", "신흥리", "3611037028", 123, "entrance"),
    # 입력한 읍면이 그 시군구에 없지만 이름이 바뀐 것으로 볼 수 없는 운영 예다.
    ("b11", "경상남도", "양산시", "원동면", "용당리", "4833032022", 208, "entrance"),
    ("b12", "경상남도", "양산시", "용당동", None, "4833011300", 208, "entrance"),
    ("b13", "충청북도", "충주시", "앙성면", "용대리", "4313032021", 120, "entrance"),
    ("b14", "충청북도", "음성군", "삼성면", "용대리", "4377035031", 120, "entrance"),
    ("b15", "경기도", "광주시", "곤지암읍", "삼리", "4161025921", 3, "entrance"),
    ("b16", "경기도", "광주시", "삼동", None, "4161010700", 3, "entrance"),
    ("b17", "경상남도", "양산시", "삼호동", None, "4833011400", 9, "entrance"),
    ("b18", "전남광주통합특별시", "순천시", "장천동", None, "1215010100", 7, "entrance"),
    ("b19", "전남광주통합특별시", "동구", "장천동", None, "1221010100", 8, "entrance"),
    ("b20", "인천광역시", "영종구", "운서동", None, "2815510300", 5, "entrance"),
    ("b21", "인천광역시", "제물포구", "중앙동1가", None, "2812510800", 5, "entrance"),
    ("b22", "부산광역시", "중구", "중앙동1가", None, "2611010600", 5, "entrance"),
    ("b23", "부산광역시", "중구", "중앙동1가", None, "2611010600", 6, "entrance"),
    ("b24", "경기도", "화성시 병점구", "진안동", None, "4159510100", 5, "entrance"),
    ("b25", "경기도", "화성시 병점구", "능동", None, "4159510300", 5, "entrance"),
    ("d01", "부산광역시", "남구", "대연동", None, "2629010600", 10, "entrance"),
    ("d02", "대구광역시", "남구", "상도동", None, "2720010100", 10, "entrance"),
    ("d03", "경상북도", "포항시 남구", "상도동", None, "4711110800", 10, "entrance"),
    ("d04", "경상북도", "포항시 남구", "대잠동", None, "4711110900", 10, "entrance"),
    ("d05", "강원특별자치도", "고성군", "거진읍", "거진리", "5182025021", 12, "entrance"),
    ("d06", "경상남도", "고성군", "고성읍", "성내리", "4882025021", 12, "entrance"),
    ("d07", "경상남도", "창원시 마산합포구", "월영동", None, "4812510100", 1, "entrance"),
    ("d08", "경상남도", "창원시 성산구", "용호동", None, "4812310900", 5, "entrance"),
    ("d09", "경기도", "수원시 팔달구", "인계동", None, "4111514100", 1111, "entrance"),
    ("d10", "대구광역시", "남구", "상도동", None, "2720010100", 11, "entrance"),
    # 부번과 산 여부만 다른 번지.
    ("a01", "충청북도", "충주시", "중앙탑면", "탑평리", "4313038521", "100-1", "entrance"),
    ("a02", "충청북도", "충주시", "중앙탑면", "탑평리", "4313038521", "산100", "entrance"),
]
# (관리번호, 시군구, 도로명, 건물번호). 전남광주통합특별시의 같은 도로명이다.
_ROADS = [
    ("r01", "순천시", "중앙로", 2),
    ("r02", "동구", "중앙로", 2),
    ("r03", "순천시", "중앙로", 3),
    ("r04", "순천시", "무등산자락길", 2),
    ("r05", "동구", "무등산자락길", 2),
]
# (관리번호, 시도, 시군구, 법정동코드, 도로명, 건물번호). 없어진 시군구의 땅에 있는 도로명 주소다.
_ROADS_IN_FORMER_SGG = [
    ("n01", "인천광역시", "제물포구", "2812510800", "신포로", 1),
    ("n02", "인천광역시", "영종구", "2815510300", "공항로", 1),
    ("n03", "인천광역시", "제물포구", "2812510800", "겹치는길", 1),
    ("n04", "인천광역시", "영종구", "2815510300", "겹치는길", 1),
    ("n05", "세종특별자치시", None, "3611033021", "부강로", 1),
    ("n06", "부산광역시", "중구", "2611010600", "대청로", 1),
    # 충주시는 지금도 있다. 청주시에만 있는 도로명을 주면 안 된다.
    ("n07", "충청북도", "청주시 청원구", "4311410100", "율량로", 1),
    # 구가 있는 시. 옛 창원시는 지금의 의창구와 성산구뿐이었다.
    ("w01", "경상남도", "창원시 마산합포구", "4812510100", "월영로", 1),
    ("w02", "경상남도", "창원시 성산구", "4812310100", "용호로", 85),
    ("w03", "경상남도", "창원시 마산합포구", "4812510100", "용호로", 85),
    ("w04", "경상남도", "창원시 성산구", "4812310100", "중앙대로", 1),
    ("w05", "경기도", "수원시 팔달구", "4111510100", "정조로", 1),
    ("w06", "전북특별자치도", "전주시 덕진구", "5211310100", "기린대로", 1),
    ("w07", "경기도", "성남시 분당구", "4113510100", "판교역로", 1),
    # 남동구는 이름이 동구로 끝나지만 동구가 아니다.
    # 두 낱말로 띄어 적는 구.
    ("w09", "부산광역시", "부산진구", "2623010100", "중앙대로", 1),
    ("w08", "인천광역시", "남동구", "2820010100", "인주대로", 1),
    # 이름이 같은 시군구의 같은 주소.
    ("s01", "대구광역시", "남구", "2720010100", "희망로", 5),
    ("s02", "경상북도", "포항시 남구", "4711110800", "희망로", 5),
    ("s03", "부산광역시", "남구", "2629010600", "희망로", 6),
    ("s04", "경상북도", "포항시 남구", "4711110800", "희망로", 7),
    ("s05", "강원특별자치도", "고성군", "5182025021", "읍내로", 1),
    ("s06", "경상남도", "고성군", "4882025021", "읍내로", 1),
    ("s07", "부산광역시", "중구", "2611010600", "옛중구길", 1),
    ("s08", "인천광역시", "제물포구", "2812510800", "옛중구길", 1),
]


def _lot_row(lot: tuple) -> dict[str, object]:
    row = dict(zip(("key", "si", "sgg", "emd", "li", "bjd", "lot", "source"), lot, strict=True))
    number = str(row.pop("lot"))
    main, _, sub = number.removeprefix("산").partition("-")
    mntn = "1" if number.startswith("산") else "0"
    return {**row, "mntn": mntn, "main": int(main), "sub": int(sub or 0)}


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
 bd_mgt_sn text, rncode_full text, rn text, rn_nrm text, buld_mnnm integer, buld_slno integer,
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
VALUES (:key, :si, :sgg, :emd, :li, :bjd, :mntn, :main, :sub, :source,
        ST_SetSRID(ST_MakePoint(127.8, 36.9), 4326))
"""),
                [_lot_row(lot) for lot in _LOTS],
            )
            await conn.execute(
                text("""
INSERT INTO mv_geocode_target
 (bd_mgt_sn, si_nm, sgg_nm, rn, rn_nrm, bjd_cd, buld_mnnm, buld_slno, buld_se_cd, pt_source,
  pt_4326)
VALUES (:key, '전남광주통합특별시', :sgg, :rn, :rn, '1200000000', :main, 0, '0', 'entrance',
        ST_SetSRID(ST_MakePoint(127.0, 35.0), 4326))
"""),
                [
                    dict(zip(("key", "sgg", "rn", "main"), road, strict=True)) for road in _ROADS
                ],
            )
            await conn.execute(
                text("""
INSERT INTO mv_geocode_target
 (bd_mgt_sn, si_nm, sgg_nm, bjd_cd, rn, rn_nrm, buld_mnnm, buld_slno, buld_se_cd, pt_source,
  pt_4326)
VALUES (:key, :si, :sgg, :bjd, :rn, :rn, :main, 0, '0', 'entrance',
        ST_SetSRID(ST_MakePoint(126.6, 37.4), 4326))
"""),
                [
                    dict(zip(("key", "si", "sgg", "bjd", "rn", "main"), road, strict=True))
                    for road in _ROADS_IN_FORMER_SGG
                ],
            )
            await conn.execute(
                text("""
CREATE TABLE mv_geocode_text_search AS
SELECT bd_mgt_sn, si_nm, sgg_nm, bjd_cd, left(bjd_cd, 5) AS sig_cd, left(bjd_cd, 2) AS sido_cd,
       rn_nrm, buld_mnnm, buld_slno, buld_se_cd, pt_source
  FROM mv_geocode_target WHERE rn_nrm IS NOT NULL
""")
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
        # 폐지된 법정동 목록에 있는 옛 이름은 지금 법정동 하나로 정해진다.
        ("충청북도 충주시 가금면 탑평리 100", ("b01", "exact", [], 1.0)),
        ("충주시 가금면 탑평리 100", ("b01", "exact", [], 1.0)),
        ("충청북도 충주시 가금면 용전리 100", ("b02", "exact", [], 1.0)),
        ("경상남도 양산시 웅상읍 용당리 208", ("b12", "exact", [], 1.0)),
        ("양산시 웅상읍 용당리 208", ("b12", "exact", [], 1.0)),
        ("경상남도 양산시 웅상읍 삼호리 9", ("b17", "exact", [], 1.0)),
        ("경기도 화성군 태안읍 진안리 5", ("b24", "exact", [], 1.0)),
        # 목록에 있는 곳에 그 번지가 없으면 이름이 같은 다른 면의 답으로 바꾸지 않는다.
        ("충청북도 충주시 가금면 용전리 101", (None, None, [], None)),
        # 옛 구 하나가 나뉜 곳은 동으로 새 구가 정해진다.
        ("인천광역시 중구 운서동 5", ("b20", "exact", [], 1.0)),
        ("인천 중구 중앙동1가 5", ("b21", "exact", [], 1.0)),
        # 옛 이름의 동이 두 구로 나뉘었으면 번지가 한쪽에만 있어도 모호하다.
        ("경기도 화성시 능동 5", ("b25", "ambiguous", [], 0.5)),
        # 시도가 없으면 지금의 부산 중구와 옛 인천 중구가 모두 맞는다.
        ("중구 중앙동1가 6", ("b23", "ambiguous", [], 0.5)),
        ("중구 운서동 5", ("b20", "exact", [], 1.0)),
        # 목록에 없는 이름은 추정한다. 그 리가 한 곳뿐이면 찾고, 둘 이상이면 모호하다고 알린다.
        ("충청북도 충주시 없던면 탑평리 100", ("b01", "eup_myeon_changed", [], 0.7)),
        ("충청북도 충주시 없던면 용전리 100", ("b02", "ambiguous", ["b04"], 0.5)),
        # 면이 읍으로 바뀐 곳은 같은 이름의 리가 다른 면에 있어도 정해진다.
        ("충청북도 충주시 오포면 매산리 5", ("b07", "exact", [], 1.0)),
        # 같은 시군구에 그 이름의 동도 있으면 어느 쪽인지 정할 수 없다.
        ("경상남도 양산시 없던읍 용당리 208", ("b11", "ambiguous", ["b12"], 0.5)),
        ("경기도 광주시 광주읍 삼리 3", ("b15", "ambiguous", ["b16"], 0.5)),
        # 그 읍면·리가 같은 시도의 다른 시군구에 있으면 시군구를 잘못 적은 것일 수 있다.
        ("충청북도 충주시 삼성면 용대리 120", ("b13", "ambiguous", ["b14"], 0.5)),
        ("충주시 삼성면 용대리 120", ("b13", "ambiguous", ["b14"], 0.5)),
        # 읍면이 동으로 바뀐 곳. 맞는 법정동이 그 동 하나뿐이다.
        ("경상남도 양산시 없던읍 삼호리 9", ("b17", "eup_myeon_changed", [], 0.7)),
        # 입력한 시군구에 맞는 리나 동이 없으면 다른 시군구의 답을 주지 않는다.
        ("충청북도 음성군 중앙탑면 탑평리 100", (None, None, [], None)),
        # 부번과 산 여부가 다르면 다른 번지다.
        ("충청북도 충주시 중앙탑면 탑평리 100-1", ("a01", "exact", [], 1.0)),
        ("충청북도 충주시 중앙탑면 탑평리 산 100", ("a02", "exact", [], 1.0)),
        ("충청북도 충주시 중앙탑면 탑평리 100-2", (None, None, [], None)),
        ("충청북도 충주시 가금면 탑평리 산 100", ("a02", "exact", [], 1.0)),
        # 옛 시도 이름이 있으면 그 시도의 법정동만 센다.
        ("전라남도 장천동 7", ("b18", "exact", [], 1.0)),
        ("광주광역시 장천동 7", (None, None, [], None)),
        ("전남광주통합특별시 장천동 7", ("b18", "ambiguous", [], 0.5)),
        # 시도를 빼도 맞는 법정동이 한 곳뿐이면 정해진다.
        ("충주시 중앙탑면 탑평리 100", ("b01", "exact", [], 1.0)),
        ("고성군 거진읍 거진리 12", ("d05", "exact", [], 1.0)),
        ("고성군 고성읍 성내리 12", ("d06", "exact", [], 1.0)),
        ("남구 대연동 10", ("d01", "exact", [], 1.0)),
        # 광역시의 남구와 포항시 남구에 같은 이름의 동이 있다. 번지가 한쪽에만 있어도 모호하다.
        ("남구 상도동 10", ("d02", "ambiguous", ["d03"], 0.5)),
        ("남구 상도동 11", ("d10", "ambiguous", [], 0.5)),
        ("남구 대잠동 10", ("d04", "exact", [], 1.0)),
        ("경상북도 남구 상도동 10", ("d03", "exact", [], 1.0)),
        ("대구광역시 남구 상도동 10", ("d02", "exact", [], 1.0)),
        ("포항시 상도동 10", ("d03", "exact", [], 1.0)),
        ("포항시 남구 상도동 10", ("d03", "exact", [], 1.0)),
        # 시나 구 한쪽만 적은 지번.
        ("경상남도 창원시 월영동 1", ("d07", "exact", [], 1.0)),
        ("경상남도 마산합포구 월영동 1", ("d07", "exact", [], 1.0)),
        ("경남 합포구 월영동 1", ("d07", "exact", [], 1.0)),
        ("경상남도 창원시 용호동 5", ("d08", "ambiguous", [], 0.5)),
        ("경상남도 성산구 용호동 5", ("d08", "exact", [], 1.0)),
        ("경상남도 창원시 성산구 용호동 5", ("d08", "exact", [], 1.0)),
        ("경기도 수원시 인계동 1111", ("d09", "exact", [], 1.0)),
        ("수원시 인계동 1111", ("d09", "exact", [], 1.0)),
        ("팔달구 인계동 1111", ("d09", "exact", [], 1.0)),
        ("경기도 수원시 인계동 1112", (None, None, [], None)),
        # 읍면동 없이 번호만 있으면 한 건뿐이어도 어느 동인지 정할 수 없다.
        ("경상북도 포항시 남구 10", ("d03", "ambiguous", ["d04"], 0.5)),
        ("영종구 5", ("b20", "ambiguous", [], 0.5)),
    ],
)
async def test_jibun_lookup_compares_eup_myeon(repository, address, expected) -> None:
    assert await _find(repository, address) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "expected"),
    [
        # 두 옛 시도에 같은 도로명과 번호가 있다. 한 건만 고르기 전에 옛 시도를 봐야 한다.
        ("광주광역시 중앙로 2", "r02"),
        ("전라남도 중앙로 2", "r01"),
        ("전남광주통합특별시 중앙로 2", "r01"),
        ("광주광역시 중앙로 3", None),
        # 비슷한 도로명으로 대신할 때도 같다.
        ("광주광역시 무등산자락로 2", "r05"),
        ("전남광주통합특별시 무등산자락로 2", "r04"),
    ],
)
async def test_road_lookup_stays_in_the_former_sido(repository, address, expected) -> None:
    response = await geocode(repository, GeocodeInput(address=address, type="road"))
    found = response.x_extension.bd_mgt_sn if response.x_extension else None
    assert found == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "expected"),
    [
        # 옛 인천 중구를 나눈 두 구 가운데 그 주소가 있는 곳을 찾는다.
        ("인천광역시 중구 신포로 1", ("n01", None, [])),
        ("인천광역시 중구 공항로 1", ("n02", None, [])),
        ("인천광역시 중구 겹치는길 1", ("n03", "ambiguous", ["n04"])),
        ("인천광역시 중구 신포로 2", (None, None, [])),
        # 옛 읍·면이 옮겨 간 시군구에서만 찾는다.
        ("충청북도 청원군 부용면 부강로 1", ("n05", None, [])),
        ("청원군 부용면 부강로 1", ("n05", None, [])),
        # 지금도 있는 시군구의 주소는 그대로다. 시도가 없으면 옛 인천 중구일 수도 있다.
        ("부산광역시 중구 대청로 1", ("n06", None, [])),
        ("중구 신포로 1", ("n01", "ambiguous", [])),
        # 일부 동만 다른 시군구로 옮긴 곳은 도로명으로 짐작하지 않는다.
        ("충청북도 청주시 상당구 율량로 1", (None, None, [])),
    ],
)
async def test_road_lookup_reads_a_former_sgg(repository, address, expected) -> None:
    await _assert_road(repository, address, expected)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "expected"),
    [
        # 구를 빼고 시까지만 적었으면 그 시의 모든 구에서 찾는다.
        ("경상남도 창원시 월영로 1", ("w01", None, [])),
        ("경상남도 창원시 중앙대로 1", ("w04", None, [])),
        ("경상남도 창원시 용호로 85", ("w02", "ambiguous", ["w03"])),
        ("경상남도 창원시 용호로 86", (None, None, [])),
        ("경기도 수원시 정조로 1", ("w05", None, [])),
        ("수원시 정조로 1", ("w05", None, [])),
        ("전라북도 전주시 기린대로 1", ("w06", None, [])),
        ("경기도 성남시 판교역로 1", ("w07", None, [])),
        # 구까지 적었으면 그 구만, 구만 적었으면 이름이 통째로 맞는 구만 본다.
        ("경상남도 창원시 성산구 용호로 85", ("w02", None, [])),
        ("경상남도 마산합포구 용호로 85", ("w03", None, [])),
        ("부산 진구 중앙대로 1", ("w09", None, [])),
        ("부산광역시 진구 중앙대로 1", ("w09", None, [])),
        ("부산 부산진구 중앙대로 1", ("w09", None, [])),
        ("경남 합포구 월영로 1", ("w01", None, [])),
        ("인천광역시 동구 인주대로 1", (None, None, [])),
        ("인천광역시 남동구 인주대로 1", ("w08", None, [])),
    ],
)
async def test_road_lookup_searches_every_ward(repository, address, expected) -> None:
    await _assert_road(repository, address, expected)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "expected"),
    [
        # 시도가 없으면 이름이 같은 시군구를 모두 본다. 시 아래의 구도 센다.
        ("남구 희망로 5", ("s01", "ambiguous", ["s02"])),
        ("남구 희망로 6", ("s03", None, [])),
        ("남구 희망로 7", ("s04", None, [])),
        ("대구광역시 남구 희망로 5", ("s01", None, [])),
        ("경상북도 남구 희망로 5", ("s02", None, [])),
        ("포항시 희망로 5", ("s02", None, [])),
        ("포항시 남구 희망로 5", ("s02", None, [])),
        ("고성군 읍내로 1", ("s05", "ambiguous", ["s06"])),
        # 옛 인천 중구의 주소도 지금의 중구와 함께 본다.
        ("중구 옛중구길 1", ("s07", "ambiguous", ["s08"])),
        ("중구 대청로 1", ("n06", None, [])),
        # 시군구가 없으면 시도 안이나 전국에서 센다.
        ("희망로 5", ("s01", "ambiguous", ["s02"])),
        ("희망로 6", ("s03", None, [])),
        ("경상북도 희망로 5", ("s02", None, [])),
        ("전남광주통합특별시 중앙로 2", ("r01", "ambiguous", ["r02"])),
        ("광주광역시 중앙로 2", ("r02", None, [])),
        ("세종특별자치시 부강로 1", ("n05", None, [])),
        ("희망로 8", (None, None, [])),
    ],
)
async def test_road_lookup_does_not_pick_one_of_same_named_sgg(
    repository, address, expected
) -> None:
    await _assert_road(repository, address, expected)


@pytest.mark.asyncio
async def test_road_candidates_are_capped_in_a_fixed_order(repository) -> None:
    """후보는 10개까지이고, 행이 저장된 순서와 상관없이 지역 코드 순이다."""
    keys = [f"{code:05d}10100x" for code in range(11110, 11230, 10)]
    rows = [
        {"key": key, "bjd": key[:10], "sgg": f"시험{index}구", "emd": f"시험{index}읍"}
        for index, key in enumerate(keys)
    ]
    insert = text("""
INSERT INTO mv_geocode_target
 (bd_mgt_sn, si_nm, sgg_nm, emd_nm, bjd_cd, rn, rn_nrm, buld_mnnm, buld_slno, buld_se_cd, pt_source)
VALUES (:key, '서울특별시', :sgg, :emd, :bjd, '흔한길', '흔한길', 1, 0, '0', 'entrance')
""")
    for order in (rows[::-1], rows[::2] + rows[1::2]):
        async with repository.engine.begin() as conn:
            await conn.execute(text("DELETE FROM mv_geocode_target WHERE rn = '흔한길'"))
            await conn.execute(insert, order)
        await _assert_road(repository, "흔한길 1", (keys[0], "ambiguous", keys[1:10]))
    # 읍면을 적었으면 그 읍면의 주소다. 상한에 잘린 곳도 찾는다.
    await _assert_road(repository, "시험11읍 흔한길 1", (keys[11], None, []))
    await _assert_road(repository, "없던읍 흔한길 1", (keys[0], "ambiguous", keys[1:10]))
    hint = RegionHint(sig_cd=keys[11][:5])
    found = await repository.lookup_by_road(parse_address("흔한길 1"), region_hint=hint)
    assert found is not None
    assert (found.bd_mgt_sn, found.region_match) == (keys[11], None)


async def _assert_road(repository, address, expected) -> None:
    response = await geocode(
        repository, GeocodeInput(address=address, type="road", fallback="off")
    )
    extension = response.x_extension
    if extension is None:
        assert expected == (None, None, [])
        return
    others = [other.bd_mgt_sn for other in extension.alternatives or ()]
    assert (extension.bd_mgt_sn, extension.region_match, others) == expected
    assert extension.confidence == (0.5 if extension.region_match == "ambiguous" else 1.0)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("충청북도 충주시 앙성면 용대리 999", "one"),
        ("충청북도 충주시 성내동 999", "one"),
        ("세종특별자치시 조치원읍 신흥리 999", "one"),
        # 외부 답을 비교할 때와 같이 구만 적은 것, 붙여 적은 것, 승격된 읍을 받는다.
        ("경기도 병점구 진안동 999", "one"),
        ("경기도 화성시 진안동 999", "one"),
        ("경기도 화성시병점구 진안동 999", "one"),
        ("충청북도 충주시 오포면 매산리 999", "one"),
        ("전라남도 순천시 장천동 999", "one"),
        # 옛 이름 표에만 있는 이름.
        ("경상남도 양산시 웅상읍 용당리 999", "one"),
        ("인천광역시 중구 운서동 999", "one"),
        ("경기도 화성시 능동 999", "many"),
        # 시도가 없으면 같은 이름의 구역이 다른 시도에 있을 수 있다.
        ("중구 중앙동1가 999", "many"),
        ("중구 운서동 999", "one"),
        # 실제로 없는 이름.
        ("충청북도 충주시 홍길동 12", "none"),
        ("충청북도 충주시 앙성면 홍길리 12", "none"),
        ("충청북도 충주시 앙성면 탑평리 12", "none"),
        ("전라남도 동구 장천동 999", "none"),
        ("홍길동구 성내동 12", "none"),
        # 도로명 주소는 시군구를 센다.
        ("충청북도 충주시 앙성면 새바지길 1", "one"),
        ("충청북도 충주시 없던면 새바지길 1", "none"),
        ("홍길동군 새바지길 1", "none"),
        # 시도가 없으면 옛 이름도 함께 센다. 같은 시군구를 두 번 세지 않는다.
        ("달성군 유가면 새바지길 1", "one"),
        ("양산시 웅상읍 새바지길 1", "one"),
        ("인천광역시 중구 신포로 999", "many"),
        # 구를 뺀 시는 구가 여럿이어도 한 곳이다.
        ("경상남도 창원시 월영로 999", "one"),
        ("경기도 수원시 정조로 9999", "one"),
        ("수원시 정조로 9999", "one"),
        ("전라북도 전주시 기린대로 999", "one"),
        ("경기도 성남시 판교역로 999", "one"),
        ("경기도 분당구 판교역로 999", "one"),
        ("부산 진구 중앙대로 999", "one"),
        # 옛 땅이 지금 한 시의 여러 구에 걸쳐도 같은 시다. 읍이 승격된 곳을 두 번 세지도 않는다.
        ("경기도 고양시 일산구 중앙로 999", "one"),
        ("경기도 화성시 태안읍 병점로 999", "one"),
        ("태안읍 병점로 999", "one"),
        ("경기도 중앙로 999", "many"),
        ("충청북도 청원군 부용면 부강로 999", "one"),
        ("충청북도 새바지길 1", "many"),
        ("새바지길 1", "many"),
        ("세종특별자치시 새바지길 1", "one"),
    ],
)
async def test_count_named_areas(repository, address, expected) -> None:
    assert await repository.count_named_areas(parse_address(address)) == expected


@pytest.mark.asyncio
async def test_former_name_still_in_the_region_table_is_not_replaced(repository) -> None:
    """옛 이름 표가 경계 자료보다 새것이면 표의 이름이 경계 표에 아직 있다. 그 이름이 먼저다."""
    address = "충청북도 충주시 가금면 용전리 100"
    assert await _find(repository, address) == ("b02", "exact", [], 1.0)
    async with repository.engine.begin() as conn:
        await conn.execute(text("INSERT INTO tl_scco_emd VALUES ('43130990', '가금면')"))
        await conn.execute(text("INSERT INTO tl_scco_li VALUES ('4313099021', '용전리')"))
    # 지금 있는 가금면 용전리에 그 번지가 없는 것이므로 중앙탑면의 답으로 바꾸지 않는다.
    assert await _find(repository, address) == (None, None, [], None)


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


@pytest.mark.asyncio
async def test_dong_named_like_a_road_is_found_by_lot(repository) -> None:
    """남성로·시장북로·세종로는 법정동이다. 지번이 도로명 주소로 읽혀도 찾는다."""
    async with repository.engine.begin() as conn:
        for table, columns, rows in (
            ("tl_scco_ctprvn", "ctprvn_cd, ctp_kor_nm", [("11", "서울특별시")]),
            ("tl_scco_sig", "sig_cd, sig_kor_nm", [("27110", "중구"), ("11110", "종로구")]),
            ("tl_scco_emd", "emd_cd, emd_kor_nm",
             [("27110108", "남성로"), ("27110109", "시장북로"), ("11110119", "세종로")]),
        ):
            await conn.execute(
                text(f"INSERT INTO {table} ({columns}) VALUES (:code, :name)"),
                [{"code": code, "name": name} for code, name in rows],
            )
        daegu, seoul = ("대구광역시", "중구"), ("서울특별시", "종로구")
        await conn.execute(
            text("""
INSERT INTO mv_geocode_target
 (bd_mgt_sn, si_nm, sgg_nm, emd_nm, bjd_cd, mntn_yn, lnbr_mnnm, lnbr_slno, rn, rn_nrm,
  buld_mnnm, buld_slno, buld_se_cd, pt_source)
VALUES (:key, :si, :sgg, :emd, :bjd, '0', :lot, 0, :rn, :rn, :main, 0, '0', 'entrance')
"""),
            [
                dict(zip(("key", "si", "sgg", "emd", "bjd", "lot", "rn", "main"), row, strict=True))
                for row in (
                    ("l01", *daegu, "시장북로", "2711010900", 31, "달구벌대로", 900),
                    # 남성로는 도로이기도 하다. 108번지와 도로명 108번은 다른 건물이다.
                    ("l02", *daegu, "남성로", "2711010800", 108, "종로", 7),
                    ("l03", *daegu, "남성로", "2711010800", 55, "남성로", 108),
                    # 도로명 주소와 지번의 번호가 같은 건물.
                    ("l04", *daegu, "남성로", "2711010800", 60, "남성로", 60),
                    ("l05", *seoul, "세종로", "1111011900", 1, "사직로", 161),
                )
            ],
        )
    for address, expected in (
        ("대구광역시 중구 시장북로 31", ("l01", "exact", [])),
        ("중구 시장북로 31", ("l01", "exact", [])),
        ("대구 시장북로 31번지", ("l01", "exact", [])),
        ("서울 종로구 세종로 1", ("l05", "exact", [])),
        ("대구광역시 중구 남성로 108", ("l03", "ambiguous", ["l02"])),
        ("중구 남성로 108", ("l03", "ambiguous", ["l02"])),
        ("대구광역시 중구 남성로 55", ("l03", "exact", [])),
        ("대구광역시 중구 남성로 60", ("l04", None, [])),
        ("대구광역시 중구 남성로 9", (None, None, [])),
        # 그 법정동이 없는 곳이나 이름만 적은 주소는 도로명 주소다.
        ("부산광역시 중구 시장북로 31", (None, None, [])),
        ("시장북로 31", (None, None, [])),
    ):
        await _assert_road(repository, address, expected)
    # 지번이라고 밝힌 입력은 도로명 주소와 섞지 않는다.
    assert await _find(repository, "대구 중구 남성로 108") == ("l02", "exact", [], 1.0)

    lot = await geocode(repository, GeocodeInput(address="중구 시장북로 31", type="road"))
    candidates = geocode_v2_from_v1(GeocodeV2Input(query="중구 시장북로 31"), lot).candidates
    assert [(c.match_kind, c.address.full) for c in candidates if c.address] == [
        ("parcel", "대구광역시 중구 시장북로 31")
    ]
    both = await geocode(repository, GeocodeInput(address="중구 남성로 108", type="road"))
    # 도로명이라고 밝힌 입력은 도로명 주소가 있으면 그것을 쓰고, 없으면 지번을 찾는다.
    for address, key in (("중구 남성로 108", "l03"), ("중구 시장북로 31", "l01")):
        stated = await geocode(repository, GeocodeInput(address=address), prefer_road=True)
        assert stated.x_extension is not None
        assert (stated.x_extension.bd_mgt_sn, stated.x_extension.confidence) == (key, 1.0)
    v2 = geocode_v2_from_v1(GeocodeV2Input(query="중구 남성로 108"), both)
    assert v2.ambiguous is True
    assert [
        (c.match_kind, c.confidence, c.address.road_address, c.address.parcel_address)
        for c in v2.candidates
        if c.address
    ] == [
        ("road", 0.5, "대구광역시 중구 남성로 108", None),
        ("parcel", 0.5, None, "대구광역시 중구 남성로 108"),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "expected"),
    [
        # 가장 비슷한 "희망로"가 대구 남구와 포항시 남구에 모두 있다.
        ("희망로길 5", ("s01", "ambiguous", ["s02"])),
        ("대구광역시 희망로길 5", ("s01", None, [])),
        ("희망로길 6", ("s03", None, [])),
        ("희망로길 9", (None, None, [])),
    ],
)
async def test_similar_road_in_many_sgg_is_ambiguous(repository, address, expected) -> None:
    response = await geocode(repository, GeocodeInput(address=address, type="road"))
    extension = response.x_extension
    if extension is None:
        assert expected == (None, None, [])
        return
    others = [other.bd_mgt_sn for other in extension.alternatives or ()]
    assert (extension.bd_mgt_sn, extension.region_match, others) == expected
    v2 = geocode_v2_from_v1(GeocodeV2Input(query=address), response)
    assert v2.ambiguous is (expected[1] == "ambiguous")
    assert [c.metadata["bd_mgt_sn"] for c in v2.candidates] == [expected[0], *expected[2]]
    assert not v2.ambiguous or all(c.confidence <= 0.5 for c in v2.candidates)
