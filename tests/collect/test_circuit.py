"""T7 — 서킷 브레이커."""

from __future__ import annotations

import pytest
from tests.collect.conftest import FakeClock

from escape_alert.collect.circuit import CircuitBreaker, CircuitState


def make(clock: FakeClock, **kwargs: float) -> CircuitBreaker:
    return CircuitBreaker(clock=clock.time, **kwargs)  # type: ignore[arg-type]


def test_starts_closed_and_allows() -> None:
    breaker = make(FakeClock())
    assert breaker.state("doom") is CircuitState.CLOSED
    assert breaker.allows("doom") is True


def test_opens_after_the_failure_threshold() -> None:
    breaker = make(FakeClock(), failure_threshold=3)
    for _ in range(2):
        breaker.record_failure("doom")
    assert breaker.allows("doom") is True
    breaker.record_failure("doom")
    assert breaker.state("doom") is CircuitState.OPEN
    assert breaker.allows("doom") is False


def test_success_resets_the_failure_count() -> None:
    breaker = make(FakeClock(), failure_threshold=3)
    breaker.record_failure("doom")
    breaker.record_failure("doom")
    breaker.record_success("doom")
    breaker.record_failure("doom")
    assert breaker.allows("doom") is True


def test_half_open_after_cooldown_allows_exactly_one_probe() -> None:
    clock = FakeClock()
    breaker = make(clock, failure_threshold=1, cooldown=300.0)
    breaker.record_failure("doom")
    assert breaker.allows("doom") is False

    clock.advance(300.0)
    assert breaker.state("doom") is CircuitState.HALF_OPEN
    assert breaker.allows("doom") is True, "쿨다운 후 한 번은 떠봐야 한다"
    assert breaker.allows("doom") is False, "half-open 에서 두 번 통과시키면 안 된다"


def test_successful_probe_closes_the_circuit() -> None:
    clock = FakeClock()
    breaker = make(clock, failure_threshold=1, cooldown=100.0)
    breaker.record_failure("doom")
    clock.advance(100.0)
    breaker.allows("doom")
    breaker.record_success("doom")
    assert breaker.state("doom") is CircuitState.CLOSED
    assert breaker.allows("doom") is True


def test_failed_probe_restarts_the_cooldown() -> None:
    clock = FakeClock()
    breaker = make(clock, failure_threshold=1, cooldown=100.0)
    breaker.record_failure("doom")
    clock.advance(100.0)
    breaker.allows("doom")
    breaker.record_failure("doom")
    assert breaker.state("doom") is CircuitState.OPEN
    assert breaker.retry_after("doom") == pytest.approx(100.0)


def test_cafes_are_tracked_separately() -> None:
    breaker = make(FakeClock(), failure_threshold=1)
    breaker.record_failure("doom")
    assert breaker.allows("doom") is False
    assert breaker.allows("jigubyeol") is True


def test_retry_after_is_zero_while_closed() -> None:
    assert make(FakeClock()).retry_after("doom") == 0.0


@pytest.mark.parametrize("kwargs", [{"failure_threshold": 0}, {"cooldown": -1.0}])
def test_invalid_settings_are_rejected(kwargs: dict[str, float]) -> None:
    with pytest.raises(ValueError):
        CircuitBreaker(**kwargs)  # type: ignore[arg-type]
