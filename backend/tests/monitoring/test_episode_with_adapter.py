"""Adapter -> isolation -> episode, end to end (no network, fake source only)."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session as SASession

from app.adapters.errors import SourceUnavailableError
from app.adapters.fake import FakeCafeAdapter, build_fake_source
from app.adapters.isolation import resolve_availability
from app.core.time import now_utc
from app.models.availability import AvailabilityEpisode
from app.models.enums import AvailabilityStatus
from app.monitoring.episode import record_observation


async def poll(
    db: SASession, adapter: FakeCafeAdapter, session_id: int, slot, at
) -> object:
    """One full monitoring cycle for a slot."""
    result = await resolve_availability(adapter, slot)
    transition = record_observation(db, session_id, result, at=at)
    db.commit()
    return transition


async def test_a_real_cancellation_flows_through_the_whole_chain(
    catalog: dict, db: SASession
) -> None:
    adapter = build_fake_source()
    slot = adapter.all_sessions()[0]
    session_id = catalog["sessions"][0].id
    clock = now_utc()

    adapter.set_status(slot, AvailabilityStatus.SOLD_OUT)
    assert (await poll(db, adapter, session_id, slot, clock)).is_cancellation is False

    adapter.set_status(slot, AvailabilityStatus.AVAILABLE)
    transition = await poll(db, adapter, session_id, slot, clock + timedelta(minutes=1))

    assert transition.is_cancellation is True
    assert transition.episode_opened is True


async def test_a_source_outage_does_not_close_an_open_episode(
    catalog: dict, db: SASession
) -> None:
    adapter = build_fake_source()
    slot = adapter.all_sessions()[0]
    session_id = catalog["sessions"][0].id
    clock = now_utc()

    adapter.set_status(slot, AvailabilityStatus.SOLD_OUT)
    await poll(db, adapter, session_id, slot, clock)
    adapter.set_status(slot, AvailabilityStatus.AVAILABLE)
    opened = await poll(db, adapter, session_id, slot, clock + timedelta(minutes=1))

    # The source goes down mid-episode.
    adapter.fail_with(SourceUnavailableError("outage"))
    during = await poll(db, adapter, session_id, slot, clock + timedelta(minutes=2))

    assert during.status is AvailabilityStatus.ERROR
    assert during.episode_closed is False

    # It comes back, still available: same episode, no duplicate alert.
    adapter.recover()
    after = await poll(db, adapter, session_id, slot, clock + timedelta(minutes=3))

    assert after.episode_opened is False
    assert after.episode_id == opened.episode_id
    assert len(db.scalars(select(AvailabilityEpisode)).all()) == 1


async def test_a_listing_contradicted_by_verification_does_not_open_an_episode(
    catalog: dict, db: SASession
) -> None:
    """The re-verification rule reaches the episode machine as UNKNOWN, not AVAILABLE."""
    adapter = build_fake_source()
    slot = adapter.all_sessions()[0]
    session_id = catalog["sessions"][0].id
    clock = now_utc()

    adapter.set_status(slot, AvailabilityStatus.SOLD_OUT)
    await poll(db, adapter, session_id, slot, clock)

    adapter.set_status(slot, AvailabilityStatus.AVAILABLE)
    adapter.set_bookable(slot, False)
    transition = await poll(db, adapter, session_id, slot, clock + timedelta(minutes=1))

    assert transition.status is AvailabilityStatus.UNKNOWN
    assert transition.episode_opened is False
    assert transition.is_cancellation is False
    assert db.scalars(select(AvailabilityEpisode)).all() == []


async def test_two_sources_are_tracked_independently(
    catalog: dict, db: SASession
) -> None:
    healthy = build_fake_source("fake-ok")
    broken = build_fake_source("fake-broken")
    broken.fail_with(SourceUnavailableError("down"))

    healthy_slot = healthy.all_sessions()[0]
    broken_slot = broken.all_sessions()[0]
    clock = now_utc()

    healthy.set_status(healthy_slot, AvailabilityStatus.SOLD_OUT)
    await poll(db, healthy, catalog["sessions"][0].id, healthy_slot, clock)
    await poll(db, broken, catalog["sessions"][1].id, broken_slot, clock)

    healthy.set_status(healthy_slot, AvailabilityStatus.AVAILABLE)
    good = await poll(
        db, healthy, catalog["sessions"][0].id, healthy_slot, clock + timedelta(minutes=1)
    )
    bad = await poll(
        db, broken, catalog["sessions"][1].id, broken_slot, clock + timedelta(minutes=1)
    )

    # The broken source being down does not hide the other source's cancellation.
    assert good.is_cancellation is True
    assert bad.status is AvailabilityStatus.ERROR
    assert bad.episode_opened is False
