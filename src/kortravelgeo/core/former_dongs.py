"""옛 법정동 이름을 지금 법정동에 잇는다.

이름은 행정표준코드의 폐지된 법정동에서 온다(``resources/former_legal_dongs.tsv``,
``docs/former-legal-dongs.md``). 시도 이름만 바뀐 것은 여기 없다. ``normalize``가 다룬다.
"""

from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
from importlib.resources import files
from typing import TYPE_CHECKING, NamedTuple

from .normalize import is_same_sgg, within_former_sido

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

_EUP_MYEON = ("읍", "면")


class Region(NamedTuple):
    """행정구역 이름. 적지 않은 단계는 None이고, 시도는 지금 이름이다."""

    si: str | None
    sgg: str | None
    emd: str | None
    li: str | None


class FormerDong(NamedTuple):
    old: Region
    # 지금 법정동코드와 이름.
    code: str
    now: Region
    # 옛 시군구 이름이 지금은 없는가. 일부 동만 다른 시군구로 옮긴 곳이면 False다.
    sgg_gone: bool


class _Index(NamedTuple):
    by_emd: Mapping[str, Sequence[FormerDong]]
    by_li: Mapping[str, Sequence[FormerDong]]
    by_sgg: Mapping[str, Sequence[FormerDong]]


@lru_cache(maxsize=1)
def _index() -> _Index:
    by_emd: dict[str, list[FormerDong]] = defaultdict(list)
    by_li: dict[str, list[FormerDong]] = defaultdict(list)
    by_sgg: dict[str, list[FormerDong]] = defaultdict(list)
    source = files("kortravelgeo").joinpath("resources", "former_legal_dongs.tsv")
    lines = [
        line for line in source.read_text(encoding="utf-8").splitlines() if line[:1] != "#"
    ]
    for line in lines[1:]:
        names = [value or None for value in line.split("\t")]
        code = names[4]
        assert code is not None
        row = FormerDong(Region(*names[:4]), code, Region(*names[5:9]), names[9] == "Y")
        if row.old.emd is not None:
            by_emd[row.old.emd].append(row)
        if row.old.li is not None:
            by_li[row.old.li].append(row)
        if row.old.sgg is not None:
            by_sgg[row.old.sgg].append(row)
    return _Index(dict(by_emd), dict(by_li), dict(by_sgg))


def load_former_dongs() -> None:
    """표를 미리 읽는다. 읽는 동안 이벤트 루프가 멈추므로 API는 요청을 받기 전에 부른다."""
    _index()


def former_dongs(asked: Region, *, former_sido: str | None = None) -> tuple[FormerDong, ...]:
    """적은 옛 이름이 가리키는 지금 법정동들. 없는 이름이면 비어 있다.

    읍·면까지만 적었으면 그 안의 모든 리다. 옛 읍·면을 지금 시군구와 함께 적은 것("원주시
    문막면")도 찾는다. 지금도 쓰는 이름인지는 보지 않으므로 호출자가 먼저 지금 이름으로 찾는다.
    """
    if asked.emd is not None:
        rows = _index().by_emd.get(asked.emd, ())
    elif asked.li is not None and asked.sgg is not None:
        rows = _index().by_li.get(asked.li, ())
    else:
        return ()
    return tuple(
        row
        for row in rows
        if (asked.li is None or row.old.li == asked.li)
        and (_is_within(asked, row.old) or _is_within(asked, row.now))
        and within_former_sido(former_sido, row.old.sgg)
    )


def _is_within(asked: Region, place: Region) -> bool:
    return (asked.si is None or place.si == asked.si) and (
        asked.sgg is None or place.sgg == asked.sgg
    )


def former_sgg_areas(asked: Region, *, former_sido: str | None = None) -> tuple[Region, ...]:
    """없어진 시군구의 땅이 지금 속한 (시도, 시군구)들. 도로명 주소를 찾을 때 쓴다.

    옛 읍·면을 함께 적었으면 그 읍·면이 옮겨 간 곳만 준다.
    """
    rows = _rows_of_former_sgg(asked, former_sido)
    return tuple(dict.fromkeys(Region(row.now.si, row.now.sgg, None, None) for row in rows))


def former_road_areas(asked: Region, *, former_sido: str | None = None) -> set[str]:
    """도로명 주소에 적은 옛 시군구나 옛 읍·면이 지금 속한 시군구 코드(5자리).

    일반구는 시로 묶는다. 옛 땅이 한 시의 여러 구에 걸쳐도 같은 시의 주소다.
    """
    if asked.emd is None:
        rows: Sequence[FormerDong] = _rows_of_former_sgg(asked, former_sido)
    else:
        rows = former_dongs(asked, former_sido=former_sido)
    return {
        f"{row.code[:4]}0" if " " in (row.now.sgg or "") else row.code[:5] for row in rows
    }


def _rows_of_former_sgg(asked: Region, former_sido: str | None) -> list[FormerDong]:
    if asked.sgg is None:
        return []
    rows = [
        row
        for row in _index().by_sgg.get(asked.sgg, ())
        if row.sgg_gone
        and (asked.si is None or row.old.si == asked.si)
        and within_former_sido(former_sido, row.old.sgg)
    ]
    if asked.emd is not None and asked.emd.endswith(_EUP_MYEON):
        rows = [row for row in rows if asked.emd in (row.old.emd, row.now.emd)]
    return rows


def is_same_legal_dong(asked: Region, answered: Region) -> bool:
    """두 이름이 같은 법정동인가. 어느 쪽이 옛 이름이어도 된다.

    면이 읍으로 바뀐 것은 옛 이름 표에 없어도 같은 곳으로 본다. 표에 없는 다른 새 이름은 잘못 적은
    것과 가를 수 없어 같게 보지 않는다.
    """
    asked_now = [asked, *(row.now for row in former_dongs(asked))]
    answered_now = [answered, *(row.now for row in former_dongs(answered))]
    return any(
        _is_same_area(a, b) and a.li == b.li and _is_same_emd(a.emd, b.emd)
        for a in asked_now
        for b in answered_now
    )


def is_same_road_area(asked: Region, answered: Region) -> bool:
    """도로명 주소의 두 구역이 같은 곳인가. ``emd``는 읍·면만 있고 동이면 None이다."""
    asked_now = [asked, *_road_areas(asked)]
    answered_now = [answered, *_road_areas(answered)]
    return any(
        _is_same_area(a, b) and (asked.emd is None or _is_same_emd(a.emd, b.emd))
        for a in asked_now
        for b in answered_now
    )


def _road_areas(region: Region) -> list[Region]:
    """옛 읍·면이나 옛 시군구가 지금 속한 구역들. 동으로 바뀐 읍·면은 ``emd``가 None이다."""
    if region.emd is None:
        return list(former_sgg_areas(region))
    return [
        row.now._replace(
            emd=row.now.emd if row.now.emd and row.now.emd.endswith(_EUP_MYEON) else None,
            li=None,
        )
        for row in former_dongs(region)
    ]


def _is_same_area(asked: Region, answered: Region) -> bool:
    return (asked.si is None or asked.si == answered.si) and (
        asked.sgg is None or is_same_sgg(asked.sgg, answered.sgg)
    )


def _is_same_emd(asked: str | None, answered: str | None) -> bool:
    if asked is None or answered is None:
        return asked == answered
    return asked == answered or (
        asked.endswith(_EUP_MYEON)
        and answered.endswith(_EUP_MYEON)
        and asked[:-1] == answered[:-1]
    )
