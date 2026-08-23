"""설정만으로 새 카페를 붙이는 선언형 어댑터.

새 방탈출 카페를 추가할 때 **파이썬 코드를 쓰지 않아도 되게** 하는 것이 목적이다.
``cafes.yaml`` 에 요청 파라미터와 CSS 셀렉터를 적으면 그대로 동작한다.

예시::

    - id: somecafe
      name: 어떤방탈출
      region: gangnam
      base_url: "https://example.com/"
      adapter_id: declarative
      options:
        reservation_path: /reservation
        params: ["date={date}", "branch={branch}"]
        branches: ["1", "2"]
        theme_selector: ".theme-box"
        theme_name_selector: "h3"
        slot_selector: ".times li"
        time_selector: ".time"
        status_selector: ".label"
        sold_out_class: "end"

``{date}`` 와 ``{branch}`` 는 요청마다 치환된다. 날짜 표기가 다르면 ``date_format`` 으로
바꾼다(기본 ``%Y-%m-%d``).

상태 판정 순서는 손으로 쓴 어댑터와 같다.

1. ``status_selector`` 로 잡은 **텍스트 라벨** ("예약가능" / "마감" …)
2. ``sold_out_class`` / ``available_class`` 클래스
3. 회차 전체 텍스트
4. 그래도 모르면 ``UNKNOWN`` — 알림 근거가 되지 않으므로 오탐이 없다

셀렉터가 안 맞으면 예외 대신 **경고를 담은 빈 결과**를 돌려준다.
그래야 Stage 3 의 diff 가드가 "수집 실패" 로 처리하고 알림을 내보내지 않는다.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date

from bs4 import BeautifulSoup, Tag
from pydantic import HttpUrl

from escape_alert.adapters.base import RequestSpec
from escape_alert.domain import labels
from escape_alert.domain.models import Cafe, ParseResult, RawResponse, Slot, SlotKey, SlotStatus

SITE_ID = "declarative"

#: 이 어댑터를 쓰려면 반드시 있어야 하는 옵션.
REQUIRED_OPTIONS = ("theme_selector", "slot_selector")

_SLUG_STRIP = re.compile("[\\s\\u00a0]+")
_DEFAULT_DATE_FORMAT = "%Y-%m-%d"


class DeclarativeAdapter:
    site_id = SITE_ID

    def validate(self, cafe: Cafe) -> list[str]:
        """설정에서 빠진 필수 옵션을 알려 준다. 문제가 없으면 빈 목록."""
        return [
            f"{cafe.id}: option {name!r} is required by the declarative adapter"
            for name in REQUIRED_OPTIONS
            if not cafe.option(name)
        ]

    def target_requests(self, cafe: Cafe, target_date: date) -> Sequence[RequestSpec]:
        base = str(cafe.base_url).rstrip("/")
        path = cafe.option("reservation_path", "/")
        templates = cafe.option_list("params", ())
        date_text = target_date.strftime(cafe.option("date_format", _DEFAULT_DATE_FORMAT))
        requires_js = cafe.option("requires_js") == "true"

        return tuple(
            RequestSpec(
                url=f"{base}{path}",
                params=tuple(_render_params(templates, date=date_text, branch=branch)),
                requires_js=requires_js,
                label=branch or "default",
            )
            for branch in cafe.option_list("branches", ("",))
        )

    def parse(self, cafe: Cafe, responses: Sequence[RawResponse], target_date: date) -> ParseResult:
        problems = self.validate(cafe)
        if problems:
            return ParseResult(cafe_id=cafe.id, warnings=tuple(problems))

        theme_selector = cafe.option("theme_selector")
        name_selector = cafe.option("theme_name_selector", "h1, h2, h3, h4")
        slot_selector = cafe.option("slot_selector")
        time_selector = cafe.option("time_selector")
        status_selector = cafe.option("status_selector")
        sold_out_class = cafe.option("sold_out_class")
        available_class = cafe.option("available_class")

        slots: list[Slot] = []
        warnings: list[str] = []
        seen: set[SlotKey] = set()

        for response in responses:
            branch = response.label or "default"
            if not response.ok:
                warnings.append(f"http {response.status_code} for branch {branch}")
                continue

            soup = BeautifulSoup(response.text, "lxml")
            blocks = soup.select(theme_selector)
            if not blocks:
                warnings.append(f"theme_selector {theme_selector!r} matched nothing on {branch}")
                continue

            for block in blocks:
                heading = block.select_one(name_selector)
                theme_name = _normalize(heading.get_text(" ", strip=True)) if heading else ""
                if not theme_name:
                    warnings.append(f"theme without a name skipped on branch {branch}")
                    continue
                theme_id = f"{branch}:{_SLUG_STRIP.sub('-', theme_name)}"

                cells = block.select(slot_selector)
                if not cells:
                    warnings.append(f"no slots for theme {theme_name}")
                    continue

                class_driven = bool(sold_out_class) and any(
                    sold_out_class in _cell_classes(c) for c in cells
                )
                for cell in cells:
                    raw_label = _text(cell, status_selector)
                    start = labels.parse_time(_time_text(cell, time_selector, raw_label))
                    if start is None:
                        warnings.append(f"unparsable time in theme {theme_name}")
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
                            status=_status(
                                cell,
                                raw_label,
                                sold_out_class=sold_out_class,
                                available_class=available_class,
                                class_driven=class_driven,
                            ),
                            raw_label=raw_label,
                            booking_url=_booking_url(cell, response.url),
                        )
                    )

        if not slots and not warnings:
            warnings.append("no slots parsed")
        return ParseResult(cafe_id=cafe.id, slots=tuple(slots), warnings=tuple(warnings))


def _render_params(templates: Sequence[str], *, date: str, branch: str) -> list[tuple[str, str]]:
    params: list[tuple[str, str]] = []
    for template in templates:
        key, _, value = template.partition("=")
        rendered = value.replace("{date}", date).replace("{branch}", branch)
        params.append((key.strip(), rendered.strip()))
    return params


def _text(cell: Tag, selector: str) -> str:
    if not selector:
        return ""
    node = cell.select_one(selector)
    return node.get_text(" ", strip=True) if node else ""


def _time_text(cell: Tag, selector: str, status_text: str) -> str:
    found = _text(cell, selector)
    if found:
        return found
    # 상태 문구를 시각으로 오인하지 않도록 라벨은 떼고 본다.
    # 빈 문자열로 replace 하면 글자 사이마다 공백이 끼어 시각 파싱이 깨진다.
    text = cell.get_text(" ", strip=True)
    return (text.replace(status_text, " ") if status_text else text).strip()


def _cell_classes(cell: Tag) -> set[str]:
    found: set[str] = set()
    for tag in (cell, cell.select_one("a")):
        if tag is None:
            continue
        raw = tag.get("class")
        if isinstance(raw, str):
            found |= set(raw.split())
        elif isinstance(raw, list):
            found |= {str(c) for c in raw}
    return found


def _status(
    cell: Tag,
    raw_label: str,
    *,
    sold_out_class: str,
    available_class: str,
    class_driven: bool,
) -> SlotStatus:
    status = labels.map_status(raw_label)
    if status is not SlotStatus.UNKNOWN:
        return status

    classes = _cell_classes(cell)
    if sold_out_class and sold_out_class in classes:
        return SlotStatus.SOLD_OUT
    if available_class and available_class in classes:
        return SlotStatus.AVAILABLE

    status = labels.map_status(cell.get_text(" ", strip=True))
    if status is not SlotStatus.UNKNOWN:
        return status
    return SlotStatus.AVAILABLE if class_driven else SlotStatus.UNKNOWN


def _booking_url(cell: Tag, page_url: str) -> HttpUrl | None:
    from urllib.parse import urljoin

    anchor = cell.select_one("a[href]")
    if anchor is None:
        return None
    href = anchor.get("href")
    if not isinstance(href, str) or not href.strip():
        return None
    resolved = urljoin(page_url, href.strip())
    return HttpUrl(resolved) if resolved.startswith(("http://", "https://")) else None


def _normalize(raw: str) -> str:
    return _SLUG_STRIP.sub(" ", re.sub(r"\(.*?\)", "", raw)).strip()
