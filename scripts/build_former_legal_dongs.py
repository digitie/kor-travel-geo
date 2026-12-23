"""폐지된 법정동 이름을 지금 법정동에 잇는 표를 만든다.

    python scripts/build_former_legal_dongs.py --abolished 폐지.zip --current 현존.zip \\
        --as-of 2026-12-23

입력은 행정표준코드관리시스템의 "법정동코드 조회자료"다. 받는 방법과 갱신 절차는
``docs/former-legal-dongs.md``에 있다. 결과는 ``src/kortravelgeo/resources`` 아래에 쓴다.

원자료에는 옛 코드가 어느 새 코드로 바뀌었는지가 없다. 폐지된 날에 생긴 코드 가운데 이름이 같은
것을 잇는다. 이을 곳을 정하지 못한 이름은 표에 넣지 않는다.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple
from xml.etree import ElementTree

from kortravelgeo.core.normalize import current_sido

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

TARGET = Path(__file__).resolve().parents[1] / "src/kortravelgeo/resources/former_legal_dongs.tsv"
SOURCE = "행정표준코드관리시스템(https://www.code.go.kr) 법정동코드 조회자료"
COLUMNS = "옛시도\t옛시군구\t옛읍면동\t옛리\t법정동코드\t시도\t시군구\t읍면동\t리\t시군구폐지"
# 이보다 먼저 폐지된 코드는 1988년에 한꺼번에 등록된 것이 많아 날짜로 이을 수 없다.
_SINCE = "19950101"
# 폐지일과 새 코드의 생성일은 며칠 어긋날 수 있다(웅상읍 폐지 4월 1일, 용당동 생성 4월 2일).
_DAYS = 3
_XLSX = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class Place(NamedTuple):
    """행정구역 이름. 시도는 지금 이름이다."""

    si: str
    sgg: str
    emd: str
    li: str

    @property
    def last(self) -> str:
        return self.li or self.emd


@dataclass(frozen=True, slots=True)
class LegalDong:
    code: str
    name: str
    created: str
    # 폐지된 코드 171건은 폐지일이 비어 있어 폐지 여부를 따로 둔다.
    abolished: str
    in_use: bool

    @property
    def place(self) -> Place:
        si, *rest = self.name.split()
        li = rest.pop() if self.code[8:] != "00" else ""
        emd = rest.pop() if rest and self.code[5:8] != "000" else ""
        sgg = " ".join(rest)
        return Place(current_sido(si, sgg) or si, sgg, emd, li)


class _Link(NamedTuple):
    """옛 코드가 새 코드와 얼마나 가까운가. 작을수록 가깝다."""

    # 0: 같은 시군구·읍면, 1: 같은 시군구, 2: 시군구만 바뀜, 3: 시군구와 읍면이 바뀜
    tier: int
    renamed: bool
    code: str


def read_codes(path: Path, *, in_use: bool) -> list[LegalDong]:
    """조회자료 ZIP 안의 xlsx를 읽는다. 셀은 모두 문자열이다."""
    with zipfile.ZipFile(path) as outer:
        book = outer.read(outer.namelist()[0])
    with zipfile.ZipFile(io.BytesIO(book)) as xlsx:
        shared = [
            "".join(node.itertext())
            for node in ElementTree.fromstring(xlsx.read("xl/sharedStrings.xml"))
        ] if "xl/sharedStrings.xml" in xlsx.namelist() else []
        sheet = ElementTree.fromstring(xlsx.read("xl/worksheets/sheet1.xml"))
    rows: list[list[str]] = []
    for row in sheet.iter(f"{_XLSX}row"):
        cells = []
        for cell in row.iter(f"{_XLSX}c"):
            value = "".join(cell.itertext())
            cells.append(shared[int(value)] if cell.get("t") == "s" else value)
        rows.append(cells)
    header, *body = rows
    index = {name.replace(" ", ""): i for i, name in enumerate(header)}
    code, name, created, abolished = (
        next(i for title, i in index.items() if title.startswith(prefix))
        for prefix in ("법정동코드", "법정동명", "생성일", "폐지일")
    )

    def day(value: str) -> str:
        return "".join(ch for ch in value if ch.isdigit())

    return [
        LegalDong(
            row[code],
            " ".join(row[name].split()),
            day(row[created]),
            day(row[abolished]),
            in_use,
        )
        for row in body
    ]


def _days_near(day: str) -> Iterator[str]:
    base = dt.date(int(day[:4]), int(day[4:6]), int(day[6:]))
    for offset in range(-_DAYS, _DAYS + 1):
        yield (base + dt.timedelta(days=offset)).strftime("%Y%m%d")


def _city(place: Place) -> str:
    """시군구의 첫 낱말에서 시·군을 뗀 것. 원주군과 원주시를 같은 곳으로 본다."""
    return place.sgg.split(" ")[0][:-1]


def _same_name(old: Place, new: Place) -> bool:
    """이름이 같은가. 면 → 읍, 리 → 동, 동 → 리로 바뀐 것은 앞부분만 본다."""
    if old.last == new.last:
        return bool(old.li) == bool(new.li)
    if old.last[:-1] != new.last[:-1]:
        return False
    return (old.last[-1] in "읍면리" and new.last[-1] in "읍면동") or (
        not old.li and old.last[-1] == "동" and bool(new.li)
    )


class _Linker:
    def __init__(self, codes: Iterable[LegalDong]) -> None:
        self.codes = {row.code: row for row in codes}
        self.places = {
            code: row.place for code, row in self.codes.items() if code[5:] != "00000"
        }
        self.created: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.by_city: dict[tuple[str, str, str], list[str]] = defaultdict(list)
        for code, place in self.places.items():
            row = self.codes[code]
            self.by_city[place.si, _city(place), place.last[:-1]].append(code)
            # 등록하자마자 폐지한 코드는 잘못 등록한 것이다.
            if row.created and not (row.abolished and row.abolished <= row.created):
                self.created[row.created, place.last[:-1]].append(code)

    def _is(self, code: str, field: str, day: str) -> bool:
        row = self.codes.get(code)
        return row is not None and bool(day) and getattr(row, field) == day

    def _tier(self, old: str, new: str) -> int | None:
        a, b = self.places[old], self.places[new]
        if not _same_name(a, b):
            return None
        same_emd = bool(a.li) and a.emd[:-1] == b.emd[:-1]
        if (
            (a.si == b.si and a.sgg == b.sgg)
            or old[:5] == new[:5]
            or (a.si == b.si and bool(a.sgg) and b.sgg.startswith(a.sgg + " "))
        ):
            return 0 if same_emd else 1
        abolished, created = self.codes[old].abolished, self.codes[new].created
        sgg_ended = self._is(old[:5] + "00000", "abolished", abolished)
        emd_ended = bool(a.li) and self._is(old[:8] + "00", "abolished", abolished)
        sgg_began = self._is(new[:5] + "00000", "created", created) or self._is(
            new[:2] + "00000000", "created", created
        )
        same_city = a.si == b.si and a.sgg.split(" ")[0] == b.sgg.split(" ")[0]
        if not (same_city or sgg_ended or emd_ended or sgg_began):
            return None
        # 시군구가 남아 있는데 다른 시도로 옮겼다면 새로 생긴 곳의 같은 읍면이거나, 읍면이 함께
        # 없어졌어야 한다(공주시 의당면 → 세종시). 이름만 같은 먼 곳을 잇지 않는다.
        if a.si != b.si and not sgg_ended and a.emd != b.emd and not (emd_ended and sgg_began):
            return None
        return 2 if same_emd else 3

    def _on_the_day(self, old: str) -> list[_Link]:
        """폐지된 날 무렵에 생긴 같은 이름의 코드 가운데 가장 가까운 것."""
        stem = self.places[old].last[:-1]
        links = [
            _Link(tier, self.places[old].last != self.places[new].last, new)
            for day in _days_near(self.codes[old].abolished)
            for new in self.created.get((day, stem), ())
            if new != old and (tier := self._tier(old, new)) is not None
        ]
        nearest = min((link[:2] for link in links), default=None)
        return [link for link in links if link[:2] == nearest]

    def _later_in_city(self, old: str) -> list[_Link]:
        """생성일이 비었거나 어긋난 코드. 같은 시군구에서 읍면과 이름이 같고 더 오래 남은 것."""
        a, abolished = self.places[old], self.codes[old].abolished
        found = [
            code
            for code in self.by_city[a.si, _city(a), a.last[:-1]]
            if code != old
            and self.places[code].last == a.last
            and bool(self.places[code].li) == bool(a.li)
            and self.places[code].emd[:-1] == a.emd[:-1]
            and self._until(code) > abolished
        ]
        first = min((self._until(code) for code in found), default=None)
        return [
            _Link(0 if a.li else 1, False, code)
            for code in found
            if self._until(code) == first
        ]

    def _until(self, code: str) -> str:
        row = self.codes[code]
        return "9" if row.in_use else row.abolished

    def successors(self) -> dict[str, set[str]]:
        """옛 코드 → 바로 다음 코드. 정하지 못하면 여러 개이거나 없다."""
        on_the_day: dict[str, list[_Link]] = {}
        later: dict[str, list[_Link]] = {}
        for code in self.places:
            row = self.codes[code]
            if row.in_use:
                continue
            if row.abolished >= _SINCE and (links := self._on_the_day(code)):
                on_the_day[code] = links
            elif links := self._later_in_city(code):
                later[code] = links
        # 새 코드 하나를 여러 옛 코드가 가리키면 더 가까운 쪽만 남긴다. 같은 날 폐지된 인천
        # 동구 금곡동이 서구 금곡동의 새 코드(검단구)로도 이어지지 않게 한다.
        claimed: dict[str, int] = {}
        for links in on_the_day.values():
            for link in links:
                claimed[link.code] = min(claimed.get(link.code, link.tier), link.tier)
        result: dict[str, set[str]] = {}
        for code, links in on_the_day.items():
            if kept := {link.code for link in links if link.tier == claimed[link.code]}:
                result[code] = kept
        result.update({code: {link.code for link in links} for code, links in later.items()})
        return self._by_siblings(result)

    def _by_siblings(self, result: dict[str, set[str]]) -> dict[str, set[str]]:
        """여럿이면 같은 구역의 다른 동이 옮겨 간 쪽만 남긴다."""

        def parent(code: str) -> str:
            return code[:8] if code[8:] != "00" else code[:5]

        moved: dict[str, Counter[str]] = defaultdict(Counter)
        for old, news in result.items():
            if len(news) == 1:
                moved[parent(old)][parent(next(iter(news)))] += 1
        return {
            old: ({new for new in news if moved[parent(old)][parent(new)]} or news)
            if len(news) > 1
            else news
            for old, news in result.items()
        }


def link_former_names(codes: Iterable[LegalDong]) -> dict[Place, tuple[str, ...]]:
    """지금은 없는 동·리 이름 → 지금 법정동코드. 시도 이름만 바뀐 것은 넣지 않는다."""
    linker = _Linker(codes)
    successors = linker.successors()
    current = {code for code in linker.places if linker.codes[code].in_use}

    def living(code: str, seen: frozenset[str] = frozenset()) -> set[str]:
        if code in current:
            return {code}
        if code in seen:
            return set()
        return {
            end for new in successors.get(code, ()) for end in living(new, seen | {code})
        }

    names_in_use = {linker.places[code] for code in current}
    table: dict[Place, set[str]] = defaultdict(set)
    for code in successors:
        place = linker.places[code]
        # 읍·면만 적은 이름은 그 안의 리로 찾는다.
        if place in names_in_use or (not place.li and place.emd[-1] in "읍면"):
            continue
        table[place] |= living(code)
    return {place: tuple(sorted(ends)) for place, ends in sorted(table.items()) if ends}


def render(
    table: dict[Place, tuple[str, ...]], codes: Iterable[LegalDong], notes: Iterable[str]
) -> str:
    current = {row.code: row.place for row in codes if row.in_use and row.code[5:] != "00000"}
    lines = [f"# {note}" for note in notes]
    lines.append(COLUMNS)
    # 도로명 주소에는 동이 없어 옛 시군구만으로 새 시군구를 찾는다. 청주시 상당구처럼 일부 동만
    # 옮겨 간 곳은 그렇게 찾으면 안 되므로, 이름이 아예 없어진 시군구인지 함께 적는다. 구가 생긴
    # 시("창원시")는 지금도 있는 이름이다. 옛 땅보다 넓을 수 있어 모든 구에서 찾아야 한다.
    sgg_in_use = {(place.si, place.sgg) for place in current.values()}
    sgg_in_use |= {(si, sgg.split(" ")[0]) for si, sgg in sgg_in_use}
    lines += [
        "\t".join((*place, code, *current[code], "" if place[:2] in sgg_in_use else "Y"))
        for place, ends in table.items()
        for code in ends
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abolished", type=Path, required=True, help="폐지 코드 조회자료 ZIP")
    parser.add_argument("--current", type=Path, required=True, help="현존 코드 조회자료 ZIP")
    parser.add_argument("--as-of", required=True, help="자료를 받은 날(YYYY-MM-DD)")
    parser.add_argument("--output", type=Path, default=TARGET)
    args = parser.parse_args()

    abolished = read_codes(args.abolished, in_use=False)
    current = read_codes(args.current, in_use=True)
    codes = [*abolished, *current]
    notes = [
        "생성 파일 - 손으로 고치지 않는다. scripts/build_former_legal_dongs.py가 만든다.",
        f"출처: {SOURCE}",
        f"기준일: {args.as_of}",
        f"폐지 {len(abolished)}건 SHA-256: {_sha256(args.abolished)}",
        f"현존 {len(current)}건 SHA-256: {_sha256(args.current)}",
    ]
    table = link_former_names(codes)
    args.output.write_text(render(table, codes, notes), encoding="utf-8", newline="\n")
    several = sum(len(ends) > 1 for ends in table.values())
    print(f"옛 이름 {len(table)}개(여러 곳 {several}개) → {args.output}")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    main()
