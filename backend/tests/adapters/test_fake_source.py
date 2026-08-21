"""The fake source can reach every state the monitoring logic has to cope with."""

from datetime import date, time

import pytest

from app.adapters.errors import SourceParseError, SourceUnavailableError
from app.adapters.fake import FakeCafeAdapter, build_fake_source, build_unavailable_source
from app.adapters.isolation import resolve_availability, safe_get_availability
from app.models.enums import AvailabilityStatus


async def test_fixture_spans_multiple_programs_dates_and_slots(
    fake_source: FakeCafeAdapter,
) -> None:
    programs = await fake_source.list_programs()
    assert len(programs) >= 2

    sessions = fake_source.all_sessions()
    assert len({item.program_external_id for item in sessions}) >= 2
    assert len({item.session_date for item in sessions}) >= 2
    assert len({item.start_time for item in sessions}) >= 2


async def test_sessions_are_listed_per_program_and_date(fake_source: FakeCafeAdapter) -> None:
    sessions = await fake_source.list_sessions("theme-a", date(2026, 9, 1))

    assert [item.start_time for item in sessions] == [time(14, 0), time(16, 30), time(19, 0)]
    assert all(item.session_date == date(2026, 9, 1) for item in sessions)


@pytest.mark.parametrize("status", list(AvailabilityStatus))
async def test_every_status_can_be_scripted(
    fake_source: FakeCafeAdapter, status: AvailabilityStatus
) -> None:
    session = fake_source.all_sessions()[0]
    fake_source.set_status(session, status)

    result = await fake_source.get_availability(session)
    assert result.status is status


async def test_statuses_are_independent_per_session(fake_source: FakeCafeAdapter) -> None:
    first, second, third = fake_source.all_sessions()[:3]
    fake_source.set_status(first, AvailabilityStatus.AVAILABLE)
    fake_source.set_status(second, AvailabilityStatus.NOT_OPEN)
    fake_source.set_status(third, AvailabilityStatus.CLOSED)

    assert (await fake_source.get_availability(first)).status is AvailabilityStatus.AVAILABLE
    assert (await fake_source.get_availability(second)).status is AvailabilityStatus.NOT_OPEN
    assert (await fake_source.get_availability(third)).status is AvailabilityStatus.CLOSED


async def test_unscripted_sessions_use_the_default_status(fake_source: FakeCafeAdapter) -> None:
    session = fake_source.all_sessions()[0]
    assert (await fake_source.get_availability(session)).status is AvailabilityStatus.SOLD_OUT


async def test_available_slot_verifies_and_resolves_to_available(
    fake_source: FakeCafeAdapter,
) -> None:
    session = fake_source.all_sessions()[0]
    fake_source.set_status(session, AvailabilityStatus.AVAILABLE)

    assert await fake_source.verify_bookable(session) is True
    assert (await resolve_availability(fake_source, session)).status is (
        AvailabilityStatus.AVAILABLE
    )


async def test_listing_says_available_but_verification_says_no(
    fake_source: FakeCafeAdapter,
) -> None:
    """A contradicted listing is UNKNOWN — never AVAILABLE, and never SOLD_OUT."""
    session = fake_source.all_sessions()[0]
    fake_source.set_status(session, AvailabilityStatus.AVAILABLE)
    fake_source.set_bookable(session, False)

    result = await resolve_availability(fake_source, session)

    assert result.status is AvailabilityStatus.UNKNOWN
    assert result.status is not AvailabilityStatus.SOLD_OUT


async def test_verification_failure_resolves_to_error(fake_source: FakeCafeAdapter) -> None:
    session = fake_source.all_sessions()[0]
    fake_source.set_status(session, AvailabilityStatus.AVAILABLE)
    fake_source.raise_on_verify = SourceUnavailableError("verify endpoint down")

    result = await resolve_availability(fake_source, session)

    assert result.status is AvailabilityStatus.ERROR
    assert result.status is not AvailabilityStatus.SOLD_OUT


async def test_verification_is_skipped_for_non_available_statuses(
    fake_source: FakeCafeAdapter,
) -> None:
    """No point re-checking a slot the listing already says is unavailable."""
    session = fake_source.all_sessions()[0]
    fake_source.set_status(session, AvailabilityStatus.SOLD_OUT)

    await resolve_availability(fake_source, session)

    assert fake_source.call_counts["verify_bookable"] == 0


@pytest.mark.parametrize(
    "exc", [SourceUnavailableError("timeout"), SourceParseError("bad json"), RuntimeError("bug")]
)
async def test_any_lookup_failure_becomes_error(
    fake_source: FakeCafeAdapter, exc: Exception
) -> None:
    session = fake_source.all_sessions()[0]
    fake_source.fail_with(exc)

    result = await safe_get_availability(fake_source, session)

    assert result.status is AvailabilityStatus.ERROR
    assert result.status is not AvailabilityStatus.SOLD_OUT


async def test_booking_url_identifies_the_slot(fake_source: FakeCafeAdapter) -> None:
    session = fake_source.all_sessions()[0]
    url = await fake_source.get_booking_url(session)

    assert session.program_external_id in url
    assert session.session_date.isoformat() in url


async def test_unhealthy_source_reports_unhealthy(fake_source: FakeCafeAdapter) -> None:
    fake_source.healthy = False
    result = await fake_source.health_check()

    assert result.healthy is False
    assert result.detail is not None


async def test_broken_source_helper_fails_every_lookup() -> None:
    broken = build_unavailable_source()
    session = build_fake_source().all_sessions()[0]

    result = await safe_get_availability(broken, session)
    assert result.status is AvailabilityStatus.ERROR


async def test_recover_restores_normal_operation(fake_source: FakeCafeAdapter) -> None:
    session = fake_source.all_sessions()[0]
    fake_source.set_status(session, AvailabilityStatus.AVAILABLE)
    fake_source.fail_with(SourceUnavailableError("outage"))
    assert (await safe_get_availability(fake_source, session)).status is AvailabilityStatus.ERROR

    fake_source.recover()

    assert (await safe_get_availability(fake_source, session)).status is (
        AvailabilityStatus.AVAILABLE
    )
