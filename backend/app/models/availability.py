"""Availability models (REQUIREMENTS.md 3, 4; ARCHITECTURE.md 4).

Both are keyed on ``Session``: the episode state machine is tracked per time slot,
independently of how many watch rules happen to point at it.
"""

from datetime import datetime

from sqlalchemy import ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.db.types import TZDateTime, enum_column
from app.models.catalog import Session
from app.models.enums import AvailabilityStatus


class AvailabilityState(Base, TimestampMixin):
    """The latest availability of a session — one row per session.

    Two statuses are kept, and the difference matters:

    ``status`` is the last *conclusive* observation — one of AVAILABLE, SOLD_OUT,
    NOT_OPEN or CLOSED. A transient ERROR or UNKNOWN leaves it alone, which is what
    lets ``SOLD_OUT -> ERROR -> AVAILABLE`` still be recognised as a cancellation
    rather than losing the SOLD_OUT that gives it meaning.

    ``last_observed_status`` is the raw most recent observation, ERROR and UNKNOWN
    included. It is for display and diagnostics only; no episode decision reads it.
    """

    __tablename__ = "availability_state"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("session.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    status: Mapped[AvailabilityStatus] = mapped_column(
        enum_column(AvailabilityStatus), nullable=False
    )
    last_observed_status: Mapped[AvailabilityStatus | None] = mapped_column(
        enum_column(AvailabilityStatus), nullable=True
    )
    observed_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)

    last_checked_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    last_successful_check_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    last_available_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    consecutive_failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    session: Mapped[Session] = relationship()


class AvailabilityEpisode(Base, TimestampMixin):
    """A stretch of time during which a session was continuously AVAILABLE.

    A transient ERROR or UNKNOWN observation does not close an episode; only
    SOLD_OUT, NOT_OPEN or CLOSED does (REQUIREMENTS.md 4.2). A session may have at
    most one open episode at a time, which is what lets a restart resume an episode
    instead of mistaking it for a fresh cancellation (REQUIREMENTS.md 8).
    """

    __tablename__ = "availability_episode"
    __table_args__ = (
        Index(
            "uq_availability_episode_open_per_session",
            "session_id",
            unique=True,
            sqlite_where=text("closed_at IS NULL"),
        ),
        Index("ix_availability_episode_session", "session_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("session.id", ondelete="CASCADE"), nullable=False
    )

    opened_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    closed_by_status: Mapped[AvailabilityStatus | None] = mapped_column(
        enum_column(AvailabilityStatus), nullable=True
    )

    #: Status observed immediately before the episode opened — SOLD_OUT means this
    #: episode is a cancellation; None means the slot was already open when first seen.
    opened_from_status: Mapped[AvailabilityStatus | None] = mapped_column(
        enum_column(AvailabilityStatus), nullable=True
    )
    last_observed_status: Mapped[AvailabilityStatus | None] = mapped_column(
        enum_column(AvailabilityStatus), nullable=True
    )
    last_notified_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)

    session: Mapped[Session] = relationship()

    @property
    def is_open(self) -> bool:
        return self.closed_at is None
