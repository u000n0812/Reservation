"""Timezone policy: Asia/Seoul application time, timezone-aware storage only."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.orm import Session as SASession

from app.core.time import APP_TIMEZONE, ensure_aware, now_kst, now_utc, to_kst, to_utc
from app.models import AvailabilityState, AvailabilityStatus


def test_app_timezone_is_asia_seoul() -> None:
    assert APP_TIMEZONE == ZoneInfo("Asia/Seoul")
    assert now_kst().utcoffset() == timedelta(hours=9)


def test_now_helpers_are_aware() -> None:
    assert now_utc().tzinfo is not None
    assert now_kst().tzinfo is not None


def test_ensure_aware_rejects_naive() -> None:
    with pytest.raises(ValueError):
        ensure_aware(datetime(2026, 9, 1, 14, 0))


def test_conversion_between_utc_and_kst() -> None:
    kst = datetime(2026, 9, 1, 14, 0, tzinfo=APP_TIMEZONE)
    assert to_utc(kst) == datetime(2026, 9, 1, 5, 0, tzinfo=UTC)
    assert to_kst(to_utc(kst)) == kst


def test_conversion_across_the_date_boundary() -> None:
    # 00:30 KST is still the previous day in UTC — the case that breaks naive code.
    kst = datetime(2026, 9, 2, 0, 30, tzinfo=APP_TIMEZONE)
    as_utc = to_utc(kst)
    assert as_utc.date() == datetime(2026, 9, 1).date()
    assert as_utc.hour == 15
    assert to_kst(as_utc) == kst


def test_stored_datetime_comes_back_aware(catalog: dict, db: SASession) -> None:
    observed = datetime(2026, 9, 1, 14, 0, tzinfo=APP_TIMEZONE)
    state = AvailabilityState(
        session=catalog["sessions"][0],
        status=AvailabilityStatus.AVAILABLE,
        observed_at=observed,
    )
    db.add(state)
    db.commit()
    db.expire_all()

    stored = db.get(AvailabilityState, state.id)
    assert stored.observed_at.tzinfo is not None
    assert stored.observed_at == observed
    assert to_kst(stored.observed_at) == observed


def test_naive_datetime_is_rejected_at_the_column(catalog: dict, db: SASession) -> None:
    state = AvailabilityState(
        session=catalog["sessions"][0],
        status=AvailabilityStatus.AVAILABLE,
        observed_at=datetime(2026, 9, 1, 14, 0),  # naive on purpose
    )
    db.add(state)
    with pytest.raises(Exception) as excinfo:
        db.commit()
    assert "naive datetime" in str(excinfo.value)
    db.rollback()


def test_values_stored_from_different_zones_compare_correctly(catalog: dict, db: SASession) -> None:
    same_instant_kst = datetime(2026, 9, 1, 14, 0, tzinfo=APP_TIMEZONE)
    same_instant_utc = datetime(2026, 9, 1, 5, 0, tzinfo=UTC)

    first = AvailabilityState(
        session=catalog["sessions"][0],
        status=AvailabilityStatus.AVAILABLE,
        observed_at=same_instant_kst,
    )
    second = AvailabilityState(
        session=catalog["sessions"][1],
        status=AvailabilityStatus.AVAILABLE,
        observed_at=same_instant_utc,
    )
    db.add_all([first, second])
    db.commit()
    db.expire_all()

    assert db.get(AvailabilityState, first.id).observed_at == (
        db.get(AvailabilityState, second.id).observed_at
    )
