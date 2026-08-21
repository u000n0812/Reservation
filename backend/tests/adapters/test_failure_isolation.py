"""One failing source must never disturb another (REQUIREMENTS.md 7)."""

import asyncio

import pytest

from app.adapters.errors import SourceUnavailableError
from app.adapters.fake import FakeCafeAdapter
from app.adapters.isolation import (
    gather_availability,
    gather_health,
    resolve_availability,
    safe_health_check,
)
from app.models.enums import AvailabilityStatus


async def test_source_a_failing_does_not_stop_source_b(
    fake_source: FakeCafeAdapter, second_fake_source: FakeCafeAdapter
) -> None:
    session_a = fake_source.all_sessions()[0]
    session_b = second_fake_source.all_sessions()[0]

    fake_source.fail_with(SourceUnavailableError("A is down"))
    second_fake_source.set_status(session_b, AvailabilityStatus.AVAILABLE)

    results = await gather_availability(
        [(fake_source, session_a), (second_fake_source, session_b)]
    )

    assert results[0].status is AvailabilityStatus.ERROR
    assert results[1].status is AvailabilityStatus.AVAILABLE
    # B was genuinely reached, not merely defaulted.
    assert second_fake_source.call_counts["get_availability"] == 1
    assert second_fake_source.call_counts["verify_bookable"] == 1


async def test_a_failing_source_does_not_hide_a_cancellation_elsewhere(
    fake_source: FakeCafeAdapter, second_fake_source: FakeCafeAdapter
) -> None:
    """The case that matters: A is broken while B has just freed a seat."""
    broken_session = fake_source.all_sessions()[0]
    fake_source.fail_with(RuntimeError("unexpected adapter bug"))

    healthy_sessions = second_fake_source.all_sessions()[:3]
    second_fake_source.set_status(healthy_sessions[0], AvailabilityStatus.SOLD_OUT)
    second_fake_source.set_status(healthy_sessions[1], AvailabilityStatus.AVAILABLE)
    second_fake_source.set_status(healthy_sessions[2], AvailabilityStatus.NOT_OPEN)

    calls = [(fake_source, broken_session)] + [
        (second_fake_source, session) for session in healthy_sessions
    ]
    results = await gather_availability(calls)

    assert [result.status for result in results] == [
        AvailabilityStatus.ERROR,
        AvailabilityStatus.SOLD_OUT,
        AvailabilityStatus.AVAILABLE,
        AvailabilityStatus.NOT_OPEN,
    ]


async def test_results_keep_the_order_of_the_calls(
    fake_source: FakeCafeAdapter, second_fake_source: FakeCafeAdapter
) -> None:
    sessions_a = fake_source.all_sessions()[:2]
    sessions_b = second_fake_source.all_sessions()[:2]
    fake_source.set_status(sessions_a[0], AvailabilityStatus.CLOSED)
    fake_source.set_status(sessions_a[1], AvailabilityStatus.UNKNOWN)
    second_fake_source.fail_with(SourceUnavailableError("B is down"))

    results = await gather_availability(
        [
            (fake_source, sessions_a[0]),
            (second_fake_source, sessions_b[0]),
            (fake_source, sessions_a[1]),
            (second_fake_source, sessions_b[1]),
        ]
    )

    assert [result.status for result in results] == [
        AvailabilityStatus.CLOSED,
        AvailabilityStatus.ERROR,
        AvailabilityStatus.UNKNOWN,
        AvailabilityStatus.ERROR,
    ]


async def test_every_source_failing_still_returns_one_result_each(
    fake_source: FakeCafeAdapter, second_fake_source: FakeCafeAdapter
) -> None:
    fake_source.fail_with(SourceUnavailableError("down"))
    second_fake_source.fail_with(SourceUnavailableError("also down"))

    results = await gather_availability(
        [
            (fake_source, fake_source.all_sessions()[0]),
            (second_fake_source, second_fake_source.all_sessions()[0]),
        ]
    )

    assert len(results) == 2
    assert all(result.status is AvailabilityStatus.ERROR for result in results)


async def test_a_hanging_source_can_be_bounded_without_affecting_others(
    second_fake_source: FakeCafeAdapter,
) -> None:
    """A source that never answers is contained by a timeout, not by luck."""

    class HangingAdapter(FakeCafeAdapter):
        async def get_availability(self, session):
            await asyncio.sleep(60)
            raise AssertionError("should never get here")

    hanging = HangingAdapter(adapter_key="fake-hanging", programs=second_fake_source.programs)
    hanging_session = second_fake_source.all_sessions()[0]
    healthy_session = second_fake_source.all_sessions()[1]
    second_fake_source.set_status(healthy_session, AvailabilityStatus.AVAILABLE)

    async def bounded() -> AvailabilityStatus:
        try:
            async with asyncio.timeout(0.05):
                return (await resolve_availability(hanging, hanging_session)).status
        except TimeoutError:
            return AvailabilityStatus.ERROR

    hanging_status, healthy_result = await asyncio.gather(
        bounded(), resolve_availability(second_fake_source, healthy_session)
    )

    assert hanging_status is AvailabilityStatus.ERROR
    assert healthy_result.status is AvailabilityStatus.AVAILABLE


async def test_health_checks_are_isolated(
    fake_source: FakeCafeAdapter, second_fake_source: FakeCafeAdapter
) -> None:
    fake_source.fail_with(SourceUnavailableError("A is down"))

    results = await gather_health([fake_source, second_fake_source])

    assert results[0].healthy is False
    assert results[1].healthy is True
    assert results[0].detail is not None


async def test_a_failing_health_check_does_not_raise(fake_source: FakeCafeAdapter) -> None:
    fake_source.fail_with(RuntimeError("kaboom"))
    result = await safe_health_check(fake_source)

    assert result.healthy is False
    assert result.checked_at.tzinfo is not None


async def test_malformed_call_list_is_rejected_rather_than_silently_truncated() -> None:
    """Silently dropping a watched slot would be worse than failing loudly."""
    with pytest.raises((TypeError, ValueError)):
        await gather_availability([("not-an-adapter-pair",)])  # type: ignore[list-item]
