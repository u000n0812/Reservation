"""카페별 서킷 브레이커.

사이트가 죽었거나 우리를 차단했을 때 30초마다 계속 두드리는 것은 상대에게도
우리에게도 손해다. 연속 실패가 임계치를 넘으면 잠시 쉬었다가 한 번만 떠본다.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

Clock = Callable[[], float]


class CircuitState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class _Entry:
    failures: int = 0
    opened_at: float | None = None
    probing: bool = False


@dataclass
class CircuitBreaker:
    """키(카페 id)별로 상태를 따로 관리한다."""

    failure_threshold: int = 3
    cooldown: float = 300.0
    clock: Clock = time.monotonic
    _entries: dict[str, _Entry] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        if self.failure_threshold < 1:
            raise ValueError("failure_threshold must be at least 1")
        if self.cooldown < 0:
            raise ValueError("cooldown must not be negative")

    def state(self, key: str) -> CircuitState:
        entry = self._entries.get(key)
        if entry is None or entry.opened_at is None:
            return CircuitState.CLOSED
        if self.clock() - entry.opened_at < self.cooldown:
            return CircuitState.OPEN
        return CircuitState.HALF_OPEN

    def allows(self, key: str) -> bool:
        """요청해도 되는지. half-open 이면 **한 번만** 통과시킨다."""
        state = self.state(key)
        if state is CircuitState.CLOSED:
            return True
        if state is CircuitState.OPEN:
            return False
        entry = self._entries[key]
        if entry.probing:
            return False
        entry.probing = True
        return True

    def record_success(self, key: str) -> None:
        self._entries.pop(key, None)

    def record_failure(self, key: str) -> None:
        entry = self._entries.setdefault(key, _Entry())
        entry.probing = False
        if entry.opened_at is not None:
            # half-open 시도가 또 실패했다. 쿨다운을 다시 시작한다.
            entry.opened_at = self.clock()
            return
        entry.failures += 1
        if entry.failures >= self.failure_threshold:
            entry.opened_at = self.clock()

    def retry_after(self, key: str) -> float:
        entry = self._entries.get(key)
        if entry is None or entry.opened_at is None:
            return 0.0
        return max(0.0, self.cooldown - (self.clock() - entry.opened_at))
