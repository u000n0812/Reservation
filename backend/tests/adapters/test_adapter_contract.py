"""The contract every source adapter must satisfy.

These tests are deliberately written against ``CafeAdapter`` only — no fake-specific
behaviour — so a real adapter can be dropped into ``ADAPTER_FACTORIES`` and held to
exactly the same bar.
"""

from dataclasses import FrozenInstanceError
from datetime import date, datetime, time, timedelta
from urllib.parse import urlparse

import pytest

from app.adapters.base import (
    AvailabilityResult,
    CafeAdapter,
    HealthCheckResult,
    ProgramInfo,
    ProviderAdapter,
    SessionInfo,
)
from app.adapters.isolation import resolve_availability, safe_get_availability, safe_health_check
from app.models.enums import AvailabilityStatus


async def _any_session(adapter: CafeAdapter) -> SessionInfo:
    """First slot the adapter advertises, across all programs and dates."""
    for program in await adapter.list_programs():
        for offset in range(60):
            on_date = date(2026, 9, 1) + timedelta(days=offset)
            sessions = await adapter.list_sessions(program.external_id, on_date)
            if sessions:
                return sessions[0]
    raise AssertionError("adapter advertised no sessions at all")


# --- interface shape ------------------------------------------------------


def test_provider_adapter_is_the_same_contract() -> None:
    assert ProviderAdapter is CafeAdapter


def test_every_required_method_is_declared() -> None:
    required = {
        "list_programs",
        "list_sessions",
        "get_availability",
        "verify_bookable",
        "get_booking_url",
        "health_check",
    }
    assert required <= set(CafeAdapter.__abstractmethods__)


def test_an_incomplete_adapter_cannot_be_instantiated() -> None:
    class Incomplete(CafeAdapter):
        adapter_key = "incomplete"

        async def list_programs(self) -> list[ProgramInfo]:
            return []

    with pytest.raises(TypeError):
        Incomplete()  # type: ignore[abstract]


def test_adapter_declares_key_and_rate_limit(adapter_under_test: CafeAdapter) -> None:
    assert isinstance(adapter_under_test.adapter_key, str)
    assert adapter_under_test.adapter_key
    # A source must state a floor for polling; priority never shortens it.
    assert adapter_under_test.min_poll_interval_seconds > 0


# --- list_programs --------------------------------------------------------


async def test_list_programs_returns_program_info(adapter_under_test: CafeAdapter) -> None:
    programs = await adapter_under_test.list_programs()

    assert isinstance(programs, list)
    assert programs, "adapter must advertise at least one program"
    for program in programs:
        assert isinstance(program, ProgramInfo)
        assert isinstance(program.external_id, str) and program.external_id
        assert isinstance(program.name, str) and program.name


async def test_program_external_ids_are_unique(adapter_under_test: CafeAdapter) -> None:
    programs = await adapter_under_test.list_programs()
    ids = [program.external_id for program in programs]
    assert len(ids) == len(set(ids))


# --- list_sessions --------------------------------------------------------


async def test_list_sessions_returns_session_info(adapter_under_test: CafeAdapter) -> None:
    session = await _any_session(adapter_under_test)

    assert isinstance(session, SessionInfo)
    assert isinstance(session.external_id, str) and session.external_id
    assert isinstance(session.session_date, date)
    assert isinstance(session.start_time, time)
    assert isinstance(session.program_external_id, str)


async def test_sessions_belong_to_the_requested_program_and_date(
    adapter_under_test: CafeAdapter,
) -> None:
    session = await _any_session(adapter_under_test)
    sessions = await adapter_under_test.list_sessions(
        session.program_external_id, session.session_date
    )

    assert sessions
    for item in sessions:
        assert item.program_external_id == session.program_external_id
        assert item.session_date == session.session_date


async def test_session_external_ids_are_unique_within_a_day(
    adapter_under_test: CafeAdapter,
) -> None:
    session = await _any_session(adapter_under_test)
    sessions = await adapter_under_test.list_sessions(
        session.program_external_id, session.session_date
    )
    ids = [item.external_id for item in sessions]
    assert len(ids) == len(set(ids))


async def test_unknown_program_yields_no_sessions(adapter_under_test: CafeAdapter) -> None:
    sessions = await adapter_under_test.list_sessions("no-such-program", date(2026, 9, 1))
    assert sessions == []


async def test_a_date_the_cafe_does_not_run_yields_no_sessions(
    adapter_under_test: CafeAdapter,
) -> None:
    programs = await adapter_under_test.list_programs()
    sessions = await adapter_under_test.list_sessions(
        programs[0].external_id, date(1999, 1, 1)
    )
    assert sessions == []


# --- get_availability -----------------------------------------------------


async def test_get_availability_returns_a_normalised_status(
    adapter_under_test: CafeAdapter,
) -> None:
    session = await _any_session(adapter_under_test)
    result = await adapter_under_test.get_availability(session)

    assert isinstance(result, AvailabilityResult)
    assert isinstance(result.status, AvailabilityStatus)
    assert result.observed_at.tzinfo is not None, "observations must be timezone-aware"


async def test_availability_result_is_immutable() -> None:
    result = AvailabilityResult(status=AvailabilityStatus.SOLD_OUT)
    with pytest.raises(FrozenInstanceError):
        result.status = AvailabilityStatus.AVAILABLE  # type: ignore[misc]


# --- verify_bookable ------------------------------------------------------


async def test_verify_bookable_returns_a_bool(adapter_under_test: CafeAdapter) -> None:
    session = await _any_session(adapter_under_test)
    assert isinstance(await adapter_under_test.verify_bookable(session), bool)


# --- get_booking_url ------------------------------------------------------


async def test_booking_url_is_a_usable_http_url(adapter_under_test: CafeAdapter) -> None:
    session = await _any_session(adapter_under_test)
    url = await adapter_under_test.get_booking_url(session)

    assert isinstance(url, str)
    parsed = urlparse(url)
    assert parsed.scheme in {"http", "https"}
    assert parsed.netloc


async def test_booking_url_is_stable_for_the_same_session(
    adapter_under_test: CafeAdapter,
) -> None:
    session = await _any_session(adapter_under_test)
    first = await adapter_under_test.get_booking_url(session)
    second = await adapter_under_test.get_booking_url(session)
    assert first == second


# --- health_check ---------------------------------------------------------


async def test_health_check_returns_a_result(adapter_under_test: CafeAdapter) -> None:
    result = await adapter_under_test.health_check()

    assert isinstance(result, HealthCheckResult)
    assert isinstance(result.healthy, bool)
    assert isinstance(result.checked_at, datetime)
    assert result.checked_at.tzinfo is not None


# --- error handling -------------------------------------------------------


async def test_a_failing_adapter_never_reports_sold_out(
    adapter_under_test: CafeAdapter,
) -> None:
    """The single most important rule: a broken lookup is ERROR, not SOLD_OUT."""
    session = await _any_session(adapter_under_test)

    class Broken(CafeAdapter):
        adapter_key = "broken"

        async def list_programs(self):
            raise RuntimeError("boom")

        async def list_sessions(self, program_external_id, on_date):
            raise RuntimeError("boom")

        async def get_availability(self, session):
            raise RuntimeError("boom")

        async def verify_bookable(self, session):
            raise RuntimeError("boom")

        async def get_booking_url(self, session):
            raise RuntimeError("boom")

        async def health_check(self):
            raise RuntimeError("boom")

    result = await safe_get_availability(Broken(), session)
    assert result.status is AvailabilityStatus.ERROR
    assert result.status is not AvailabilityStatus.SOLD_OUT

    health = await safe_health_check(Broken())
    assert health.healthy is False


async def test_resolved_availability_is_always_one_of_the_six(
    adapter_under_test: CafeAdapter,
) -> None:
    session = await _any_session(adapter_under_test)
    result = await resolve_availability(adapter_under_test, session)
    assert result.status in set(AvailabilityStatus)
