"""Per-source health tracking (REQUIREMENTS.md 7; ARCHITECTURE.md 3.4).

One row per cafe, so a failing source is visible on its own without implying
anything about the other sources still being polled.
"""

from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.db.types import TZDateTime, enum_column
from app.models.catalog import Cafe
from app.models.enums import SourceHealthStatus


class SourceHealth(Base, TimestampMixin):
    """Latest health snapshot for one cafe's source adapter."""

    __tablename__ = "source_health"

    id: Mapped[int] = mapped_column(primary_key=True)
    cafe_id: Mapped[int] = mapped_column(
        ForeignKey("cafe.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    status: Mapped[SourceHealthStatus] = mapped_column(
        enum_column(SourceHealthStatus), nullable=False, default=SourceHealthStatus.UNKNOWN
    )

    last_checked_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    last_error_at: Mapped[datetime | None] = mapped_column(TZDateTime, nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    consecutive_failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    cafe: Mapped[Cafe] = relationship()
