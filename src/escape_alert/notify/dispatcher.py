"""취소 이벤트 목록 -> 텔레그램 발송.

**이벤트끼리는 독립적이다.** Stage 2 의 "부분 실패=전체 실패" 원칙과는 반대다.
거기서는 한 카페의 여러 요청이 같은 스냅샷을 이루므로 하나만 성공하면
스냅샷이 오염된다. 여기서는 이벤트 다섯 건이 서로 다른 취소 다섯 건이라,
하나가 안 보내졌다고 나머지 네 건의 가치가 없어지지 않는다. 그래서 하나
실패해도 멈추지 않고 계속 시도한다.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from escape_alert.domain.models import Cafe, CancellationEvent
from escape_alert.notify.formatter import format_cancellation_message
from escape_alert.notify.telegram_client import SendResult
from escape_alert.store.notification_store import NotificationStore

NowFn = Callable[[], datetime]


class SendsMessages(Protocol):
    async def send_message(self, chat_id: str, text: str) -> SendResult: ...


@dataclass
class DispatchOutcome:
    event: CancellationEvent
    sent: bool
    skipped_duplicate: bool = False
    error: str = ""


@dataclass
class Dispatcher:
    client: SendsMessages
    store: NotificationStore
    chat_id: str
    cafes: dict[str, Cafe] = field(default_factory=dict)
    now: NowFn = lambda: datetime.now(UTC)

    async def dispatch(self, events: list[CancellationEvent]) -> list[DispatchOutcome]:
        outcomes: list[DispatchOutcome] = []
        for event in events:
            outcomes.append(await self._dispatch_one(event))
        return outcomes

    async def _dispatch_one(self, event: CancellationEvent) -> DispatchOutcome:
        if await self.store.already_sent(event):
            return DispatchOutcome(event=event, sent=False, skipped_duplicate=True)

        cafe = self.cafes.get(event.cafe_id)
        if cafe is None:
            outcome = DispatchOutcome(
                event=event, sent=False, error=f"unknown cafe: {event.cafe_id}"
            )
            await self.store.record(
                event, SendResult(ok=False, error=outcome.error), sent_at=self.now()
            )
            return outcome

        text = format_cancellation_message(event, cafe)
        result = await self.client.send_message(self.chat_id, text)
        await self.store.record(event, result, sent_at=self.now())
        return DispatchOutcome(event=event, sent=result.ok, error=result.error)
