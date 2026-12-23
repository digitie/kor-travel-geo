"""폐지된 법정동 이름을 지금 법정동에 잇는 표와, 그 표를 만드는 스크립트."""

from __future__ import annotations

import inspect

import pytest

from kortravelgeo.api import app
from kortravelgeo.client import AsyncAddressClient
from kortravelgeo.core.former_dongs import Region, _index, former_dongs, former_sgg_areas
from kortravelgeo.settings import Settings
from scripts.build_former_legal_dongs import LegalDong, link_former_names, render


@pytest.mark.parametrize(
    ("asked", "codes"),
    [
        (Region("경상남도", "양산시", "웅상읍", "용당리"), ["4833011300"]),
        (Region(None, "양산시", "웅상읍", "용당리"), ["4833011300"]),
        (Region("충청북도", "충주시", "가금면", "탑평리"), ["4313038521"]),
        (Region("충청북도", None, "가금면", "탑평리"), ["4313038521"]),
        # 삼성면은 음성군에 있던 적만 있다. 잘못 적은 이름을 옛 이름으로 보지 않는다.
        (Region("충청북도", "충주시", "삼성면", "용대리"), []),
        (Region("인천광역시", "중구", "운서동", None), ["2815510300"]),
        (Region("인천광역시", "중구", "송월동1가", None), ["2812514900"]),
        # 같은 날 폐지된 다른 구의 같은 이름과 섞이지 않는다.
        (Region("인천광역시", "동구", "금곡동", None), ["2812510600"]),
        (Region("인천광역시", "서구", "금곡동", None), ["2829010700"]),
        (Region("경기도", "화성시", "능동", None), ["4159510300", "4159710100"]),
        # 두 번 바뀐 이름은 끝까지 따라간다.
        (Region("경기도", "화성군", "태안읍", "진안리"), ["4159510100"]),
        # 옛 읍·면을 지금 시군구와 함께 적은 것도 찾는다.
        (Region("강원특별자치도", "원주시", "문막면", "동화리"), ["5113025022"]),
        (Region("충청북도", "청주시 흥덕구", "강외면", "오송리"), ["4311325028"]),
        # 시도를 옮긴 군위군은 파서가 대구로 읽는다.
        (Region("대구광역시", "군위군", "고로면", "학성리"), ["2772037024"]),
        (Region("충청북도", "충주시", "중앙탑면", "탑평리"), []),
    ],
)
def test_former_name_leads_to_the_current_legal_dong(asked: Region, codes: list[str]) -> None:
    assert sorted({row.code for row in former_dongs(asked)}) == codes


def test_former_sido_keeps_only_its_own_land() -> None:
    asked = Region("전남광주통합특별시", "화순군", "북면", None)
    assert former_dongs(asked, former_sido="전라남도")
    assert former_dongs(asked, former_sido="광주광역시") == ()


@pytest.mark.parametrize(
    ("asked", "areas"),
    [
        (Region("인천광역시", "중구", None, None), {"제물포구", "영종구"}),
        (Region("인천광역시", "서구", None, None), {"서해구", "검단구"}),
        (Region("인천광역시", "남구", None, None), {"미추홀구"}),
        (Region("충청북도", "청원군", "부용면", None), {None}),
        # 지금도 있는 시군구에서 일부 동만 옮겨 갔다.
        (Region("충청북도", "청주시 상당구", None, None), set()),
        (Region("충청남도", "공주시", None, None), set()),
        (Region("부산광역시", "중구", None, None), set()),
        # 구가 생긴 시는 없어진 이름이 아니다. 옛 창원시는 지금의 창원시보다 좁았다.
        (Region("경상남도", "창원시", None, None), set()),
        (Region("경상남도", "마산시", None, None), {"창원시 마산합포구", "창원시 마산회원구"}),
    ],
)
def test_only_a_gone_sgg_is_replaced(asked: Region, areas: set[str | None]) -> None:
    assert {area.sgg for area in former_sgg_areas(asked)} == areas


def test_client_reads_the_table_before_the_first_request() -> None:
    """표를 읽는 동안 이벤트 루프가 멈추므로 첫 요청에서 읽으면 안 된다."""
    _index.cache_clear()
    AsyncAddressClient(settings=Settings(_env_file=None)).prepare()
    assert _index.cache_info().currsize == 1
    assert "client.prepare()" in inspect.getsource(app.lifespan)


def test_table_has_no_current_or_broken_rows() -> None:
    rows = [row for group in _index().by_emd.values() for row in group]
    assert len(rows) > 9_000
    assert all(len(row.code) == 10 and row.code.isdigit() for row in rows)
    assert all(row.old != row.now for row in rows)
    assert len({(row.old, row.code) for row in rows}) == len(rows)


def _dong(code: str, name: str, created: str = "", abolished: str = "") -> LegalDong:
    return LegalDong(code, name, created, abolished, not abolished)


def _link(*codes: LegalDong) -> dict[str, list[str]]:
    return {
        " ".join(name for name in place if name): list(ends)
        for place, ends in link_former_names(codes).items()
    }


def test_link_follows_renames_to_the_end() -> None:
    assert _link(
        _dong("4159025000", "경기도 화성시 태안읍", "20010321", "20060102"),
        _dong("4159025021", "경기도 화성시 태안읍 진안리", "20010321", "20060102"),
        _dong("4159010100", "경기도 화성시 진안동", "20060101", "20260131"),
        _dong("4159500000", "경기도 화성시 병점구", "20260201"),
        _dong("4159510100", "경기도 화성시 병점구 진안동", "20260201"),
    ) == {"경기도 화성시 태안읍 진안리": ["4159510100"], "경기도 화성시 진안동": ["4159510100"]}


def test_link_does_not_join_the_same_name_in_a_far_place() -> None:
    """같은 날 생겼어도 시군구가 남아 있으면 다른 시도의 같은 이름은 다른 곳이다."""
    assert _link(
        _dong("3171000000", "울산광역시 울주군", "19970715"),
        _dong("3171025000", "울산광역시 울주군 범서면", "19970715", "20010301"),
        _dong("3171025021", "울산광역시 울주군 범서면 중리", "19970715", "20010301"),
        _dong("5211110200", "전북특별자치도 전주시 완산구 중동", "20010301"),
    ) == {}


def test_link_keeps_the_nearest_of_the_same_names() -> None:
    old = [
        _dong("2811000000", "인천광역시 중구", "19880423", "20260701"),
        _dong("2811010100", "인천광역시 중구 신흥동", "19880423", "20260701"),
        _dong("2811010200", "인천광역시 중구 사동", "19880423", "20260701"),
        _dong("2914000000", "광주광역시 남구", "19950301", "20260701"),
        _dong("2914010200", "광주광역시 남구 사동", "19950301", "20260701"),
    ]
    new = [
        _dong("2812500000", "인천광역시 제물포구", "20260701"),
        _dong("2812510100", "인천광역시 제물포구 신흥동", "20260701"),
        _dong("2812510200", "인천광역시 제물포구 사동", "20260701"),
        _dong("1223000000", "전남광주통합특별시 남구", "20260701"),
        _dong("1223010200", "전남광주통합특별시 남구 사동", "20260701"),
    ]
    assert _link(*old, *new) == {
        "인천광역시 중구 사동": ["2812510200"],
        "인천광역시 중구 신흥동": ["2812510100"],
    }


def test_link_leaves_a_split_name_with_every_place() -> None:
    codes = [
        _dong("4413000000", "충청남도 천안시", "19950510", "20080623"),
        _dong("4413010100", "충청남도 천안시 쌍용동", "19950510", "20080623"),
        _dong("4413100000", "충청남도 천안시 동남구", "20080623"),
        _dong("4413110100", "충청남도 천안시 동남구 쌍용동", "20080623"),
        _dong("4413300000", "충청남도 천안시 서북구", "20080623"),
        _dong("4413310100", "충청남도 천안시 서북구 쌍용동", "20080623"),
    ]
    table = link_former_names(codes)
    assert list(table.values()) == [("4413110100", "4413310100")]
    assert render(table, codes, ["기준일"]).splitlines()[2:] == [
        "충청남도\t천안시\t쌍용동\t\t4413110100\t충청남도\t천안시 동남구\t쌍용동\t\t",
        "충청남도\t천안시\t쌍용동\t\t4413310100\t충청남도\t천안시 서북구\t쌍용동\t\t",
    ]
