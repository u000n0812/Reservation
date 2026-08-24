"""SnapshotStore — upsert · 조회 · 이중 방어 · 보관 정책."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from tests.detect.conftest import CAFE_ID, NOW, TARGET_DATE, key, result, slot

from escape_alert.domain.models import FetchResult, SlotStatus
from escape_alert.store.snapshot_store import RejectedFetchResultError, SnapshotStore


async def test_save_then_previous_round_trips(session) -> None:
    store = SnapshotStore(session)
    await store.save(result(slot(SlotStatus.SOLD_OUT)))
    previous = await store.previous(CAFE_ID, TARGET_DATE)
    assert previous[key()].status is SlotStatus.SOLD_OUT


async def test_save_upserts_the_same_slot(session) -> None:
    store = SnapshotStore(session)
    await store.save(result(slot(SlotStatus.SOLD_OUT)))
    await store.save(result(slot(SlotStatus.AVAILABLE), fetched_at=NOW + timedelta(minutes=1)))
    previous = await store.previous(CAFE_ID, TARGET_DATE)
    assert len(previous) == 1
    assert previous[key()].status is SlotStatus.AVAILABLE


async def test_previous_is_empty_before_any_save(session) -> None:
    store = SnapshotStore(session)
    assert await store.previous(CAFE_ID, TARGET_DATE) == {}


async def test_previous_is_scoped_to_cafe_and_date(session) -> None:
    store = SnapshotStore(session)
    await store.save(result(slot(SlotStatus.SOLD_OUT)))
    other_cafe = FetchResult(
        cafe_id="other",
        target_date=TARGET_DATE,
        fetched_at=NOW,
        ok=True,
        slots=(
            slot(SlotStatus.SOLD_OUT).model_copy(
                update={
                    "key": slot(SlotStatus.SOLD_OUT).key.model_copy(update={"cafe_id": "other"})
                }
            ),
        ),
    )
    await store.save(other_cafe)
    assert await store.previous("other", TARGET_DATE) != {}
    assert len(await store.previous(CAFE_ID, TARGET_DATE)) == 1

    other_date = TARGET_DATE + timedelta(days=1)
    assert await store.previous(CAFE_ID, other_date) == {}


async def test_failed_fetch_result_is_rejected(session) -> None:
    store = SnapshotStore(session)
    with pytest.raises(RejectedFetchResultError):
        await store.save(result(ok=False))


async def test_log_failure_records_the_error(session) -> None:
    from sqlalchemy import select

    from escape_alert.store.schema import FetchLogRow

    store = SnapshotStore(session)
    await store.log_failure(result(ok=False, error="boom"))
    rows = (await session.execute(select(FetchLogRow))).scalars().all()
    assert len(rows) == 1
    assert rows[0].ok is False
    assert rows[0].error == "boom"


async def test_log_failure_rejects_a_successful_result(session) -> None:
    store = SnapshotStore(session)
    with pytest.raises(ValueError, match="successful"):
        await store.log_failure(result(slot(SlotStatus.AVAILABLE)))


async def test_save_records_a_fetch_log_entry(session) -> None:
    from sqlalchemy import select

    from escape_alert.store.schema import FetchLogRow

    store = SnapshotStore(session)
    await store.save(result(slot(SlotStatus.SOLD_OUT)))
    rows = (await session.execute(select(FetchLogRow))).scalars().all()
    assert len(rows) == 1
    assert rows[0].ok is True
    assert rows[0].slot_count == 1


async def test_booking_url_round_trips(session) -> None:
    store = SnapshotStore(session)
    slot_with_url = slot(SlotStatus.AVAILABLE).model_copy(
        update={"booking_url": "https://a.test/book"}
    )
    await store.save(result(slot_with_url))
    previous = await store.previous(CAFE_ID, TARGET_DATE)
    assert str(previous[key()].booking_url) == "https://a.test/book"


async def test_missing_booking_url_round_trips_as_none(session) -> None:
    store = SnapshotStore(session)
    await store.save(result(slot(SlotStatus.AVAILABLE)))
    previous = await store.previous(CAFE_ID, TARGET_DATE)
    assert previous[key()].booking_url is None


async def test_purge_before_removes_only_older_dates(session) -> None:
    store = SnapshotStore(session)
    old = slot(SlotStatus.SOLD_OUT, day=date(2026, 1, 1))
    new = slot(SlotStatus.SOLD_OUT, day=date(2026, 12, 1))
    await store.save(
        FetchResult(
            cafe_id=CAFE_ID, target_date=old.key.date, fetched_at=NOW, ok=True, slots=(old,)
        )
    )
    await store.save(
        FetchResult(
            cafe_id=CAFE_ID, target_date=new.key.date, fetched_at=NOW, ok=True, slots=(new,)
        )
    )

    removed = await store.purge_before(date(2026, 6, 1))

    assert removed == 1
    assert await store.previous(CAFE_ID, old.key.date) == {}
    assert await store.previous(CAFE_ID, new.key.date) != {}


async def test_purge_fetch_log_before_removes_only_older_entries(session) -> None:
    store = SnapshotStore(session)
    await store.log_failure(result(ok=False, fetched_at=NOW - timedelta(days=30)))
    await store.log_failure(result(ok=False, fetched_at=NOW))

    removed = await store.purge_fetch_log_before(NOW - timedelta(days=1))

    assert removed == 1


async def test_purge_before_on_an_empty_store_removes_nothing(session) -> None:
    store = SnapshotStore(session)
    assert await store.purge_before(date(2026, 1, 1)) == 0
