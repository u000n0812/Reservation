"""The Availability Episode state machine (REQUIREMENTS.md 4; ARCHITECTURE.md 4.2).

This is the core of cancellation detection, and it is deliberately free of any
site-specific knowledge: it consumes the six normalised statuses and nothing else.

The rules it enforces, each of which has a test:

* ``SOLD_OUT -> AVAILABLE`` is the cancellation event.
* ``ERROR`` and ``UNKNOWN`` are "could not decide". They never open an episode,
  never close one, and never overwrite the last conclusive status — so
  ``AVAILABLE -> ERROR -> AVAILABLE`` stays one episode, and
  ``SOLD_OUT -> ERROR -> AVAILABLE`` is still a cancellation.
* Only ``SOLD_OUT``, ``NOT_OPEN`` or ``CLOSED`` closes an episode.
* Once closed, a later ``AVAILABLE`` opens a *new* episode and counts as a new event.
* An episode already open in the database is resumed, not reopened — which is what
  stops a service restart from looking like a fresh cancellation.

Deciding who gets notified, and how often, is not done here: this module reports
what happened to the episode, and the notification layer applies each watch rule's
settings to that.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session as SASession

from app.adapters.base import AvailabilityResult
from app.core.time import now_utc
from app.models.availability import AvailabilityEpisode, AvailabilityState
from app.models.enums import (
    EPISODE_CLOSING_STATUSES,
    EPISODE_INCONCLUSIVE_STATUSES,
    AvailabilityStatus,
)


@dataclass(frozen=True, slots=True)
class EpisodeTransition:
    """What one observation did to a session's episode."""

    session_id: int
    status: AvailabilityStatus
    #: Last conclusive status before this observation; ``None`` on first contact.
    previous_status: AvailabilityStatus | None
    episode_id: int | None
    episode_opened: bool = False
    episode_closed: bool = False
    episode_continued: bool = False
    #: True when the observation could not be decided (ERROR / UNKNOWN).
    inconclusive: bool = False

    @property
    def is_cancellation(self) -> bool:
        """A seat came free on a slot we had seen sold out — the event we exist for."""
        return self.episode_opened and self.previous_status is AvailabilityStatus.SOLD_OUT

    @property
    def is_initial_available(self) -> bool:
        """The very first look at this slot already showed it open."""
        return self.episode_opened and self.previous_status is None

    @property
    def is_newly_available(self) -> bool:
        """Any transition into an open episode, however it came about."""
        return self.episode_opened


def get_state(db: SASession, session_id: int) -> AvailabilityState | None:
    return db.scalar(select(AvailabilityState).where(AvailabilityState.session_id == session_id))


def get_open_episode(db: SASession, session_id: int) -> AvailabilityEpisode | None:
    """The episode currently open for this session, if any."""
    return db.scalar(
        select(AvailabilityEpisode).where(
            AvailabilityEpisode.session_id == session_id,
            AvailabilityEpisode.closed_at.is_(None),
        )
    )


def record_observation(
    db: SASession,
    session_id: int,
    result: AvailabilityResult,
    *,
    at: datetime | None = None,
) -> EpisodeTransition:
    """Apply one observation to a session's availability state and episode.

    The caller commits. Returns what happened, for the notification layer to act on.
    """
    observed_at = at or result.observed_at or now_utc()
    status = result.status
    state = get_state(db, session_id)
    open_episode = get_open_episode(db, session_id)

    if state is None:
        # First contact: there is no previous status, whatever we are about to
        # store. Reading it back off the row we just created would make the slot
        # look like its own predecessor.
        previous_status = None
        state = AvailabilityState(
            session_id=session_id, status=status, observed_at=observed_at
        )
        db.add(state)
        db.flush()
    else:
        previous_status = _last_conclusive(state)

    state.last_checked_at = observed_at
    state.last_observed_status = status

    if status is AvailabilityStatus.ERROR:
        state.consecutive_failure_count += 1
        return _inconclusive(session_id, status, previous_status, open_episode)

    # Anything that is not ERROR came back from the source successfully.
    state.last_successful_check_at = observed_at

    if status is AvailabilityStatus.UNKNOWN:
        return _inconclusive(session_id, status, previous_status, open_episode)

    state.consecutive_failure_count = 0

    if status is AvailabilityStatus.AVAILABLE:
        transition = _apply_available(
            db, session_id, state, open_episode, previous_status, observed_at
        )
    else:
        transition = _apply_unavailable(
            session_id, state, open_episode, previous_status, status, observed_at
        )

    state.status = status
    state.observed_at = observed_at
    return transition


def _last_conclusive(state: AvailabilityState) -> AvailabilityStatus | None:
    """The stored status, unless nothing conclusive has ever been seen."""
    if state.status in EPISODE_INCONCLUSIVE_STATUSES:
        return None
    return state.status


def _inconclusive(
    session_id: int,
    status: AvailabilityStatus,
    previous_status: AvailabilityStatus | None,
    open_episode: AvailabilityEpisode | None,
) -> EpisodeTransition:
    """ERROR / UNKNOWN: record the attempt, leave the episode exactly as it was."""
    return EpisodeTransition(
        session_id=session_id,
        status=status,
        previous_status=previous_status,
        episode_id=open_episode.id if open_episode else None,
        episode_continued=open_episode is not None,
        inconclusive=True,
    )


def _apply_available(
    db: SASession,
    session_id: int,
    state: AvailabilityState,
    open_episode: AvailabilityEpisode | None,
    previous_status: AvailabilityStatus | None,
    observed_at: datetime,
) -> EpisodeTransition:
    state.last_available_at = observed_at

    if open_episode is not None:
        # Already open — including an episode restored from disk after a restart.
        open_episode.last_observed_status = AvailabilityStatus.AVAILABLE
        return EpisodeTransition(
            session_id=session_id,
            status=AvailabilityStatus.AVAILABLE,
            previous_status=previous_status,
            episode_id=open_episode.id,
            episode_continued=True,
        )

    episode = AvailabilityEpisode(
        session_id=session_id,
        opened_at=observed_at,
        opened_from_status=previous_status,
        last_observed_status=AvailabilityStatus.AVAILABLE,
    )
    db.add(episode)
    db.flush()
    return EpisodeTransition(
        session_id=session_id,
        status=AvailabilityStatus.AVAILABLE,
        previous_status=previous_status,
        episode_id=episode.id,
        episode_opened=True,
    )


def _apply_unavailable(
    session_id: int,
    state: AvailabilityState,
    open_episode: AvailabilityEpisode | None,
    previous_status: AvailabilityStatus | None,
    status: AvailabilityStatus,
    observed_at: datetime,
) -> EpisodeTransition:
    assert status in EPISODE_CLOSING_STATUSES

    if open_episode is None:
        return EpisodeTransition(
            session_id=session_id,
            status=status,
            previous_status=previous_status,
            episode_id=None,
        )

    open_episode.closed_at = observed_at
    open_episode.closed_by_status = status
    open_episode.last_observed_status = status
    return EpisodeTransition(
        session_id=session_id,
        status=status,
        previous_status=previous_status,
        episode_id=open_episode.id,
        episode_closed=True,
    )
