"""Availability state and episode persistence (REQUIREMENTS.md 3, 4)."""

from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as SASession

from app.core.time import now_utc
from app.models import AvailabilityEpisode, AvailabilityState, AvailabilityStatus
from app.models.enums import EPISODE_CLOSING_STATUSES, EPISODE_INCONCLUSIVE_STATUSES


@pytest.mark.parametrize("status", list(AvailabilityStatus))
def test_every_status_round_trips(catalog: dict, db: SASession, status: AvailabilityStatus) -> None:
    session = catalog["sessions"][0]
    db.add(AvailabilityState(session=session, status=status, observed_at=now_utc()))
    db.commit()

    stored = db.scalar(select(AvailabilityState).where(AvailabilityState.session_id == session.id))
    assert stored.status is status


def test_error_and_unknown_are_never_treated_as_sold_out() -> None:
    # A transient failure must not be conflated with a definitive "no seats".
    assert AvailabilityStatus.ERROR not in EPISODE_CLOSING_STATUSES
    assert AvailabilityStatus.UNKNOWN not in EPISODE_CLOSING_STATUSES
    assert EPISODE_INCONCLUSIVE_STATUSES == {
        AvailabilityStatus.ERROR,
        AvailabilityStatus.UNKNOWN,
    }
    assert EPISODE_CLOSING_STATUSES == {
        AvailabilityStatus.SOLD_OUT,
        AvailabilityStatus.NOT_OPEN,
        AvailabilityStatus.CLOSED,
    }


def test_state_is_unique_per_session(catalog: dict, db: SASession) -> None:
    session = catalog["sessions"][0]
    db.add(AvailabilityState(session=session, status=AvailabilityStatus.SOLD_OUT,
                             observed_at=now_utc()))
    db.commit()

    db.add(AvailabilityState(session_id=session.id, status=AvailabilityStatus.AVAILABLE,
                             observed_at=now_utc()))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_state_updates_in_place(catalog: dict, db: SASession) -> None:
    session = catalog["sessions"][0]
    state = AvailabilityState(
        session=session, status=AvailabilityStatus.SOLD_OUT, observed_at=now_utc()
    )
    db.add(state)
    db.commit()

    observed = now_utc()
    state.status = AvailabilityStatus.AVAILABLE
    state.observed_at = observed
    state.last_available_at = observed
    db.commit()

    stored = db.get(AvailabilityState, state.id)
    assert stored.status is AvailabilityStatus.AVAILABLE
    assert stored.last_available_at is not None


def test_episode_persists_open_and_closed_state(catalog: dict, db: SASession) -> None:
    session = catalog["sessions"][0]
    opened = now_utc()
    episode = AvailabilityEpisode(
        session=session,
        opened_at=opened,
        opened_from_status=AvailabilityStatus.SOLD_OUT,
        last_observed_status=AvailabilityStatus.AVAILABLE,
    )
    db.add(episode)
    db.commit()

    assert db.get(AvailabilityEpisode, episode.id).is_open is True

    episode.closed_at = opened + timedelta(minutes=10)
    episode.closed_by_status = AvailabilityStatus.SOLD_OUT
    db.commit()

    stored = db.get(AvailabilityEpisode, episode.id)
    assert stored.is_open is False
    assert stored.closed_by_status is AvailabilityStatus.SOLD_OUT


def test_only_one_open_episode_per_session(catalog: dict, db: SASession) -> None:
    session = catalog["sessions"][0]
    db.add(AvailabilityEpisode(session=session, opened_at=now_utc()))
    db.commit()

    db.add(AvailabilityEpisode(session_id=session.id, opened_at=now_utc()))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_a_closed_episode_allows_a_new_one(catalog: dict, db: SASession) -> None:
    """AVAILABLE -> SOLD_OUT -> AVAILABLE is two separate episodes."""
    session = catalog["sessions"][0]
    first = AvailabilityEpisode(
        session=session,
        opened_at=now_utc() - timedelta(hours=2),
        opened_from_status=AvailabilityStatus.SOLD_OUT,
    )
    db.add(first)
    db.commit()

    first.closed_at = now_utc() - timedelta(hours=1)
    first.closed_by_status = AvailabilityStatus.SOLD_OUT
    db.commit()

    second = AvailabilityEpisode(
        session=session,
        opened_at=now_utc(),
        opened_from_status=AvailabilityStatus.SOLD_OUT,
    )
    db.add(second)
    db.commit()

    episodes = db.scalars(
        select(AvailabilityEpisode).where(AvailabilityEpisode.session_id == session.id)
    ).all()
    assert len(episodes) == 2
    assert [item.is_open for item in episodes] == [False, True]


def test_episodes_are_tracked_per_session_independently(catalog: dict, db: SASession) -> None:
    first_session, second_session = catalog["sessions"][0], catalog["sessions"][1]
    db.add_all(
        [
            AvailabilityEpisode(session=first_session, opened_at=now_utc()),
            AvailabilityEpisode(session=second_session, opened_at=now_utc()),
        ]
    )
    db.commit()

    open_episodes = db.scalars(
        select(AvailabilityEpisode).where(AvailabilityEpisode.closed_at.is_(None))
    ).all()
    assert len(open_episodes) == 2
