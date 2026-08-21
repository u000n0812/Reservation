"""The Availability Episode state machine (REQUIREMENTS.md 4)."""

from collections.abc import Callable

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session as SASession

from app.models.availability import AvailabilityEpisode, AvailabilityState
from app.models.enums import AvailabilityStatus
from app.monitoring.episode import get_open_episode, get_state

AVAILABLE = AvailabilityStatus.AVAILABLE
SOLD_OUT = AvailabilityStatus.SOLD_OUT
NOT_OPEN = AvailabilityStatus.NOT_OPEN
CLOSED = AvailabilityStatus.CLOSED
UNKNOWN = AvailabilityStatus.UNKNOWN
ERROR = AvailabilityStatus.ERROR


# --- the core cancellation event -----------------------------------------


def test_sold_out_to_available_is_a_cancellation(observe: Callable) -> None:
    observe(SOLD_OUT)
    transition = observe(AVAILABLE)

    assert transition.episode_opened is True
    assert transition.is_cancellation is True
    assert transition.previous_status is SOLD_OUT


def test_sold_out_staying_sold_out_is_not_an_event(observe: Callable) -> None:
    observe(SOLD_OUT)
    transition = observe(SOLD_OUT)

    assert transition.episode_opened is False
    assert transition.episode_closed is False
    assert transition.is_cancellation is False


def test_available_staying_available_does_not_re_open(observe: Callable) -> None:
    observe(SOLD_OUT)
    first = observe(AVAILABLE)
    second = observe(AVAILABLE)

    assert second.episode_opened is False
    assert second.episode_continued is True
    assert second.is_cancellation is False
    assert second.episode_id == first.episode_id


def test_first_ever_look_showing_available_is_initial_not_cancellation(
    observe: Callable,
) -> None:
    transition = observe(AVAILABLE)

    assert transition.episode_opened is True
    assert transition.is_initial_available is True
    assert transition.is_cancellation is False
    assert transition.previous_status is None


def test_not_open_to_available_opens_an_episode_but_is_not_a_cancellation(
    observe: Callable,
) -> None:
    """A slot that just went on sale is newly available, but nobody cancelled."""
    observe(NOT_OPEN)
    transition = observe(AVAILABLE)

    assert transition.episode_opened is True
    assert transition.is_newly_available is True
    assert transition.is_cancellation is False
    assert transition.previous_status is NOT_OPEN


# --- what closes an episode ----------------------------------------------


@pytest.mark.parametrize("closing_status", [SOLD_OUT, NOT_OPEN, CLOSED])
def test_conclusive_unavailable_closes_the_episode(
    observe: Callable, db: SASession, closing_status: AvailabilityStatus
) -> None:
    observe(SOLD_OUT)
    observe(AVAILABLE)
    transition = observe(closing_status)

    assert transition.episode_closed is True

    episode = db.get(AvailabilityEpisode, transition.episode_id)
    assert episode.is_open is False
    assert episode.closed_by_status is closing_status


def test_closing_with_no_open_episode_is_a_no_op(observe: Callable) -> None:
    transition = observe(SOLD_OUT)

    assert transition.episode_closed is False
    assert transition.episode_id is None


# --- ERROR / UNKNOWN never decide anything -------------------------------


@pytest.mark.parametrize("inconclusive", [ERROR, UNKNOWN])
def test_inconclusive_does_not_close_an_open_episode(
    observe: Callable, db: SASession, inconclusive: AvailabilityStatus
) -> None:
    """AVAILABLE -> ERROR -> AVAILABLE is one episode, not two."""
    observe(SOLD_OUT)
    opened = observe(AVAILABLE)
    during = observe(inconclusive)
    after = observe(AVAILABLE)

    assert during.inconclusive is True
    assert during.episode_closed is False
    assert during.episode_continued is True

    # Same episode throughout — so no second cancellation alert is warranted.
    assert after.episode_opened is False
    assert after.episode_id == opened.episode_id
    assert after.is_cancellation is False

    episodes = db.scalars(select(AvailabilityEpisode)).all()
    assert len(episodes) == 1


@pytest.mark.parametrize("inconclusive", [ERROR, UNKNOWN])
def test_inconclusive_does_not_open_an_episode(
    observe: Callable, db: SASession, inconclusive: AvailabilityStatus
) -> None:
    observe(SOLD_OUT)
    transition = observe(inconclusive)

    assert transition.episode_opened is False
    assert db.scalars(select(AvailabilityEpisode)).all() == []


@pytest.mark.parametrize("inconclusive", [ERROR, UNKNOWN])
def test_inconclusive_preserves_the_last_conclusive_status(
    observe: Callable, inconclusive: AvailabilityStatus
) -> None:
    """SOLD_OUT -> ERROR -> AVAILABLE is still a cancellation."""
    observe(SOLD_OUT)
    observe(inconclusive)
    transition = observe(AVAILABLE)

    assert transition.previous_status is SOLD_OUT
    assert transition.is_cancellation is True


def test_a_run_of_errors_still_preserves_the_cancellation(observe: Callable) -> None:
    observe(SOLD_OUT)
    for _ in range(5):
        observe(ERROR)
    transition = observe(AVAILABLE)

    assert transition.is_cancellation is True


def test_error_is_never_treated_as_sold_out(observe: Callable, db: SASession) -> None:
    """The rule that must never break: an outage is not a sold-out slot."""
    observe(AVAILABLE)
    transition = observe(ERROR)

    assert transition.episode_closed is False
    assert get_open_episode(db, transition.session_id) is not None


def test_inconclusive_first_contact_leaves_no_conclusive_status(
    observe: Callable,
) -> None:
    """An outage on first contact must not be mistaken for a known state."""
    observe(ERROR)
    transition = observe(AVAILABLE)

    assert transition.previous_status is None
    assert transition.is_initial_available is True
    assert transition.is_cancellation is False


# --- repeated cancellations ----------------------------------------------


def test_available_gone_and_back_is_a_second_episode(
    observe: Callable, db: SASession
) -> None:
    """AVAILABLE -> SOLD_OUT -> AVAILABLE must alert again."""
    observe(SOLD_OUT)
    first = observe(AVAILABLE)
    observe(SOLD_OUT)
    second = observe(AVAILABLE)

    assert second.episode_opened is True
    assert second.is_cancellation is True
    assert second.episode_id != first.episode_id

    episodes = db.scalars(
        select(AvailabilityEpisode).order_by(AvailabilityEpisode.id)
    ).all()
    assert len(episodes) == 2
    assert [episode.is_open for episode in episodes] == [False, True]


def test_many_cancellation_cycles_each_produce_one_event(
    observe: Callable, db: SASession
) -> None:
    observe(SOLD_OUT)
    cancellations = 0
    for _ in range(3):
        if observe(AVAILABLE).is_cancellation:
            cancellations += 1
        observe(AVAILABLE)  # still open, must not double-count
        observe(SOLD_OUT)

    assert cancellations == 3
    assert len(db.scalars(select(AvailabilityEpisode)).all()) == 3


# --- persisted state ------------------------------------------------------


def test_state_tracks_conclusive_and_raw_status_separately(
    observe: Callable, db: SASession
) -> None:
    observe(SOLD_OUT)
    transition = observe(ERROR)

    state = get_state(db, transition.session_id)
    # Episode logic still sees SOLD_OUT...
    assert state.status is SOLD_OUT
    # ...while the UI can still show that the last look errored.
    assert state.last_observed_status is ERROR


def test_error_count_rises_and_resets(observe: Callable, db: SASession) -> None:
    observe(ERROR)
    observe(ERROR)
    transition = observe(ERROR)
    assert get_state(db, transition.session_id).consecutive_failure_count == 3

    transition = observe(SOLD_OUT)
    assert get_state(db, transition.session_id).consecutive_failure_count == 0


def test_unknown_counts_as_a_successful_fetch(observe: Callable, db: SASession) -> None:
    """UNKNOWN means the source answered; it just could not be interpreted."""
    transition = observe(UNKNOWN)
    state = get_state(db, transition.session_id)

    assert state.last_successful_check_at is not None
    assert state.consecutive_failure_count == 0


def test_error_is_not_a_successful_fetch(observe: Callable, db: SASession) -> None:
    transition = observe(ERROR)
    state = get_state(db, transition.session_id)

    assert state.last_checked_at is not None
    assert state.last_successful_check_at is None


def test_last_available_at_is_recorded(observe: Callable, db: SASession) -> None:
    observe(SOLD_OUT)
    assert get_state(db, observe(AVAILABLE).session_id).last_available_at is not None


def test_episode_records_what_it_opened_from_and_closed_by(
    observe: Callable, db: SASession
) -> None:
    observe(SOLD_OUT)
    observe(AVAILABLE)
    transition = observe(CLOSED)

    episode = db.get(AvailabilityEpisode, transition.episode_id)
    assert episode.opened_from_status is SOLD_OUT
    assert episode.closed_by_status is CLOSED


def test_one_state_row_per_session(observe: Callable, db: SASession) -> None:
    for status in (SOLD_OUT, AVAILABLE, ERROR, SOLD_OUT):
        observe(status)

    assert len(db.scalars(select(AvailabilityState)).all()) == 1


# --- sessions are independent --------------------------------------------


def test_sessions_do_not_interfere(observe: Callable, db: SASession) -> None:
    observe(SOLD_OUT, session_index=0)
    observe(SOLD_OUT, session_index=1)

    first = observe(AVAILABLE, session_index=0)
    second = observe(ERROR, session_index=1)

    assert first.is_cancellation is True
    assert second.inconclusive is True

    # Only session 0 has an open episode.
    open_episodes = db.scalars(
        select(AvailabilityEpisode).where(AvailabilityEpisode.closed_at.is_(None))
    ).all()
    assert len(open_episodes) == 1
    assert open_episodes[0].session_id == first.session_id
