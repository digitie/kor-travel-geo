"""행정구역 이름 후보 SQL(``_DISTRICT_SEARCH_SQL``)을 실제 PostGIS fixture에서 검증한다.

2026-11-10 geocode 504 수정(대표점을 페이지 뒤로, title 공백 제거 1회, 길이 하한)이 점수·순서·
total·대표점·지역 힌트를 바꾸지 않았는지 본다.
"""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import text

from kortravelgeo.dto.region import RegionHint
from kortravelgeo.infra import geocode_repo, search_repo
from kortravelgeo.infra.engine import make_async_engine
from kortravelgeo.infra.search_repo import SearchRepository
from kortravelgeo.infra.sql import INDEX_SQL
from kortravelgeo.settings import Settings
from tests.integration._pg_guard import require_disposable_database
from tests.integration._plans import region_plan_counts

# (table, code column, name column, code, name, envelope origin x or None=EMPTY)
_SIDO = ("tl_scco_ctprvn", "ctprvn_cd", "ctp_kor_nm")
_SGG = ("tl_scco_sig", "sig_cd", "sig_kor_nm")
_EMD = ("tl_scco_emd", "emd_cd", "emd_kor_nm")
_LI = ("tl_scco_li", "li_cd", "li_kor_nm")
_ROWS = [
    ("tl_scco_ctprvn", "ctprvn_cd", "ctp_kor_nm", "11", "서울특별시", 0),
    ("tl_scco_ctprvn", "ctprvn_cd", "ctp_kor_nm", "41", "경기도", 100),
    ("tl_scco_ctprvn", "ctprvn_cd", "ctp_kor_nm", "51", "강원특별자치도", 200),
    ("tl_scco_sig", "sig_cd", "sig_kor_nm", "11110", "종로구", 300),
    ("tl_scco_sig", "sig_cd", "sig_kor_nm", "41111", "수원시 장안구", 400),
    ("tl_scco_sig", "sig_cd", "sig_kor_nm", "51760", "평창군", 500),
    ("tl_scco_emd", "emd_cd", "emd_kor_nm", "11110101", "청운동", 600),
    ("tl_scco_emd", "emd_cd", "emd_kor_nm", "41111131", "이목동", 700),
    ("tl_scco_emd", "emd_cd", "emd_kor_nm", "51760380", "대관령면", 800),
    ("tl_scco_li", "li_cd", "li_kor_nm", "5176038024", "횡계리", 900),
    ("tl_scco_li", "li_cd", "li_kor_nm", "5176038023", "용산리", None),
]
# 이름이 겹치는 구역. "창군"은 평창군과 그 읍면만으로 첫 10건이 차고 다른 시군구의 리가 뒤에 온다.
_CROWDED_ROWS = [
    (*_SIDO, "11", "서울특별시", 0),
    (*_SIDO, "12", "전남광주통합특별시", 10),
    (*_SIDO, "26", "부산광역시", 20),
    (*_SIDO, "27", "대구광역시", 30),
    (*_SIDO, "28", "인천광역시", 35),
    (*_SIDO, "41", "경기도", 40),
    (*_SIDO, "43", "충청북도", 50),
    (*_SIDO, "47", "경상북도", 60),
    (*_SIDO, "48", "경상남도", 70),
    (*_SIDO, "51", "강원특별자치도", 80),
    (*_SGG, "11140", "중구", 90),
    (*_SGG, "11560", "영등포구", 95),
    (*_SGG, "11680", "강남구", 100),
    (*_SGG, "12330", "광산구", 110),
    (*_SGG, "26110", "중구", 115),
    (*_SGG, "26230", "부산진구", 118),
    (*_SGG, "26350", "해운대구", 120),
    (*_SGG, "28200", "남동구", 125),
    (*_SGG, "41111", "수원시 장안구", 130),
    (*_SGG, "41113", "수원시 권선구", 140),
    (*_SGG, "41285", "고양시 일산동구", 145),
    (*_SGG, "41360", "남양주시", 150),
    (*_SGG, "41610", "광주시", 160),
    (*_SGG, "41630", "양주시", 170),
    (*_SGG, "43720", "보은군", 172),
    (*_SGG, "43740", "영동군", 175),
    (*_SGG, "47170", "안동시", 180),
    (*_SGG, "48170", "진주시", 190),
    (*_SGG, "48250", "김해시", 200),
    (*_SGG, "48820", "고성군", 210),
    (*_SGG, "48850", "하동군", 212),
    (*_SGG, "51130", "원주시", 215),
    (*_SGG, "51760", "평창군", 220),
    (*_SGG, "51820", "고성군", 230),
    (*_EMD, "11140112", "남대문로1가", 280),
    (*_EMD, "11140113", "남대문로2가", 285),
    (*_EMD, "11560121", "문래동1가", 290),
    (*_EMD, "11560122", "문래동2가", 295),
    (*_EMD, "41113126", "수원동", 300),
    (*_EMD, "47170102", "남동", 305),
    (*_EMD, "47170101", "운흥동", 310),
    (*_EMD, "48170101", "강남동", 320),
    (*_EMD, "48170102", "하동", 322),
    (*_EMD, "48170103", "영동", 324),
    (*_EMD, "48250101", "안동", 330),
    (*_EMD, "48250310", "대동면", 340),
    (*_EMD, "51130110", "일산동", 350),
    *((*_EMD, f"11680{n}", f"역삼{n}동", 400 + n) for n in range(101, 113)),
    *((*_EMD, f"51760{n}", f"미탄{n}면", 600 + n) for n in range(310, 322)),
    (*_LI, "4825031021", "장창군리", 1000),
    (*_LI, "4372031021", "남대문리", 1003),
    (*_LI, "5176031021", "문래리", 1006),
    # 읍면동 표에 상위 읍면이 없는 리.
    (*_LI, "5176099921", "외딴리", 1010),
]


@pytest_asyncio.fixture
async def repository():
    async with _repository(_ROWS) as repo:
        yield repo


@pytest_asyncio.fixture
async def crowded():
    async with _repository(_CROWDED_ROWS) as repo:
        yield repo


@asynccontextmanager
async def _repository(rows):
    dsn = os.getenv("KTG_TEST_PG_DSN")
    if not dsn:
        pytest.skip("set KTG_TEST_PG_DSN to a disposable PostGIS database")
    admin = make_async_engine(Settings(pg_dsn=dsn))
    schema = "district_search_" + uuid4().hex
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
            for table, code_col, name_col in {(r[0], r[1], r[2]) for r in rows}:
                await conn.execute(text(
                    f"CREATE TABLE {table} ({code_col} text PRIMARY KEY, {name_col} text, "
                    "geom geometry(Geometry,5179))"
                ))
            for table, _code_col, _name_col, code, name, origin in rows:
                geom = (
                    "ST_GeomFromText('POLYGON EMPTY', 5179)"
                    if origin is None
                    else "ST_SetSRID(ST_MakeEnvelope(:x0, 2000000, :x0 + 10, 2000010), 5179)"
                )
                await conn.execute(
                    text(f"INSERT INTO {table} VALUES (:code, :name, {geom})"),
                    {"code": code, "name": name, "x0": 1000000 + (origin or 0)},
                )
        yield SearchRepository(engine)
    finally:
        if engine is not None:
            await engine.dispose()
        if created:
            async with admin.begin() as conn:
                await conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        await admin.dispose()


async def _search(repo, query, *, page=1, size=10, region_hint=None):
    rows, total = await repo.search(
        query, search_type="district", page=page, size=size, region_hint=region_hint
    )
    return [(row.lookup.bd_mgt_sn.removeprefix("region:"), row.score) for row in rows], total


@pytest.mark.asyncio
async def test_district_scores_order_and_total(repository):
    # 공백 든 시군구 이름(수원시 장안구)도 공백을 빼고 맞춘다 — leaf 일치 0.98, 포함 0.85.
    assert await _search(repository, "수원시 장안구") == (
        [("41111", 0.98), ("41111131", 0.85)],
        2,
    )
    assert await _search(repository, "경기도수원시장안구") == (
        [("41111", 1.0), ("41111131", 0.85)],
        2,
    )
    # 뒤끝 일치(0.95)는 title 끝, 포함(0.85)은 중간이다.
    rows, total = await _search(repository, "평창군대관령면")
    assert total == 3
    assert rows[0] == ("51760380", 0.95)
    assert {code for code, _ in rows[1:]} == {"5176038023", "5176038024"}
    assert {score for _, score in rows[1:]} == {0.85}


@pytest.mark.asyncio
async def test_district_search_accepts_former_sido_name(repository):
    current, _total = await _search(repository, "강원특별자치도 평창군 대관령면")
    former, _total = await _search(repository, "강원도 평창군 대관령면")
    assert former == current
    assert former[0] == ("51760380", 1.0)


@pytest.mark.asyncio
async def test_district_full_address_longer_than_any_title_has_no_candidates(repository):
    assert await _search(repository, "강원특별자치도 평창군 대관령면 올림픽로 123") == ([], 0)


@pytest.mark.asyncio
async def test_district_like_wildcards_are_not_dropped_by_length_floor(repository):
    # '%'가 많아 입력은 어떤 title보다 길지만 LIKE로는 맞는다 — 길이 하한은 '%'를 세지 않는다.
    query = "종로" + "%" * 30 + "운동"
    assert await _search(repository, query) == ([("11110101", 0.85)], 1)
    assert await _search(repository, "서울%구") == ([("11110", 0.85), ("11110101", 0.85)], 2)


@pytest.mark.asyncio
async def test_district_pagination_keeps_total(repository):
    first, total = await _search(repository, "대관령면", size=1)
    assert (first, total) == ([("51760380", 0.98)], 3)
    second, total = await _search(repository, "대관령면", page=2, size=1)
    assert total == 3
    assert len(second) == 1
    assert second[0][0] in {"5176038023", "5176038024"}
    assert await _search(repository, "대관령면", page=4, size=1) == ([], 0)


@pytest.mark.asyncio
async def test_district_point_comes_from_matching_level_and_empty_geometry_is_null(repository):
    rows, _ = await repository.search("횡계리", search_type="district", page=1, size=10)
    assert [row.lookup.bd_mgt_sn for row in rows] == ["region:5176038024"]
    point = rows[0].lookup.point
    assert point is not None
    async with repository.engine.connect() as conn:
        expected = (
            await conn.execute(text(
                "SELECT ST_X(p), ST_Y(p) FROM (SELECT ST_Transform(ST_PointOnSurface(geom), 4326)"
                " AS p FROM tl_scco_li WHERE li_cd = '5176038024') s"
            ))
        ).one()
    assert (point.x, point.y) == pytest.approx(tuple(expected))

    rows, _ = await repository.search("용산리", search_type="district", page=1, size=10)
    assert [row.lookup.bd_mgt_sn for row in rows] == ["region:5176038023"]
    assert rows[0].lookup.point is None


@pytest.mark.asyncio
async def test_district_region_hint_filters_before_ranking(repository):
    assert await _search(repository, "청운동", region_hint=RegionHint(sig_cd="41111")) == ([], 0)
    assert await _search(repository, "청운동", region_hint=RegionHint(sig_cd="11110")) == (
        [("11110101", 0.98)],
        1,
    )


@pytest.mark.asyncio
async def test_district_matches_through_upper_region_names(repository):
    # 읍면동·리를 미리 거를 때, 검색어가 상위 구역 이름에만 있는 행도 남아야 한다.
    rows, total = await _search(repository, "강원특별자치도")
    assert (rows[0], total) == (("51", 1.0), 5)
    rows, total = await _search(repository, "창군")
    assert ({code for code, _ in rows}, total) == (
        {"51760", "51760380", "5176038023", "5176038024"},
        4,
    )
    rows, total = await _search(repository, "평창군 대관")
    assert ({code for code, _ in rows}, total) == ({"51760380", "5176038023", "5176038024"}, 3)
    assert await _search(repository, "대관령면 횡") == ([("5176038024", 0.85)], 1)
    assert await _search(repository, "대관령면 횡계리 9") == ([], 0)


async def _names(repo, query, **options):
    rows, _total = await repo.search(
        query, search_type="district", page=1, **{"size": 10, **options}
    )
    return [row.title for row in rows], {row.ambiguous for row in rows}


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [1, 10, 100])
@pytest.mark.parametrize(
    ("query", "first", "ambiguous"),
    [
        # 시도의 이름과 줄임말.
        ("부산", "부산광역시", False),
        ("부산시", "부산광역시", False),
        ("충북", "충청북도", False),
        ("강원특별자치도", "강원특별자치도", False),
        ("대구", "대구광역시", False),
        # 옛 광주광역시와 경기도 광주시가 모두 맞다.
        ("광주", "전남광주통합특별시", True),
        ("광주시", "경기도 광주시", False),
        ("경기도 광주", "경기도 광주시", False),
        # 접미사만 뺀 시군구가 읍면동과 부분 일치보다 먼저다.
        ("강남", "서울특별시 강남구", False),
        ("강남동", "경상남도 진주시 강남동", False),
        ("고성", "강원특별자치도 고성군", True),
        ("해운대", "부산광역시 해운대구", False),
        # 일반구가 있는 시는 시만 적으면 언제나 구가 여럿이다. 이름이 같은 동으로 가지 않는다.
        ("수원", "경기도 수원시 권선구", True),
        ("수원시", "경기도 수원시 권선구", True),
        ("장안", "경기도 수원시 장안구", False),
        # 동 이름이면서 접미사만 뺀 시군구 이름이다. 시군구를 먼저 준다.
        ("안동", "경상북도 안동시", True),
        ("하동", "경상남도 하동군", True),
        ("영동", "충청북도 영동군", True),
        ("남동", "인천광역시 남동구", True),
        # 시 아래의 일반구는 구만 떼어 부르는 일이 드물어 동이 먼저다.
        ("일산동", "강원특별자치도 원주시 일산동", True),
        # 접미사만 뺀 읍면동·리.
        ("장창군", "경상남도 김해시 대동면 장창군리", False),
        # "동1가"까지 접미사다. 같은 이름의 리 하나로 정하지 않고, 동을 먼저 준다.
        ("문래", "서울특별시 영등포구 문래동1가", True),
        ("문래동", "서울특별시 영등포구 문래동1가", True),
        ("남대문", "서울특별시 중구 남대문로1가", True),
        # 시도의 줄임말이 앞에 붙은 모양.
        ("서울 중구", "서울특별시 중구", False),
        ("서울 강남", "서울특별시 강남구", False),
        ("경기 광주", "경기도 광주시", False),
        ("경남 하동군", "경상남도 하동군", False),
        ("충북 영동", "충청북도 영동군", False),
        ("경기 수원시", "경기도 수원시 권선구", True),
        ("충북 영동 군", "충청북도 영동군", False),
        # 적힌 그대로 찾아지면 줄임말로 읽지 않는다.
        ("서울 특별시 중구", "서울특별시 중구", False),
        ("부산 진구", "부산광역시 부산진구", False),
        ("부산 진", "부산광역시 부산진구", False),
        # 부분 일치. 평창군의 읍면이 첫 10건을 채워도 다른 시군구의 리를 본다.
        ("창군", "강원특별자치도 평창군", True),
        ("미탄31", "강원특별자치도 평창군 미탄310면", True),
        ("평창", "강원특별자치도 평창군", False),
    ],
)
async def test_district_ambiguity_does_not_depend_on_page_size(
    crowded, query, first, ambiguous, size
):
    names, verdicts = await _names(crowded, query, size=size)
    assert (names[0], verdicts) == (first, {ambiguous})


@pytest.mark.asyncio
async def test_district_expands_short_sido_only_without_any_match(crowded):
    """적힌 그대로 찾아지면 뒤 페이지가 비어도 줄임말을 편 답을 섞지 않는다."""
    async with crowded.engine.begin() as conn:
        for code, name in (("26350101", "대구동"), ("27110101", "동인동"), ("27110102", "동문동")):
            await conn.execute(
                text("INSERT INTO tl_scco_emd (emd_cd, emd_kor_nm) VALUES (:code, :name)"),
                {"code": code, "name": name},
            )
    assert await _search(crowded, "대구 동") == ([("26350101", 0.98)], 1)
    assert await _search(crowded, "대구 동", page=2, size=1) == ([], 0)
    # 편 이름으로 찾을 때도 페이지와 전체 건수가 맞는다.
    found = [("27110102", 0.85), ("27110101", 0.85)]
    assert await _search(crowded, "대구 동", region_hint=RegionHint(sig_cd="27110")) == (found, 2)
    assert await _search(
        crowded, "대구 동", page=2, size=1, region_hint=RegionHint(sig_cd="27110")
    ) == (found[1:], 2)


@pytest.mark.asyncio
async def test_district_tail_match_starts_at_word_boundary(crowded):
    """낱말 가운데의 끝 글자가 같다고 0.95를 주지 않는다."""
    assert await _search(crowded, "양주시") == ([("41630", 0.98), ("41360", 0.85)], 2)
    assert await _search(crowded, "운대구") == ([("26350", 0.85)], 1)
    assert await _search(crowded, "장안구") == ([("41111", 0.95)], 1)
    found = [("48250310", 0.95), ("4825031021", 0.85)]
    assert await _search(crowded, "김해시 대동면") == (found, 2)


@pytest.mark.asyncio
async def test_district_hint_narrows_ambiguity(crowded):
    hint = RegionHint(sig_cd="41610")
    assert await _names(crowded, "광주", region_hint=hint) == (["경기도 광주시"], {False})


@pytest.mark.asyncio
async def test_district_keeps_li_without_eup_myeon_row(crowded):
    names, _ambiguous = await _names(crowded, "평창", size=100)
    assert "강원특별자치도 평창군 외딴리" in names


@pytest.mark.asyncio
async def test_district_ambiguity_does_not_depend_on_collation(crowded):
    async with crowded.engine.begin() as conn:
        for code, name in (("4825031022", "B가산리"), ("4825031023", "a가산리")):
            await conn.execute(
                text("INSERT INTO tl_scco_li (li_cd, li_kor_nm) VALUES (:code, :name)"),
                {"code": code, "name": name},
            )
    found = {}
    for collation in ("C", "und-x-icu"):
        async with crowded.engine.begin() as conn:
            for table, _code, name in (_SIDO, _SGG, _EMD, _LI):
                await conn.execute(
                    text(f'ALTER TABLE {table} ALTER {name} TYPE text COLLATE "{collation}"')
                )
            first = await conn.scalar(
                text("SELECT li_kor_nm FROM tl_scco_li WHERE li_kor_nm LIKE '%가산리' "
                     "ORDER BY li_kor_nm LIMIT 1")
            )
        verdicts = [
            (await _names(crowded, query, size=size))[1]
            for query in ("가산", "창군", "강남", "광주", "안동")
            for size in (1, 100)
        ]
        found[collation] = (first, verdicts)
    assert (found["C"][0], found["und-x-icu"][0]) == ("B가산리", "a가산리")
    assert found["C"][1] == found["und-x-icu"][1]


def _plan_nodes(plan):
    yield plan
    for child in plan.get("Plans", ()):
        yield from _plan_nodes(child)


_NO_REGION = dict.fromkeys(
    (
        *("sig_cd_filter", "sig_cd_prefix", "bjd_cd_filter", "bjd_cd_prefix"),
        *("only_sgg", "excluded_sgg", "si", "sgg", "emd", "li"),
    )
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("statement", "params"),
    [
        (search_repo._DISTRICT_SEARCH_SQL, {"query": "대관령면 횡계리 9998"}),
        (geocode_repo._JIBUN_LEGAL_DONGS, {"li": "횡계리"}),
        (geocode_repo._JIBUN_MISSING_EUP_MYEON, {"emd": "도암면", "li": "횡계리"}),
    ],
    ids=["district", "legal_dongs", "missing_eup_myeon"],
)
async def test_region_name_queries_read_name_index_not_boundary_table(
    repository, statement, params
):
    """이름으로 찾는 조회가 도형이 든 리 표를 읽지 않는다(T-331·T-334)."""
    ddl = [line for line in INDEX_SQL.splitlines() if "_name ON tl_scco_" in line]
    assert len(ddl) == 2
    async with repository.engine.connect() as conn:
        await conn.execution_options(isolation_level="AUTOCOMMIT")
        for line in ddl:
            await conn.execute(text(line.removesuffix(";")))
        for table in ("tl_scco_emd", "tl_scco_li"):
            await conn.execute(text(f"VACUUM (ANALYZE) {table}"))
        # 시험 표가 작아 표 전체 읽기가 더 싸다. 색인을 쓸 수 있는지만 본다.
        await conn.execute(text("SET enable_seqscan = off"))
        names = statement.compile().params
        paging = {"limit": 10, "offset": 0, "whole_sido": None, "shared_sido_name": False}
        values = {**_NO_REGION, **paging, **params}
        plan = (
            await conn.execute(
                text(f"EXPLAIN (ANALYZE, FORMAT JSON) {statement.text}"),
                {name: values[name] for name in names},
            )
        ).scalar_one()
        await conn.execute(text("RESET enable_seqscan"))
    root = (json.loads(plan) if isinstance(plan, str) else plan)[0]["Plan"]
    nodes = list(_plan_nodes(root))
    # 대표점을 구하는 마지막 단계만 리 표의 도형을 PK로 읽는다. 맞는 행이 없으면 실행되지 않는다.
    reads = [
        node
        for node in nodes
        if node.get("Relation Name") == "tl_scco_li" and node["Actual Loops"] > 0
    ]
    assert reads
    assert {(node["Node Type"], node.get("Index Name")) for node in reads} == {
        ("Index Only Scan", "idx_scco_li_name")
    }
    if "query" in params:
        # 번지로 끝나는 주소는 전체 이름을 만들기 전에 모두 빠진다.
        candidates = [n for n in nodes if n.get("Subplan Name") == "CTE candidate_lis"]
        assert [node["Actual Rows"] for node in candidates] == [0]


@pytest.mark.asyncio
async def test_repeated_district_search_keeps_planning_with_values(repository):
    """같은 연결에서 되풀이해도 값과 무관한 generic plan으로 바뀌지 않는다."""
    for _ in range(12):
        await _search(repository, "대관령면")
    assert await region_plan_counts(repository.engine) == [(0, True)]
