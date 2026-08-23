"""``?go=rev.make`` 계열 PHP 예약 솔루션 어댑터.

이 솔루션은 국내 여러 방탈출 카페가 공유한다. 확인된 사용처:

- 둠이스케이프  ``/layout/res/home.php?go=rev.make&s_zizum={지점}&rev_days={날짜}``
- 룸엘이스케이프 ``/home.php?go=rev.make&themeSeq={테마}``
- 포인트나인 · 클레버타운 · 나비잠 · 황금열쇠 (동일 경로 구조)

그래서 이 어댑터 하나가 여러 카페를 담당한다. 경로·파라미터명·지점 목록은
카페별 ``options`` 로 주입한다.

**DOM 구조.** 같은 솔루션이라도 배포 시점에 따라 마크업이 다르다. 실측 기준:

``info_box`` 레이아웃 — 둠이스케이프 (2026-08 실측)::

    div.info_box
        .tit .name             테마명
        .time li               회차
            span.num           시각
            span.txt           "예약가능" / "예약마감"
            a[href]            예약 가능할 때만 링크가 붙는다

``theme_box`` 레이아웃 — 2024년경 포인트나인·황금열쇠 구현에서 확인::

    .theme_box
        h3.h3_theme            테마명
        .reserve_Time li a     회차. class="end" 면 마감
            span.time          시각

레이아웃을 순서대로 시도하고, 둘 다 안 맞으면 ``h3`` 기준 구획으로 폴백한다.
상태 판정은 **텍스트 라벨을 최우선**으로 본다. 클래스명은 배포마다 바뀌지만
"예약가능/예약마감" 문구는 사용자에게 보이는 값이라 훨씬 안정적이다.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag
from pydantic import HttpUrl

from escape_alert.adapters.base import RequestSpec
from escape_alert.domain import labels
from escape_alert.domain.models import Cafe, ParseResult, RawResponse, Slot, SlotKey, SlotStatus

SITE_ID = "revmake"

_DEFAULT_PATH = "/layout/res/home.php"
_DEFAULT_BRANCH_PARAM = "s_zizum"
_DEFAULT_DATE_PARAM = "rev_days"
_SOLD_OUT_CLASS = "end"
_AVAILABLE_CLASS = "on"
_SLUG_STRIP = re.compile(r"[\s\u00a0]+")

#: 이 중 하나라도 있으면 "예약 화면은 제대로 받았다"고 본다.
#: 테마가 0개여도 그날 운영을 안 하는 정상적인 상태일 수 있다.
_PAGE_MARKERS = ('form[name="register"]', 'input[name="rev_days"]', ".resv_wrap", ".rev_wrap")


@dataclass(frozen=True)
class _Layout:
    """한 배포본의 마크업 규칙."""

    name: str
    theme: str
    theme_name: str
    slot: str


_LAYOUTS: tuple[_Layout, ...] = (
    _Layout("info_box", "div.info_box", ".tit .name", ".time li"),
    _Layout("theme_box", ".theme_box", ".h3_theme, h3", ".reserve_Time li, li"),
)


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
                RequestSpec(
                    url=f"{base}{path}",
                    params=tuple(params),
                    requires_js=cafe.option("requires_js") == "true",
                    label=branch or "default",
                )
            )
        return tuple(specs)

    def parse(self, cafe: Cafe, responses: Sequence[RawResponse], target_date: date) -> ParseResult:
        slots: list[Slot] = []
        warnings: list[str] = []
        seen: set[SlotKey] = set()
        recognized = bool(responses)

        for response in responses:
            branch = response.label or "default"
            if not response.ok:
                warnings.append(f"http {response.status_code} for branch {branch}")
                continue

            soup = BeautifulSoup(response.text, "lxml")
            if not _page_recognized(soup):
                recognized = False
            sections = _theme_sections(soup)
            if not sections:
                warnings.append(f"no theme section found for branch {branch}")
                continue

            for theme_name, cells in sections:
                theme_id = _theme_id(branch, theme_name)
                # 이 구획이 클래스(.end)로 마감을 표시하는지 먼저 본다.
                # 그런 배포본에서는 클래스가 없는 회차가 곧 예약가능이다.
                class_driven = any(_SOLD_OUT_CLASS in _cell_classes(c) for c in cells)
                for cell in cells:
                    start = labels.parse_time(_cell_time_text(cell))
                    if start is None:
                        warnings.append(f"unparsable time in {theme_name}")
                        continue
                    key = SlotKey(
                        cafe_id=cafe.id, theme_id=theme_id, date=target_date, start_time=start
                    )
                    if key in seen:
                        continue
                    seen.add(key)
                    slots.append(
                        Slot(
                            key=key,
                            status=_cell_status(cell, class_driven=class_driven),
                            raw_label=_cell_status_text(cell) or _cell_time_text(cell),
                            booking_url=_booking_url(cell, response.url),
                        )
                    )

        if not slots and not warnings:
            warnings.append("no slots parsed")
        return ParseResult(
            cafe_id=cafe.id,
            slots=tuple(slots),
            warnings=tuple(warnings),
            page_recognized=recognized,
        )


def _page_recognized(soup: BeautifulSoup) -> bool:
    """예약 화면의 뼈대가 보이는지. 테마가 없어도 그날 운영을 안 하는 것일 수 있다."""
    return any(soup.select_one(marker) is not None for marker in _PAGE_MARKERS)


def _theme_sections(soup: BeautifulSoup) -> list[tuple[str, list[Tag]]]:
    """(테마명, 회차 노드 목록). 알려진 레이아웃을 순서대로 시도한다."""
    for layout in _LAYOUTS:
        sections: list[tuple[str, list[Tag]]] = []
        for block in soup.select(layout.theme):
            heading = block.select_one(layout.theme_name)
            name = heading.get_text(strip=True) if heading else ""
            cells = block.select(layout.slot)
            if name and cells:
                sections.append((_normalize_theme(name), cells))
        if sections:
            return sections
    return _h3_sections(soup)


def _h3_sections(soup: BeautifulSoup) -> list[tuple[str, list[Tag]]]:
    """폴백: 테마를 감싸는 컨테이너 없이 ``h3`` 로만 구획된 배포본."""
    sections: list[tuple[str, list[Tag]]] = []
    for heading in soup.select("h3"):
        name = heading.get_text(strip=True)
        if not name or heading.parent is None:
            continue
        cells: list[Tag] = []
        for sibling in heading.parent.next_siblings:
            if not isinstance(sibling, Tag):
                continue
            # 다음 테마가 시작되면 멈춘다. 안 그러면 뒤 테마의 회차까지 빨아들인다.
            if sibling.name == "h3" or sibling.find("h3") is not None:
                break
            cells.extend(sibling.select("li"))
        if cells:
            sections.append((_normalize_theme(name), cells))
    return sections


def _cell_status_text(cell: Tag) -> str:
    node = cell.select_one("span.txt")
    return node.get_text(strip=True) if node else ""


def _cell_classes(cell: Tag) -> set[str]:
    return _classes(cell) | _classes(cell.select_one("a"))


def _cell_status(cell: Tag, *, class_driven: bool) -> SlotStatus:
    """텍스트 라벨 > 클래스 > 전체 텍스트 순으로 판정한다.

    클래스명은 배포마다 바뀌지만 화면에 보이는 "예약가능/예약마감" 문구는 안정적이라
    라벨을 최우선으로 본다. ``class_driven`` 은 이 구획이 ``.end`` 로 마감을 표시하는
    배포본이라는 뜻이며, 그때만 "클래스 없음 = 예약가능"으로 읽는다.
    판정 근거가 없으면 UNKNOWN 이다. UNKNOWN 은 알림 근거가 되지 않으므로 오탐이 없다.
    """
    status = labels.map_status(_cell_status_text(cell))
    if status is not SlotStatus.UNKNOWN:
        return status

    classes = _cell_classes(cell)
    if _SOLD_OUT_CLASS in classes:
        return SlotStatus.SOLD_OUT
    if _AVAILABLE_CLASS in classes:
        return SlotStatus.AVAILABLE

    status = labels.map_status(cell.get_text(" ", strip=True))
    if status is not SlotStatus.UNKNOWN:
        return status
    return SlotStatus.AVAILABLE if class_driven else SlotStatus.UNKNOWN


def _classes(tag: Tag | None) -> set[str]:
    if tag is None:
        return set()
    raw = tag.get("class")
    if isinstance(raw, str):
        return set(raw.split())
    if isinstance(raw, list):
        return {str(c) for c in raw}
    return set()


def _cell_time_text(cell: Tag) -> str:
    node = cell.select_one("span.num") or cell.select_one("span.time") or cell.select_one(".time")
    if node is not None:
        return node.get_text(strip=True)
    # 상태 문구를 시각으로 오인하지 않도록 라벨은 떼고 본다.
    # 빈 문자열로 replace 하면 글자 사이마다 공백이 끼어 시각 파싱이 통째로 깨진다.
    text = cell.get_text(" ", strip=True)
    status_text = _cell_status_text(cell)
    return (text.replace(status_text, " ") if status_text else text).strip()


def _booking_url(cell: Tag, page_url: str) -> HttpUrl | None:
    anchor = cell.select_one("a[href]")
    if anchor is None:
        return None
    href = anchor.get("href")
    if not isinstance(href, str) or not href.strip():
        return None
    resolved = urljoin(page_url, href.strip())
    # javascript:; · # 같은 앵커는 예약 링크가 아니다. 그대로 두면 모델 검증에서 터진다.
    return HttpUrl(resolved) if resolved.startswith(("http://", "https://")) else None


def _normalize_theme(raw: str) -> str:
    """괄호 주석을 떼어 테마명을 안정화한다(크롤러 관행과 동일)."""
    return _SLUG_STRIP.sub(" ", re.sub(r"\(.*?\)", "", raw)).strip()


def _theme_id(branch: str, theme_name: str) -> str:
    """지점이 다르면 테마명이 같아도 다른 슬롯이다."""
    return f"{branch}:{_SLUG_STRIP.sub('-', theme_name)}"
