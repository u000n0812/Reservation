"""Custom SQLAlchemy column types."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime
from sqlalchemy import Enum as SAEnum
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

from app.core.time import ensure_aware


def enum_column(enum_class: type[StrEnum]) -> SAEnum:
    """A CHECK-constrained VARCHAR column storing the enum's string values."""
    return SAEnum(
        enum_class,
        native_enum=False,
        validate_strings=True,
        values_callable=lambda members: [member.value for member in members],
    )


class TZDateTime(TypeDecorator[datetime]):
    """A datetime column that only ever accepts and returns timezone-aware values.

    Values are normalised to UTC before being written (SQLite cannot store an offset)
    and re-attached to UTC when read back, so the round trip never yields a naive
    datetime. Callers convert to Asia/Seoul for display via ``app.core.time.to_kst``.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return ensure_aware(value).astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: Any, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
