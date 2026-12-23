from __future__ import annotations

import inspect
import re
from datetime import UTC, datetime
from typing import Any

import pytest

from kortravelgeo.core.consistency_definitions import CASE_DEFINITIONS
from kortravelgeo.core.normalize import AddrParts
from kortravelgeo.dto.admin import ConsistencyCase, ConsistencyReport
from kortravelgeo.exceptions import InvalidInputError
from kortravelgeo.infra import (
    admin_repo,
    concurrency,
    coordinates,
    geocode_repo,
    geometry_repo,
    pobox_repo,
    reverse_repo,
    search_repo,
    zip_repo,
)
from kortravelgeo.infra import sql as infra_sql
from kortravelgeo.infra.load_job_executor import LoadJobExecutor
from kortravelgeo.loaders import batch_dag, consistency
from kortravelgeo.loaders.consistency import CASE_SQL, DEFAULT_CASES


def test_reverse_sql_transforms_input_once_and_keeps_indexed_column_raw() -> None:
    sql = str(reverse_repo._NEAREST_SQL)

    assert "WITH target_pt AS" in sql
    assert "knn_candidates AS MATERIALIZED" in sql
    assert "ST_Transform(ST_SetSRID(ST_MakePoint(:x, :y), :in_srid), 5179)" in sql
    assert "WHERE distance_m <= :radius_m" in sql
    assert "ST_Transform(t.pt_5179" not in sql
    assert "ORDER BY t.pt_5179 <-> p.geom" in sql
    assert "ST_DWithin(t.pt_5179, p.geom, :radius_m)" not in sql


def test_reverse_radius_sql_keeps_dwithin_prefilter_for_benchmark_path() -> None:
    sql = str(reverse_repo._RADIUS_SQL)

    assert "WITH target_pt AS" in sql
    assert "ST_Transform(ST_SetSRID(ST_MakePoint(:x, :y), :in_srid), 5179)" in sql
    assert "ST_DWithin(t.pt_5179, p.geom, :radius_m)" in sql
    assert "ORDER BY t.pt_5179 <-> p.geom" in sql
    assert "knn_candidates AS MATERIALIZED" not in sql


def test_sppn_reverse_sql_uses_covers_and_keeps_polygon_indexed_column_raw() -> None:
    sql = str(reverse_repo._SPPN_AREAS_SQL)

    assert "WITH target_pt AS" in sql
    assert "ST_Transform(ST_SetSRID(ST_MakePoint(:x, :y), :in_srid), 5179)" in sql
    assert "ST_Covers(m.geom, p.geom)" in sql
    assert "ST_Transform(m.geom" not in sql
    assert "ORDER BY ST_Area(m.geom) ASC" in sql


def test_zipcode_point_sql_uses_covers_and_keeps_polygon_indexed_column_raw() -> None:
    sql = str(zip_repo._ZIP_BY_POINT)

    assert "WITH target_pt AS" in sql
    assert "ST_Transform(ST_SetSRID(ST_MakePoint(:x, :y), 4326), 5179)" in sql
    assert "ST_Covers(k.geom, p.geom)" in sql
    assert "ST_Contains(k.geom, p.geom)" not in sql
    assert "ST_Transform(k.geom" not in sql


def test_sppn_reverse_projection_sql_transforms_input_point_only() -> None:
    sql = str(coordinates._POINT_TO_5179_SQL)

    assert "ST_Transform(ST_SetSRID(ST_MakePoint(:x, :y), :in_srid), 5179)" in sql
    assert "ST_X(geom) AS x5179" in sql
    assert "ST_Transform(m.geom" not in sql
    assert "ST_Transform(t.pt_5179" not in sql


def test_trgm_repos_use_set_local_not_global_threshold() -> None:
    geocode_source = inspect.getsource(geocode_repo.GeocodeRepository.fuzzy_roads)
    search_source = inspect.getsource(search_repo.SearchRepository.search)

    assert "SET LOCAL pg_trgm.similarity_threshold" in geocode_source
    assert "SET LOCAL pg_trgm.similarity_threshold" in search_source
    assert "SET pg_trgm.similarity_threshold" not in geocode_source.replace("SET LOCAL", "")


def test_search_repo_uses_exact_preflight_before_broad_trgm_search() -> None:
    exact_sql = str(search_repo._SEARCH_EXACT_SQL)
    source = inspect.getsource(search_repo.SearchRepository.search)

    assert "WITH exact_keys AS MATERIALIZED" in exact_sql
    assert "UNION ALL" in exact_sql
    assert "SELECT DISTINCT ON (bd_mgt_sn)" in exact_sql
    assert "FROM mv_geocode_target" in exact_sql
    assert "mv_geocode_text_search" not in exact_sql
    assert "rn_nrm = :query_nrm" in exact_sql
    assert "buld_nm_nrm = :query_nrm" in exact_sql
    assert "sigungu_buld_nm_nrm = :query_nrm" in exact_sql
    assert "OR (buld_nm_nrm = :query_nrm" not in exact_sql
    assert "GREATEST(" not in exact_sql
    assert "_SEARCH_EXACT_SQL" in source
    assert "exact_total > 0" in source
    assert source.index("_SEARCH_EXACT_SQL") < source.rindex("_SEARCH_SQL")


def test_search_repo_supports_district_candidates_from_admin_polygons() -> None:
    sql = str(search_repo._DISTRICT_SEARCH_SQL)
    source = inspect.getsource(search_repo.SearchRepository._search_district)

    assert "tl_scco_sig" in sql
    assert "tl_scco_emd" in sql
    assert "ST_PointOnSurface" in sql
    assert "map_region_search" in source
    assert source.index("PLAN_PER_CALL_SQL") < source.index("_DISTRICT_SEARCH_SQL")


def test_district_search_defers_points_and_normalizes_titles_once() -> None:
    """2026-11-10 geocode 504: 행정구역 2만 행마다 대표점·공백 제거를 반복하지 않는다."""
    sql = str(search_repo._DISTRICT_SEARCH_SQL)
    limit_at = sql.index("LIMIT :limit OFFSET :offset")

    # 대표점은 페이지(LIMIT) 뒤 LATERAL에서만 — 이름 후보 CTE에는 geometry가 없다.
    assert sql.count("ST_PointOnSurface") == 2
    assert sql.index("ST_PointOnSurface") > limit_at
    districts = sql[sql.index("districts AS (") : sql.index("normalized AS MATERIALIZED")]
    assert "geom" not in districts
    # title 공백 제거는 행마다 한 번(MATERIALIZED), 점수식은 그 열을 다시 쓴다.
    assert sql.count("regexp_replace(d.title") == 1
    assert "regexp_replace(n.title" not in sql
    # regexp보다 먼저 거르는 길이 하한 — LIKE 메타문자('%', '\')는 길이에서 뺀다.
    assert "char_length(replace(replace(q.query_nrm, '%', ''), '\\', '')) AS min_title_len" in sql
    assert "WHERE char_length(d.title) >= q.min_title_len" in sql


def test_regions_within_radius_sql_keeps_region_geometry_indexable() -> None:
    sql = str(geometry_repo._REGIONS_WITHIN_RADIUS_SQL)
    refresh_sql = infra_sql.REGION_RADIUS_PARTS_REFRESH_SQL

    assert sql.count("ST_Transform(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326), 5179)") == 1
    assert "FROM region_radius_parts p" in sql
    assert "JOIN sido_candidates sido ON sido.code = p.parent_sido_cd" in sql
    assert "JOIN sigungu_candidates sigungu ON sigungu.code = p.parent_sig_cd" in sql
    assert "ST_DWithin(p.geom, target.geom, :radius_m)" in sql
    assert "FROM tl_scco_ctprvn" in sql
    assert "FROM tl_scco_sig" in sql
    assert "FROM tl_scco_emd" in sql
    assert "ST_Covers(c.geom, target.geom)" in sql
    assert "ST_Covers(s.geom, target.geom)" in sql
    assert "ST_Covers(e.geom, target.geom)" in sql
    assert "ST_Subdivide(s.geom, 256)" in refresh_sql
    assert "left(s.sig_cd, 2) AS parent_sido_cd" in refresh_sql
    assert "left(e.emd_cd, 5) AS parent_sig_cd" in refresh_sql
    assert "idx_region_radius_parts_geom" in infra_sql.INDEX_SQL
    assert "ST_DWithin(c.geom, target.geom, :radius_m)" not in sql
    assert "ST_DWithin(s.geom, target.geom, :radius_m)" not in sql
    assert "ST_DWithin(e.geom, target.geom, :radius_m)" not in sql
    assert "ST_Transform(p.geom" not in sql
    assert "ST_Transform(c.geom" not in sql
    assert "ST_Transform(s.geom" not in sql
    assert "ST_Transform(e.geom" not in sql


def test_road_geometry_sql_reads_index_backed_candidates_before_ranking() -> None:
    sql = str(geometry_repo._ROAD_GEOMETRY_SQL)
    scan_sql = str(geometry_repo._ROAD_GEOMETRY_SCAN_SQL)
    ranked = geometry_repo._ROAD_RANKED_SQL

    # T-311: query_nrm은 full_nrm(지역명 || 도로명)의 (1) 도로명 안 (2) 지역명 안 (3) 지역명 끝 +
    # 도로명 앞 중 한 곳에 있어야 한다. 세 갈래를 인덱스 조건으로 바꿔 전체 스캔을 대신한다.
    assert sql.lstrip().startswith("WITH RECURSIVE")
    # 지역명 부분: tl_scco_sig 행은 시도명 || 시군구명, 없는 sig_cd는 시도명.
    assert (
        "FROM tl_scco_sig s\n    LEFT JOIN tl_scco_ctprvn c ON c.ctprvn_cd = left(s.sig_cd, 2)"
    ) in sql
    assert "regexp_replace(c.ctp_kor_nm, '\\s+', '', 'g') AS region_nrm" in sql
    # (1) 도로명 안
    assert (
        "regexp_replace(m.rn, '\\s+', '', 'g')\n"
        "         LIKE '%' || regexp_replace(:query, '\\s+', '', 'g') || '%'"
    ) in sql
    # (2) 지역명 안 — 시도명만 가진 sig_cd는 loose index scan을 One-Time Filter 뒤에 둔다.
    assert "OR m.sig_cd = ANY (ARRAY(" in sql
    assert "FROM sig_regions g\n           CROSS JOIN query_input qi\n" in sql
    assert "(SELECT min(m.sig_cd) FROM tl_sprd_manage m WHERE m.sig_cd > r.sig_cd)" in sql
    assert (
        "FROM road_sigs r\n"
        "          WHERE EXISTS (\n"
        "                  SELECT 1\n"
        "                    FROM sido_regions g\n"
    ) in sql
    assert "AND NOT EXISTS (SELECT 1 FROM tl_scco_sig s WHERE s.sig_cd = r.sig_cd)" in sql
    assert sql.count("WHERE strpos(g.region_nrm, qi.query_nrm) > 0") == 2
    # (3) 지역명 끝 + 도로명 앞
    assert "OR regexp_replace(m.rn, '\\s+', '', 'g') LIKE ANY (ARRAY(" in sql
    assert "SELECT substr(qi.query_nrm, k + 1) || '%'" in sql
    assert "generate_series(1, char_length(qi.query_nrm) - 1) AS k" in sql
    assert sql.count("WHERE right(g.region_nrm, k) = left(qi.query_nrm, k)") == 2
    # planner는 인덱스 식이 SQL 식과 글자 그대로 같을 때만 trigram 인덱스를 쓴다.
    assert (
        "idx_sprd_manage_rn_nrm_trgm\n"
        "  ON tl_sprd_manage USING GIN ((regexp_replace(rn, '\\s+', '', 'g')) gin_trgm_ops);"
    ) in infra_sql.INDEX_SQL
    # 점수·정렬은 후보 조건 뒤에 전체 스캔 SQL과 같은 식으로 계산한다.
    assert sql.endswith(ranked)
    assert scan_sql.endswith(ranked)
    assert "WHEN full_nrm LIKE '%' || query_nrm || '%' THEN 0.82" in ranked
    assert "ORDER BY score DESC, char_length(title), title, rncode_full" in ranked
    assert "sig_regions" not in scan_sql
    assert "LIKE ANY" not in scan_sql


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("query", "expected_sql"),
    [
        ("세종대로", "_ROAD_GEOMETRY_SQL"),
        ("경기도 성남시 분당구 삼평동 681", "_ROAD_GEOMETRY_SQL"),
        ("중구", "_ROAD_GEOMETRY_SQL"),
        # LIKE 메타문자: 후보 분해가 원래 LIKE 조건과 달라 전체 스캔만 정확하다.
        ("세종_로", "_ROAD_GEOMETRY_SCAN_SQL"),
        ("판교역로 100%", "_ROAD_GEOMETRY_SCAN_SQL"),
        ("판교\\역로", "_ROAD_GEOMETRY_SCAN_SQL"),
        # 공백을 뺀 한 글자: 후보가 테이블 절반 가까이라 전체 스캔이 더 빠르다.
        ("도", "_ROAD_GEOMETRY_SCAN_SQL"),
        (" 로 ", "_ROAD_GEOMETRY_SCAN_SQL"),
    ],
)
async def test_road_geometries_uses_full_scan_only_for_like_metachars_or_one_char(
    query: str, expected_sql: str
) -> None:
    class Result:
        def mappings(self) -> Result:
            return self

        def all(self) -> list[dict[str, Any]]:
            return []

    class Conn:
        def __init__(self) -> None:
            self.statements: list[object] = []
            self.params: list[dict[str, Any]] = []

        async def execute(
            self, statement: object, params: dict[str, Any] | None = None
        ) -> Result:
            self.statements.append(statement)
            self.params.append(params or {})
            return Result()

    class Connect:
        def __init__(self, conn: Conn) -> None:
            self.conn = conn

        async def __aenter__(self) -> Conn:
            return self.conn

        async def __aexit__(self, *_args: object) -> bool:
            return False

    class Engine:
        def __init__(self) -> None:
            self.conn = Conn()

        def begin(self) -> Connect:
            return Connect(self.conn)

    engine = Engine()

    rows = await geometry_repo.GeometryRepository(engine).road_geometries(  # type: ignore[arg-type]
        query, limit=7
    )

    assert rows == []
    # 같은 트랜잭션에서 plan 설정을 먼저 걸고 본 질의를 실행한다.
    assert engine.conn.statements == [
        geometry_repo._ROAD_GEOMETRY_PLAN_SETTINGS_SQL,
        getattr(geometry_repo, expected_sql),
    ]
    settings_sql = str(geometry_repo._ROAD_GEOMETRY_PLAN_SETTINGS_SQL)
    assert "set_config('plan_cache_mode', 'force_custom_plan', true)" in settings_sql
    assert "set_config('jit', 'off', true)" in settings_sql
    assert engine.conn.params[1]["query"] == query
    assert engine.conn.params[1]["limit"] == 7


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("search_type", "searched"),
    [
        # 도로명·건물명 검색은 비슷한 정도로 찾으므로 시도 줄임말을 펴지 않는다.
        ("address", {"서울 중앙"}),
        ("road", {"서울 중앙"}),
        ("district", {"서울 중앙", "서울특별시 중앙"}),
    ],
)
async def test_only_district_search_expands_short_sido(
    search_type: Any, searched: set[str]
) -> None:
    class Result:
        def mappings(self) -> Result:
            return self

        def all(self) -> list[dict[str, Any]]:
            return []

    class Conn:
        async def execute(self, _statement: object, params: dict[str, Any] | None = None) -> Result:
            seen.update(v for k, v in (params or {}).items() if k in {"query", "query_nrm"})
            return Result()

        async def __aenter__(self) -> Conn:
            return self

        async def __aexit__(self, *_args: object) -> bool:
            return False

    class Engine:
        def begin(self) -> Conn:
            return Conn()

    seen: set[str] = set()
    repository = search_repo.SearchRepository(Engine())  # type: ignore[arg-type]
    assert await repository.search("서울 중앙", search_type=search_type, page=1, size=5) == ([], 0)
    assert {q.replace(" ", "") for q in seen} == {
        q.replace(" ", "") for q in searched
    }


def test_text_search_queries_use_slim_mv_before_target_join() -> None:
    fuzzy_sql = str(geocode_repo._FUZZY_ROADS)
    search_sql = str(search_repo._SEARCH_SQL)

    assert "WITH candidates AS MATERIALIZED" in fuzzy_sql
    assert "FROM mv_geocode_text_search ts" in fuzzy_sql
    assert "AND ts.buld_mnnm = :mnnm" in fuzzy_sql
    assert "AND ts.buld_slno = :slno" in fuzzy_sql
    assert "AND ts.buld_se_cd = :buld_se_cd" in fuzzy_sql
    assert "JOIN mv_geocode_target t ON t.bd_mgt_sn = c.bd_mgt_sn" in fuzzy_sql
    assert "WITH query_input AS" in search_sql
    assert "SELECT CAST(:query_nrm AS text) AS query_nrm" in search_sql
    assert "regexp_replace(:query" not in search_sql
    assert "FROM mv_geocode_text_search ts" in search_sql
    assert "ts.sigungu_buld_nm_nrm % q.query_nrm" in search_sql
    assert "JOIN mv_geocode_target t ON t.bd_mgt_sn = s.bd_mgt_sn" in search_sql


def test_search_query_normalization_folds_unicode_variants() -> None:
    query = " 서울시  왕산로\uff11\uff18\uff19\uff0d\uff14 "

    assert search_repo._normalize_search_query(query) == "서울시왕산로189-4"


def test_mv_sql_includes_search_indexes_and_slim_text_search_mv() -> None:
    mv_sql = infra_sql.MV_SQL
    text_search_sql = infra_sql.TEXT_SEARCH_MV_SQL

    assert "idx_mv_rn_nrm_exact" in mv_sql
    assert "ON mv_geocode_target (rn_nrm, bd_mgt_sn)" in mv_sql
    assert "idx_mv_buld_nm_nrm_exact" in mv_sql
    assert "WHERE buld_nm_nrm IS NOT NULL" in mv_sql
    assert "sigungu_buld_nm_nrm" in mv_sql
    assert "idx_mv_sigungu_buld_nm_nrm_exact" in mv_sql
    assert "CREATE MATERIALIZED VIEW mv_geocode_text_search AS" in text_search_sql
    assert "FROM mv_geocode_target" in text_search_sql
    assert "left(bjd_cd, 5) AS sig_cd" in text_search_sql
    assert "sigungu_buld_nm_nrm" in text_search_sql
    assert "buld_slno" in text_search_sql
    assert "buld_se_cd" in text_search_sql
    assert "idx_mv_text_search_rn_trgm" in text_search_sql
    assert "idx_mv_text_search_bjd_prefix_buld" in text_search_sql
    assert "sig_cd, buld_mnnm, buld_slno, buld_se_cd, bd_mgt_sn" in text_search_sql
    assert "sido_cd, buld_mnnm, buld_slno, buld_se_cd, bd_mgt_sn" in text_search_sql
    assert "idx_mv_text_search_sigungu_buld_nm_trgm" in text_search_sql
    assert "idx_mv_text_search_rn_exact" not in text_search_sql


def test_optional_filters_cast_parameters_for_psycopg_type_inference() -> None:
    geocode_sql = str(geocode_repo._LOOKUP_ROAD)
    reverse_sql = str(reverse_repo._NEAREST_SQL)
    search_sql = str(search_repo._SEARCH_SQL)
    zip_sql = str(zip_repo._ZIP_BY_ADDRESS)
    pobox_sql = str(pobox_repo._POBOX_SQL)

    assert "CAST(:si AS text) IS NULL" in geocode_sql
    assert "CAST(:buld_se_cd AS text) IS NULL" in geocode_sql
    assert "CAST(:sig_cd_filter AS text) IS NULL" in geocode_sql
    assert "CAST(:bjd_cd_prefix AS text) IS NULL" in reverse_sql
    assert "CAST(:sig_cd_prefix AS text) IS NULL" in search_sql
    assert "CAST(:mnnm AS integer) IS NULL" in zip_sql
    assert "CAST(:include_bulk AS boolean)" in str(zip_repo._ZIP_BY_BD)
    assert "CAST(:query AS text) IS NULL" in pobox_sql


def test_region_hint_filters_are_present_on_all_address_lookup_sql_surfaces() -> None:
    statements = {
        "geocode_road": str(geocode_repo._LOOKUP_ROAD),
        "geocode_jibun": str(geocode_repo._LOOKUP_JIBUN),
        "geocode_fuzzy": str(geocode_repo._FUZZY_ROADS),
        "search_exact": str(search_repo._SEARCH_EXACT_SQL),
        "search_fuzzy": str(search_repo._SEARCH_SQL),
        "search_district": str(search_repo._DISTRICT_SEARCH_SQL),
        "reverse_nearest": str(reverse_repo._NEAREST_SQL),
        "reverse_radius": str(reverse_repo._RADIUS_SQL),
        "geometry_road": str(geometry_repo._ROAD_GEOMETRY_SQL),
        "geometry_road_scan": str(geometry_repo._ROAD_GEOMETRY_SCAN_SQL),
    }

    for name, sql in statements.items():
        assert "CAST(:sig_cd_filter AS text)" in sql, name
        assert "CAST(:sig_cd_prefix AS text)" in sql, name
        assert "CAST(:bjd_cd_filter AS text)" in sql, name
        assert "CAST(:bjd_cd_prefix AS text)" in sql, name

    assert "ts.sig_cd = CAST(:sig_cd_filter AS text)" in statements["search_fuzzy"]
    assert "ts.sido_cd = left(CAST(:sig_cd_prefix AS text), 2)" in statements["search_fuzzy"]
    assert "bjd_cd LIKE CAST(:sig_cd_filter AS text) || '%'" in statements["geocode_road"]
    assert "t.bjd_cd LIKE CAST(:sig_cd_filter AS text) || '%'" in statements["reverse_nearest"]


def test_geocode_uses_separate_suffix_retry_for_district_only_compound_sigungu_names() -> None:
    lookup_sql = str(geocode_repo._LOOKUP_ROAD)
    suffix_sql = str(geocode_repo._LOOKUP_ROAD_SGG_SUFFIX)
    source = inspect.getsource(geocode_repo.GeocodeRepository.lookup_by_road)

    assert "sgg_nm LIKE '% ' || CAST(:sgg AS text)" not in lookup_sql
    assert "right(sgg_nm, char_length(CAST(:sgg_suffix AS text)))" in suffix_sql
    assert "_LOOKUP_ROAD_SGG_SUFFIX" in source
    assert source.index("_LOOKUP_ROAD") < source.index("_LOOKUP_ROAD_SGG_SUFFIX")
    assert geocode_repo._sgg_suffix(AddrParts(raw="", normalized="", sgg="수지구")) == "수지구"
    assert geocode_repo._sgg_suffix(AddrParts(raw="", normalized="", sgg="용인시 수지구")) is None
    assert geocode_repo._sgg_suffix(AddrParts(raw="", normalized="", sgg="용인시")) is None


def test_sido_without_sgg_jibun_sql_pins_null_sgg_for_index_seek() -> None:
    """T-320: 세종 지번 lookup은 sgg_nm IS NULL을 명시해 idx_mv_jibun_name_exact를 번지까지 탄다."""
    sql = str(geocode_repo._LOOKUP_JIBUN_SIDO_WITHOUT_SGG)

    assert "WHERE si_nm = CAST(:si AS text)" in sql
    assert "AND sgg_nm IS NULL" in sql
    assert "CAST(:sgg AS text)" not in sql
    # 시군구가 가르던 같은 이름의 리(조치원읍·전의면 신흥리)는 읍면동으로 가른다.
    for statement in (sql, str(geocode_repo._LOOKUP_JIBUN)):
        assert "AND (CAST(:emd AS text) IS NULL OR emd_nm = CAST(:emd AS text))" in statement
        assert "AND (CAST(:li AS text) IS NULL OR li_nm = CAST(:li AS text))" in statement
    assert "AND lnbr_mnnm = :mnnm" in sql
    # 일반 지번 SQL은 그대로다(시군구가 빠진 다른 시도 입력은 시군구 조건 없이 찾는다).
    assert "(CAST(:sgg AS text) IS NULL OR sgg_nm = CAST(:sgg AS text))" in str(
        geocode_repo._LOOKUP_JIBUN
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("raw", "expected_sql", "expected_params"),
    [
        (
            "세종특별자치시 조치원읍 신흥리 123",
            "_LOOKUP_JIBUN_SIDO_WITHOUT_SGG",
            {"si": "세종특별자치시", "emd": "조치원읍", "li": "신흥리", "mnnm": 123},
        ),
        (
            "세종특별자치시 한솔동 산 12-1",
            "_LOOKUP_JIBUN_SIDO_WITHOUT_SGG",
            {"si": "세종특별자치시", "emd": "한솔동", "li": None, "mntn_yn": "1", "slno": 1},
        ),
        (
            "경기도 양평군 양평읍 양근리 123",
            "_LOOKUP_JIBUN",
            {"si": "경기도", "sgg": "양평군", "emd": "양평읍", "li": "양근리", "mnnm": 123},
        ),
        # 읍면 없이 적은 리는 리 이름으로 비교한다.
        (
            "충청남도 태안군 신진도리 75-6",
            "_LOOKUP_JIBUN",
            {"si": "충청남도", "sgg": "태안군", "emd": None, "li": "신진도리", "mnnm": 75},
        ),
        # 시군구를 빠뜨린 세종 외 입력은 기존처럼 시군구 조건 없이 찾는다.
        (
            "서울특별시 태평로1가 31",
            "_LOOKUP_JIBUN",
            {"si": "서울특별시", "sgg": None, "emd": "태평로1가", "mnnm": 31},
        ),
    ],
)
async def test_lookup_by_jibun_uses_null_sgg_sql_only_for_sido_without_sgg(
    raw: str, expected_sql: str, expected_params: dict[str, Any]
) -> None:
    from kortravelgeo.core.normalize import parse_address

    engine = _FakeMvEngine([])

    row = await geocode_repo.GeocodeRepository(engine).lookup_by_jibun(  # type: ignore[arg-type]
        parse_address(raw)
    )

    assert row is None
    statement = getattr(geocode_repo, expected_sql)
    assert engine.statements[0] is statement
    params = engine.params[0]
    assert expected_params.items() <= params.items()
    # 실제 SQLAlchemy는 빠진 bind 값을 거부한다 — SQL이 쓰는 이름을 모두 넘겨야 한다.
    assert set(re.findall(r"(?<!:):(\w+)", str(statement))) <= set(params)


def _where_term_holds(term: str, params: dict[str, Any], row: dict[str, Any]) -> bool:
    if match := re.fullmatch(r"CAST\(:(\w+) AS text(?:\[\])?\) IS NULL", term):
        return params[match[1]] is None
    if match := re.fullmatch(r"(\w+) IS NULL", term):
        return row[match[1]] is None
    if match := re.fullmatch(r"(\w+) = (?:CAST\(:(\w+) AS text\)|:(\w+))", term):
        value = params[match[2] or match[3]]
        return value is not None and row[match[1]] == value
    raise AssertionError(f"unsupported WHERE term: {term}")


def _where_holds(sql: str, params: dict[str, Any], row: dict[str, Any]) -> bool:
    """지번 lookup SQL의 WHERE를 한 행에 평가하는 테스트용 소형 해석기(T-320 리뷰).

    이 SQL이 쓰는 형태(``col = CAST(:p AS text)``·``col = :p``·``col IS NULL``·
    ``CAST(:p AS text) IS NULL``와 그 OR 묶음)만 알고, 모르는 형태를 평가하게 되면 실패한다.
    """
    where = sql.split("WHERE", 1)[1].split("ORDER BY", 1)[0]
    for conjunct in re.split(r"\n\s*AND ", where.strip()):
        terms = conjunct.strip()
        if terms.startswith("(") and terms.endswith(")"):
            terms = terms[1:-1]
        if not any(_where_term_holds(term.strip(), params, row) for term in terms.split(" OR ")):
            return False
    return True


class _FakeMvResult:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows

    def mappings(self) -> _FakeMvResult:
        return self

    def all(self) -> list[dict[str, Any]]:
        return self.rows

    def scalars(self) -> list[Any]:
        return [next(iter(row.values())) for row in self.rows]


class _FakeMvEngine:
    """``mv_geocode_target`` 행으로 지번 lookup SQL의 WHERE·DISTINCT ON·ORDER BY를 흉내 낸다.

    경계 표 조회(``_JIBUN_LEGAL_DONGS``·``_LOADED_LEGAL_DONGS`` 등)는 빈 결과다. 그 판정은
    실제 PostGIS에서 도는 ``tests/integration/test_jibun_region_match.py``가 본다.
    """

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows
        self.statements: list[object] = []
        self.params: list[dict[str, Any]] = []

    def connect(self) -> _FakeMvEngine:
        return self

    async def __aenter__(self) -> _FakeMvEngine:
        return self

    async def __aexit__(self, *_args: object) -> bool:
        return False

    async def execute(
        self, statement: object, params: dict[str, Any] | None = None
    ) -> _FakeMvResult:
        if params is None or statement in (
            geocode_repo._JIBUN_LEGAL_DONGS,
            geocode_repo._JIBUN_MISSING_EUP_MYEON,
            geocode_repo._LOADED_LEGAL_DONGS,
        ):
            return _FakeMvResult([])
        self.statements.append(statement)
        self.params.append(params)
        matched = [row for row in self.rows if _where_holds(str(statement), params, row)]
        # ORDER BY CASE WHEN pt_source = 'entrance' THEN 0 ELSE 1 END, bd_mgt_sn
        matched.sort(key=lambda row: (row["pt_source"] != "entrance", row["bd_mgt_sn"]))
        by_legal_dong = {row["bjd_cd"]: row for row in reversed(matched)}
        return _FakeMvResult([row for row in matched if by_legal_dong[row["bjd_cd"]] is row])


def _sejong_lot_123_row(
    bd_mgt_sn: str, emd_nm: str, li_nm: str, rn: str, buld_mnnm: int, buld_slno: int
) -> dict[str, Any]:
    return {
        "bd_mgt_sn": bd_mgt_sn,
        "road_nm": rn,
        "buld_mnnm": buld_mnnm,
        "buld_slno": buld_slno,
        "buld_se_cd": "0",
        "si_nm": "세종특별자치시",
        "sgg_nm": None,
        "emd_nm": emd_nm,
        "li_nm": li_nm,
        "bjd_cd": bd_mgt_sn[:10],
        "mntn_yn": "0",
        "lnbr_mnnm": 123,
        "lnbr_slno": 0,
        "pt_source": "centroid",
    }


# 운영 mv_geocode_target 행(2026-09 조회): 세종 신흥리는 조치원읍·전의면에 모두 있고 두 곳 다
# 123번지가 있다. 전의면 123번지는 다른 리(금사리)에도 있다.
_SEJONG_LOT_123_ROWS = [
    _sejong_lot_123_row("36110250325800100008700016", "조치원읍", "신흥리", "군청로", 87, 16),
    _sejong_lot_123_row("36110250325800100009300000", "조치원읍", "신흥리", "군청로", 93, 0),
    _sejong_lot_123_row("36110370457405000001300000", "전의면", "금사리", "금사길", 13, 0),
    _sejong_lot_123_row("36110370457428400002700000", "전의면", "신흥리", "생송1길", 27, 0),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("raw", "bd_mgt_sn"),
    [
        # 읍면동 조건이 빠지면 bd_mgt_sn이 앞선 조치원읍 신흥리 123(군청로 87-16)으로 OK된다.
        ("세종특별자치시 전의면 신흥리 123", "36110370457428400002700000"),
        ("세종특별자치시 조치원읍 신흥리 123", "36110250325800100008700016"),
        # 리 조건이 빠지면 전의면 신흥리 123이 금사리 123으로 간다.
        ("세종특별자치시 전의면 금사리 123", "36110370457405000001300000"),
    ],
)
async def test_sejong_jibun_lookup_splits_same_named_li_by_emd(raw: str, bd_mgt_sn: str) -> None:
    """T-320 리뷰: 시군구가 가르던 같은 이름의 리를 세종에서는 읍면동이 가른다."""
    from kortravelgeo.core.normalize import parse_address

    engine = _FakeMvEngine(_SEJONG_LOT_123_ROWS)

    found = await geocode_repo.GeocodeRepository(engine).lookup_by_jibun(  # type: ignore[arg-type]
        parse_address(raw)
    )

    assert engine.statements == [geocode_repo._LOOKUP_JIBUN_SIDO_WITHOUT_SGG]
    assert found is not None
    assert found.bd_mgt_sn == bd_mgt_sn
    assert found.text == raw


def test_reverse_repo_expands_both_address_type() -> None:
    source = inspect.getsource(reverse_repo.ReverseRepository.nearest)

    assert 'address_type == "both"' in source
    assert 'address_type="road"' in source
    assert 'address_type="parcel"' in source


def test_sppn_geocode_sql_verifies_point_inside_makarea_polygon() -> None:
    sql = str(geocode_repo._SPPN_AREA_BY_POINT)

    assert "ST_SetSRID(ST_MakePoint(:x, :y), 5179)" in sql
    assert "ST_Covers(m.geom, p.geom)" in sql
    assert "ST_Transform(m.geom" not in sql


def test_sppn_geocode_projection_sql_transforms_calculated_point_only() -> None:
    sql = str(coordinates._POINT_5179_TO_4326_SQL)

    assert "ST_SetSRID(ST_MakePoint(:x, :y), 5179)" in sql
    assert "ST_X(ST_Transform(geom, 4326)) AS lon" in sql
    assert "ST_Transform(m.geom" not in sql
    assert "ST_Transform(t.pt_5179" not in sql


def test_coordinate_projection_methods_delegate_to_shared_helpers() -> None:
    geocode_source = inspect.getsource(geocode_repo.GeocodeRepository.project_sppn_point_4326)
    reverse_source = inspect.getsource(reverse_repo.ReverseRepository.project_reverse_point_5179)

    assert "project_point_5179_to_4326" in geocode_source
    assert "project_point_to_5179" in reverse_source
    assert "_SPPN_POINT_4326" not in geocode_source
    assert "_POINT_TO_5179_SQL" not in reverse_source


def test_coordinate_srid_parser_uses_common_crs_normalization() -> None:
    assert coordinates.srid_from_crs("epsg-4326") == 4326
    assert coordinates.srid_from_crs("EPSG5179") == 5179


def test_consistency_cases_cover_c1_through_c10_with_metrics() -> None:
    assert tuple(f"C{index}" for index in range(1, 11)) == DEFAULT_CASES
    assert set(CASE_SQL) == set(DEFAULT_CASES)
    assert tuple(case.code for case in CASE_DEFINITIONS) == DEFAULT_CASES
    assert "ST_Distance" in CASE_SQL["C4"].sql
    assert "ST_Covers" in CASE_SQL["C6"].sql
    assert "ST_DWithin" in CASE_SQL["C8"].sql
    assert "source_yyyymm" in CASE_SQL["C10"].sql


def test_consistency_sample_rows_are_stable_and_decision_ready() -> None:
    now = datetime.now(UTC)
    report = ConsistencyReport(
        report_id="consistency_test",
        scope="full",
        severity_max="ERROR",
        source_set={},
        started_at=now,
        finished_at=now,
        generated_by="api",
        cases=(
            ConsistencyCase(
                code="C4",
                name="출입구 좌표와 건물 polygon 거리 이상치",
                severity="ERROR",
                count=1,
                threshold="50m 초과 WARN, 500m 초과 ERROR",
                metric={"over_500m": 1.0},
                sample=(
                    {
                        "bd_mgt_sn": "1111010100100010000000001",
                        "ent_man_no": "1",
                        "source_kind": "locsum",
                        "dist_m": 650.25,
                    },
                ),
            ),
        ),
    )

    first = admin_repo._consistency_sample_rows(report)
    second = admin_repo._consistency_sample_rows(report)

    assert first[0]["sample_id"] == second[0]["sample_id"]
    assert first[0]["severity"] == "ERROR"
    assert first[0]["sig_cd"] == "11110"
    assert first[0]["distance_m"] == 650.25
    assert first[0]["has_polygon"] is True
    assert first[0]["source_snapshot"]["bd_mgt_sn"] == "1111010100100010000000001"


def test_batch_dag_defers_consistency_and_mv_refresh_until_successors() -> None:
    # The ADR-017 successor chain now lives in the Dagster-executed batch DAG leaf
    # (T-290j/T-290k retired the in-process JobQueue): serial source loads → consistency_check
    # → the promotion gate → mv_refresh swap.
    dag_source = inspect.getsource(batch_dag._run_full_load_batch)

    assert "consistency_check" in dag_source
    assert '"strategy": "swap"' in dag_source
    assert "consistency report severity ERROR" in dag_source
    # log_tail persistence lives on the shared LoadJobExecutor (T-290g).
    assert "log_tail" in inspect.getsource(LoadJobExecutor)


def test_load_job_executor_adopt_dagster_guards_terminal_rows() -> None:
    source = inspect.getsource(LoadJobExecutor.adopt_dagster)

    assert "state = 'queued'" in source
    assert "state = 'running'" in source
    assert "executor = 'dagster'" in source
    assert "orchestrator_run_id = :orchestrator_run_id" in source
    assert "RETURNING job_id" in source
    assert "LoadJobAdoptionError" in source


def test_insert_load_batch_preserves_child_queue_order() -> None:
    source = inspect.getsource(admin_repo.AdminRepository.insert_load_batch)

    assert "enumerate(children)" in source
    # T-290j: the child column list now carries executor between payload_summary/created_at.
    assert "payload_summary, executor, created_at" in source
    assert (
        "clock_timestamp() + (CAST(:child_order AS integer) * interval '1 microsecond')"
        in source
    )
    assert '"child_order": index' in source


def test_insert_load_batch_stamps_executor_and_dagster_root_is_queued() -> None:
    # T-290j: the executor is stamped on the root + every child; a dagster batch root starts
    # 'queued' so the Dagster op can adopt it, an in-process root stays 'running'. T-290k PR3
    # flipped the default to 'dagster'.
    source = inspect.getsource(admin_repo.AdminRepository.insert_load_batch)

    assert 'executor: str = "dagster"' in source
    assert 'root_state = "queued" if executor == "dagster" else "running"' in source
    assert '"executor": executor' in source


# (test_batch_consistency_error_reaches_promotion_gate removed in T-290k PR4: the in-process
# consistency handler + its promotion gate are retired; the gate is now covered against the
# Dagster batch DAG leaf by tests/unit/test_batch_dag.py::test_gate_blocks_mv_on_consistency_error
# and ::test_forced_promotion_bypasses_error_gate_and_threads_metadata.)


@pytest.mark.asyncio
async def test_consistency_cases_disable_statement_timeout_per_case() -> None:
    class Result:
        def mappings(self) -> Result:
            return self

        def one(self) -> dict[str, Any]:
            return {"count": 0, "total": 1, "metric": {}, "sample": []}

    class Conn:
        def __init__(self) -> None:
            self.statements: list[str] = []

        async def execute(self, statement: object, *_args: object, **_kwargs: object) -> Result:
            self.statements.append(str(statement))
            return Result()

    class Begin:
        def __init__(self, conn: Conn) -> None:
            self.conn = conn

        async def __aenter__(self) -> Conn:
            return self.conn

        async def __aexit__(self, *_args: object) -> bool:
            return False

    class Engine:
        def __init__(self) -> None:
            self.conn = Conn()

        def begin(self) -> Begin:
            return Begin(self.conn)

    engine = Engine()
    case = await consistency.run_case(engine, "C1")  # type: ignore[arg-type]

    assert engine.conn.statements[0] == "SET LOCAL statement_timeout = 0"
    assert case.code == "C1"
    assert case.severity == "OK"


@pytest.mark.asyncio
async def test_consistency_sample_point_hydration_tolerates_missing_mv() -> None:
    class Conn:
        def __init__(self, scalar_result: object) -> None:
            self.scalar_result = scalar_result
            self.scalar_statements: list[str] = []
            self.execute_calls: list[tuple[str, dict[str, Any] | None]] = []

        async def scalar(self, statement: object) -> object:
            self.scalar_statements.append(str(statement))
            return self.scalar_result

        async def execute(
            self,
            statement: object,
            params: dict[str, Any] | None = None,
        ) -> None:
            self.execute_calls.append((str(statement), params))

    missing_conn = Conn(None)
    await admin_repo._hydrate_consistency_sample_points(missing_conn, "report-1")

    assert missing_conn.scalar_statements == ["SELECT to_regclass('mv_geocode_target')"]
    assert missing_conn.execute_calls == []

    present_conn = Conn("mv_geocode_target")
    await admin_repo._hydrate_consistency_sample_points(present_conn, "report-1")

    assert len(present_conn.execute_calls) == 1
    assert present_conn.execute_calls[0][1] == {"report_id": "report-1"}


def test_mv_refresh_release_metadata_uses_operational_timeout() -> None:
    source = inspect.getsource(admin_repo.AdminRepository.record_mv_refresh_release)

    assert "SET LOCAL statement_timeout = '{MAINTENANCE_STATEMENT_TIMEOUT}'" in source
    assert "_infer_current_source_set" in source
    assert "_collect_row_counts_for_conn" in source


def test_list_serving_releases_attaches_dataset_version_additive_fields() -> None:
    """T-291d: the admin releases list must carry the same version_token/change_type/
    reference_months fields the external /v2/dataset/version projection computes — reusing
    _resolve_reference_months (the lineage-fallback walk), not a second, divergent
    implementation."""
    list_source = inspect.getsource(admin_repo.AdminRepository.list_serving_releases)
    assert "_with_dataset_version_fields" in list_source

    attach_source = inspect.getsource(admin_repo.AdminRepository._with_dataset_version_fields)
    assert "derive_version_token(release.serving_release_id)" in attach_source
    assert "derive_change_type(release.release_kind)" in attach_source
    assert "_resolve_reference_months(" in attach_source
    assert "release.model_copy(" in attach_source
    assert '"source_set": own_source_set' in attach_source
    # Must attach the *computed* reference_months, not the raw own_source_set — pins the
    # exact key/value pairing so a copy-paste mistake (e.g. attaching own_source_set under
    # both keys) fails this test instead of silently leaking un-normalized data.
    assert '"reference_months": reference_months' in attach_source
    # Other _serving_release() callers (rollback_plan, record_mv_refresh_release) must NOT
    # be forced through the extra per-row snapshot lookup — only the admin list view needs it.
    rollback_source = inspect.getsource(admin_repo.AdminRepository.rollback_plan)
    assert "_with_dataset_version_fields" not in rollback_source


def test_snapshot_source_set_merges_resolved_reference_months_under_yyyymm_by_kind() -> None:
    """T-291e: a hot-swap/rollback row's own source_set (form C, e.g. {"hot_swap": {...}})
    normalizes to nothing on its own — merging the write-time-resolved lineage result under
    "yyyymm_by_kind" (form B's own read key) makes this row's stored source_set normalize
    directly on every future read, without repeating the 5-hop lineage walk."""
    merged = admin_repo._snapshot_source_set(
        {"hot_swap": {"current_database": "db1"}},
        None,
        {"juso": "202606", "locsum": "202605"},
    )
    assert merged["hot_swap"] == {"current_database": "db1"}
    assert merged["yyyymm_by_kind"] == {"juso": "202606", "locsum": "202605"}
    # source_set_hash is computed from the ORIGINAL source_set at the call site (unaffected
    # by this merge) — this only pins that the merge itself doesn't drop resolved_reference_
    # months when it's falsy, and doesn't add the key at all in that case.
    assert "yyyymm_by_kind" not in admin_repo._snapshot_source_set(
        {"hot_swap": {"current_database": "db1"}}, None, None
    )


def test_insert_dataset_snapshot_and_release_self_completes_form_c_rows_at_write_time() -> None:
    """T-291e: hot-swap/rollback recording resolves the lineage fallback ONCE at write time
    (reusing _resolve_reference_months_for_conn — the same walk T-291b+c/T-291d read paths
    use) and stores the result on the row itself, instead of leaving every future read to
    repeat the 5-hop walk. Rows whose own source_set already normalizes (forms A/B/D) must
    NOT be resolved again — source-inspection because this function needs a real connection
    to exercise end-to-end."""
    source = inspect.getsource(admin_repo._insert_dataset_snapshot_and_release)
    assert "normalize_reference_months_from_source_set(source_set) is None" in source
    assert "_resolve_reference_months_for_conn(" in source
    assert "resolved_reference_months" in source
    assert "_snapshot_source_set(\n" in source or "_snapshot_source_set(" in source


def test_resolve_reference_months_for_conn_is_module_level_and_shared() -> None:
    """T-291e: extracted from the AdminRepository method (which now just delegates) so both
    the instance method's existing callers (list_serving_releases, find_dataset_version) and
    the module-level _insert_dataset_snapshot_and_release can reuse the identical walk — one
    implementation, not two that could silently diverge."""
    delegate_source = inspect.getsource(admin_repo.AdminRepository._resolve_reference_months)
    assert "_resolve_reference_months_for_conn(" in delegate_source
    assert callable(admin_repo._resolve_reference_months_for_conn)


def test_delete_pending_restore_candidate_matches_only_pending_restore_releases() -> None:
    """T-291e: the daily restore-drill's own record_restore_candidate(activate=False) call
    always leaves a pending release+snapshot row in the ops ledger even after the drill's
    throwaway DB is dropped — this deletes exactly that row, via the pure
    _match_pending_restore_rows predicate (behaviorally tested separately, below)."""
    source = inspect.getsource(
        admin_repo.AdminRepository.delete_pending_restore_candidate_by_target_database
    )
    assert "state = 'pending' AND release_kind = 'restore'" in source
    assert "_match_pending_restore_rows(rows, target_database)" in source
    # release deleted before snapshot — ops.serving_releases.dataset_snapshot_id is ON
    # DELETE RESTRICT against ops.dataset_snapshots, so the FK forbids the reverse order.
    release_delete_at = source.index("DELETE FROM ops.serving_releases")
    snapshot_delete_at = source.index("DELETE FROM ops.dataset_snapshots")
    assert release_delete_at < snapshot_delete_at


def test_match_pending_restore_rows_prefix_boundary_prevents_false_positives() -> None:
    """T-291e (adversarial review follow-up): the trailing ";" in the matched prefix is
    what actually prevents a target_database that's a string-prefix of another (e.g. "foo"
    vs "foobar") from false-matching — not startswith() alone. Extracted as a pure function
    (no DB object dependencies) specifically so this boundary property is directly
    testable, matching this same PR's own precedent for items 1/3/4."""
    rows = [
        {
            "serving_release_id": "rel-exact",
            "dataset_snapshot_id": "snap-exact",
            "notes": "restore target_database=foo; restore_artifact_id=a1",
        },
        {
            "serving_release_id": "rel-collision",
            "dataset_snapshot_id": "snap-collision",
            # "foo" is a plain string-prefix of "foobar" — must NOT match target_database="foo".
            "notes": "restore target_database=foobar; restore_artifact_id=a2",
        },
        {
            "serving_release_id": "rel-other",
            "dataset_snapshot_id": "snap-other",
            "notes": "restore target_database=bar; restore_artifact_id=a3",
        },
        {
            "serving_release_id": "rel-no-notes",
            "dataset_snapshot_id": "snap-no-notes",
            "notes": None,
        },
    ]
    assert admin_repo._match_pending_restore_rows(rows, "foo") == [
        ("rel-exact", "snap-exact")
    ]
    assert admin_repo._match_pending_restore_rows(rows, "nonexistent") == []


def test_admin_repo_explain_is_select_only_and_uses_json_format() -> None:
    assert admin_repo._validated_explain_sql(" SELECT 1 ") == "SELECT 1"
    with pytest.raises(InvalidInputError):
        admin_repo._validated_explain_sql("DELETE FROM x")
    with pytest.raises(InvalidInputError):
        admin_repo._validated_explain_sql("SELECT 1; SELECT 2")

    source = inspect.getsource(admin_repo.AdminRepository.explain)
    assert "EXPLAIN (" in source
    assert "FORMAT JSON" in source
    assert "set_config('statement_timeout'" in source


def test_admin_repo_exposes_table_cache_log_metric_queries() -> None:
    source = inspect.getsource(admin_repo.AdminRepository)

    assert "pg_stat_user_tables" in source
    assert "geo_cache" in source
    assert "GROUP BY kind, state" in source
    assert "jsonb_array_length(log_tail)" in source


def test_admin_repo_table_stats_prefers_anchored_live_tuples_over_reltuples() -> None:
    """Issue #515: a stats reset (restore/hot-swap) makes `n_live_tup` a post-reset delta.

    The query must decide by whether a vacuum/analyze has been OBSERVED for the relation, not by
    whether the counter happens to be non-zero — otherwise a table that took a few writes since
    the reset reports those few writes as its row count, and a DELETE-emptied table reports its
    stale `reltuples`. Behaviour against a real server is covered by
    tests/integration/test_admin_table_stats_estimates.py.
    """
    # Only this method's SQL, and only its SQL: every clause asserted below also appears in the
    # prose comments above it, so matching against raw source passes on a query whose SQL says
    # the opposite of its comments.
    source = inspect.getsource(admin_repo.AdminRepository.table_stats)
    sql = re.sub(
        r"\s+",
        " ",
        " ".join(
            line.split("--", 1)[0]
            for line in source.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ),
    )

    # Pin the whole expression, not its parts. Asserting the pieces separately still passes when
    # the polarity is inverted (`IS NULL`) — i.e. on the maximally wrong query, the one that
    # trusts `n_live_tup` only when the stats HAVE been reset.
    assert (
        "CASE WHEN COALESCE( s.last_vacuum, s.last_autovacuum, s.last_analyze,"
        " s.last_autoanalyze ) IS NOT NULL THEN GREATEST(s.n_live_tup, 0)::bigint"
        " ELSE GREATEST(GREATEST(s.n_live_tup, 0)::bigint, GREATEST(c.reltuples, 0)::bigint)"
        " END AS row_count," in sql
    ), "anchored CASE expression changed; update this test only if the SEMANTICS still hold"

    # Unanchored is unanchored: `reltuples >= 0` must not re-enter as a second condition, or a
    # `pg_restore`d database (reltuples = -1, live counter good) reports 0 for every table.
    assert "c.reltuples >= 0" not in sql
    assert "NULLIF(GREATEST(s.n_live_tup, 0), 0)" not in sql
    # The estimate has to be flagged so the UI does not present it as exact — for the WHOLE
    # unanchored branch, with no extra qualifier that would leave some guesses labelled exact.
    assert (
        "( COALESCE(s.last_vacuum, s.last_autovacuum, s.last_analyze, s.last_autoanalyze)"
        " IS NULL ) AS row_count_estimated," in sql
    )


def _normalized_sql(func) -> str:
    """A function's SQL with comments stripped and whitespace collapsed.

    Comment-stripping matters: every clause asserted below also appears in the prose above it,
    so matching raw source passes on a query whose SQL says the opposite of its comments.
    """
    def _strip(line: str) -> str:
        # Trailing `#` comments too, not just whole-line ones: an inline
        # `{"limit": limit + 1},  # +1 detects saturation` would otherwise splice that prose
        # into the text these tests assert on, which is the failure mode the stripping exists
        # to prevent.
        return line.split("--", 1)[0].split("  #", 1)[0]

    return re.sub(
        r"\s+",
        " ",
        " ".join(
            _strip(line)
            for line in inspect.getsource(func).splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ),
    )


def test_ops_table_stats_capture_does_not_persist_unknown_row_counts_as_zero() -> None:
    """Issue #523: `reltuples` is -1 for "never analyzed", not 0.

    `GREATEST(c.reltuples, 0)` wrote that -1 into `ops.table_stats_snapshots.estimated_rows` as
    `0 rows` — a persisted HISTORY row that cannot later be told apart from a genuinely empty
    table. On the production database 20 relations are in that state at any given time.

    NOTE for future readers: the sibling test for `table_stats` asserts `"c.reltuples >= 0" not
    in sql`. That ban is scoped to THAT method, where it would be a bogus second anchoring
    condition. Here it is the only way to separate "unknown" from "0 rows" — do not "fix" it.

    Behaviour is covered against a real server by
    tests/integration/test_admin_table_stats_estimates.py, which asserts the actual persisted
    values for all four arms — including the ANCHORED one, which has to be captured before the
    statistics reset un-anchors the probe table (a capture taken afterwards exercises only the
    fallbacks, and reverting the anchored arm then passes the whole suite).

    This test deliberately does NOT pin the whole expression as one literal: an earlier
    revision did, and a purely cosmetic reflow failed it with a message telling the reader the
    semantics had changed — which invites pasting the new string in and turning the test into a
    ratchet that can never fail meaningfully.
    """
    sql = _normalized_sql(admin_repo.AdminRepository.capture_table_stats_snapshots)

    # The exact regression.
    assert "GREATEST(c.reltuples, 0)::bigint AS estimated_rows" not in sql
    # Unknown must be expressible. A query with no NULL arm cannot distinguish "no signal".
    assert "ELSE NULL END AS estimated_rows," in sql
    # A partitioned parent must NOT go through the anchored branch: it stores no tuples of its
    # own, so `n_live_tup` is structurally 0 while ANALYZE still sets `last_analyze`.
    assert "WHEN c.relkind = 'p' AND c.reltuples >= 0 THEN c.reltuples::bigint" in sql
    # The anchored arm must be gated to the relkinds whose live counter means something.
    assert "WHEN c.relkind IN ('r','m') THEN" in sql
    # Provenance so a reader can tell an anchored count from a guess from "no signal".
    assert "END AS estimated_rows_source," in sql
    assert '"estimated_rows_source": row["estimated_rows_source"],' in sql
    assert "THEN 'partition_rollup'" in sql, "the 'p' arm needs its own provenance label"
    # `dead_tuples` had the identical defect: the LEFT JOIN is always NULL for indexes, so
    # COALESCE(..., 0) fabricated a zero into a permanent history row (issue #525).
    assert "GREATEST(COALESCE(s.n_dead_tup, 0), 0)::bigint AS dead_tuples," not in sql
    assert (
        "CASE WHEN c.relkind IN ('r','p','m')"
        " THEN GREATEST(COALESCE(s.n_dead_tup, 0), 0)::bigint"
        " ELSE NULL END AS dead_tuples," in sql
    )
    # Saturation must be detected, not silently swallowed.
    assert '{"limit": limit + 1}' in sql
    assert '"truncated": True, "capture_limit": limit' in sql


def test_postload_maintenance_stats_does_not_report_unknown_row_counts_as_zero() -> None:
    """Issue #523, same defect on the T-146 report — generated right after an MV swap, where
    ANALYZE is opt-in and `reltuples` is therefore still -1."""
    from kortravelgeo.loaders import postload_maintenance

    sql = _normalized_sql(postload_maintenance.collect_postload_object_stats)

    assert "GREATEST(c.reltuples, 0)::bigint AS estimated_rows" not in sql
    assert (
        "CASE WHEN c.relkind IN ('r','m') AND COALESCE( s.last_vacuum, s.last_autovacuum,"
        " s.last_analyze, s.last_autoanalyze ) IS NOT NULL"
        " THEN GREATEST(s.n_live_tup, 0)::bigint"
        " WHEN c.reltuples >= 0 OR COALESCE(s.n_live_tup, 0) > 0"
        " THEN GREATEST( GREATEST(s.n_live_tup, 0)::bigint, GREATEST(c.reltuples, 0)::bigint )"
        " ELSE NULL END AS estimated_rows," in sql
    )
    # The index branch already used NULL for "not applicable"; the table branch now matches it.
    assert "NULL::bigint AS estimated_rows," in sql


def test_admin_upload_helpers_prevent_path_escape(tmp_path) -> None:
    from kortravelgeo.api.routers import admin

    assert admin._safe_filename("../../서울.zip") == "서울.zip"
    assert "/" not in admin._safe_path_token("../../../etc/cron.d")
    upload_dir = admin._safe_upload_dir(tmp_path, admin._safe_path_token("../../../etc/cron.d"))
    assert upload_dir.relative_to((tmp_path / "uploads").resolve())


def test_admin_repo_active_upload_refs_scan_queued_and_running_payloads() -> None:
    source = inspect.getsource(admin_repo.AdminRepository.active_upload_set_ids)

    assert "state IN ('queued','running')" in source
    assert "payload::text LIKE '%upload_%'" in source
    assert "extract_upload_set_ids" in source


@pytest.mark.asyncio
async def test_cross_process_lock_uses_autocommit_lock_connection() -> None:
    """Exclusive locks go through Common ``pg_advisory.exclusive``: a dedicated AUTOCOMMIT
    connection that only holds the lock (no explicit commits needed)."""

    class Result:
        def scalar(self) -> bool:
            return True

    class Conn:
        def __init__(self) -> None:
            self.statements: list[str] = []
            self.isolation_level: str | None = None

        async def execute(self, statement: object, _params: dict[str, Any]) -> Result:
            self.statements.append(str(statement))
            return Result()

        async def execution_options(self, **options: str) -> Conn:
            self.isolation_level = options.get("isolation_level")
            return self

    class Connect:
        def __init__(self, conn: Conn) -> None:
            self.conn = conn

        async def __aenter__(self) -> Conn:
            return self.conn

        async def __aexit__(self, *_args: object) -> bool:
            return False

    class Engine:
        def __init__(self) -> None:
            self.conn = Conn()

        def connect(self) -> Connect:
            return Connect(self.conn)

    engine = Engine()
    key = concurrency.AdvisoryLockKey.global_key(concurrency.AdvisoryLockNamespace.MV_REFRESH)

    async with concurrency.cross_process_lock(engine, key):  # type: ignore[arg-type]
        pass

    assert engine.conn.isolation_level == "AUTOCOMMIT"
    assert engine.conn.statements == [
        "SELECT pg_try_advisory_lock(:lock_id)",
        "SELECT pg_advisory_unlock(:lock_id)",
    ]


def test_consistency_severity_filter_is_pushed_to_sql() -> None:
    source = inspect.getsource(admin_repo.AdminRepository.list_consistency_reports)

    assert "min_severity_rank" in source
    assert "WHERE" in source
    assert "severity_rank.get(report.severity_max" not in source
