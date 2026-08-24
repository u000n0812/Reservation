"""수집 결과 하나를 취소 이벤트로 바꾸는 파이프라인.

순서가 중요하다: **이전 스냅샷을 먼저 읽고, 그 다음에 저장한다.**
읽기와 저장 순서가 바뀌면(또는 읽기를 저장 뒤로 미루면), "이전 스냅샷"을 조회할 때
방금 넣은 새 값을 읽어버려 diff 가 항상 "변화 없음"이 되어 버린다.
"""

from __future__ import annotations

from dataclasses import dataclass

from escape_alert.detect.engine import DiffEngine
from escape_alert.domain.models import CancellationEvent, FetchResult
from escape_alert.store.snapshot_store import SnapshotStore


@dataclass
class DetectionPipeline:
    store: SnapshotStore
    engine: DiffEngine

    async def process(self, result: FetchResult) -> list[CancellationEvent]:
        if not result.ok:
            # 실패한 수집은 비교도 저장도 하지 않는다. 다음 성공한 수집이
            # 여전히 "직전"으로 삼을 스냅샷은 그대로 남아 있어야 한다.
            await self.store.log_failure(result)
            return []

        previous = await self.store.previous(result.cafe_id, result.target_date)
        events = self.engine.diff(previous, result)
        await self.store.save(result)
        return events
