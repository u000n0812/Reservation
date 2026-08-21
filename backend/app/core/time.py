"""Timezone policy helpers.

EscapeWatch runs on Asia/Seoul time. Storage may be UTC, but every datetime that
crosses an application boundary must be timezone-aware; naive datetimes are rejected.
"""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

APP_TIMEZONE = ZoneInfo("Asia/Seoul")


def now_utc() -> datetime:
    """Current time as a timezone-aware UTC datetime."""
    return datetime.now(tz=UTC)


def now_kst() -> datetime:
    """Current time as a timezone-aware Asia/Seoul datetime."""
    return datetime.now(tz=APP_TIMEZONE)


def ensure_aware(value: datetime) -> datetime:
    """Return ``value`` unchanged, raising if it is naive."""
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise ValueError("naive datetime is not allowed; use a timezone-aware datetime")
    return value


def to_utc(value: datetime) -> datetime:
    """Convert a timezone-aware datetime to UTC."""
    return ensure_aware(value).astimezone(UTC)


def to_kst(value: datetime) -> datetime:
    """Convert a timezone-aware datetime to Asia/Seoul."""
    return ensure_aware(value).astimezone(APP_TIMEZONE)
