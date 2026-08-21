"""Notification delivery log (REQUIREMENTS.md 6; ARCHITECTURE.md 6).

Only delivery outcomes are recorded here. Secrets such as the Discord webhook URL
are never stored on an event and never written to logs.
"""

from datetime import datetime

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.db.types import TZDateTime, enum_column
from app.models.availability import AvailabilityEpisode
from app.models.enums import NotificationChannel, NotificationEventType, NotificationStatus
from app.models.watch import WatchRule


class NotificationEvent(Base, TimestampMixin):
    """One attempt to deliver one notification on one channel."""

    __tablename__ = "notification_event"
    __table_args__ = (
        Index("ix_notification_event_rule", "watch_rule_id"),
        Index("ix_notification_event_episode", "availability_episode_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    watch_rule_id: Mapped[int] = mapped_column(
        ForeignKey("watch_rule.id", ondelete="CASCADE"), nullable=False
    )
    #: Null for events not tied to an episode, such as a test notification.
    availability_episode_id: Mapped[int | None] = mapped_column(
        ForeignKey("availability_episode.id", ondelete="SET NULL"), nullable=True
    )

    channel: Mapped[NotificationChannel] = mapped_column(
        enum_column(NotificationChannel), nullable=False
    )
    event_type: Mapped[NotificationEventType] = mapped_column(
        enum_column(NotificationEventType), nullable=False
    )
    status: Mapped[NotificationStatus] = mapped_column(
        enum_column(NotificationStatus), nullable=False, default=NotificationStatus.PENDING
    )

    sent_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)

    watch_rule: Mapped[WatchRule] = relationship()
    episode: Mapped[AvailabilityEpisode | None] = relationship()
