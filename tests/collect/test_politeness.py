"""T4/T5/T6 — 최소 간격 · 동시성 상한 · robots.txt."""

from __future__ import annotations

import asyncio

import pytest
from tests.collect.conftest import FakeClock

from escape_alert.collect.politeness import HostThrottle, RobotsPolicy, host_of


def test_host_of_extracts_the_netloc() -> None:
    assert host_of("https://Doomescape.com/a?b=1") == "doomescape.com"
    assert host_of("https://www.example.test:8443/x") == "www.example.test:8443"


async def test_first_request_does_not_wait() -> None:
    clock = FakeClock()
    throttle = HostThrottle(min_interval=30.0, clock=clock.time, sleeper=clock.sleep, jitter=0.0)
    assert await throttle.wait("a.test") == 0.0


async def test_consecutive_requests_respect_the_minimum_interval() -> None:
    clock = FakeClock()
    throttle = HostThrottle(min_interval=30.0, clock=clock.time, sleeper=clock.sleep, jitter=0.0)
    await throttle.wait("a.test")
    delay = await throttle.wait("a.test")
    assert delay == pytest.approx(30.0)


async def test_time_already_elapsed_counts_towards_the_interval() -> None:
    clock = FakeClock()
    throttle = HostThrottle(min_interval=30.0, clock=clock.time, sleeper=clock.sleep, jitter=0.0)
    await throttle.wait("a.test")
    clock.advance(25.0)
    assert await throttle.wait("a.test") == pytest.approx(5.0)


async def test_no_wait_when_enough_time_has_passed() -> None:
    clock = FakeClock()
    throttle = HostThrottle(min_interval=30.0, clock=clock.time, sleeper=clock.sleep, jitter=0.0)
    await throttle.wait("a.test")
    clock.advance(60.0)
    assert await throttle.wait("a.test") == 0.0


async def test_hosts_are_throttled_independently() -> None:
    clock = FakeClock()
    throttle = HostThrottle(min_interval=30.0, clock=clock.time, sleeper=clock.sleep, jitter=0.0)
    await throttle.wait("a.test")
    assert await throttle.wait("b.test") == 0.0


async def test_jitter_adds_at_most_the_configured_amount() -> None:
    clock = FakeClock()
    throttle = HostThrottle(min_interval=10.0, clock=clock.time, sleeper=clock.sleep, jitter=2.0)
    await throttle.wait("a.test")
    delay = await throttle.wait("a.test")
    assert 10.0 <= delay <= 12.0


async def test_concurrency_is_capped_per_host() -> None:
    throttle = HostThrottle(min_interval=0.0, max_concurrency=2)
    live = 0
    peak = 0

    async def worker() -> None:
        nonlocal live, peak
        async with throttle.semaphore("a.test"):
            live += 1
            peak = max(peak, live)
            await asyncio.sleep(0)
            live -= 1

    await asyncio.gather(*(worker() for _ in range(8)))
    assert peak <= 2


@pytest.mark.parametrize("kwargs", [{"min_interval": -1.0}, {"max_concurrency": 0}])
def test_invalid_throttle_settings_are_rejected(kwargs: object) -> None:
    with pytest.raises(ValueError):
        HostThrottle(**{"min_interval": 1.0, **kwargs})  # type: ignore[arg-type]


def test_robots_disallow_is_respected() -> None:
    policy = RobotsPolicy(user_agent="escape-alert")
    policy.remember("a.test", "User-agent: *\nDisallow: /private", 200)
    assert policy.allows("https://a.test/private/x") is False
    assert policy.allows("https://a.test/public") is True


def test_robots_allow_all() -> None:
    policy = RobotsPolicy(user_agent="escape-alert")
    policy.remember("doom.test", "User-agent:*\nAllow:/", 200)
    assert policy.allows("https://doom.test/layout/res/home.php") is True


def test_missing_robots_allows_everything() -> None:
    policy = RobotsPolicy(user_agent="escape-alert")
    policy.remember("a.test", None, 404)
    assert policy.allows("https://a.test/anything") is True
    assert policy.warnings == []


def test_unreachable_robots_allows_but_warns() -> None:
    # robots.txt 일시 장애로 감시가 멈추는 편이 더 나쁘다. 다만 조용히 넘어가지는 않는다.
    policy = RobotsPolicy(user_agent="escape-alert")
    policy.remember("a.test", None, 0)
    assert policy.allows("https://a.test/anything") is True
    assert any("unavailable" in w for w in policy.warnings)


def test_unknown_host_is_allowed_until_checked() -> None:
    assert RobotsPolicy(user_agent="escape-alert").allows("https://never-seen.test/x") is True


def test_cache_expires_after_the_ttl() -> None:
    clock = FakeClock()
    policy = RobotsPolicy(user_agent="escape-alert", ttl=100.0, clock=clock.time)
    policy.remember("a.test", "User-agent: *\nDisallow:", 200)
    assert policy.is_cached("a.test") is True
    clock.advance(101.0)
    assert policy.is_cached("a.test") is False


async def test_waiting_does_not_compound_across_requests() -> None:
    """대기 시각을 잘못 기록하면 요청마다 간격이 늘어나 주기 안에 못 끝난다."""
    clock = FakeClock()
    throttle = HostThrottle(min_interval=1.0, clock=clock.time, sleeper=clock.sleep, jitter=0.0)
    for _ in range(4):
        await throttle.wait("a.test")
    # 첫 요청은 대기 없음, 이후 세 번이 각각 1초. 누적되면 1+2+3=6 이 된다.
    assert clock.total_slept == pytest.approx(3.0)


async def test_interval_is_measured_from_the_request_start() -> None:
    clock = FakeClock()
    throttle = HostThrottle(min_interval=10.0, clock=clock.time, sleeper=clock.sleep, jitter=0.0)
    await throttle.wait("a.test")
    clock.advance(4.0)  # 요청이 4초 걸렸다
    assert await throttle.wait("a.test") == pytest.approx(6.0)
    clock.advance(4.0)
    assert await throttle.wait("a.test") == pytest.approx(6.0)
