"""EscapeWatch ORM models.

Importing this package registers every model on ``Base.metadata``, which is what
Alembic autogenerate and ``create_all`` rely on.
"""

from app.db.base import Base
from app.models.availability import AvailabilityEpisode, AvailabilityState
from app.models.catalog import Area, Cafe, Program, Session
from app.models.enums import (
    AreaCode,
    AvailabilityStatus,
    NotificationChannel,
    NotificationEventType,
    NotificationStatus,
    SourceHealthStatus,
    WatchPriority,
    WatchStatus,
)
from app.models.notification import NotificationEvent
from app.models.source_health import SourceHealth
from app.models.watch import WatchRule, WatchTarget

__all__ = [
    "Area",
    "AreaCode",
    "AvailabilityEpisode",
    "AvailabilityState",
    "AvailabilityStatus",
    "Base",
    "Cafe",
    "NotificationChannel",
    "NotificationEvent",
    "NotificationEventType",
    "NotificationStatus",
    "Program",
    "Session",
    "SourceHealth",
    "SourceHealthStatus",
    "WatchPriority",
    "WatchRule",
    "WatchStatus",
    "WatchTarget",
]
