"""발송 이력 — 같은 취소 이벤트의 중복 발송을 막는다.

Stage 3 의 `DiffEngine` 쿨다운은 "같은 취소를 반복 **감지**하지 않는다"이고,
이 저장소는 "감지된 이벤트를 반복 **발송**하지 않는다"이다. 층이 다르다.
프로세스가 발송 도중 죽었다가 재시작해도, DB 에 남은 이력이 있으면 같은
이벤트를 다시 보내지 않는다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from escape_alert.domain.models import CancellationEvent
from escape_alert.notify.telegram_client import SendResult
from escape_alert.store.schema import NotificationLogRow


@dataclass
class NotificationStore:
    session: AsyncSession

    async def already_sent(self, event: CancellationEvent) -> bool:
        """이 이벤트가 **성공적으로** 발송된 적이 있는지.

        실패했던 시도는 다시 시도할 수 있어야 하므로 `ok=True` 인 기록만 본다.
        """
        stmt = select(NotificationLogRow.ok).where(*_event_where(event))
        rows = (await self.session.execute(stmt)).scalars().all()
        return any(rows)

    async def record(self, event: CancellationEvent, result: SendResult, sent_at: datetime) -> None:
        key = event.slot_key
        await self.session.merge(
            NotificationLogRow(
                cafe_id=event.cafe_id,
                theme_id=key.theme_id,
                slot_date=key.date.isoformat(),
                start_time=key.start_time.isoformat(),
                detected_at=event.detected_at,
                sent_at=sent_at,
                ok=result.ok,
                error=result.error,
            )
        )


def _event_where(event: CancellationEvent) -> tuple[ColumnElement[bool], ...]:
    key = event.slot_key
    return (
        NotificationLogRow.cafe_id == event.cafe_id,
        NotificationLogRow.theme_id == key.theme_id,
        NotificationLogRow.slot_date == key.date.isoformat(),
        NotificationLogRow.start_time == key.start_time.isoformat(),
        NotificationLogRow.detected_at == event.detected_at,
    )
