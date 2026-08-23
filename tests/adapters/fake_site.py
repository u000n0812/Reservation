"""테스트 전용 사이트 어댑터(테스트 더블).

실제 카페가 아니다. `SiteAdapter` 계약과 계약 테스트 스위트 자체를 검증하기 위한
최소 구현이며, 실제 세 카페 파서가 따라야 할 구조의 참조 구현이기도 하다.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from bs4 import BeautifulSoup, Tag

from escape_alert.adapters.base import RequestSpec
from escape_alert.domain import labels
from escape_alert.domain.models import Cafe, ParseResult, RawResponse, Slot, SlotKey


class FakeGridAdapter:
    """테마-시간 그리드 구조를 파싱하는 참조 어댑터."""

    site_id = "fake_grid"

    def target_requests(self, cafe: Cafe, target_date: date) -> Sequence[RequestSpec]:
        return (
            RequestSpec(
                url=f"{cafe.base_url}reserve",
                params=(("date", target_date.isoformat()),),
                label=target_date.isoformat(),
            ),
        )

    def parse(self, cafe: Cafe, responses: Sequence[RawResponse], target_date: date) -> ParseResult:
        slots: list[Slot] = []
        warnings: list[str] = []
        seen: set[SlotKey] = set()

        for response in responses:
            if not response.ok:
                warnings.append(f"http {response.status_code} for {response.label or response.url}")
                continue
            soup = BeautifulSoup(response.text, "lxml")
            board = soup.select_one(".reserve")
            if board is None:
                warnings.append(f"reservation board not found: {response.label or response.url}")
                continue

            page_date = labels.parse_date(board.get("data-date") or "", reference=target_date)
            if page_date is None:
                warnings.append("page date missing")
                page_date = target_date

            for theme in board.select(".theme"):
                theme_id = _attr(theme, "data-theme-id")
                if not theme_id:
                    warnings.append("theme without id skipped")
                    continue
                for cell in theme.select(".time"):
                    start = labels.parse_time(_attr(cell, "data-time") or "")
                    if start is None:
                        warnings.append(f"unparsable time in theme {theme_id}")
                        continue
                    label_node = cell.select_one(".label")
                    raw_label = label_node.get_text(strip=True) if label_node else ""
                    key = SlotKey(
                        cafe_id=cafe.id, theme_id=theme_id, date=page_date, start_time=start
                    )
                    if key in seen:
                        warnings.append(f"duplicate slot ignored: {key}")
                        continue
                    seen.add(key)
                    slots.append(
                        Slot(key=key, status=labels.map_status(raw_label), raw_label=raw_label)
                    )

        return ParseResult(cafe_id=cafe.id, slots=tuple(slots), warnings=tuple(warnings))


def _attr(tag: Tag, name: str) -> str:
    value = tag.get(name)
    if isinstance(value, list):
        return value[0] if value else ""
    return value or ""
