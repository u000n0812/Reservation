"""``?go=rev.make`` 계열 레거시 PHP 예약 솔루션 어댑터.

이 솔루션은 국내 여러 방탈출 카페가 공유한다. 확인된 사용처:

- 둠이스케이프  ``/layout/res/home.php?go=rev.make&s_zizum={지점}&rev_days={날짜}``
- 룸엘이스케이프 ``/home.php?go=rev.make&themeSeq={테마}``
- 포인트나인 · 클레버타운 · 나비잠 · 황금열쇠 (동일 경로 구조)

그래서 이 어댑터 하나가 여러 카페를 담당한다. 경로·파라미터명·지점 목록은
카페별 ``options`` 로 주입한다.

**DOM 구조 (독립된 두 크롤러 구현에서 교차 확인)**::

    .theme_box
        h3.h3_theme            테마명
        .reserve_Time li a     회차. class="end" 면 마감, 없으면 예약가능
            span.time          시각 텍스트

배포본마다 ``.theme_box`` 로 감싸지 않고 ``h3`` 뒤 형제 노드에 회차를 두기도 해서,
1차로 ``.theme_box``, 실패하면 ``h3`` 기준 구획으로 폴백한다.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date

from bs4 import BeautifulSoup, Tag

from escape_alert.adapters.base import RequestSpec
from escape_alert.domain import labels
from escape_alert.domain.models import Cafe, ParseResult, RawResponse, Slot, SlotKey, SlotStatus

SITE_ID = "revmake"

_DEFAULT_PATH = "/layout/res/home.php"
_DEFAULT_BRANCH_PARAM = "s_zizum"
_DEFAULT_DATE_PARAM = "rev_days"
_SOLD_OUT_CLASS = "end"
_SLUG_STRIP = re.compile(r"[\s\u00a0]+")


class RevMakeAdapter:
    site_id = SITE_ID

    def target_requests(self, cafe: Cafe, target_date: date) -> Sequence[RequestSpec]:
        path = cafe.option("reservation_path", _DEFAULT_PATH)
        branch_param = cafe.option("branch_param", _DEFAULT_BRANCH_PARAM)
        date_param = cafe.option("date_param", _DEFAULT_DATE_PARAM)
        branches = cafe.option_list("branches", ("",))
        base = str(cafe.base_url).rstrip("/")

        specs: list[RequestSpec] = []
        for branch in branches:
            params: list[tuple[str, str]] = [("go", "rev.make")]
            if branch:
                params.append((branch_param, branch))
            params.append((date_param, target_date.isoformat()))
            specs.append(
                RequestSpec(url=f"{base}{path}", params=tuple(params), label=branch or "default")
            )
        return tuple(specs)

    def parse(self, cafe: Cafe, responses: Sequence[RawResponse], target_date: date) -> ParseResult:
        slots: list[Slot] = []
        warnings: list[str] = []
        seen: set[SlotKey] = set()

        for response in responses:
            branch = response.label or "default"
            if not response.ok:
                warnings.append(f"http {response.status_code} for branch {branch}")
                continue

            soup = BeautifulSoup(response.text, "lxml")
            sections = _theme_sections(soup)
            if not sections:
                warnings.append(f"no theme section found for branch {branch}")
                continue

            for theme_name, cells in sections:
                theme_id = _theme_id(branch, theme_name)
                for cell in cells:
                    start = labels.parse_time(_cell_time_text(cell))
                    if start is None:
                        warnings.append(f"unparsable time in {theme_name}")
                        continue
                    key = SlotKey(
                        cafe_id=cafe.id,
                        theme_id=theme_id,
                        date=target_date,
                        start_time=start,
                    )
                    if key in seen:
                        continue
                    seen.add(key)
                    slots.append(
                        Slot(
                            key=key,
                            status=_cell_status(cell),
                            raw_label=_cell_time_text(cell),
                        )
                    )

        if not slots and not warnings:
            warnings.append("no slots parsed")
        return ParseResult(cafe_id=cafe.id, slots=tuple(slots), warnings=tuple(warnings))


def _theme_sections(soup: BeautifulSoup) -> list[tuple[str, list[Tag]]]:
    """(테마명, 회차 <a> 목록) 목록. 두 가지 배포 구조를 모두 다룬다."""
    sections: list[tuple[str, list[Tag]]] = []

    boxes = soup.select(".theme_box")
    if boxes:
        for box in boxes:
            heading = box.select_one(".h3_theme") or box.select_one("h3")
            name = heading.get_text(strip=True) if heading else ""
            if not name:
                continue
            sections.append((_normalize_theme(name), box.select("li a")))
        if sections:
            return sections

    # 폴백: .theme_box 로 감싸지 않는 배포본. h3 하나가 테마 하나를 연다.
    for heading in soup.select("h3"):
        name = heading.get_text(strip=True)
        if not name:
            continue
        cells: list[Tag] = []
        for sibling in heading.parent.next_siblings if heading.parent else []:
            if not isinstance(sibling, Tag):
                continue
            # 다음 테마가 시작되면 멈춘다. 안 그러면 뒤 테마의 회차까지 빨아들인다.
            if sibling.find("h3") is not None or sibling.name == "h3":
                break
            cells.extend(sibling.select("li a"))
        if cells:
            sections.append((_normalize_theme(name), cells))
    return sections


def _cell_status(cell: Tag) -> SlotStatus:
    raw_classes = cell.get("class")
    classes: list[str]
    if isinstance(raw_classes, str):
        classes = raw_classes.split()
    elif isinstance(raw_classes, list):
        classes = [str(c) for c in raw_classes]
    else:
        classes = []
    if _SOLD_OUT_CLASS in classes:
        return SlotStatus.SOLD_OUT
    # class 로 판정되지 않으면 텍스트 라벨로 한 번 더 확인한다.
    text = cell.get_text(" ", strip=True)
    status = labels.map_status(text)
    return SlotStatus.AVAILABLE if status is SlotStatus.UNKNOWN else status


def _cell_time_text(cell: Tag) -> str:
    node = cell.select_one("span.time") or cell.select_one(".time")
    return node.get_text(strip=True) if node else cell.get_text(" ", strip=True)


def _normalize_theme(raw: str) -> str:
    """괄호 주석을 떼어 테마명을 안정화한다(크롤러 관행과 동일)."""
    return _SLUG_STRIP.sub(" ", re.sub(r"\(.*?\)", "", raw)).strip()


def _theme_id(branch: str, theme_name: str) -> str:
    """지점이 다르면 테마명이 같아도 다른 슬롯이다."""
    return f"{branch}:{_SLUG_STRIP.sub('-', theme_name)}"
