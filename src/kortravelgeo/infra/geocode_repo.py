"""Raw SQL geocode repository."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from sqlalchemy.sql.elements import TextClause

from kortravelgeo.core.former_dongs import (
    FormerDong,
    Region,
    former_dongs,
    former_road_areas,
    former_sgg_areas,
)
from kortravelgeo.core.normalize import AddrParts, former_sido_sgg
from kortravelgeo.core.protocols import AddressLookup, SppnAreaLookup
from kortravelgeo.dto.common import Point
from kortravelgeo.dto.geocode import JibunRegionMatch
from kortravelgeo.dto.region import RegionHint, region_params

from ._rows import map_address, map_sppn_area
from .coordinates import project_point_5179_to_4326
from .sql import PLAN_PER_CALL_SQL

FUZZY_ROAD_SIMILARITY_THRESHOLD = 0.42
_EUP_MYEON_SUFFIXES = ("읍", "면")

_BASE_SELECT = """
SELECT bd_mgt_sn, rncode_full, rn AS road_nm, buld_mnnm, buld_slno, buld_se_cd,
       buld_nm, bjd_cd, adm_cd, adm_kor_nm, mntn_yn, lnbr_mnnm, lnbr_slno, zip_no,
       si_nm, sgg_nm, emd_nm, li_nm, pnu, pt_source,
       CASE WHEN pt_4326 IS NULL THEN NULL ELSE ST_X(pt_4326) END AS lon,
       CASE WHEN pt_4326 IS NULL THEN NULL ELSE ST_Y(pt_4326) END AS lat
  FROM mv_geocode_target
"""

_REGION_FILTER = """
   AND (CAST(:sig_cd_filter AS text) IS NULL OR bjd_cd LIKE CAST(:sig_cd_filter AS text) || '%')
   AND (CAST(:sig_cd_prefix AS text) IS NULL OR bjd_cd LIKE CAST(:sig_cd_prefix AS text))
   AND (CAST(:bjd_cd_filter AS text) IS NULL OR bjd_cd = CAST(:bjd_cd_filter AS text))
   AND (CAST(:bjd_cd_prefix AS text) IS NULL OR bjd_cd LIKE CAST(:bjd_cd_prefix AS text))
"""

_TEXT_SEARCH_REGION_FILTER = """
   AND (CAST(:sig_cd_filter AS text) IS NULL OR ts.sig_cd = CAST(:sig_cd_filter AS text))
   AND (
     CAST(:sig_cd_prefix AS text) IS NULL
     OR ts.sido_cd = left(CAST(:sig_cd_prefix AS text), 2)
   )
   AND (CAST(:bjd_cd_filter AS text) IS NULL OR ts.bjd_cd = CAST(:bjd_cd_filter AS text))
   AND (CAST(:bjd_cd_prefix AS text) IS NULL OR ts.bjd_cd LIKE CAST(:bjd_cd_prefix AS text))
"""



def _former_sido_filter(column: str) -> str:
    """입력에 적힌 옛 시도의 시군구만 남긴다(``core.normalize.former_sido_sgg``).

    한 건만 고르는 SQL도 있어, 결과를 받은 뒤가 아니라 고르기 전에 걸러야 한다.
    """
    return f"""
   AND (CAST(:only_sgg AS text[]) IS NULL OR {column} = ANY(CAST(:only_sgg AS text[])))
   AND (
     CAST(:excluded_sgg AS text[]) IS NULL OR {column} IS NULL
     OR {column} <> ALL(CAST(:excluded_sgg AS text[]))
   )
"""


def _former_sido_params(parts: AddrParts) -> dict[str, list[str] | None]:
    only, excluded = former_sido_sgg(parts.former_sido)
    return {"only_sgg": only, "excluded_sgg": excluded}


def _named_sgg_filter(column: str) -> str:
    """적은 시군구와 맞는 시군구. 일반구가 있는 시("창원시 성산구")는 시나 구만 적어도 맞는다.

    "남구"는 광주 남구와 포항시 남구에 모두 맞는다. "남동구"는 "동구"에 맞지 않는다.
    """
    return f"""(
     CAST(:sgg AS text) IS NULL
     OR {column} = CAST(:sgg AS text)
     OR starts_with({column}, CAST(:sgg AS text) || ' ')
     OR right({column}, char_length(CAST(:sgg AS text)) + 1) = ' ' || CAST(:sgg AS text)
   )"""


# 시도와 시군구를 모두 적은 도로명 주소. 그 시군구에 같은 주소는 한 곳뿐이다.
_LOOKUP_ROAD = text(
    _BASE_SELECT
    + """
WHERE (CAST(:si AS text) IS NULL OR si_nm = CAST(:si AS text))
   AND (CAST(:sgg AS text) IS NULL OR sgg_nm = CAST(:sgg AS text))
"""
    + _REGION_FILTER
    + _former_sido_filter("sgg_nm")
    + """
   AND rn_nrm = :road_nrm
   AND buld_mnnm = :mnnm
   AND buld_slno = :slno
   AND (CAST(:buld_se_cd AS text) IS NULL OR buld_se_cd = CAST(:buld_se_cd AS text))
 ORDER BY CASE WHEN pt_source = 'entrance' THEN 0 ELSE 1 END, bd_mgt_sn
 LIMIT 1
"""
)

# 후보 수의 상한. 이만큼 나왔으면 더 있을 수 있다. 지번은 운영 자료에서 한 시군구의 최대가 3이다.
_CANDIDATE_LIMIT = 10

# 시군구를 하나로 정할 수 없는 도로명 주소. 시도나 시군구를 빼거나, 일반구가 있는 시를 시나 구만
# 적은 것이다. 시군구마다 한 건씩 고르므로 둘 이상이면 여러 곳에 같은 주소가 있는 것이다.
# ``bd_mgt_sn``은 하나뿐이고 법정동코드로 시작하므로, 후보 순서는 늘 같고 지역 코드 순이다.
_LOOKUP_ROAD_BY_SGG = text(
    "\nSELECT u.* FROM ("
    + _BASE_SELECT.replace("SELECT bd_mgt_sn", "SELECT DISTINCT ON (si_nm, sgg_nm) bd_mgt_sn", 1)
    + f"""
 WHERE (CAST(:si AS text) IS NULL OR si_nm = CAST(:si AS text))
   AND {_named_sgg_filter("sgg_nm")}
   AND (CAST(:emd AS text) IS NULL OR emd_nm = CAST(:emd AS text))
"""
    + _REGION_FILTER
    + _former_sido_filter("sgg_nm")
    + f"""
   AND rn_nrm = :road_nrm
   AND buld_mnnm = :mnnm
   AND buld_slno = :slno
   AND (CAST(:buld_se_cd AS text) IS NULL OR buld_se_cd = CAST(:buld_se_cd AS text))
 ORDER BY si_nm, sgg_nm, CASE WHEN pt_source = 'entrance' THEN 0 ELSE 1 END, bd_mgt_sn
) u
 ORDER BY CASE WHEN u.pt_source = 'entrance' THEN 0 ELSE 1 END, u.bd_mgt_sn
 LIMIT {_CANDIDATE_LIMIT}
"""
)

def _jibun_sql(region_where: str) -> str:
    """법정동마다 한 건씩 고르는 지번 lookup SQL.

    같은 번지에 건물이 여럿이면 법정동 안에서 출입구 좌표를 우선해 하나만 남긴다. 결과가 둘
    이상이면 서로 다른 법정동의 같은 번지라는 뜻이다.
    """
    return (
        "\nSELECT u.* FROM ("
        + _BASE_SELECT.replace("SELECT bd_mgt_sn", "SELECT DISTINCT ON (bjd_cd) bd_mgt_sn", 1)
        + region_where
        + """
   AND (CAST(:emd AS text) IS NULL OR emd_nm = CAST(:emd AS text))
   AND (CAST(:li AS text) IS NULL OR li_nm = CAST(:li AS text))
"""
        + _REGION_FILTER
        + _former_sido_filter("sgg_nm")
        + """
   AND mntn_yn = :mntn_yn
   AND lnbr_mnnm = :mnnm
   AND lnbr_slno = :slno
 ORDER BY bjd_cd, CASE WHEN pt_source = 'entrance' THEN 0 ELSE 1 END, bd_mgt_sn
) u
 ORDER BY CASE WHEN u.pt_source = 'entrance' THEN 0 ELSE 1 END, u.bd_mgt_sn
 LIMIT :limit
"""
    )


# 시도와 시군구를 모두 적은 지번. idx_mv_jibun_name_exact(si_nm, sgg_nm, mntn_yn, ...)를 앞에서부터
# 탄다. 시도가 없으면 앞 열이 비어, PostgreSQL 18은 색인 건너뛰기(skip scan)로 찾지만 17 이하는 표나
# 색인을 끝까지 읽어 제한 시간을 넘긴다. 그래서 읍면동이나 리를 적은 입력은 시군구를 하나로 정할 수
# 없으면 ``_JIBUN_LEGAL_DONGS``와 ``_LOOKUP_JIBUN_IN_LEGAL_DONGS``로 찾는다. 읍면동과 리가 모두 없는
# v1 지번(``중구 5``)만 시도 없이 여기로 오며, 그 속도는 건너뛰기에 기댄다.
_LOOKUP_JIBUN = text(
    _jibun_sql(
        """
WHERE (CAST(:si AS text) IS NULL OR si_nm = CAST(:si AS text))
   AND (CAST(:sgg AS text) IS NULL OR sgg_nm = CAST(:sgg AS text))"""
    )
)

# 세종특별자치시처럼 시군구가 없는 시도(MV sgg_nm NULL)의 지번 lookup(T-320). ``sgg_nm IS NULL``을
# 명시해야 idx_mv_jibun_name_exact(si_nm, sgg_nm, mntn_yn, lnbr_mnnm, lnbr_slno, emd_nm,
# li_nm, ...)가 시도 전체 범위(운영 세종 27,879행)가 아니라 번지·리까지 index 조건으로 탄다.
_LOOKUP_JIBUN_SIDO_WITHOUT_SGG = text(
    _jibun_sql(
        """
WHERE si_nm = CAST(:si AS text)
   AND sgg_nm IS NULL"""
    )
)

# 이미 정한 법정동들의 지번 lookup. idx_mv_jibun(bjd_cd, mntn_yn, lnbr_mnnm, lnbr_slno)을 탄다.
_LOOKUP_JIBUN_IN_LEGAL_DONGS = text(_jibun_sql("\nWHERE bjd_cd = ANY(CAST(:bjd_cds AS text[]))"))

# 아래 두 조회는 이름 색인(``idx_scco_li_name``·``idx_scco_emd_name``)에서 시작해 코드로 상위 구역을
# 찾는다. 시군구를 적지 않은 입력도 같은 이름의 행만 읽고, 경계 도형이 든 표 전체를 읽지 않는다.
#
# 입력한 시도·시군구(경계 표).
_NAMED_SIG_CTE = f"""
WITH sig AS MATERIALIZED (
  SELECT s.sig_cd
    FROM tl_scco_sig s
    JOIN tl_scco_ctprvn c ON c.ctprvn_cd = left(s.sig_cd, 2)
   WHERE (CAST(:si AS text) IS NULL OR c.ctp_kor_nm = CAST(:si AS text))
     AND {_named_sgg_filter("s.sig_kor_nm")}
{_former_sido_filter("s.sig_kor_nm")}
)"""

# 입력한 이름에 맞는 법정동 목록(경계 표). MV에는 건물이 있는 번지만 있어, 번지가 한쪽에만 있는
# 같은 이름의 리는 여기서만 알 수 있다. 리가 없는 입력은 읍면동의 모든 리와, 리가 없는 동을 센다.
_JIBUN_LEGAL_DONGS = text(
    _NAMED_SIG_CTE
    + f""",
legal_dong AS (
  SELECT li.li_cd AS bjd_cd
    FROM tl_scco_li li
    JOIN sig ON sig.sig_cd = left(li.li_cd, 5)
    JOIN tl_scco_emd e ON e.emd_cd = left(li.li_cd, 8)
   WHERE li.li_kor_nm = CAST(:li AS text)
     AND (CAST(:emd AS text) IS NULL OR e.emd_kor_nm = CAST(:emd AS text))
  UNION ALL
  SELECT coalesce(li.li_cd, e.emd_cd || '00')
    FROM tl_scco_emd e
    JOIN sig ON sig.sig_cd = left(e.emd_cd, 5)
    LEFT JOIN tl_scco_li li ON li.li_cd BETWEEN e.emd_cd || '00' AND e.emd_cd || '99'
   WHERE CAST(:li AS text) IS NULL
     AND (CAST(:emd AS text) IS NULL OR e.emd_kor_nm = CAST(:emd AS text))
)
SELECT DISTINCT bjd_cd
  FROM legal_dong
 WHERE true
{_REGION_FILTER}
 ORDER BY bjd_cd
"""
)

# 옛 이름 표가 준 법정동코드 가운데 경계 표에 있는 것. 표와 적재한 자료의 기준일이 다를 수 있다.
_LOADED_LEGAL_DONGS = text(
    f"""
SELECT former.bjd_cd
  FROM unnest(CAST(:bjd_cds AS text[])) AS former(bjd_cd)
 WHERE (
     EXISTS (SELECT 1 FROM tl_scco_li li WHERE li.li_cd = former.bjd_cd)
     OR (
       right(former.bjd_cd, 2) = '00'
       AND EXISTS (SELECT 1 FROM tl_scco_emd e WHERE e.emd_cd = left(former.bjd_cd, 8))
     )
   )
{_REGION_FILTER}
"""
)

# 외부에 보낼 주소의 행정구역이 실제로 있는지, 한 곳인지 센다. 외부 답을 비교할 때처럼 시군구는 시나
# 구만 적은 것과 붙여 적은 것을, 읍면은 승격된 것을 같게 본다(``core.former_dongs``).
_NAMED_AREAS = text(
    f"""
WITH sig AS MATERIALIZED (
  SELECT s.sig_cd,
         -- 도로명은 일반구("창원시 성산구")를 시로 묶는다. 코드의 끝자리를 0으로 바꾸면 시 코드다.
         CASE WHEN s.sig_kor_nm LIKE '% %' THEN left(s.sig_cd, 4) || '0'
              ELSE s.sig_cd END AS city_cd
    FROM tl_scco_sig s
    JOIN tl_scco_ctprvn c ON c.ctprvn_cd = left(s.sig_cd, 2)
   WHERE (CAST(:si AS text) IS NULL OR c.ctp_kor_nm = CAST(:si AS text))
     AND (
       CAST(:sgg AS text) IS NULL
       OR replace(s.sig_kor_nm, ' ', '') = replace(CAST(:sgg AS text), ' ', '')
       OR starts_with(s.sig_kor_nm, CAST(:sgg AS text) || ' ')
       OR right(s.sig_kor_nm, char_length(CAST(:sgg AS text)) + 1) = ' ' || CAST(:sgg AS text)
     )
{_former_sido_filter("s.sig_kor_nm")}
),
emd AS MATERIALIZED (
  SELECT e.emd_cd, sig.city_cd
    FROM tl_scco_emd e
    JOIN sig ON sig.sig_cd = left(e.emd_cd, 5)
   WHERE e.emd_kor_nm = ANY(CAST(:emds AS text[]))
)
SELECT city_cd AS area FROM sig WHERE CAST(:emds AS text[]) IS NULL
UNION
SELECT CASE WHEN CAST(:is_road AS boolean) THEN city_cd ELSE emd_cd || '00' END
  FROM emd WHERE CAST(:li AS text) IS NULL
UNION
SELECT li.li_cd
  FROM tl_scco_li li
  JOIN emd ON emd.emd_cd = left(li.li_cd, 8)
 WHERE li.li_kor_nm = CAST(:li AS text)
 LIMIT 2
"""
)

# 입력한 읍면이 그 시군구에 없을 때, 입력이 가리킬 수 있는 법정동 목록. 읍면이 있으면 비어 있다.
#   li: 같은 시군구의 같은 이름 리. 읍면 이름이 바뀐 곳이다(가금면 → 중앙탑면).
#   dong: 같은 시군구의 "X동". 읍면이 동으로 바뀐 곳이다(웅상읍 용당리 → 용당동).
#   elsewhere: 같은 시도 다른 시군구의 같은 읍면·리. 시군구를 잘못 적었을 수 있다.
_JIBUN_MISSING_EUP_MYEON = text(
    _NAMED_SIG_CTE
    + f""",
named_li AS MATERIALIZED (
  SELECT li.li_cd, e.emd_kor_nm AS emd_nm
    FROM tl_scco_li li
    JOIN tl_scco_emd e ON e.emd_cd = left(li.li_cd, 8)
   WHERE li.li_kor_nm = CAST(:li AS text)
),
legal_dong AS (
  SELECT 'li' AS kind, n.li_cd AS bjd_cd, n.emd_nm
    FROM named_li n
    JOIN sig ON sig.sig_cd = left(n.li_cd, 5)
  UNION ALL
  SELECT 'dong', e.emd_cd || '00', e.emd_kor_nm
    FROM tl_scco_emd e
    JOIN sig ON sig.sig_cd = left(e.emd_cd, 5)
   WHERE e.emd_kor_nm = left(CAST(:li AS text), -1) || '동'
  UNION ALL
  SELECT 'elsewhere', n.li_cd, n.emd_nm
    FROM named_li n
    JOIN tl_scco_sig s ON s.sig_cd = left(n.li_cd, 5)
   WHERE n.emd_nm = CAST(:emd AS text)
     AND left(n.li_cd, 2) IN (SELECT left(sig_cd, 2) FROM sig)
{_former_sido_filter("s.sig_kor_nm")}
)
SELECT kind, bjd_cd, emd_nm
  FROM legal_dong
 WHERE NOT EXISTS (
     SELECT 1
       FROM tl_scco_emd e
       JOIN sig ON sig.sig_cd = left(e.emd_cd, 5)
      WHERE e.emd_kor_nm = CAST(:emd AS text)
   )
{_REGION_FILTER}
 ORDER BY bjd_cd
 LIMIT 50
"""
)

# 법정동코드를 이미 정했으면 이름은 비교하지 않는다.
_ANY_NAME: dict[str, Any] = {"emd": None, "li": None, "only_sgg": None, "excluded_sgg": None}

_FUZZY_ROADS = text(
    """
WITH matched AS MATERIALIZED (
  SELECT ts.bd_mgt_sn, ts.si_nm, ts.sgg_nm, ts.pt_source,
         similarity(ts.rn_nrm, :road_nrm) AS confidence
   FROM mv_geocode_text_search ts
   WHERE (CAST(:si AS text) IS NULL OR ts.si_nm = CAST(:si AS text))
     AND (CAST(:sgg AS text) IS NULL OR ts.sgg_nm = CAST(:sgg AS text))
"""
    + _TEXT_SEARCH_REGION_FILTER
    + _former_sido_filter("ts.sgg_nm")
    + """
     AND ts.rn_nrm % :road_nrm
     AND ts.buld_mnnm = :mnnm
     AND ts.buld_slno = :slno
     AND ts.buld_se_cd = :buld_se_cd
), candidates AS MATERIALIZED (
  SELECT DISTINCT ON (m.si_nm, m.sgg_nm) m.bd_mgt_sn, m.confidence
    FROM matched m
   WHERE m.confidence = (SELECT max(confidence) FROM matched)
   ORDER BY m.si_nm, m.sgg_nm,
            CASE WHEN m.pt_source = 'entrance' THEN 0 ELSE 1 END,
            m.bd_mgt_sn
)
SELECT t.bd_mgt_sn, t.rncode_full, t.rn AS road_nm, t.buld_mnnm, t.buld_slno, t.buld_se_cd,
       t.buld_nm, t.bjd_cd, t.adm_cd, t.adm_kor_nm, t.mntn_yn, t.lnbr_mnnm, t.lnbr_slno,
       t.zip_no, t.si_nm, t.sgg_nm, t.emd_nm, t.li_nm, t.pnu, t.pt_source,
       CASE WHEN t.pt_4326 IS NULL THEN NULL ELSE ST_X(t.pt_4326) END AS lon,
       CASE WHEN t.pt_4326 IS NULL THEN NULL ELSE ST_Y(t.pt_4326) END AS lat,
       c.confidence
  FROM candidates c
  JOIN mv_geocode_target t ON t.bd_mgt_sn = c.bd_mgt_sn
 ORDER BY c.confidence DESC,
          CASE WHEN t.pt_source = 'entrance' THEN 0 ELSE 1 END,
          t.bd_mgt_sn
 LIMIT :limit
"""
)

_SPPN_AREA_BY_POINT = text(
    """
WITH target_pt AS (
  SELECT ST_SetSRID(ST_MakePoint(:x, :y), 5179) AS geom
)
SELECT m.sig_cd,
       m.makarea_id,
       m.makarea_nm,
       m.ntfc_yn,
       m.ntfc_de,
       m.mvm_res_cd,
       m.source_file,
       m.source_yyyymm,
       ST_Area(m.geom) AS area_m2,
       ST_X(ST_Transform(p.geom, 4326)) AS lon,
       ST_Y(ST_Transform(p.geom, 4326)) AS lat
  FROM tl_sppn_makarea m, target_pt p
 WHERE ST_Covers(m.geom, p.geom)
 ORDER BY ST_Area(m.geom) ASC, m.sig_cd, m.makarea_id
 LIMIT 1
"""
)

def _jibun_region_names(parts: AddrParts) -> tuple[str | None, str | None]:
    """(읍면동, 리). 읍면 없이 리만 적은 입력은 파서가 리를 읍면동 자리에 둔다."""
    if parts.li is None and parts.emd is not None and parts.emd.endswith("리"):
        return None, parts.emd
    return parts.emd, parts.li


def _asked_region(parts: AddrParts, *, emd: str | None, li: str | None) -> Region:
    return Region(parts.si, parts.sgg, emd, li)


def _names_one_sgg(parts: AddrParts) -> bool:
    return parts.si is not None and (parts.sgg is not None or parts.sido_without_sgg)


def _may_omit_ward(parts: AddrParts) -> bool:
    """시나 구 한쪽만 적었을 수 있는가("창원시", "성산구"). 두 낱말이면 일반구까지 적은 것이다."""
    return parts.sgg is not None and " " not in parts.sgg


def _is_one_legal_dong(
    parts: AddrParts,
    *,
    emd: str | None,
    li: str | None,
    region_hint: RegionHint | None,
) -> bool:
    """입력만으로 법정동 하나가 정해지는가. 아니면 경계 표에서 몇 곳인지 센다."""
    if region_hint is not None and region_hint.bjd_cd and len(region_hint.bjd_cd) == 10:
        return True
    if not _names_one_sgg(parts) or emd is None:
        return False
    return li is not None or not emd.endswith(_EUP_MYEON_SUFFIXES)


def _missing_eup_myeon_choices(
    emd: str, rows: list[dict[str, Any]]
) -> tuple[list[str], JibunRegionMatch]:
    """``_JIBUN_MISSING_EUP_MYEON`` 결과에서 후보 법정동코드와 맞춘 방법을 고른다.

    면이 읍으로 바뀐 곳(이름 앞부분이 같음)이 있으면 같은 시군구의 다른 읍면에 있는 같은 이름의
    리는 뺀다. 후보가 그 읍 하나뿐이면 승격된 같은 곳이므로 추정이 아니라 ``exact``다. 입력한
    시군구에 맞는 곳이 하나도 없으면 다른 시군구의 답도 주지 않는다.
    """
    by_kind: dict[str, list[dict[str, Any]]] = {"li": [], "dong": [], "elsewhere": []}
    for row in rows:
        by_kind[row["kind"]].append(row)
    promoted = [row for row in by_kind["li"] if row["emd_nm"][:-1] == emd[:-1]]
    here = (promoted or by_kind["li"]) + by_kind["dong"]
    choices = [row["bjd_cd"] for row in here + by_kind["elsewhere"]] if here else []
    if len(choices) > 1:
        return choices, "ambiguous"
    became_eup = bool(promoted) and emd.endswith("면") and promoted[0]["emd_nm"].endswith("읍")
    return choices, "exact" if became_eup else "eup_myeon_changed"


def _named_area_params(
    parts: AddrParts, *, emd: str | None, li: str | None
) -> dict[str, Any]:
    emds = None
    if emd is not None:
        promoted = emd.endswith(_EUP_MYEON_SUFFIXES)
        emds = [emd[:-1] + suffix for suffix in _EUP_MYEON_SUFFIXES] if promoted else [emd]
    return {
        **_former_sido_params(parts),
        "si": parts.si,
        "sgg": parts.sgg,
        "emds": emds,
        "li": li,
        "is_road": parts.is_road,
    }


def _with_region_match(
    found: list[AddressLookup], region_match: JibunRegionMatch
) -> AddressLookup | None:
    if not found:
        return None
    first, *others = (replace(row, region_match=region_match) for row in found)
    return replace(first, alternatives=tuple(others))


class GeocodeRepository:
    """Geocode lookups against ``mv_geocode_target``."""

    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def lookup_by_road(
        self,
        parts: AddrParts,
        *,
        region_hint: RegionHint | None = None,
    ) -> AddressLookup | None:
        """도로명 주소를 찾는다. 적은 이름으로 시군구를 하나로 정할 수 없으면 시군구마다 찾는다.

        한 곳에만 있으면 그 답을 주고, 둘 이상이면 하나를 고르지 않고 ``region_match='ambiguous'``와
        나머지 후보를 싣는다(예: ``남구 중앙로 2``, ``중앙로 10``). 후보는
        옛 시군구에서 찾은 것까지 ``_CANDIDATE_LIMIT``건이 상한이다.
        """
        if parts.road_nrm is None or parts.mnnm is None:
            return None
        emd = parts.emd if (parts.emd or "").endswith(_EUP_MYEON_SUFFIXES) else None
        params = {
            **region_params(region_hint),
            "si": parts.si,
            "sgg": parts.sgg,
            "road_nrm": parts.road_nrm,
            "mnnm": parts.mnnm,
            "slno": parts.slno,
            "buld_se_cd": parts.buld_se_cd,
            **_former_sido_params(parts),
        }
        async with self.engine.connect() as conn:
            if _names_one_sgg(parts):
                row = (await conn.execute(_LOOKUP_ROAD, params)).mappings().first()
                if row is not None:
                    return map_address(dict(row), address_type="road")
            found: list[AddressLookup] = []
            if not _names_one_sgg(parts) or _may_omit_ward(parts):
                # 읍면을 적었으면 그 읍면이 먼저다. 이름이 바뀐 읍면일 수 있어, 없으면 빼고 찾는다.
                for name in dict.fromkeys((emd, None)):
                    rows = await conn.execute(_LOOKUP_ROAD_BY_SGG, {**params, "emd": name})
                    found = [map_address(dict(r), address_type="road") for r in rows.mappings()]
                    if found:
                        break
            if not found:
                return await self._lookup_road_by_former_sgg(conn, parts, region_hint)
            if parts.si is None:
                # 시도 없이 "중구"라고 적으면 지금의 중구와 옛 인천 중구가 모두 맞는다.
                seen = {row.bd_mgt_sn for row in found}
                found += [
                    row
                    for row in await self._roads_in_former_sgg(conn, parts, region_hint)
                    if row.bd_mgt_sn not in seen
                ]
            if len(found) == 1:
                return found[0]
            return _with_region_match(found[:_CANDIDATE_LIMIT], "ambiguous")

    @staticmethod
    async def _roads_in_former_sgg(
        conn: AsyncConnection, parts: AddrParts, region_hint: RegionHint | None
    ) -> list[AddressLookup]:
        """없어진 시군구로 적은 도로명 주소를 그 땅의 지금 시군구들에서 찾는다."""
        found: list[AddressLookup] = []
        asked = _asked_region(parts, emd=parts.emd, li=None)
        for area in former_sgg_areas(asked, former_sido=parts.former_sido):
            row = (
                await conn.execute(
                    _LOOKUP_ROAD,
                    {
                        **region_params(region_hint),
                        "si": area.si,
                        "sgg": area.sgg,
                        "road_nrm": parts.road_nrm,
                        "mnnm": parts.mnnm,
                        "slno": parts.slno,
                        "buld_se_cd": parts.buld_se_cd,
                        # 옛 시도는 옛 시군구 이름으로 이미 골랐다.
                        "only_sgg": None,
                        "excluded_sgg": None,
                    },
                )
            ).mappings().first()
            if row is not None:
                found.append(map_address(dict(row), address_type="road"))
        return found

    async def _lookup_road_by_former_sgg(
        self, conn: AsyncConnection, parts: AddrParts, region_hint: RegionHint | None
    ) -> AddressLookup | None:
        """지금 이름으로 찾지 못한 도로명 주소의 답을 없어진 시군구에서 찾는다.

        옛 시군구 하나가 여러 곳으로 나뉘었고(인천 중구 → 제물포구·영종구) 두 곳 이상에 같은
        주소가 있으면 모호하다. 시도가 없으면 같은 이름의 시군구가 지금 다른 시도에 있을 수 있다.
        """
        found = await self._roads_in_former_sgg(conn, parts, region_hint)
        if not found:
            return None
        if len(found) == 1 and (
            parts.si is not None
            or not (
                await conn.execute(_NAMED_AREAS, _named_area_params(parts, emd=None, li=None))
            ).all()
        ):
            return found[0]
        return _with_region_match(found, "ambiguous")

    async def lookup_by_jibun(
        self,
        parts: AddrParts,
        *,
        region_hint: RegionHint | None = None,
    ) -> AddressLookup | None:
        """지번을 찾는다. 입력에 읍면이 있으면 리 이름이 같아도 다른 읍면의 답을 주지 않는다.

        행정구역을 하나로 정할 수 없으면 ``region_match='ambiguous'``와 나머지 후보를 싣는다.
        시도와 시군구를 모두 적었으면 그 이름으로 바로 찾는다. 하나라도 빠졌거나 시나 구만 적었으면
        이름에 맞는 법정동 코드를 먼저 찾고 그 코드로 번지를 찾는다. 번지가 한 곳에만 있어도 맞는
        법정동이 둘 이상이면 모호하다. MV에는 건물이 있는 번지만 있기 때문이다.

        지금은 없는 이름이면 옛 법정동 표로 지금 법정동을 찾는다(``core.former_dongs``). 한 곳이면
        ``exact``, 여러 곳이면 모호하다(예: 충주시 가금면 → 중앙탑면, 양산시 웅상읍 용당리 → 용당동,
        인천 중구 운서동 → 영종구 운서동).

        표에도 없는 읍면이면 이름만 보고 맞는 법정동을 찾는다. 한 곳뿐이면 추정하고
        (``eup_myeon_changed``), 둘 이상이면 모호하다. 면이 같은 이름의 읍으로 승격된 곳은 추정이
        아니라 같은 곳이다.
        """
        if parts.mnnm is None:
            return None
        emd, li = _jibun_region_names(parts)
        region = {
            **region_params(region_hint),
            **_former_sido_params(parts),
            "si": parts.si,
            "sgg": parts.sgg,
            "emd": emd,
            "li": li,
        }
        lot = {
            "mntn_yn": parts.mntn_yn,
            "mnnm": parts.mnnm,
            "slno": parts.slno,
            "limit": _CANDIDATE_LIMIT,
        }
        async with self.engine.connect() as conn:

            async def lots(statement: TextClause, params: dict[str, Any]) -> list[AddressLookup]:
                rows = (await conn.execute(statement, {**params, **lot})).mappings().all()
                return [map_address(dict(row), address_type="parcel") for row in rows]

            async def legal_dongs(statement: TextClause) -> list[dict[str, Any]]:
                await conn.execute(text(PLAN_PER_CALL_SQL))
                rows = (await conn.execute(statement, region)).mappings().all()
                return [dict(row) for row in rows]

            async def loaded(rows: tuple[FormerDong, ...]) -> list[str]:
                if not rows:
                    return []
                codes = list(dict.fromkeys(row.code for row in rows))
                result = await conn.execute(_LOADED_LEGAL_DONGS, {**region, "bjd_cds": codes})
                return list(result.scalars())

            former = former_dongs(
                _asked_region(parts, emd=emd, li=li), former_sido=parts.former_sido
            )
            has_dong = emd is not None or li is not None
            if _names_one_sgg(parts) or not has_dong:
                found = await lots(
                    _LOOKUP_JIBUN_SIDO_WITHOUT_SGG if parts.sido_without_sgg else _LOOKUP_JIBUN,
                    region,
                )
                if found:
                    ambiguous = len(found) > 1
                    if not ambiguous and not _is_one_legal_dong(
                        parts, emd=emd, li=li, region_hint=region_hint
                    ):
                        ambiguous = not has_dong or len(await legal_dongs(_JIBUN_LEGAL_DONGS)) > 1
                    return _with_region_match(found, "ambiguous" if ambiguous else "exact")

            in_use: list[str] = []
            if has_dong:
                in_use = [row["bjd_cd"] for row in await legal_dongs(_JIBUN_LEGAL_DONGS)]
            if in_use and (not _names_one_sgg(parts) or _may_omit_ward(parts)):
                found = await lots(
                    _LOOKUP_JIBUN_IN_LEGAL_DONGS, {**region, **_ANY_NAME, "bjd_cds": in_use}
                )
                if found:
                    places = set(in_use)
                    # 시도 없이 "중구 중앙동1가"라고 적으면 부산 중구와 옛 인천 중구가 모두 맞는다.
                    if parts.si is None and emd is not None:
                        places.update(await loaded(former))
                    return _with_region_match(found, "ambiguous" if len(places) > 1 else "exact")

            if former_codes := await loaded(former):
                if in_use and _names_one_sgg(parts):
                    # 지금도 있는 법정동이다. 그곳에 이 번지가 없는 것이다.
                    return None
                found = await lots(
                    _LOOKUP_JIBUN_IN_LEGAL_DONGS,
                    {**region, **_ANY_NAME, "bjd_cds": former_codes},
                )
                one = len(former_codes) == 1 and not in_use
                return _with_region_match(found, "exact" if one else "ambiguous")

            # 입력한 읍면이 그 시군구에 있으면 그 읍면에 이 번지가 없는 것이므로 다른 읍면의 답으로
            # 바꾸지 않는다(``_JIBUN_MISSING_EUP_MYEON``이 빈 목록을 준다).
            if emd is None or li is None or not emd.endswith(_EUP_MYEON_SUFFIXES):
                return None
            choices, region_match = _missing_eup_myeon_choices(
                emd, await legal_dongs(_JIBUN_MISSING_EUP_MYEON)
            )
            if not choices:
                return None
            found = await lots(
                _LOOKUP_JIBUN_IN_LEGAL_DONGS,
                {**region, **_ANY_NAME, "bjd_cds": choices},
            )
            return _with_region_match(found, region_match)

    async def count_named_areas(self, parts: AddrParts) -> Literal["none", "one", "many"]:
        """적은 이름의 행정구역이 몇 곳인가. 외부에 묻기 전에 본다.

        지번은 법정동을, 도로명 주소는 시·군·자치구를 센다(일반구는 시로 묶는다). 옛 이름 표에만
        있는 이름도 센다. 하나도 없으면 주소가 아닌 말(사람 이름 등)이거나 잘못 적은 것이라 외부에
        보내지 않는다. 여러 곳이면 외부 답은 그중 하나일 뿐이다.
        """
        if parts.is_road:
            emd = parts.emd if (parts.emd or "").endswith(_EUP_MYEON_SUFFIXES) else None
            li = None
        else:
            emd, li = _jibun_region_names(parts)
        async with self.engine.connect() as conn:
            rows = await conn.execute(_NAMED_AREAS, _named_area_params(parts, emd=emd, li=li))
            areas = set(rows.scalars())
        if not areas or parts.si is None:
            # 옛 이름이 지금 이름과 같은 구역을 가리킬 수 있어 같은 단위의 코드로 합친다.
            asked = _asked_region(parts, emd=emd, li=li)
            if parts.is_road:
                areas |= former_road_areas(asked, former_sido=parts.former_sido)
            else:
                areas |= {r.code for r in former_dongs(asked, former_sido=parts.former_sido)}
        if not areas:
            return "none"
        return "one" if len(areas) == 1 else "many"

    async def fuzzy_roads(
        self,
        parts: AddrParts,
        *,
        region_hint: RegionHint | None = None,
    ) -> list[AddressLookup]:
        """이름이 가장 비슷한 도로의 같은 번호를 시군구마다 한 건씩 준다.

        비슷한 정도가 같은 곳이 여러 시군구에 있으면 모두 준다. 덜 비슷한 도로는 넣지 않는다.
        """
        if parts.road_nrm is None or parts.mnnm is None:
            return []
        async with self.engine.begin() as conn:
            await conn.execute(
                text(
                    "SET LOCAL pg_trgm.similarity_threshold = "
                    f"{FUZZY_ROAD_SIMILARITY_THRESHOLD:.2f}"
                )
            )
            rows = (
                await conn.execute(
                    _FUZZY_ROADS,
                    {
                        **region_params(region_hint),
                        "si": parts.si,
                        "sgg": parts.sgg,
                        "road_nrm": parts.road_nrm,
                        "mnnm": parts.mnnm,
                        "slno": parts.slno,
                        "buld_se_cd": parts.buld_se_cd,
                        **_former_sido_params(parts),
                        "limit": _CANDIDATE_LIMIT,
                    },
                )
            ).mappings().all()
        return [map_address(dict(row), address_type="road") for row in rows]

    async def lookup_sppn_area(self, point_5179: Point) -> SppnAreaLookup | None:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(
                    _SPPN_AREA_BY_POINT,
                    {"x": point_5179.x, "y": point_5179.y},
                )
            ).mappings().first()
        return map_sppn_area(dict(row)) if row else None

    async def project_sppn_point_4326(self, point_5179: Point) -> Point | None:
        return await project_point_5179_to_4326(self.engine, point_5179)
