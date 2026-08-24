"""알림 테스트 공통 도구."""

from __future__ import annotations

from datetime import UTC, date, datetime, time

from escape_alert.domain.models import Cafe, CancellationEvent, Region, SlotKey, SlotStatus

CAFE = Cafe(
    id="doom",
    name="둠이스케이프",
    region=Region.OTHER,
    base_url="https://doomescape.com/",
    adapter_id="revmake",
)
NOW = datetime(2026, 8, 26, 9, 0, tzinfo=UTC)


def event(
    theme_id: str = "1:나폴리탄",
    day: date = date(2026, 8, 26),
    hour: int = 20,
    booking_url: str | None = None,
    detected_at: datetime = NOW,
) -> CancellationEvent:
    key = SlotKey(cafe_id=CAFE.id, theme_id=theme_id, date=day, start_time=time(hour, 0))
    return CancellationEvent(
        cafe_id=CAFE.id,
        slot_key=key,
        detected_at=detected_at,
        previous_status=SlotStatus.SOLD_OUT,
        booking_url=booking_url,
    )
