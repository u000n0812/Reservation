"""DiffEngine 시나리오 테스트.

**오탐 0 이 목표다.** T1(정상 취소)을 제외한 나머지는 전부
"이벤트가 나오면 안 되는" 상황을 하나씩 증명한다.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from tests.detect.conftest import NOW, key, result, slot

from escape_alert.detect.engine import DiffEngine
from escape_alert.domain.models import SlotStatus


def test_t1_sold_out_to_available_is_a_cancellation() -> None:
    previous = {key(): slot(SlotStatus.SOLD_OUT).key and slot(SlotStatus.SOLD_OUT)}
    events = DiffEngine().diff(previous, result(slot(SlotStatus.AVAILABLE)), now=NOW)
    assert len(events) == 1
    assert events[0].slot_key == key()
    assert events[0].previous_status is SlotStatus.SOLD_OUT
    assert events[0].cafe_id == "doom"


def test_t2_cold_start_produces_no_event() -> None:
    # 이전 관측이 아예 없다. "SOLD_OUT 이었다가 풀렸다"고 말할 근거가 없다.
    events = DiffEngine().diff({}, result(slot(SlotStatus.AVAILABLE)), now=NOW)
    assert events == []


def test_t3_failed_fetch_is_never_diffed() -> None:
    previous = {key(): slot(SlotStatus.SOLD_OUT)}
    events = DiffEngine().diff(previous, result(ok=False), now=NOW)
    assert events == []


def test_t4_zero_slots_from_a_failed_result_is_not_a_mass_cancellation() -> None:
    # 사이트 개편으로 파싱 0건이면 FetchResult.ok=False 로 온다(Stage 2 가 보장).
    # 이걸 "모든 슬롯이 사라졌다 = 전부 취소"로 읽으면 알림 폭탄이 된다.
    previous = {
        key("t1", 13): slot(SlotStatus.SOLD_OUT, "t1", 13),
        key("t2", 15): slot(SlotStatus.SOLD_OUT, "t2", 15),
    }
    events = DiffEngine().diff(previous, result(ok=False), now=NOW)
    assert events == []


def test_t5_past_slots_are_ignored() -> None:
    previous = {key(hour=8): slot(SlotStatus.SOLD_OUT, hour=8)}
    # NOW 는 09:00. 08:00 슬롯은 이미 지났다.
    events = DiffEngine().diff(previous, result(slot(SlotStatus.AVAILABLE, hour=8)), now=NOW)
    assert events == []


def test_t5_future_slot_on_the_boundary_still_fires() -> None:
    previous = {key(hour=10): slot(SlotStatus.SOLD_OUT, hour=10)}
    events = DiffEngine().diff(previous, result(slot(SlotStatus.AVAILABLE, hour=10)), now=NOW)
    assert len(events) == 1


@pytest.mark.parametrize(
    ("prior_status", "current_status"),
    [
        (SlotStatus.UNKNOWN, SlotStatus.AVAILABLE),
        (SlotStatus.SOLD_OUT, SlotStatus.UNKNOWN),
        (SlotStatus.UNKNOWN, SlotStatus.UNKNOWN),
    ],
)
def test_t6_unknown_on_either_side_never_fires(
    prior_status: SlotStatus, current_status: SlotStatus
) -> None:
    previous = {key(): slot(prior_status)}
    events = DiffEngine().diff(previous, result(slot(current_status)), now=NOW)
    assert events == []


def test_t7_closed_to_available_is_not_a_cancellation() -> None:
    # 운영시간이 바뀐 것이지 취소가 아니다.
    previous = {key(): slot(SlotStatus.CLOSED)}
    events = DiffEngine().diff(previous, result(slot(SlotStatus.AVAILABLE)), now=NOW)
    assert events == []


def test_t8_available_to_sold_out_is_not_a_cancellation() -> None:
    previous = {key(): slot(SlotStatus.AVAILABLE)}
    events = DiffEngine().diff(previous, result(slot(SlotStatus.SOLD_OUT)), now=NOW)
    assert events == []


def test_t9_repeated_detection_within_cooldown_is_suppressed() -> None:
    engine = DiffEngine(cooldown=timedelta(minutes=10))
    previous = {key(): slot(SlotStatus.SOLD_OUT)}

    first = engine.diff(previous, result(slot(SlotStatus.AVAILABLE)), now=NOW)
    assert len(first) == 1

    # 같은 슬롯이 여전히 AVAILABLE 인 다음 주기. previous 를 다시 SOLD_OUT 으로
    # 주더라도(예: 두 스냅샷 사이에 마감->해제가 있었다 해도) 쿨다운 안이면 억제한다.
    second = engine.diff(
        previous, result(slot(SlotStatus.AVAILABLE)), now=NOW + timedelta(minutes=5)
    )
    assert second == []


def test_t9_detection_fires_again_after_cooldown_expires() -> None:
    engine = DiffEngine(cooldown=timedelta(minutes=10))
    previous = {key(): slot(SlotStatus.SOLD_OUT)}
    engine.diff(previous, result(slot(SlotStatus.AVAILABLE)), now=NOW)

    later = engine.diff(
        previous, result(slot(SlotStatus.AVAILABLE)), now=NOW + timedelta(minutes=11)
    )
    assert len(later) == 1


def test_t10_slot_disappearing_from_the_result_is_not_a_cancellation() -> None:
    # 테마나 시간대가 통째로 삭제되면 슬롯이 새 결과에 아예 없다.
    # current 에 없는 키는 순회 대상이 아니므로 이벤트가 나올 수 없다 — 못박아 둔다.
    previous = {
        key("t1", 13): slot(SlotStatus.SOLD_OUT, "t1", 13),
        key("t2", 15): slot(SlotStatus.SOLD_OUT, "t2", 15),
    }
    events = DiffEngine().diff(previous, result(slot(SlotStatus.AVAILABLE, "t1", 13)), now=NOW)
    assert len(events) == 1
    assert events[0].slot_key.theme_id == "t1"


def test_t11_mixed_cancelled_and_unchanged_slots_report_only_the_cancelled_one() -> None:
    previous = {
        key("t1", 13): slot(SlotStatus.SOLD_OUT, "t1", 13),
        key("t2", 15): slot(SlotStatus.AVAILABLE, "t2", 15),
        key("t3", 17): slot(SlotStatus.SOLD_OUT, "t3", 17),
    }
    current = result(
        slot(SlotStatus.AVAILABLE, "t1", 13),
        slot(SlotStatus.AVAILABLE, "t2", 15),
        slot(SlotStatus.SOLD_OUT, "t3", 17),
    )
    events = DiffEngine().diff(previous, current, now=NOW)
    assert len(events) == 1
    assert events[0].slot_key.theme_id == "t1"


def test_events_carry_the_booking_url() -> None:
    previous = {key(): slot(SlotStatus.SOLD_OUT)}
    available = slot(SlotStatus.AVAILABLE)
    available = available.model_copy(update={"booking_url": "https://a.test/book"})
    events = DiffEngine().diff(previous, result(available), now=NOW)
    assert str(events[0].booking_url) == "https://a.test/book"


def test_diff_is_deterministic_given_the_same_inputs() -> None:
    previous = {key(): slot(SlotStatus.SOLD_OUT)}
    engine1 = DiffEngine()
    engine2 = DiffEngine()
    e1 = engine1.diff(previous, result(slot(SlotStatus.AVAILABLE)), now=NOW)
    e2 = engine2.diff(previous, result(slot(SlotStatus.AVAILABLE)), now=NOW)
    assert [e.slot_key for e in e1] == [e.slot_key for e in e2]
