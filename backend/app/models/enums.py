"""Domain enumerations shared across EscapeWatch models."""

from enum import StrEnum


class AreaCode(StrEnum):
    """Supported areas (REQUIREMENTS.md 2)."""

    GANGNAM = "GANGNAM"
    HONGDAE = "HONGDAE"


class AvailabilityStatus(StrEnum):
    """Normalised availability status (REQUIREMENTS.md 3).

    ``ERROR`` and ``UNKNOWN`` mean "could not decide this time", never "sold out".
    """

    AVAILABLE = "AVAILABLE"
    SOLD_OUT = "SOLD_OUT"
    NOT_OPEN = "NOT_OPEN"
    CLOSED = "CLOSED"
    UNKNOWN = "UNKNOWN"
    ERROR = "ERROR"


#: Statuses that close an open Availability Episode (REQUIREMENTS.md 4.2).
EPISODE_CLOSING_STATUSES = frozenset(
    {
        AvailabilityStatus.SOLD_OUT,
        AvailabilityStatus.NOT_OPEN,
        AvailabilityStatus.CLOSED,
    }
)

#: Statuses that leave an open Episode untouched (REQUIREMENTS.md 4.2).
EPISODE_INCONCLUSIVE_STATUSES = frozenset(
    {
        AvailabilityStatus.UNKNOWN,
        AvailabilityStatus.ERROR,
    }
)


class WatchPriority(StrEnum):
    """Watch priority (REQUIREMENTS.md 5). Never overrides a source rate limit."""

    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class WatchStatus(StrEnum):
    """Pause / resume state of a watch rule (REQUIREMENTS.md 8)."""

    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"


class NotificationChannel(StrEnum):
    """Notification channels (REQUIREMENTS.md 6.1)."""

    BROWSER = "BROWSER"
    SOUND = "SOUND"
    DISCORD = "DISCORD"


class NotificationEventType(StrEnum):
    """Why a notification was raised."""

    CANCELLATION_DETECTED = "CANCELLATION_DETECTED"
    INITIAL_AVAILABLE = "INITIAL_AVAILABLE"
    REPEAT_WHILE_AVAILABLE = "REPEAT_WHILE_AVAILABLE"
    TEST = "TEST"


class NotificationStatus(StrEnum):
    """Delivery outcome of a notification event."""

    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"


class SourceHealthStatus(StrEnum):
    """Health of a cafe source adapter."""

    OK = "OK"
    ERROR = "ERROR"
    UNKNOWN = "UNKNOWN"
