"""DetectionPipeline — diff 를 먼저, 저장은 그 다음."""

from __future__ import annotations

from datetime import timedelta

from tests.detect.conftest import CAFE_ID, NOW, TARGET_DATE, key, result, slot

from escape_alert.detect.engine import DiffEngine
from escape_alert.detect.pipeline import DetectionPipeline
from escape_alert.domain.models import SlotStatus
from escape_alert.store.snapshot_store import SnapshotStore


async def test_first_successful_result_is_a_cold_start(session) -> None:
    pipeline = DetectionPipeline(store=SnapshotStore(session), engine=DiffEngine())
    events = await pipeline.process(result(slot(SlotStatus.SOLD_OUT)))
    assert events == []
    previous = await pipeline.store.previous(CAFE_ID, TARGET_DATE)
    assert previous[key()].status is SlotStatus.SOLD_OUT


async def test_second_result_diffs_against_the_first_not_itself(session) -> None:
    pipeline = DetectionPipeline(store=SnapshotStore(session), engine=DiffEngine())
    await pipeline.process(result(slot(SlotStatus.SOLD_OUT)))

    events = await pipeline.process(
        result(slot(SlotStatus.AVAILABLE), fetched_at=NOW + timedelta(minutes=1))
    )

    assert len(events) == 1, "저장을 diff 보다 먼저 하면 자기 자신과 비교해 0건이 된다"


async def test_snapshot_reflects_the_latest_state_after_processing(session) -> None:
    pipeline = DetectionPipeline(store=SnapshotStore(session), engine=DiffEngine())
    await pipeline.process(result(slot(SlotStatus.SOLD_OUT)))
    await pipeline.process(
        result(slot(SlotStatus.AVAILABLE), fetched_at=NOW + timedelta(minutes=1))
    )
    previous = await pipeline.store.previous(CAFE_ID, TARGET_DATE)
    assert previous[key()].status is SlotStatus.AVAILABLE


async def test_failed_result_is_logged_but_not_saved_as_a_snapshot(session) -> None:
    pipeline = DetectionPipeline(store=SnapshotStore(session), engine=DiffEngine())
    await pipeline.process(result(slot(SlotStatus.SOLD_OUT)))

    events = await pipeline.process(result(ok=False, fetched_at=NOW + timedelta(minutes=1)))

    assert events == []
    # 실패 이후에도 이전 스냅샷이 그대로 "직전"으로 남아 있어야 한다.
    previous = await pipeline.store.previous(CAFE_ID, TARGET_DATE)
    assert previous[key()].status is SlotStatus.SOLD_OUT


async def test_snapshot_survives_a_failure_sandwiched_between_successes(session) -> None:
    pipeline = DetectionPipeline(store=SnapshotStore(session), engine=DiffEngine())
    await pipeline.process(result(slot(SlotStatus.SOLD_OUT)))
    await pipeline.process(result(ok=False, fetched_at=NOW + timedelta(minutes=1)))

    events = await pipeline.process(
        result(slot(SlotStatus.AVAILABLE), fetched_at=NOW + timedelta(minutes=2))
    )

    assert len(events) == 1, "실패 사이에 끼여도 다음 성공은 그 이전 성공과 비교해야 한다"
