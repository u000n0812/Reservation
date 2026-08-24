"""슬롯 스냅샷 저장소.

**`ok=False` 인 `FetchResult` 는 저장하지 않는다.** Stage 2 의 수집기가 이미
부분 실패를 전체 실패로 걸러 주지만, 저장 단계에서 또 막아 이중으로 방어한다.
실수로 실패 결과가 여기까지 흘러들어도 스냅샷이 오염되지 않는다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from escape_alert.domain.models import FetchResult, Slot, SlotKey, SlotStatus
from escape_alert.store.schema import FetchLogRow, SlotSnapshotRow


class RejectedFetchResultError(ValueError):
    """실패한 `FetchResult` 를 저장하려고 한 경우."""


@dataclass
class SnapshotStore:
    session: AsyncSession

    async def save(self, result: FetchResult) -> None:
        # Stage 2 가 이미 걸러 주지만, 저장 단계에서 다시 한번 막는다(이중 방어).
        if not result.ok:
            raise RejectedFetchResultError(
                f"refusing to save a failed FetchResult for {result.cafe_id}"
            )

        self.session.add(
            FetchLogRow(
                cafe_id=result.cafe_id,
                target_date=result.target_date.isoformat(),
                fetched_at=result.fetched_at,
                ok=True,
                slot_count=len(result.slots),
            )
        )
        for slot in result.slots:
            await self.session.merge(_to_row(result.cafe_id, slot, result.fetched_at))

    async def log_failure(self, result: FetchResult) -> None:
        """실패도 기록은 남긴다 — 슬롯은 아니지만 운영 가시성엔 필요하다."""
        if result.ok:
            raise ValueError("log_failure called with a successful FetchResult")
        self.session.add(
            FetchLogRow(
                cafe_id=result.cafe_id,
                target_date=result.target_date.isoformat(),
                fetched_at=result.fetched_at,
                ok=False,
                slot_count=0,
                error=result.error,
            )
        )

    async def previous(self, cafe_id: str, target_date: date) -> dict[SlotKey, Slot]:
        """그 날짜에 대해 이전에 저장된 슬롯 스냅샷. 슬롯 키 -> Slot."""
        stmt = select(SlotSnapshotRow).where(
            SlotSnapshotRow.cafe_id == cafe_id,
            SlotSnapshotRow.slot_date == target_date.isoformat(),
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        out: dict[SlotKey, Slot] = {}
        for row in rows:
            slot = _from_row(row)
            out[slot.key] = slot
        return out

    async def purge_before(self, cutoff: date) -> int:
        """``cutoff`` 이전 날짜의 슬롯 스냅샷을 지운다. 지운 행 수를 돌려준다."""
        result = await self.session.execute(
            delete(SlotSnapshotRow).where(SlotSnapshotRow.slot_date < cutoff.isoformat())
        )
        assert isinstance(result, CursorResult)
        return int(result.rowcount or 0)

    async def purge_fetch_log_before(self, cutoff: datetime) -> int:
        result = await self.session.execute(
            delete(FetchLogRow).where(FetchLogRow.fetched_at < cutoff)
        )
        assert isinstance(result, CursorResult)
        return int(result.rowcount or 0)


def _to_row(cafe_id: str, slot: Slot, observed_at: datetime) -> SlotSnapshotRow:
    return SlotSnapshotRow(
        cafe_id=cafe_id,
        theme_id=slot.key.theme_id,
        slot_date=slot.key.date.isoformat(),
        start_time=slot.key.start_time.isoformat(),
        status=slot.status.value,
        raw_label=slot.raw_label,
        booking_url=str(slot.booking_url) if slot.booking_url else None,
        observed_at=observed_at,
    )


def _from_row(row: SlotSnapshotRow) -> Slot:
    from datetime import time as _time

    key = SlotKey(
        cafe_id=row.cafe_id,
        theme_id=row.theme_id,
        date=date.fromisoformat(row.slot_date),
        start_time=_time.fromisoformat(row.start_time),
    )
    return Slot(
        key=key,
        status=SlotStatus(row.status),
        raw_label=row.raw_label,
        booking_url=row.booking_url,  # type: ignore[arg-type]
    )
