"""요청 예의 — 호스트별 최소 간격 · 지터 · 동시성 상한 · robots.txt.

대상은 소상공인 서버다. 30초 주기로 도는 감시 도구가 그 서버를 괴롭히면 안 된다.
여기 있는 규칙은 성능 최적화가 아니라 **지켜야 할 하한선**이다.
"""

from __future__ import annotations

import asyncio
import random
import time
import urllib.robotparser
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from urllib.parse import urlsplit

#: 테스트에서 실제로 기다리지 않도록 시계와 sleep 을 주입할 수 있게 한다.
Clock = Callable[[], float]
Sleeper = Callable[[float], Awaitable[None]]


@dataclass
class HostThrottle:
    """호스트별 최소 간격 + 지터 + 동시 요청 상한."""

    min_interval: float
    max_concurrency: int = 2
    jitter: float = 0.3
    clock: Clock = time.monotonic
    sleeper: Sleeper = asyncio.sleep
    _last: dict[str, float] = field(default_factory=dict, init=False)
    _locks: dict[str, asyncio.Lock] = field(default_factory=dict, init=False)
    _slots: dict[str, asyncio.Semaphore] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        if self.min_interval < 0:
            raise ValueError("min_interval must not be negative")
        if self.max_concurrency < 1:
            raise ValueError("max_concurrency must be at least 1")

    def semaphore(self, host: str) -> asyncio.Semaphore:
        if host not in self._slots:
            self._slots[host] = asyncio.Semaphore(self.max_concurrency)
        return self._slots[host]

    async def wait(self, host: str) -> float:
        """직전 요청으로부터 최소 간격이 지날 때까지 기다린다. 실제로 잔 시간을 돌려준다."""
        lock = self._locks.setdefault(host, asyncio.Lock())
        async with lock:
            now = self.clock()
            last = self._last.get(host)
            delay = 0.0
            if last is not None:
                target = last + self.min_interval + random.uniform(0, self.jitter)
                delay = max(0.0, target - now)
                if delay:
                    await self.sleeper(delay)
            # 잔 뒤의 현재 시각이 곧 이번 요청의 출발 시각이다.
            # 여기에 delay 를 또 더하면 대기가 매 요청마다 누적된다.
            self._last[host] = self.clock()
            return delay


def host_of(url: str) -> str:
    return urlsplit(url).netloc.lower()


@dataclass
class RobotsPolicy:
    """robots.txt 를 확인하고 캐시한다.

    - 정상 응답: 규칙대로 판정
    - 4xx: 규칙 없음 → 허용 (일반적인 관행)
    - 5xx / 네트워크 오류: 판정 불가 → **허용하되 경고**.
      감시 도구가 robots.txt 일시 장애로 멈추는 편이 더 나쁘다.
    """

    user_agent: str
    ttl: float = 3600.0
    clock: Clock = time.monotonic
    _cache: dict[str, tuple[float, urllib.robotparser.RobotFileParser | None]] = field(
        default_factory=dict, init=False
    )
    warnings: list[str] = field(default_factory=list, init=False)

    def remember(self, host: str, robots_text: str | None, status_code: int) -> None:
        parser: urllib.robotparser.RobotFileParser | None = None
        if status_code and 200 <= status_code < 300 and robots_text is not None:
            parser = urllib.robotparser.RobotFileParser()
            parser.parse(robots_text.splitlines())
        elif status_code >= 500 or status_code == 0:
            self.warnings.append(f"robots.txt unavailable for {host} (status {status_code})")
        self._cache[host] = (self.clock(), parser)

    def is_cached(self, host: str) -> bool:
        entry = self._cache.get(host)
        return entry is not None and self.clock() - entry[0] < self.ttl

    def allows(self, url: str) -> bool:
        entry = self._cache.get(host_of(url))
        if entry is None or entry[1] is None:
            return True
        return entry[1].can_fetch(self.user_agent, url)
