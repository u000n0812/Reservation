"""취소 감지 테스트 공통 도구."""

from __future__ import annotations

from datetime import date, datetime, time

from escape_alert.domain.models import KST, FetchResult, Slot, SlotKey, SlotStatus

CAFE_ID = "doom"
TARGET_DATE = date(2026, 8, 26)
NOW = datetime(2026, 8, 26, 9, 0, tzinfo=KST)


def key(theme: str = "t1", hour: int = 20, minute: int = 0, day: date = TARGET_DATE) -> SlotKey:
    return SlotKey(cafe_id=CAFE_ID, theme_id=theme, date=day, start_time=time(hour, minute))


def slot(
    status: SlotStatus, theme: str = "t1", hour: int = 20, minute: int = 0, day: date = TARGET_DATE
) -> Slot:
    return Slot(key=key(theme, hour, minute, day), status=status, raw_label=status.value)


def result(
    *slots: Slot, ok: bool = True, fetched_at: datetime = NOW, error: str = ""
) -> FetchResult:
    if not ok:
        return FetchResult.failure(
            cafe_id=CAFE_ID, target_date=TARGET_DATE, fetched_at=fetched_at, error=error or "failed"
        )
    return FetchResult(
        cafe_id=CAFE_ID, target_date=TARGET_DATE, fetched_at=fetched_at, ok=True, slots=tuple(slots)
    )
