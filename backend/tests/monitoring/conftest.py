"""Helpers for driving the episode state machine through status sequences."""

from collections.abc import Callable
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session as SASession

from app.adapters.base import AvailabilityResult
from app.core.time import now_utc
from app.models.enums import AvailabilityStatus
from app.monitoring.episode import EpisodeTransition, record_observation


@pytest.fixture
def observe(db: SASession, catalog: dict) -> Callable[..., EpisodeTransition]:
    """Feed one status to a session and commit, returning the transition.

    Observations are spaced a minute apart so ordering is unambiguous.
    """
    clock = {"now": now_utc()}

    def _observe(
        status: AvailabilityStatus, *, session_index: int = 0
    ) -> EpisodeTransition:
        clock["now"] += timedelta(minutes=1)
        session = catalog["sessions"][session_index]
        transition = record_observation(
            db,
            session.id,
            AvailabilityResult(status=status, observed_at=clock["now"]),
            at=clock["now"],
        )
        db.commit()
        return transition

    return _observe
