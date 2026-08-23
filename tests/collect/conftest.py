"""수집기 테스트 공통 도구.

시계에 의존하는 테스트가 실제로 기다리면 스위트가 느려지고 불안정해진다.
가짜 시계와 가짜 sleep 을 주입해 **논리만** 검증한다.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FakeClock:
    """주입 가능한 단조 시계. ``sleep`` 이 호출되면 그만큼 시계가 흐른다."""

    now: float = 0.0
    slept: list[float] = field(default_factory=list)

    def time(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds

    def advance(self, seconds: float) -> None:
        self.now += seconds

    @property
    def total_slept(self) -> float:
        return sum(self.slept)
