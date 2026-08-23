"""날짜 스윕 분산.

조회 범위가 30일인데 매 주기 전부 훑으면 30초 주기를 감당할 수 없다.
그래서 **임박한 날짜는 매 주기**, 먼 날짜는 **순환**해서 조회한다.

취소는 임박한 날짜일수록 가치가 크다. 오늘 저녁 자리가 났는데 10분 뒤에 알면
이미 늦지만, 3주 뒤 자리는 몇 분 늦어도 문제가 없다. 그래서 이 분배는
성능 타협이 아니라 **요구사항에 맞는 우선순위**다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class SweepPlanner:
    """주기마다 조회할 날짜 목록을 만든다. 순수 함수라 시계가 필요 없다."""

    lookahead_days: int = 30
    hot_window_days: int = 3
    batch_size: int = 3

    def __post_init__(self) -> None:
        if self.lookahead_days < 0:
            raise ValueError("lookahead_days must not be negative")
        if self.hot_window_days < 0:
            raise ValueError("hot_window_days must not be negative")
        if self.batch_size < 1:
            raise ValueError("batch_size must be at least 1")

    @property
    def hot_count(self) -> int:
        """매 주기 조회하는 날짜 수 (오늘 포함)."""
        return min(self.hot_window_days + 1, self.lookahead_days + 1)

    @property
    def cold_count(self) -> int:
        return (self.lookahead_days + 1) - self.hot_count

    @property
    def cycles_per_full_sweep(self) -> int:
        """먼 날짜 전부를 한 바퀴 도는 데 걸리는 주기 수."""
        if self.cold_count == 0:
            return 1
        return -(-self.cold_count // self.batch_size)

    def plan(self, cycle: int, today: date) -> list[date]:
        """``cycle`` 번째 주기에 조회할 날짜. 항상 오름차순."""
        if cycle < 0:
            raise ValueError("cycle must not be negative")
        hot = [today + timedelta(days=i) for i in range(self.hot_count)]
        if self.cold_count == 0:
            return hot

        start = (cycle * self.batch_size) % self.cold_count
        cold = [
            today + timedelta(days=self.hot_count + (start + i) % self.cold_count)
            for i in range(min(self.batch_size, self.cold_count))
        ]
        return sorted(set(hot) | set(cold))

    def requests_per_cycle(self, requests_per_date: int) -> int:
        """주기당 요청 수. 요청 예산을 눈으로 확인할 때 쓴다."""
        return (self.hot_count + min(self.batch_size, self.cold_count)) * requests_per_date
