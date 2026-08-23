"""수집기 조립.

스크립트와 Stage 6 스케줄러가 같은 조립 경로를 쓰므로,
설정값이 실제로 수집기에 꽂히는지 확인한다. 네트워크는 타지 않는다.
"""

from __future__ import annotations

from escape_alert.collect.factory import build_collector
from escape_alert.config.loader import load_config


async def test_settings_reach_the_assembled_collector() -> None:
    config = load_config()
    async with build_collector(config) as collector:
        assert collector.planner is not None
        assert collector.planner.lookahead_days == config.settings.lookahead_days
        assert collector.planner.hot_window_days == config.settings.hot_window_days
        assert collector.planner.batch_size == config.settings.sweep_batch_size

        throttle = collector.fetcher.throttle
        assert throttle.min_interval == config.settings.min_host_interval_seconds
        assert throttle.max_concurrency == config.settings.max_concurrency_per_host

        assert collector.fetcher.user_agent == config.settings.user_agent
        assert collector.fetcher.client.timeout.read == config.settings.request_timeout_seconds
        assert collector.breaker.failure_threshold >= 1


async def test_every_configured_cafe_is_reachable_through_the_registry() -> None:
    config = load_config()
    async with build_collector(config) as collector:
        for cafe in config.enabled_cafes:
            assert cafe.adapter_id in collector.registry


async def test_no_browser_fetcher_by_default() -> None:
    # requires_js 카페가 없으므로 브라우저 수집기를 붙이지 않는다.
    config = load_config()
    async with build_collector(config) as collector:
        assert collector.fetcher.browser_fetcher is None


async def test_client_is_closed_on_exit() -> None:
    config = load_config()
    async with build_collector(config) as collector:
        client = collector.fetcher.client
    assert client.is_closed
