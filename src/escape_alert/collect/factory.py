"""설정에서 실제 수집기를 조립한다.

여기 모아 두면 스크립트와 Stage 6 의 스케줄러가 같은 조립 경로를 쓴다.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx

from escape_alert.adapters import registry as default_registry
from escape_alert.adapters.registry import AdapterRegistry
from escape_alert.collect.circuit import CircuitBreaker
from escape_alert.collect.collector import Collector
from escape_alert.collect.fetcher import BrowserFetcher, HttpFetcher
from escape_alert.collect.politeness import HostThrottle, RobotsPolicy
from escape_alert.collect.sweep import SweepPlanner
from escape_alert.config.loader import AppConfig


@asynccontextmanager
async def build_collector(
    config: AppConfig,
    *,
    registry: AdapterRegistry | None = None,
    browser_fetcher: BrowserFetcher | None = None,
) -> AsyncIterator[Collector]:
    settings = config.settings
    async with httpx.AsyncClient(
        timeout=settings.request_timeout_seconds,
        follow_redirects=True,
        headers={"User-Agent": settings.user_agent},
    ) as client:
        yield Collector(
            config=config,
            registry=registry or default_registry,
            fetcher=HttpFetcher(
                client=client,
                throttle=HostThrottle(
                    min_interval=settings.min_host_interval_seconds,
                    max_concurrency=settings.max_concurrency_per_host,
                    jitter=0.5,
                ),
                robots=RobotsPolicy(user_agent=settings.user_agent),
                user_agent=settings.user_agent,
                browser_fetcher=browser_fetcher,
            ),
            breaker=CircuitBreaker(failure_threshold=3, cooldown=300.0),
            planner=SweepPlanner(
                lookahead_days=settings.lookahead_days,
                hot_window_days=settings.hot_window_days,
                batch_size=settings.sweep_batch_size,
            ),
        )
