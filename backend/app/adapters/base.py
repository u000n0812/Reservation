"""The source adapter contract.

Everything site-specific — endpoints, selectors, payload shapes — lives behind this
interface. Core monitoring code only ever sees the plain DTOs defined here and the
six normalised statuses from ``AvailabilityStatus`` (ARCHITECTURE.md 3.1).

The DTOs are deliberately not ORM models: an adapter must not need a database
session, and core decides what to persist.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime, time

from app.core.time import now_utc
from app.models.enums import AvailabilityStatus


@dataclass(frozen=True, slots=True)
class ProgramInfo:
    """A theme/program as the source describes it."""

    external_id: str
    name: str
    booking_url: str | None = None


@dataclass(frozen=True, slots=True)
class SessionInfo:
    """A single time slot as the source describes it.

    ``session_date`` and ``start_time`` are Asia/Seoul wall-clock values, matching
    how cafes publish their timetables.
    """

    external_id: str
    program_external_id: str
    session_date: date
    start_time: time
    capacity: int | None = None


@dataclass(frozen=True, slots=True)
class AvailabilityResult:
    """One normalised availability observation.

    ``detail`` is free-form diagnostic text for operators. It must never carry
    secrets, and it is not used for any decision.
    """

    status: AvailabilityStatus
    observed_at: datetime = field(default_factory=now_utc)
    detail: str | None = None

    @classmethod
    def error(cls, detail: str | None = None) -> "AvailabilityResult":
        return cls(status=AvailabilityStatus.ERROR, detail=detail)


@dataclass(frozen=True, slots=True)
class HealthCheckResult:
    """Outcome of probing whether a source is responding at all."""

    healthy: bool
    checked_at: datetime = field(default_factory=now_utc)
    detail: str | None = None


class CafeAdapter(ABC):
    """Interface every cafe source must implement (ARCHITECTURE.md 3.2).

    Implementations should prefer an official API, then the booking page's own
    JSON/XHR endpoints, then HTML parsing, and only then browser automation
    (ARCHITECTURE.md 3.3).

    On failure, implementations may either raise a ``SourceError`` or return
    ``AvailabilityStatus.ERROR``. Both are handled identically by
    ``app.adapters.isolation``; neither may ever be reported as ``SOLD_OUT``.
    """

    #: Stable identifier matching ``Cafe.adapter_key`` and SOURCE_CATALOG.md.
    adapter_key: str

    #: Shortest interval the scheduler may poll this source at. A hard limit —
    #: watch priority never shortens it (REQUIREMENTS.md 5).
    min_poll_interval_seconds: float = 60.0

    @abstractmethod
    async def list_programs(self) -> list[ProgramInfo]:
        """Every program this cafe offers."""

    @abstractmethod
    async def list_sessions(self, program_external_id: str, on_date: date) -> list[SessionInfo]:
        """Time slots for one program on one date. Empty list if the cafe is closed."""

    @abstractmethod
    async def get_availability(self, session: SessionInfo) -> AvailabilityResult:
        """Normalised availability of one slot, as advertised by the source.

        A listing that merely looks open is not yet ``AVAILABLE`` to core:
        ``verify_bookable`` has to confirm it (REQUIREMENTS.md 3.2).
        """

    @abstractmethod
    async def verify_bookable(self, session: SessionInfo) -> bool:
        """Re-check that the slot can genuinely be booked right now."""

    @abstractmethod
    async def get_booking_url(self, session: SessionInfo) -> str:
        """Page a user should land on when they act on a notification."""

    @abstractmethod
    async def health_check(self) -> HealthCheckResult:
        """Whether this source is currently responding."""


#: ARCHITECTURE.md names the interface either way; they are the same contract.
ProviderAdapter = CafeAdapter
