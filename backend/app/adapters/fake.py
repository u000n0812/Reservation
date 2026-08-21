"""An in-memory source used to exercise the adapter contract.

This is a test and development double, not a real cafe. It reaches no network and
must never be registered against a real ``Cafe`` row.

It can be driven into any of the six normalised statuses, made to raise instead of
answering, and made unhealthy — which is what lets the contract and isolation tests
cover paths a real source only reaches occasionally.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, time

from app.adapters.base import (
    AvailabilityResult,
    CafeAdapter,
    HealthCheckResult,
    ProgramInfo,
    SessionInfo,
)
from app.adapters.errors import SourceUnavailableError
from app.core.time import now_utc
from app.models.enums import AvailabilityStatus

DEFAULT_BASE_URL = "https://fake-escape.example.com"


@dataclass
class FakeProgram:
    """One program plus the dates and times it runs."""

    external_id: str
    name: str
    dates: list[date]
    start_times: list[time]

    def sessions(self, on_date: date) -> list[SessionInfo]:
        if on_date not in self.dates:
            return []
        return [
            SessionInfo(
                external_id=f"{self.external_id}:{on_date.isoformat()}:{start.strftime('%H%M')}",
                program_external_id=self.external_id,
                session_date=on_date,
                start_time=start,
                capacity=4,
            )
            for start in self.start_times
        ]


@dataclass
class FakeCafeAdapter(CafeAdapter):
    """A scriptable source. Every behaviour is set explicitly by the test."""

    adapter_key: str = "fake-cafe"
    base_url: str = DEFAULT_BASE_URL
    min_poll_interval_seconds: float = 60.0
    programs: list[FakeProgram] = field(default_factory=list)

    #: Status returned for a slot with no explicit entry in ``statuses``.
    default_status: AvailabilityStatus = AvailabilityStatus.SOLD_OUT
    #: Per-session overrides, keyed by ``SessionInfo.external_id``.
    statuses: dict[str, AvailabilityStatus] = field(default_factory=dict)
    #: Per-session bookability overrides. Defaults to "bookable iff AVAILABLE".
    bookable: dict[str, bool] = field(default_factory=dict)

    #: When set, every lookup raises this instead of answering.
    raise_on_call: Exception | None = None
    #: When set, only ``verify_bookable`` raises.
    raise_on_verify: Exception | None = None
    healthy: bool = True

    #: How many times each method was called, so isolation tests can prove that a
    #: sibling source really was reached.
    call_counts: dict[str, int] = field(default_factory=lambda: defaultdict(int))

    def _record(self, method: str) -> None:
        self.call_counts[method] += 1
        if self.raise_on_call is not None:
            raise self.raise_on_call

    # --- scripting helpers -------------------------------------------------

    def set_status(self, session: SessionInfo | str, status: AvailabilityStatus) -> None:
        self.statuses[_key(session)] = status

    def set_bookable(self, session: SessionInfo | str, is_bookable: bool) -> None:
        self.bookable[_key(session)] = is_bookable

    def fail_with(self, exc: Exception) -> None:
        """Make every lookup raise ``exc`` — simulates an outage."""
        self.raise_on_call = exc

    def recover(self) -> None:
        self.raise_on_call = None
        self.raise_on_verify = None
        self.healthy = True

    def all_sessions(self) -> list[SessionInfo]:
        return [
            session
            for program in self.programs
            for on_date in program.dates
            for session in program.sessions(on_date)
        ]

    # --- CafeAdapter contract ---------------------------------------------

    async def list_programs(self) -> list[ProgramInfo]:
        self._record("list_programs")
        return [
            ProgramInfo(
                external_id=program.external_id,
                name=program.name,
                booking_url=f"{self.base_url}/programs/{program.external_id}",
            )
            for program in self.programs
        ]

    async def list_sessions(self, program_external_id: str, on_date: date) -> list[SessionInfo]:
        self._record("list_sessions")
        for program in self.programs:
            if program.external_id == program_external_id:
                return program.sessions(on_date)
        return []

    async def get_availability(self, session: SessionInfo) -> AvailabilityResult:
        self._record("get_availability")
        status = self.statuses.get(session.external_id, self.default_status)
        return AvailabilityResult(
            status=status, observed_at=now_utc(), detail=f"fake source: {status.value}"
        )

    async def verify_bookable(self, session: SessionInfo) -> bool:
        self._record("verify_bookable")
        if self.raise_on_verify is not None:
            raise self.raise_on_verify
        if session.external_id in self.bookable:
            return self.bookable[session.external_id]
        status = self.statuses.get(session.external_id, self.default_status)
        return status is AvailabilityStatus.AVAILABLE

    async def get_booking_url(self, session: SessionInfo) -> str:
        self._record("get_booking_url")
        return (
            f"{self.base_url}/book"
            f"?program={session.program_external_id}"
            f"&date={session.session_date.isoformat()}"
            f"&time={session.start_time.strftime('%H%M')}"
        )

    async def health_check(self) -> HealthCheckResult:
        self.call_counts["health_check"] += 1
        if self.raise_on_call is not None:
            raise self.raise_on_call
        return HealthCheckResult(
            healthy=self.healthy,
            checked_at=now_utc(),
            detail=None if self.healthy else "fake source marked unhealthy",
        )


def _key(session: SessionInfo | str) -> str:
    return session if isinstance(session, str) else session.external_id


def build_fake_source(
    adapter_key: str = "fake-cafe",
    *,
    base_url: str = DEFAULT_BASE_URL,
    dates: list[date] | None = None,
    start_times: list[time] | None = None,
) -> FakeCafeAdapter:
    """A fake cafe with two programs across several dates and time slots."""
    dates = dates or [date(2026, 9, 1), date(2026, 9, 2), date(2026, 9, 3)]
    start_times = start_times or [time(14, 0), time(16, 30), time(19, 0)]

    return FakeCafeAdapter(
        adapter_key=adapter_key,
        base_url=base_url,
        programs=[
            FakeProgram(
                external_id="theme-a",
                name="가짜 테마 A",
                dates=dates,
                start_times=start_times,
            ),
            FakeProgram(
                external_id="theme-b",
                name="가짜 테마 B",
                dates=dates[:2],
                start_times=start_times[:2],
            ),
        ],
    )


def build_unavailable_source(adapter_key: str = "fake-broken") -> FakeCafeAdapter:
    """A fake cafe whose every lookup fails, for isolation tests."""
    adapter = build_fake_source(adapter_key)
    adapter.fail_with(SourceUnavailableError("simulated outage"))
    adapter.healthy = False
    return adapter
