"""Declarative base and shared column mixins."""

from datetime import datetime

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.time import now_utc
from app.db.types import TZDateTime


class Base(DeclarativeBase):
    """Base class for all EscapeWatch ORM models."""


class TimestampMixin:
    """``created_at`` / ``updated_at`` columns, always timezone-aware."""

    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, nullable=False, default=now_utc
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime, nullable=False, default=now_utc, onupdate=now_utc
    )
