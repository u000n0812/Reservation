"""지구별방탈출 계열 예약 페이지 어댑터.

확인된 사용처:

- 지구별방탈출 ``/reservation?branch={지점}&theme=&date={YYYY-MM-DD}``
- play33 (동일 경로 구조)

**요청 전략.** ``theme`` 을 비우면 해당 지점의 **모든 테마**가 한 페이지에 나온다
(페이지의 테마 선택기에서 ``value=""`` 가 "전체"다). 그래서 날짜 하나당 지점 수만큼만
요청한다. 테마별로 따로 요청하면 요청량이 테마 배수로 늘어 30초 주기를 감당할 수 없다.

**DOM 구조** (2026-08 실측)::

    .res-item                      테마 하나
        h2                         테마명
        ul.res-times li
            div.res-times-btn > button
                label              "예약가능" / "예약불가"
                span               시각

테마 목록을 설정에 적어 두지 않는다. 카페가 테마를 추가·교체해도 페이지에서 그대로
읽히므로 설정이 낡아 조용히 놓치는 일이 없다.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date

from bs4 import BeautifulSoup, Tag

from escape_alert.adapters.base import RequestSpec
from escape_alert.domain import labels
from escape_alert.domain.models import Cafe, ParseResult, RawResponse, Slot, SlotKey

SITE_ID = "earthstar"

_DEFAULT_PATH = "/reservation"
_SLUG_STRIP = re.compile(r"[\s ]+")

#: 예약 화면의 뼈대. 테마가 0개여도 그날 운영을 안 하는 정상 상태일 수 있다.
_PAGE_MARKERS = ('select[name="theme"]', 'select[name="branch"]', ".res-item")


class EarthStarAdapter:
    site_id = SITE_ID

    def target_requests(self, cafe: Cafe, target_date: date) -> Sequence[RequestSpec]:
        path = cafe.option("reservation_path", _DEFAULT_PATH)
        base = str(cafe.base_url).rstrip("/")
        return tuple(
            RequestSpec(
                url=f"{base}{path}",
                # theme 를 비우면 지점의 전체 테마가 한 번에 온다.
                params=(("branch", branch), ("theme", ""), ("date", target_date.isoformat())),
                label=branch,
            )
            for branch in cafe.option_list("branches", ("",))
        )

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
            if not any(soup.select_one(m) is not None for m in _PAGE_MARKERS):
                recognized = False
            items = soup.select(".res-item")
            if not items:
                warnings.append(f"no theme section found for branch {branch}")
                continue

            for item in items:
                theme_name = _theme_name(item)
                if not theme_name:
                    warnings.append(f"theme without a name skipped on branch {branch}")
                    continue
                theme_id = f"{branch}:{_SLUG_STRIP.sub('-', theme_name)}"

                buttons = item.select(".res-times-btn > button")
                if not buttons:
                    warnings.append(f"no time buttons for theme {theme_name}")
                    continue

                for button in buttons:
                    label_node = button.select_one("label")
                    time_node = button.select_one("span")
                    raw_label = label_node.get_text(strip=True) if label_node else ""
                    start = labels.parse_time(time_node.get_text(strip=True) if time_node else "")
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
                        Slot(key=key, status=labels.map_status(raw_label), raw_label=raw_label)
                    )

        if not slots and not warnings:
            warnings.append("no slots parsed")
        return ParseResult(
            cafe_id=cafe.id,
            slots=tuple(slots),
            warnings=tuple(warnings),
            page_recognized=recognized,
        )


def _theme_name(item: Tag) -> str:
    heading = item.select_one("h2") or item.select_one("h3")
    return heading.get_text(" ", strip=True) if heading else ""
