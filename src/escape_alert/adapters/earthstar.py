"""지구별방탈출 계열 예약 페이지 어댑터.

확인된 사용처:

- 지구별방탈출 ``/reservation?branch={지점}&theme={테마}&date={YYYY-MM-DD}``
- play33 (동일 경로 구조)

**DOM 구조**::

    div.res-times-btn > button
        label   상태 라벨 ("예약가능" 등)
        span    시각 텍스트

이 페이지는 **테마를 요청 파라미터로 지정**하고 응답에는 테마명이 없다.
그래서 테마 목록을 ``cafes.yaml`` 의 ``themes`` 로 알고 있어야 하고,
어떤 응답이 어떤 테마인지는 ``RequestSpec.label`` 로 전달한다.

수집기 계약: ``RequestSpec.label`` 을 ``RawResponse.label`` 에 그대로 실어 준다.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from bs4 import BeautifulSoup

from escape_alert.adapters.base import RequestSpec
from escape_alert.domain import labels
from escape_alert.domain.models import Cafe, ParseResult, RawResponse, Slot, SlotKey

SITE_ID = "earthstar"

_DEFAULT_PATH = "/reservation"
_LABEL_SEP = "/"


class EarthStarAdapter:
    site_id = SITE_ID

    def target_requests(self, cafe: Cafe, target_date: date) -> Sequence[RequestSpec]:
        path = cafe.option("reservation_path", _DEFAULT_PATH)
        base = str(cafe.base_url).rstrip("/")

        specs: list[RequestSpec] = []
        for branch in cafe.option_list("branches", ("",)):
            for theme in cafe.themes_for_branch(branch):
                specs.append(
                    RequestSpec(
                        url=f"{base}{path}",
                        params=(
                            ("branch", branch),
                            ("theme", theme.id),
                            ("date", target_date.isoformat()),
                        ),
                        label=f"{branch}{_LABEL_SEP}{theme.id}",
                    )
                )
        return tuple(specs)

    def parse(self, cafe: Cafe, responses: Sequence[RawResponse], target_date: date) -> ParseResult:
        slots: list[Slot] = []
        warnings: list[str] = []
        seen: set[SlotKey] = set()

        for response in responses:
            theme_id = _theme_id_from_label(response.label)
            if not theme_id:
                warnings.append(f"response without theme label: {response.url}")
                continue
            if not response.ok:
                warnings.append(f"http {response.status_code} for theme {theme_id}")
                continue

            soup = BeautifulSoup(response.text, "lxml")
            buttons = soup.select("div.res-times-btn > button")
            if not buttons:
                warnings.append(f"no time buttons for theme {theme_id}")
                continue

            for button in buttons:
                label_node = button.select_one("label")
                time_node = button.select_one("span")
                raw_label = label_node.get_text(strip=True) if label_node else ""
                start = labels.parse_time(time_node.get_text(strip=True) if time_node else "")
                if start is None:
                    warnings.append(f"unparsable time in theme {theme_id}")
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
        return ParseResult(cafe_id=cafe.id, slots=tuple(slots), warnings=tuple(warnings))


def _theme_id_from_label(label: str) -> str:
    """``"{branch}/{themeId}"`` 에서 지점을 포함한 테마 식별자를 만든다."""
    if not label:
        return ""
    branch, _, theme = label.partition(_LABEL_SEP)
    if not theme:
        return branch
    return f"{branch}:{theme}"
