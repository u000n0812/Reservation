"""Watch models (REQUIREMENTS.md 2, 5, 6, 8).

A ``WatchRule`` holds the user's settings; the concrete dates and time slots it
covers live in its ``WatchTarget`` rows, so a single rule can span several dates
and several sessions at once.
"""

from datetime import date, datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time import now_utc
from app.db.base import Base, TimestampMixin
from app.db.types import TZDateTime, enum_column
from app.models.catalog import Cafe, Program, Session
from app.models.enums import NotificationChannel, WatchPriority, WatchStatus

DEFAULT_REPEAT_INTERVAL_SECONDS = 300


class WatchRule(Base, TimestampMixin):
    """One user-registered watch: a program plus its notification settings."""

    __tablename__ = "watch_rule"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    cafe_id: Mapped[int] = mapped_column(ForeignKey("cafe.id", ondelete="CASCADE"), nullable=False)
    program_id: Mapped[int] = mapped_column(
        ForeignKey("program.id", ondelete="CASCADE"), nullable=False
    )
    party_size: Mapped[int | None] = mapped_column(Integer, nullable=True)

    priority: Mapped[WatchPriority] = mapped_column(
        enum_column(WatchPriority), nullable=False, default=WatchPriority.P2
    )
    status: Mapped[WatchStatus] = mapped_column(
        enum_column(WatchStatus), nullable=False, default=WatchStatus.ACTIVE
    )

    # Notification channels — several may be enabled at once (REQUIREMENTS.md 6.1).
    notify_browser: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_sound: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notify_discord: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Repeat while available (REQUIREMENTS.md 4.4).
    repeat_while_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    repeat_interval_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=DEFAULT_REPEAT_INTERVAL_SECONDS
    )

    # Notify for a slot that is already AVAILABLE when the watch is created
    # (REQUIREMENTS.md 4.3). Defaults to on, so nothing already open is missed.
    alert_on_initial_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    last_checked_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    last_successful_check_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    last_notification_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)

    cafe: Mapped[Cafe] = relationship()
    program: Mapped[Program] = relationship()
    targets: Mapped[list["WatchTarget"]] = relationship(
        back_populates="watch_rule",
        cascade="all, delete-orphan",
        order_by="WatchTarget.id",
    )

    @property
    def is_active(self) -> bool:
        return self.status is WatchStatus.ACTIVE

    def pause(self) -> None:
        self.status = WatchStatus.PAUSED

    def resume(self) -> None:
        self.status = WatchStatus.ACTIVE

    @property
    def enabled_channels(self) -> list[NotificationChannel]:
        """Channels currently enabled on this rule."""
        enabled = []
        if self.notify_browser:
            enabled.append(NotificationChannel.BROWSER)
        if self.notify_sound:
            enabled.append(NotificationChannel.SOUND)
        if self.notify_discord:
            enabled.append(NotificationChannel.DISCORD)
        return enabled

    @property
    def watched_dates(self) -> list[date]:
        """Distinct dates covered by this rule, in ascending order."""
        return sorted({target.session.session_date for target in self.targets})

    def mark_checked(self, *, at: datetime | None = None, successful: bool) -> None:
        """Record a polling attempt. A failed attempt still counts as a check."""
        checked_at = at or now_utc()
        self.last_checked_at = checked_at
        if successful:
            self.last_successful_check_at = checked_at


class WatchTarget(Base, TimestampMixin):
    """One (rule, session) pair — the unit that is actually polled."""

    __tablename__ = "watch_target"
    __table_args__ = (
        UniqueConstraint("watch_rule_id", "session_id", name="uq_watch_target_rule_session"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    watch_rule_id: Mapped[int] = mapped_column(
        ForeignKey("watch_rule.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[int] = mapped_column(
        ForeignKey("session.id", ondelete="CASCADE"), nullable=False
    )

    watch_rule: Mapped[WatchRule] = relationship(back_populates="targets")
    session: Mapped[Session] = relationship()
