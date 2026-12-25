"""Pure address normalization helpers."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace

from kortravelgeo.exceptions import InvalidAddressError

_SPACE_RE = re.compile(r"\s+")
_SEPARATOR_RE = re.compile(r"[,\uFF0C\u3001;\uFF1B]")
_NUMBER_HYPHEN_RE = re.compile(r"(?<=\d)\s*-\s*(?=\d)")
_DASH_TRANSLATION = str.maketrans(
    {
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
        "\u2212": "-",
        "\uFF0D": "-",
    }
)
_BRACKET_RE = re.compile(r"[\(\[\{]([^)\]\}]*)[\)\]\}]")
_ROAD_RE = re.compile(
    r"(?P<road>[가-힣0-9A-Za-z·.\-\s]+?(?:대로\d+(?:번)?길|로\d+(?:번)?길|대로|로|길))\s*"
    r"(?P<under>지하\s*)?(?P<main>\d+)(?:-(?P<sub>\d+))?"
    r"(?:\s*(?:번지|번))?(?![가-힣]*길|로|\d)"
)
_JIBUN_RE = re.compile(
    r"(?P<mt>산\s*)?(?P<main>\d+)(?:-(?P<sub>\d+))?(?:\s*(?:번지|번))?(?![길로\d])"
)
# 읍면동·리 바로 다음에 오는 번지 토큰("681", "199-40", "산 12-3", "31-2번지", "123 번지")
# (T-320). 번호에 바로 붙은 동·통·반·출구 번호("101동", "3번출구", "737번지2층")는 번지가
# 아니다. 호/층은 부번까지 적은 번지에 붙은 접미사("642-16호", #339)만 허용하고, 본번에 바로
# 붙은 "1203호"·"2층"은 호수·층으로 본다. 그 밖의 글자·문장부호("737.", "737번지일원",
# "123일대", "'737'")는 번지 뒤 detail이다(T-317까지의 파싱과 같다).
# 번호 바로 뒤가 층(2F)·단지·관(3관)·게이트면 번지가 아니라 시설 번호다(T-320 2차 검증). "737B"·
# "737관리사무소"처럼 그 밖의 글자가 붙은 것은 번지로 두고 붙은 글자는 detail로 간다.
_LOT_UNIT_AFTER = r"[\d동통반]|\s*번\s*(?:출구|게이트)|번지?\d|[Ff](?![A-Za-z])|단지|관(?![가-힣])"
_LEADING_LOT_RE = re.compile(
    r"[\"'\u2018\u2019\u201c\u201d]?(?P<mt>산\s*)?(?P<main>\d+)"
    rf"(?:-(?P<sub>\d+)(?!{_LOT_UNIT_AFTER})|(?![호층]|-\d|{_LOT_UNIT_AFTER}))"
    r"(?:\s*(?:번지|번))?"
)
# "태평로1가"·"종로1가"·"을지로2가"처럼 숫자+"가"로 끝나는 토큰은 법정동 이름이다(T-317).
# 도로명은 대로/로/길로 끝나므로 이 토큰의 "…로" + 숫자를 도로명 + 건물번호로 읽으면 안 된다.
_LEGAL_DONG_GA_RE = re.compile(r"(?<!\S)[가-힣]+\d+가(?!\S)")

_SIDO_ALIASES = {
    "서울": "서울특별시",
    "부산": "부산광역시",
    "대구": "대구광역시",
    "인천": "인천광역시",
    "광주": "전남광주통합특별시",
    "광주광역시": "전남광주통합특별시",
    "전남광주": "전남광주통합특별시",
    "대전": "대전광역시",
    "울산": "울산광역시",
    "세종": "세종특별자치시",
    "경기": "경기도",
    "강원": "강원특별자치도",
    "강원자치도": "강원특별자치도",
    "전북자치도": "전북특별자치도",
    "제주자치도": "제주특별자치도",
    "전남광주특별시": "전남광주통합특별시",
    "충북": "충청북도",
    "충남": "충청남도",
    "전북": "전북특별자치도",
    "전남": "전남광주통합특별시",
    "전라남도": "전남광주통합특별시",
    "경북": "경상북도",
    "경남": "경상남도",
    "제주": "제주특별자치도",
    "서울시": "서울특별시",
    "부산시": "부산광역시",
    "대구시": "대구광역시",
    "인천시": "인천광역시",
    "대전시": "대전광역시",
    "울산시": "울산광역시",
    "세종시": "세종특별자치시",
    "강원도": "강원특별자치도",
    "전라북도": "전북특별자치도",
    "전북도": "전북특별자치도",
    "제주도": "제주특별자치도",
    "충북도": "충청북도",
    "충남도": "충청남도",
    "전남도": "전남광주통합특별시",
    "경북도": "경상북도",
    "경남도": "경상남도",
}

# 지금은 쓰지 않는 시도 이름(입력 토큰 → 옛 공식 이름). 새 이름은 ``_SIDO_ALIASES``가 준다.
# "강원"·"전북"·"제주도"는 지금 이름의 줄임말로도 쓰므로 넣지 않는다.
_FORMER_SIDO = {
    "강원도": "강원도",
    "전라북도": "전라북도",
    "전북도": "전라북도",
    "전라남도": "전라남도",
    "전남도": "전라남도",
    "전남": "전라남도",
    "광주광역시": "광주광역시",
    "광주": "광주광역시",
}
_JEONNAM_GWANGJU = "전남광주통합특별시"
# 옛 광주광역시의 자치구. 통합 뒤에도 이름이 같고, 옛 전라남도에는 같은 이름의 시군구가 없다.
_FORMER_GWANGJU_SGG = frozenset({"동구", "서구", "남구", "북구", "광산구"})
_GYEONGBUK_NAMES = frozenset({"경상북도", "경북", "경북도"})

_SIDO_SUFFIXES = ("특별시", "광역시", "특별자치시", "특별자치도", "자치도", "도")
# 시군구 없이 시도 바로 아래에 읍면동이 오는 시도. MV ``sgg_nm``이 NULL이다(T-320).
_SIDO_WITHOUT_SGG = frozenset({"세종특별자치시"})
_SGG_SUFFIXES = ("시", "군", "구")
# 앞에 도시 이름이 붙은 구를 "부산 진구"처럼 띄어 적으면 시도 이름과 겹쳐 뒤쪽만 남는다.
_SPLIT_WARDS = {
    ("부산광역시", "진구"): "부산진구",
    ("경상남도", "합포구"): "마산합포구",
    ("경상남도", "회원구"): "마산회원구",
}
_DONG_SUFFIXES = ("읍", "면", "동", "가", "리")
# 이름이 "로"로 끝나는 법정동과 그 시도·시군구. 지번을 적어도 도로명 주소로 읽힌다(T-345).
_ROAD_LIKE_DONGS = {
    "남성로": ("대구광역시", "중구"),
    "시장북로": ("대구광역시", "중구"),
    "세종로": ("서울특별시", "종로구"),
}


@dataclass(frozen=True, slots=True)
class AddrParts:
    raw: str
    normalized: str
    si: str | None = None
    sgg: str | None = None
    emd: str | None = None
    li: str | None = None
    road: str | None = None
    road_nrm: str | None = None
    mnnm: int | None = None
    slno: int = 0
    mt: bool = False
    under: bool = False
    detail: str | None = None
    bracket_note: str | None = None
    is_road: bool = False
    # 입력에 적힌, 지금은 쓰지 않는 시도 이름. ``si``는 언제나 지금 이름이다.
    former_sido: str | None = None

    @property
    def mntn_yn(self) -> str:
        return "1" if self.mt else "0"

    @property
    def buld_se_cd(self) -> str:
        return "1" if self.under else "0"

    @property
    def sgg_nrm(self) -> str | None:
        return self.sgg.replace(" ", "") if self.sgg else None

    @property
    def sido_without_sgg(self) -> bool:
        """시군구가 없는 시도(세종특별자치시) 주소라 시군구 없이도 행정구역이 온전하다."""
        return self.sgg is None and self.si in _SIDO_WITHOUT_SGG


def normalize_spaces(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).translate(_DASH_TRANSLATION)
    normalized = _SEPARATOR_RE.sub(" ", normalized)
    normalized = _NUMBER_HYPHEN_RE.sub("-", normalized)
    return _SPACE_RE.sub(" ", normalized.strip())


def normalize_sido(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return _SIDO_ALIASES.get(stripped, stripped)


def compact(value: str | None) -> str | None:
    if value is None:
        return None
    return re.sub(r"\s+", "", value)


def _pop_sido(tokens: list[str]) -> tuple[str | None, str | None, int]:
    """맨 앞 시도 토큰을 (지금 이름, 옛 이름, 소비한 토큰 수)로 읽는다.

    "광주시"는 경기도의 시군구다. 바로 뒤에 옛 광주광역시의 구가 올 때만 시도로 읽는다.
    경상북도 군위군은 2023년에 대구광역시로 옮겨졌다.
    """
    if not tokens:
        return None, None, 0
    head = tokens[0]
    following = tokens[1] if len(tokens) > 1 else None
    if head == "광주시" and following in _FORMER_GWANGJU_SGG:
        return _JEONNAM_GWANGJU, "광주광역시", 1
    if head in _GYEONGBUK_NAMES and following == "군위군":
        return "대구광역시", "경상북도", 1
    if head in _SIDO_ALIASES or head.endswith(_SIDO_SUFFIXES):
        return normalize_sido(head), _FORMER_SIDO.get(head), 1
    return None, None, 0


def modernize_sido(query: str) -> str:
    """검색어 맨 앞의 옛 시도 이름만 지금 이름으로 바꾼다. 아니면 입력 그대로다.

    "광주"만 적힌 검색어는 경기도 광주시일 수 있어, 뒤에 옛 광주광역시의 구가 올 때만 바꾼다.
    """
    tokens = normalize_spaces(query).split()
    si, former, _count = _pop_sido(tokens)
    if si is None or former is None:
        return query
    if tokens[0] == "광주" and (len(tokens) < 2 or tokens[1] not in _FORMER_GWANGJU_SGG):
        return query
    return " ".join([si, *tokens[1:]])


def expand_sido(query: str) -> str:
    """행정구역 검색어 맨 앞의 시도 줄임말("서울 중구")을 지금 이름으로 편다.

    "부산 진구"(부산진구)처럼 띄어 쓴 이름이 달라질 수 있으므로 적힌 그대로 찾지 못했을 때만 쓴다.
    뒤에 다른 말이 있을 때만 편다. 줄임말 하나만 적은 검색어는 이름이 겹칠 수 있어 ``whole_sido``가
    따로 본다. "광주"는 ``modernize_sido``와 같은 기준이다.
    """
    tokens = normalize_spaces(query).split()
    if len(tokens) < 2 or tokens[0] == "광주":
        return modernize_sido(query)
    si, _former, _count = _pop_sido(tokens)
    return query if si is None else " ".join([si, *tokens[1:]])


def whole_sido(query: str) -> str | None:
    """검색어 전체가 시도 이름이나 줄임말("부산", "충북")이면 지금 시도 이름을 돌려준다."""
    return _SIDO_ALIASES.get(compact(normalize_spaces(query)) or "")


def is_shared_sido_name(query: str) -> bool:
    """검색어 전체가 시도의 줄임말이면서 다른 시군구의 이름이기도 한가. 경기도 광주시뿐이다."""
    return compact(normalize_spaces(query)) == "광주"


def current_sido(si: str | None, sgg: str | None) -> str | None:
    """공급자가 준 시도 이름을 지금 이름으로 바꾼다. 공급자 자료는 옛 이름을 쓸 수 있다."""
    if si is None:
        return None
    return _pop_sido([si, *(sgg or "").split()])[0] or si


def is_same_sgg(asked: str, answered: str | None) -> bool:
    """물어본 시군구와 답의 시군구가 같은 곳인가. 이름이 바뀐 시군구는 ``former_dongs``가 본다.

    한쪽이 시("용인시")나 구("수지구")만 적었으면 적은 것만 비교한다. 구가 생기기 전의 자료는
    "화성시 동탄구"를 "화성시"로 답한다. 공백 없이 붙여 적은 것("수원시장안구")도 같게 본다.
    """
    if answered is None:
        return False
    asked, answered = asked.replace(" ", ""), answered.replace(" ", "")
    return (
        asked == answered
        or _is_part_of_sgg(asked, answered)
        or (answered.endswith("시") and _is_part_of_sgg(answered, asked))
    )


def _is_part_of_sgg(part: str, whole: str) -> bool:
    """``part``가 일반구가 있는 시("수원시장안구")의 시 이름이나 구 이름인가."""
    if not whole.endswith("구"):
        return False
    return (part.endswith("시") and whole.startswith(part)) or (
        part.endswith("구") and whole.removesuffix(part).endswith("시")
    )


def within_former_sido(former_sido: str | None, sgg_nm: str | None) -> bool:
    """찾은 시군구가 입력한 옛 시도의 땅인가.

    통합된 시도에는 두 옛 시도의 시군구가 섞여 있다. "광주광역시 중앙로 1"처럼 시군구가 없는
    입력이 옛 전라남도의 같은 도로명으로 가지 않게 한다.
    """
    only, excluded = former_sido_sgg(former_sido)
    return (only is None or sgg_nm in only) and (excluded is None or sgg_nm not in excluded)


def former_sido_sgg(former_sido: str | None) -> tuple[list[str] | None, list[str] | None]:
    """옛 시도의 땅을 (이 시군구만, 이 시군구는 빼고)로 나타낸다. SQL 조건에도 같은 값을 쓴다."""
    if former_sido == "광주광역시":
        return sorted(_FORMER_GWANGJU_SGG), None
    if former_sido == "전라남도":
        return None, sorted(_FORMER_GWANGJU_SGG)
    return None, None


def _pop_region(
    tokens: list[str],
) -> tuple[str | None, str | None, str | None, str | None, str | None, int]:
    """앞쪽 행정구역 토큰을 떼어 (시도, 옛 시도, 시군구, 읍면동, 리, 소비한 토큰 수)를 돌려준다."""
    sgg = emd = li = None
    si, former_sido, idx = _pop_sido(tokens)
    if idx < len(tokens) and tokens[idx].endswith(_SGG_SUFFIXES):
        sgg = tokens[idx]
        sgg = _SPLIT_WARDS.get((si or "", sgg), sgg)
        idx += 1
        if idx < len(tokens) and tokens[idx].endswith("구") and (sgg.endswith("시")):
            sgg = f"{sgg} {tokens[idx]}"
            idx += 1
    if idx < len(tokens) and tokens[idx].endswith(_DONG_SUFFIXES):
        emd = tokens[idx]
        idx += 1
    if idx < len(tokens) and tokens[idx].endswith("리"):
        li = tokens[idx]
        idx += 1
    return si, former_sido, sgg, emd, li, idx


def parse_address(raw: str) -> AddrParts:
    """Parse a Korean road or parcel address into conservative matching parts."""

    normalized = normalize_spaces(raw)
    if not normalized:
        msg = "address must not be empty"
        raise InvalidAddressError(msg)

    bracket_note: str | None = None
    bracket_match = _BRACKET_RE.search(normalized)
    if bracket_match:
        bracket_note = normalize_spaces(bracket_match.group(1))
        normalized = normalize_spaces(_BRACKET_RE.sub(" ", normalized))

    under = "지하" in normalized
    normalized_without_under = normalize_spaces(normalized.replace("지하", " "))
    tokens = normalized_without_under.split()
    si, former_sido, sgg, emd, li, region_token_count = _pop_region(tokens)
    # 법정동 "N가" 토큰은 같은 길이의 공백으로 가려 번호 탐색에서만 뺀다. 길이를 보존하므로
    # match 위치(detail 잘라내기)는 원문 기준 그대로 쓸 수 있다.
    number_source = _LEGAL_DONG_GA_RE.sub(
        lambda match: " " * len(match.group()), normalized_without_under
    )

    road_source = _LEGAL_DONG_GA_RE.sub(
        lambda match: " " * len(match.group()), normalized
    )
    road_match = _ROAD_RE.search(road_source)
    if road_match:
        road = normalize_spaces(road_match.group("road").split()[-1])
        main = int(road_match.group("main"))
        sub = int(road_match.group("sub") or 0)
        detail = normalized[road_match.end() :].strip() or bracket_note
        return AddrParts(
            raw=raw,
            normalized=normalized_without_under,
            si=si,
            sgg=sgg,
            emd=emd,
            li=li,
            road=road,
            road_nrm=compact(road),
            mnnm=main,
            slno=sub,
            under=bool(road_match.group("under")),
            detail=detail,
            bracket_note=bracket_note,
            is_road=True,
            former_sido=former_sido,
        )

    jibun_match: re.Match[str] | None = None
    if emd or li:
        # 지번 번지는 읍면동·리 바로 다음 토큰이다(T-320). 마지막 숫자를 번지로 잡으면
        # "상계동 1234 … 1203호"·"역삼동 737 2층"의 호수·층 번호나 "신림1동"·"하귀1리"의
        # 이름 속 숫자를 번지로 읽는다. 그 자리에 번지가 없으면 번호 없는 주소로 본다.
        # tokens는 공백 하나로 정규화한 문자열을 나눈 것이라 join 길이 + 1이 다음 토큰 위치다.
        lot_start = len(" ".join(tokens[:region_token_count])) + 1
        jibun_match = _LEADING_LOT_RE.match(number_source, lot_start)
    else:
        # 읍면동·리 anchor가 없으면 번지 위치를 정할 수 없어 기존처럼 마지막 번호를 쓴다.
        for match in _JIBUN_RE.finditer(number_source):
            jibun_match = match
    if jibun_match is None:
        msg = "address number could not be parsed"
        raise InvalidAddressError(msg)

    main = int(jibun_match.group("main"))
    sub = int(jibun_match.group("sub") or 0)
    detail = normalized_without_under[jibun_match.end() :].strip() or bracket_note
    return AddrParts(
        raw=raw,
        normalized=normalized_without_under,
        si=si,
        sgg=sgg,
        emd=emd,
        li=li,
        mnnm=main,
        slno=sub,
        mt=bool(jibun_match.group("mt")),
        under=under,
        detail=detail,
        bracket_note=bracket_note,
        is_road=False,
        former_sido=former_sido,
    )


def lot_in_road_like_dong(parts: AddrParts) -> AddrParts | None:
    """이름이 "로"로 끝나는 법정동의 지번일 수 있는 도로명 주소를 지번으로 다시 읽는다.

    그 법정동이 있는 시도나 시군구를 적었을 때만이다. 이름만 적은 "세종로 1"은 다른 도시의 도로일 수
    있고, 동 이름만 적은 다른 지번도 지번으로 찾지 않는다.
    """
    area = _ROAD_LIKE_DONGS.get(parts.road_nrm or "")
    if area is None or parts.under or parts.emd or parts.li:
        return None
    si, sgg = area
    if (parts.si, parts.sgg) not in {(si, sgg), (None, sgg), (si, None)}:
        return None
    return replace(
        parts, si=si, sgg=sgg, emd=parts.road, road=None, road_nrm=None, is_road=False
    )


# 번지의 본번·부번은 네 자리까지, 건물번호 본번은 다섯 자리까지다. 넘으면 전화번호 같은 숫자다.
_MAX_LOT_MAIN = 9_999
_MAX_BUILDING_MAIN = 99_999
_MAX_SUB = 9_999


def provider_address(parts: AddrParts) -> str | None:
    """외부 주소 API에 보낼 주소. 보낼 만한 주소가 아니면 None이다.

    입력에는 동·호수, 사람 이름, 전화번호가 붙어 올 수 있어 원문을 보내지 않는다. 파싱한 행정구역과
    도로명·번호만으로 새로 만든다. 도로명 주소의 "…동"은 주소 요소가 아니고 이름("홍길동")일 수도
    있어 읍·면만 넣는다. 지번은 시군구와 동, 또는 시군구와 읍·면·리가 모두 있어야 한다. 하나라도
    없으면 같은 번지가 여러 곳일 수 있는데 외부 답은 그중 한 곳만 온다.

    옛 시도는 옛 공식 이름으로 보낸다. 시도를 옮긴 군위군만 옛 이름으로 찾지 못해 새 이름을 쓴다.
    """
    if parts.mnnm is None or parts.slno > _MAX_SUB or (parts.detail or "").startswith("-"):
        return None
    number = f"{parts.mnnm}-{parts.slno}" if parts.slno else str(parts.mnnm)
    keep_former = parts.former_sido is not None and parts.former_sido != "경상북도"
    region = [parts.former_sido if keep_former else parts.si, parts.sgg]
    if parts.is_road:
        if parts.road is None or parts.mnnm > _MAX_BUILDING_MAIN:
            return None
        if parts.emd is not None and parts.emd.endswith(("읍", "면")):
            region.append(parts.emd)
        tail = [joined_road_name(parts), "지하" if parts.under else None, number]
    else:
        if parts.sgg is None and not parts.sido_without_sgg:
            return None
        if parts.emd is None or parts.mnnm > _MAX_LOT_MAIN:
            return None
        # 읍·면 없이 적은 리는 ``emd``에 온다.
        if parts.li is None and parts.emd.endswith(("읍", "면", "리")):
            return None
        region += [parts.emd, parts.li]
        tail = ["산" if parts.mt else None, number]
    return " ".join(token for token in (*region, *tail) if token)


def joined_road_name(parts: AddrParts) -> str | None:
    """"천변우로 79번길"처럼 띄어 쓴 도로명은 파싱 결과에 "79번길"만 남으므로 앞 토큰을 붙인다."""
    road = parts.road
    if road is None or not road[0].isdigit():
        return road
    split = re.search(rf"(?<!\S)(\S+로)\s{re.escape(road)}(?=\s|\d|$)", parts.normalized)
    return f"{split.group(1)}{road}" if split else road
