"""Raw SQL search repository."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from kortravelgeo.core.normalize import (
    compact,
    expand_sido,
    is_shared_sido_name,
    modernize_sido,
    normalize_spaces,
    parse_address,
    whole_sido,
)
from kortravelgeo.core.protocols import SearchLookup
from kortravelgeo.dto.region import RegionHint, region_params
from kortravelgeo.exceptions import InvalidAddressError

from ._rows import map_region_search, map_search
from .sql import PLAN_PER_CALL_SQL

_SEARCH_ROAD_ADDRESS_SQL = text(
    """
SELECT bd_mgt_sn, rncode_full, rn AS road_nm, buld_mnnm, buld_slno,
       buld_se_cd, buld_nm, bjd_cd, adm_cd, adm_kor_nm, mntn_yn,
       lnbr_mnnm, lnbr_slno, zip_no, si_nm, sgg_nm, emd_nm, li_nm,
       pnu, pt_source,
       CASE WHEN pt_4326 IS NULL THEN NULL ELSE ST_X(pt_4326) END AS lon,
       CASE WHEN pt_4326 IS NULL THEN NULL ELSE ST_Y(pt_4326) END AS lat,
       1.0::double precision AS score, count(*) OVER () AS total
  FROM mv_geocode_target
 WHERE rn_nrm = :road_nrm
   AND buld_mnnm = :mnnm
   AND buld_slno = :slno
   AND buld_se_cd = :buld_se_cd
   AND (CAST(:si AS text) IS NULL OR si_nm = CAST(:si AS text))
   AND (CAST(:sgg AS text) IS NULL OR sgg_nm = CAST(:sgg AS text))
   AND (CAST(:emd AS text) IS NULL OR emd_nm = CAST(:emd AS text))
   AND (CAST(:li AS text) IS NULL OR li_nm = CAST(:li AS text))
   AND (CAST(:sig_cd_filter AS text) IS NULL OR bjd_cd LIKE CAST(:sig_cd_filter AS text) || '%')
   AND (CAST(:sig_cd_prefix AS text) IS NULL OR bjd_cd LIKE CAST(:sig_cd_prefix AS text))
   AND (CAST(:bjd_cd_filter AS text) IS NULL OR bjd_cd = CAST(:bjd_cd_filter AS text))
   AND (CAST(:bjd_cd_prefix AS text) IS NULL OR bjd_cd LIKE CAST(:bjd_cd_prefix AS text))
 ORDER BY bd_mgt_sn
 LIMIT :limit OFFSET :offset
"""
)

_SEARCH_EXACT_SQL = text(
    """
WITH exact_keys AS MATERIALIZED (
  SELECT bd_mgt_sn, 1.0::double precision AS score, 0 AS match_priority
    FROM mv_geocode_target
   WHERE (CAST(:sig_cd_filter AS text) IS NULL OR bjd_cd LIKE CAST(:sig_cd_filter AS text) || '%')
     AND (CAST(:sig_cd_prefix AS text) IS NULL OR bjd_cd LIKE CAST(:sig_cd_prefix AS text))
     AND (CAST(:bjd_cd_filter AS text) IS NULL OR bjd_cd = CAST(:bjd_cd_filter AS text))
     AND (CAST(:bjd_cd_prefix AS text) IS NULL OR bjd_cd LIKE CAST(:bjd_cd_prefix AS text))
     AND rn_nrm = :query_nrm
  UNION ALL
  SELECT bd_mgt_sn, 1.0::double precision AS score, 1 AS match_priority
    FROM mv_geocode_target
   WHERE (CAST(:sig_cd_filter AS text) IS NULL OR bjd_cd LIKE CAST(:sig_cd_filter AS text) || '%')
     AND (CAST(:sig_cd_prefix AS text) IS NULL OR bjd_cd LIKE CAST(:sig_cd_prefix AS text))
     AND (CAST(:bjd_cd_filter AS text) IS NULL OR bjd_cd = CAST(:bjd_cd_filter AS text))
     AND (CAST(:bjd_cd_prefix AS text) IS NULL OR bjd_cd LIKE CAST(:bjd_cd_prefix AS text))
     AND buld_nm_nrm IS NOT NULL
     AND buld_nm_nrm = :query_nrm
  UNION ALL
  SELECT bd_mgt_sn, 1.0::double precision AS score, 2 AS match_priority
    FROM mv_geocode_target
   WHERE (CAST(:sig_cd_filter AS text) IS NULL OR bjd_cd LIKE CAST(:sig_cd_filter AS text) || '%')
     AND (CAST(:sig_cd_prefix AS text) IS NULL OR bjd_cd LIKE CAST(:sig_cd_prefix AS text))
     AND (CAST(:bjd_cd_filter AS text) IS NULL OR bjd_cd = CAST(:bjd_cd_filter AS text))
     AND (CAST(:bjd_cd_prefix AS text) IS NULL OR bjd_cd LIKE CAST(:bjd_cd_prefix AS text))
     AND sigungu_buld_nm_nrm IS NOT NULL
     AND sigungu_buld_nm_nrm = :query_nrm
),
deduped AS (
  SELECT DISTINCT ON (bd_mgt_sn) bd_mgt_sn, score, match_priority
    FROM exact_keys
   ORDER BY bd_mgt_sn, match_priority
),
matched AS (
  SELECT t.bd_mgt_sn, t.rncode_full, t.rn AS road_nm, t.buld_mnnm, t.buld_slno,
         t.buld_se_cd, t.buld_nm, t.bjd_cd, t.adm_cd, t.adm_kor_nm, t.mntn_yn,
         t.lnbr_mnnm, t.lnbr_slno, t.zip_no, t.si_nm, t.sgg_nm, t.emd_nm, t.li_nm,
         t.pnu, t.pt_source,
         CASE WHEN t.pt_4326 IS NULL THEN NULL ELSE ST_X(t.pt_4326) END AS lon,
         CASE WHEN t.pt_4326 IS NULL THEN NULL ELSE ST_Y(t.pt_4326) END AS lat,
         d.score,
         d.match_priority
    FROM deduped d
    JOIN mv_geocode_target t ON t.bd_mgt_sn = d.bd_mgt_sn
)
SELECT *, count(*) OVER () AS total
  FROM matched
 ORDER BY score DESC NULLS LAST, match_priority, bd_mgt_sn
 LIMIT :limit OFFSET :offset
"""
)

_SEARCH_SQL = text(
    """
WITH query_input AS (
  SELECT CAST(:query_nrm AS text) AS query_nrm
),
scored AS MATERIALIZED (
  SELECT ts.bd_mgt_sn,
         GREATEST(
           similarity(ts.rn_nrm, q.query_nrm),
           similarity(ts.buld_nm_nrm, q.query_nrm),
           similarity(ts.sigungu_buld_nm_nrm, q.query_nrm)
         ) AS score
    FROM mv_geocode_text_search ts
    CROSS JOIN query_input q
   WHERE (CAST(:sig_cd_filter AS text) IS NULL OR ts.sig_cd = CAST(:sig_cd_filter AS text))
     AND (
       CAST(:sig_cd_prefix AS text) IS NULL
       OR ts.sido_cd = left(CAST(:sig_cd_prefix AS text), 2)
     )
     AND (CAST(:bjd_cd_filter AS text) IS NULL OR ts.bjd_cd = CAST(:bjd_cd_filter AS text))
     AND (CAST(:bjd_cd_prefix AS text) IS NULL OR ts.bjd_cd LIKE CAST(:bjd_cd_prefix AS text))
     AND (
       ts.rn_nrm ILIKE '%' || q.query_nrm || '%'
       OR ts.buld_nm_nrm ILIKE '%' || q.query_nrm || '%'
       OR ts.sigungu_buld_nm_nrm ILIKE '%' || q.query_nrm || '%'
       OR ts.rn_nrm % q.query_nrm
       OR ts.buld_nm_nrm % q.query_nrm
       OR ts.sigungu_buld_nm_nrm % q.query_nrm
     )
),
ranked AS (
  SELECT t.bd_mgt_sn, t.rncode_full, t.rn AS road_nm, t.buld_mnnm, t.buld_slno,
         t.buld_se_cd, t.buld_nm, t.bjd_cd, t.adm_cd, t.adm_kor_nm, t.mntn_yn,
         t.lnbr_mnnm, t.lnbr_slno, t.zip_no, t.si_nm, t.sgg_nm, t.emd_nm, t.li_nm,
         t.pnu, t.pt_source,
         CASE WHEN t.pt_4326 IS NULL THEN NULL ELSE ST_X(t.pt_4326) END AS lon,
         CASE WHEN t.pt_4326 IS NULL THEN NULL ELSE ST_Y(t.pt_4326) END AS lat,
         s.score
    FROM scored s
    JOIN mv_geocode_target t ON t.bd_mgt_sn = s.bd_mgt_sn
)
SELECT *, count(*) OVER () AS total
  FROM ranked
 ORDER BY score DESC NULLS LAST, bd_mgt_sn
 LIMIT :limit OFFSET :offset
"""
)

# 행정구역 이름 후보(T-311). geocode가 도로·지번을 못 찾으면 이 SQL로 떨어지므로(``client.py``
# ``_geocode_road_or_region_candidates``) 적재처럼 못 찾는 주소가 이어지는 호출자가 매번 탄다.
# 2026-11-10 odroid(CPU 포화)에서 이 SQL이 statement_timeout 5초를 넘겨 geocode가 504를 냈다 —
# 같은 주소는 다시 보내도 같은 504라 Map MOIS 적재 run이 끝났다. 결과는 그대로 두고 비용만 줄인다.
#
# - 대표점(ST_PointOnSurface + ST_Transform)은 페이지에 남은 행에만 계산한다(LIMIT 뒤 LATERAL).
# - 행정구역 전체 이름의 공백 제거(regexp_replace)는 행마다 한 번만 한다(``normalized``).
# - 길이 하한으로 regexp 전에 거른다. 시도의 줄임말은 이름보다 길지 않고, 나머지 맞는 조건은 모두
#   ``query_nrm``이 공백 뺀 title의 부분 문자열(또는 그 LIKE 패턴)일 때만 참이다. 공백 제거는 길이를
#   줄이기만 하므로
#   ``char_length(title) >= (query_nrm 길이 - '%' 수 - '\' 수)``는 일치의 필요조건이다.
#   '%'는 빈 문자열과도, '\'는 escape로 다음 글자와 묶여 한 글자로 맞을 수 있어 둘 다 뺀다.
#   전체 주소 입력(``... 올림픽로 123``)은 어떤 행정구역 이름보다 길어 여기서 거의 다 빠진다.
# - 전체 이름을 만들기 전에 읍면동·리를 이름 색인만 읽어 거른다(T-334, ``candidate_*``). 맞는 행은
#   상위 구역 이름에 검색어 전체가 들어 있거나(``whole_*``), 검색어의 마지막 글자가 그 행의 이름에
#   있다. LIKE 특수문자(``%``·``_``·``\``)가 든 검색어는 거르지 않는다. 번지로 끝나는 주소는 여기서
#   거의 다 빠진다.
#
# 맞은 정도(``match_rank``)는 이름이 통째로 맞는 것을 부분 일치보다 위에 둔다. 순서는 1 전체 이름,
# 2 그 구역의 이름, 3 낱말 경계에서 시작하는 뒤끝, 4 시도의 줄임말, 5 접미사만 뺀 시군구("강남";
# 일반구가 있는 시는 시 이름과 구 이름 각각), 6 접미사만 뺀 읍면동·리("문래동1가"는 "문래동"과
# "문래"), 7 부분 일치다. 4~7의 점수는 모두 0.85다. "광주"는 옛 광역시와 경기도 광주시가 모두 맞아
# 시도도 5로 둔다.
#
# ``ambiguous``는 가장 잘 맞은 구역이 둘 이상이고 하나가 나머지를 품지 않는다는 판정이다. 페이지로
# 자르기 전에 하므로 limit이나 정렬 규칙에 따라 바뀌지 않는다. "안동"처럼 동 이름이면서 접미사만 뺀
# 시군구 이름이면 어느 쪽인지 알 수 없어 함께 보고, 시군구를 먼저 준다. 점수는 그대로다.
# 시 아래의 일반구("일산동구")는 구만 떼어 부르는 일이 드물어 동보다 뒤에 둔다.
_DISTRICT_SEARCH_SQL = text(
    """
WITH query_input AS MATERIALIZED (
  SELECT q.query_nrm,
         char_length(replace(replace(q.query_nrm, '%', ''), '\\', '')) AS min_title_len,
         CASE WHEN q.query_nrm ~ '[%_\\\\]' THEN NULL ELSE right(q.query_nrm, 1) END AS last_char
    FROM (SELECT regexp_replace(:query, '\\s+', '', 'g') AS query_nrm) q
),
whole_regions AS MATERIALIZED (
  SELECT c.ctprvn_cd AS code
    FROM tl_scco_ctprvn c
    CROSS JOIN query_input q
   WHERE strpos(regexp_replace(c.ctp_kor_nm, '\\s+', '', 'g'), q.query_nrm) > 0
  UNION ALL
  SELECT s.sig_cd
    FROM tl_scco_sig s
    CROSS JOIN query_input q
    LEFT JOIN tl_scco_ctprvn c ON c.ctprvn_cd = left(s.sig_cd, 2)
   WHERE strpos(
           regexp_replace(concat(c.ctp_kor_nm, s.sig_kor_nm), '\\s+', '', 'g'),
           q.query_nrm
         ) > 0
),
candidate_emds AS MATERIALIZED (
  SELECT e.emd_cd, e.emd_kor_nm
    FROM tl_scco_emd e
    CROSS JOIN query_input q
   WHERE q.last_char IS NULL
      OR strpos(e.emd_kor_nm, q.last_char) > 0
      OR left(e.emd_cd, 2) IN (SELECT code FROM whole_regions)
      OR left(e.emd_cd, 5) IN (SELECT code FROM whole_regions)
),
whole_emds AS MATERIALIZED (
  SELECT e.emd_cd AS code
    FROM candidate_emds e
    CROSS JOIN query_input q
    LEFT JOIN tl_scco_sig s ON s.sig_cd = left(e.emd_cd, 5)
    LEFT JOIN tl_scco_ctprvn c ON c.ctprvn_cd = left(e.emd_cd, 2)
   WHERE strpos(
           regexp_replace(concat(c.ctp_kor_nm, s.sig_kor_nm, e.emd_kor_nm), '\\s+', '', 'g'),
           q.query_nrm
         ) > 0
),
candidate_lis AS MATERIALIZED (
  SELECT l.li_cd, l.li_kor_nm
    FROM tl_scco_li l
    CROSS JOIN query_input q
   WHERE q.last_char IS NULL
      OR strpos(l.li_kor_nm, q.last_char) > 0
      OR left(l.li_cd, 2) IN (SELECT code FROM whole_regions)
      OR left(l.li_cd, 5) IN (SELECT code FROM whole_regions)
      OR left(l.li_cd, 8) IN (SELECT code FROM whole_emds)
),
districts AS (
  SELECT 1 AS level,
         c.ctprvn_cd AS code,
         c.ctp_kor_nm AS title,
         c.ctp_kor_nm AS si_nm,
         NULL::text AS sgg_nm,
         NULL::text AS emd_nm,
         NULL::text AS li_nm,
         c.ctprvn_cd AS region_code
    FROM tl_scco_ctprvn c
   WHERE (
       CAST(:sig_cd_filter AS text) IS NULL
       OR c.ctprvn_cd = left(CAST(:sig_cd_filter AS text), 2)
     )
     AND (
       CAST(:sig_cd_prefix AS text) IS NULL
       OR c.ctprvn_cd = left(CAST(:sig_cd_prefix AS text), 2)
     )
     AND (
       CAST(:bjd_cd_filter AS text) IS NULL
       OR c.ctprvn_cd = left(CAST(:bjd_cd_filter AS text), 2)
     )
     AND (
       CAST(:bjd_cd_prefix AS text) IS NULL
       OR c.ctprvn_cd = left(CAST(:bjd_cd_prefix AS text), 2)
     )
  UNION ALL
  SELECT 2 AS level,
         s.sig_cd AS code,
         concat_ws(' ', c.ctp_kor_nm, s.sig_kor_nm) AS title,
         c.ctp_kor_nm AS si_nm,
         s.sig_kor_nm AS sgg_nm,
         NULL::text AS emd_nm,
         NULL::text AS li_nm,
         s.sig_cd AS region_code
    FROM tl_scco_sig s
    LEFT JOIN tl_scco_ctprvn c ON c.ctprvn_cd = left(s.sig_cd, 2)
   WHERE (CAST(:sig_cd_filter AS text) IS NULL OR s.sig_cd = CAST(:sig_cd_filter AS text))
     AND (CAST(:sig_cd_prefix AS text) IS NULL OR s.sig_cd LIKE CAST(:sig_cd_prefix AS text))
     AND (CAST(:bjd_cd_filter AS text) IS NULL OR s.sig_cd = left(CAST(:bjd_cd_filter AS text), 5))
     AND (
       CAST(:bjd_cd_prefix AS text) IS NULL
       OR s.sig_cd LIKE left(CAST(:bjd_cd_prefix AS text), 5) || '%'
     )
  UNION ALL
  SELECT 3 AS level,
         e.emd_cd AS code,
         concat_ws(' ', c.ctp_kor_nm, s.sig_kor_nm, e.emd_kor_nm) AS title,
         c.ctp_kor_nm AS si_nm,
         s.sig_kor_nm AS sgg_nm,
         e.emd_kor_nm AS emd_nm,
         NULL::text AS li_nm,
         e.emd_cd AS region_code
    FROM candidate_emds e
    LEFT JOIN tl_scco_sig s ON s.sig_cd = left(e.emd_cd, 5)
    LEFT JOIN tl_scco_ctprvn c ON c.ctprvn_cd = left(e.emd_cd, 2)
   WHERE (CAST(:sig_cd_filter AS text) IS NULL OR left(e.emd_cd, 5) = CAST(:sig_cd_filter AS text))
     AND (CAST(:sig_cd_prefix AS text) IS NULL OR e.emd_cd LIKE CAST(:sig_cd_prefix AS text))
     AND (CAST(:bjd_cd_filter AS text) IS NULL OR e.emd_cd = left(CAST(:bjd_cd_filter AS text), 8))
     AND (CAST(:bjd_cd_prefix AS text) IS NULL OR e.emd_cd LIKE CAST(:bjd_cd_prefix AS text))
  UNION ALL
  SELECT 4 AS level,
         l.li_cd AS code,
         concat_ws(' ', c.ctp_kor_nm, s.sig_kor_nm, e.emd_kor_nm, l.li_kor_nm) AS title,
         c.ctp_kor_nm AS si_nm,
         s.sig_kor_nm AS sgg_nm,
         e.emd_kor_nm AS emd_nm,
         l.li_kor_nm AS li_nm,
         l.li_cd AS region_code
    FROM candidate_lis l
    LEFT JOIN tl_scco_emd e ON e.emd_cd = left(l.li_cd, 8)
    LEFT JOIN tl_scco_sig s ON s.sig_cd = left(l.li_cd, 5)
    LEFT JOIN tl_scco_ctprvn c ON c.ctprvn_cd = left(l.li_cd, 2)
   WHERE (CAST(:sig_cd_filter AS text) IS NULL OR left(l.li_cd, 5) = CAST(:sig_cd_filter AS text))
     AND (CAST(:sig_cd_prefix AS text) IS NULL OR l.li_cd LIKE CAST(:sig_cd_prefix AS text))
     AND (CAST(:bjd_cd_filter AS text) IS NULL OR l.li_cd = CAST(:bjd_cd_filter AS text))
     AND (CAST(:bjd_cd_prefix AS text) IS NULL OR l.li_cd LIKE CAST(:bjd_cd_prefix AS text))
),
normalized AS MATERIALIZED (
  SELECT d.*,
         regexp_replace(d.title, '\\s+', '', 'g') AS title_nrm
    FROM districts d
    CROSS JOIN query_input q
   WHERE char_length(d.title) >= q.min_title_len
),
matched AS MATERIALIZED (
  SELECT n.*,
         CASE
           WHEN n.title_nrm = q.query_nrm THEN 1
           WHEN regexp_replace(
             coalesce(n.li_nm, n.emd_nm, n.sgg_nm, n.si_nm),
             '\\s+', '', 'g'
           ) = q.query_nrm THEN 2
           WHEN right(n.title_nrm, char_length(q.query_nrm)) = q.query_nrm
            AND EXISTS (
              SELECT 1
                FROM generate_series(1, char_length(n.title)) AS i
               WHERE substr(n.title, i, 1) = ' '
                 AND regexp_replace(substr(n.title, i), '\\s+', '', 'g') = q.query_nrm
            ) THEN 3
           WHEN n.level = 1 AND n.title = CAST(:whole_sido AS text)
             THEN CASE WHEN CAST(:shared_sido_name AS boolean) THEN 5 ELSE 4 END
           WHEN n.level = 2 AND q.query_nrm IN (
             left(split_part(n.sgg_nm, ' ', 1), -1),
             split_part(n.sgg_nm, ' ', 1),
             left(split_part(n.sgg_nm, ' ', 2), -1)
           ) THEN 5
           WHEN n.level >= 3
            AND left(coalesce(n.li_nm, n.emd_nm), -1) = q.query_nrm
            AND right(n.title_nrm, 1) IN ('읍', '면', '동', '가', '리') THEN 6
           WHEN n.level = 3
            AND right(n.emd_nm, 1) = '가'
            AND q.query_nrm IN (
              regexp_replace(n.emd_nm, '[0-9]+가$', ''),
              regexp_replace(n.emd_nm, '(동|로)?[0-9]+가$', '')
            ) THEN 6
           WHEN n.title_nrm LIKE '%' || q.query_nrm || '%' THEN 7
         END AS match_rank
    FROM normalized n
    CROSS JOIN query_input q
),
ranked AS (
  SELECT m.*,
         CASE m.match_rank WHEN 1 THEN 1.0 WHEN 2 THEN 0.98 WHEN 3 THEN 0.95 ELSE 0.85 END AS score
    FROM matched m
   WHERE m.match_rank IS NOT NULL
),
best AS (
  SELECT min(match_rank) AS match_rank FROM ranked
),
peers AS (
  SELECT r.code
    FROM ranked r
    CROSS JOIN best b
   WHERE r.match_rank = b.match_rank
      OR (b.match_rank = 2 AND r.match_rank = 5)
),
verdict AS (
  SELECT NOT bool_and(starts_with(p.code, widest.code)) AS ambiguous
    FROM peers p
    CROSS JOIN (SELECT code FROM peers ORDER BY char_length(code), code LIMIT 1) widest
),
ordered AS (
  SELECT r.*,
         CASE
           WHEN b.match_rank = 2
            AND r.match_rank = 5
            AND q.query_nrm <> left(split_part(r.sgg_nm, ' ', 2), -1) THEN 0
           ELSE r.match_rank
         END AS match_order
    FROM ranked r
    CROSS JOIN best b
    CROSS JOIN query_input q
),
page AS (
  SELECT r.*, count(*) OVER () AS total
    FROM ordered r
   ORDER BY r.match_order, char_length(r.code), r.title, r.code
   LIMIT :limit OFFSET :offset
)
SELECT p.code, p.title, p.si_nm, p.sgg_nm, p.emd_nm, p.li_nm, p.region_code,
       pt.lon, pt.lat, p.score, p.total, v.ambiguous
  FROM page p
  CROSS JOIN verdict v
  LEFT JOIN LATERAL (
    SELECT CASE WHEN ST_IsEmpty(g.geom) THEN NULL
                ELSE ST_X(ST_Transform(ST_PointOnSurface(g.geom), 4326))
            END AS lon,
           CASE WHEN ST_IsEmpty(g.geom) THEN NULL
                ELSE ST_Y(ST_Transform(ST_PointOnSurface(g.geom), 4326))
            END AS lat
      FROM (
        SELECT c.geom FROM tl_scco_ctprvn c WHERE p.level = 1 AND c.ctprvn_cd = p.code
        UNION ALL
        SELECT s.geom FROM tl_scco_sig s WHERE p.level = 2 AND s.sig_cd = p.code
        UNION ALL
        SELECT e.geom FROM tl_scco_emd e WHERE p.level = 3 AND e.emd_cd = p.code
        UNION ALL
        SELECT l.geom FROM tl_scco_li l WHERE p.level = 4 AND l.li_cd = p.code
      ) g
     LIMIT 1
  ) pt ON true
 ORDER BY p.match_order, char_length(p.code), p.title, p.code
"""
)


def _normalize_search_query(query: str) -> str:
    return compact(normalize_spaces(query)) or ""


class SearchRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def search(
        self,
        query: str,
        *,
        search_type: Literal["address", "place", "district", "road"],
        page: int,
        size: int,
        region_hint: RegionHint | None = None,
    ) -> tuple[list[SearchLookup], int]:
        if search_type not in {"address", "road", "district"}:
            return ([], 0)
        offset = (page - 1) * size
        hint_params = region_params(region_hint)
        # 경계 표와 MV에는 지금 시도 이름만 있다.
        expanded = expand_sido(query)
        query = modernize_sido(query)
        if search_type == "district":
            found = await self._search_district(query, size, offset, hint_params)
            # 줄임말을 펴면 띄어 쓴 이름("서울 특별시 중구", "부산 진구")이 달라진다. 적힌 그대로
            # 하나도 없을 때만 펴서 찾는다. 뒤 페이지가 비었으면 첫 페이지에도 없는지 먼저 본다.
            if found[1] or expanded == query:
                return found
            if offset and (await self._search_district(query, 1, 0, hint_params))[1]:
                return found
            return await self._search_district(expanded, size, offset, hint_params)
        query_nrm = _normalize_search_query(query)
        params = {
            "query": query,
            "query_nrm": query_nrm,
            "limit": size,
            "offset": offset,
            **hint_params,
        }
        exact_params = {
            "query_nrm": query_nrm,
            "limit": size,
            "offset": offset,
            **hint_params,
        }
        async with self.engine.begin() as conn:
            exact_rows = (
                await conn.execute(_SEARCH_EXACT_SQL, exact_params)
            ).mappings().all()
            exact_total = int(exact_rows[0]["total"]) if exact_rows else 0
            if exact_total > 0:
                return ([map_search(dict(row)) for row in exact_rows], exact_total)
        # 완성된 도로명 주소의 번호·지역은 일반 문자열 유사도로 대체하지 않는다.
        # 건물명·도로명 자동완성은 기존 정확/삼중자 검색을 그대로 사용한다.
        if search_type == "address":
            try:
                parts = parse_address(query)
            except InvalidAddressError:
                parts = None
            if parts is not None and parts.is_road and parts.mnnm is not None:
                address_params = {
                    **hint_params,
                    "road_nrm": parts.road_nrm,
                    "mnnm": parts.mnnm,
                    "slno": parts.slno,
                    "buld_se_cd": parts.buld_se_cd,
                    "si": parts.si,
                    "sgg": parts.sgg,
                    "emd": parts.emd,
                    "li": parts.li,
                    "limit": size,
                    "offset": offset,
                }
                async with self.engine.connect() as conn:
                    rows = (
                        await conn.execute(_SEARCH_ROAD_ADDRESS_SQL, address_params)
                    ).mappings().all()
                    total = int(rows[0]["total"]) if rows else 0
                    if not rows and offset > 0:
                        first = (
                            await conn.execute(
                                _SEARCH_ROAD_ADDRESS_SQL,
                                {**address_params, "limit": 1, "offset": 0},
                            )
                        ).mappings().first()
                        total = int(first["total"]) if first else 0
                return ([map_search(dict(row)) for row in rows], total)
        async with self.engine.begin() as conn:
            await conn.execute(text("SET LOCAL pg_trgm.similarity_threshold = 0.35"))
            rows = (await conn.execute(_SEARCH_SQL, params)).mappings().all()
        total = int(rows[0]["total"]) if rows else 0
        return ([map_search(dict(row)) for row in rows], total)

    async def _search_district(
        self, query: str, limit: int, offset: int, hint_params: Mapping[str, str | None]
    ) -> tuple[list[SearchLookup], int]:
        params = {
            "query": query,
            "whole_sido": whole_sido(query),
            "shared_sido_name": is_shared_sido_name(query),
            "limit": limit,
            "offset": offset,
            **hint_params,
        }
        async with self.engine.begin() as conn:
            await conn.execute(text(PLAN_PER_CALL_SQL))
            rows = (await conn.execute(_DISTRICT_SEARCH_SQL, params)).mappings().all()
        total = int(rows[0]["total"]) if rows else 0
        return ([map_region_search(dict(row)) for row in rows], total)
