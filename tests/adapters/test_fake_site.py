"""참조 어댑터로 계약 스위트 자체를 검증한다.

실제 세 카페 파서가 들어오면 같은 방식으로 이 스위트를 재사용한다.
"""

from __future__ import annotations

from datetime import date, time

from tests.adapters.contract import (
    assert_edge_cases,
    assert_parse_contract,
    assert_request_contract,
)
from tests.adapters.fake_site import FakeGridAdapter
from tests.conftest import fixture_response

from escape_alert.domain.models import Cafe, Region, SlotKey, SlotStatus

CAFE = Cafe(
    id="fake",
    name="테스트 카페",
    region=Region.OTHER,
    base_url="https://example.test/",
    adapter_id="fake_grid",
)
OPEN_DAY = date(2026, 8, 23)
BUSY_DAY = date(2026, 8, 24)


def test_request_contract() -> None:
    assert_request_contract(FakeGridAdapter(), CAFE, OPEN_DAY)


def test_target_requests_carry_the_date() -> None:
    specs = FakeGridAdapter().target_requests(CAFE, OPEN_DAY)
    assert specs[0].params_dict() == {"date": "2026-08-23"}


def test_parse_contract_on_open_day() -> None:
    result = assert_parse_contract(
        FakeGridAdapter(), CAFE, [fixture_response("fake_grid", "open-day")], OPEN_DAY
    )
    assert len(result.slots) == 6
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 3
    assert len(result.by_status(SlotStatus.SOLD_OUT)) == 2
    assert len(result.by_status(SlotStatus.CLOSED)) == 1


def test_specific_slot_is_parsed_exactly() -> None:
    result = FakeGridAdapter().parse(CAFE, [fixture_response("fake_grid", "open-day")], OPEN_DAY)
    wanted = SlotKey(cafe_id="fake", theme_id="t2", date=OPEN_DAY, start_time=time(15, 20))
    slot = next(s for s in result.slots if s.key == wanted)
    assert slot.status is SlotStatus.AVAILABLE
    assert slot.raw_label == "예약하기"


def test_parse_contract_on_cp949_busy_day() -> None:
    result = assert_parse_contract(
        FakeGridAdapter(), CAFE, [fixture_response("fake_grid", "busy-day-cp949")], BUSY_DAY
    )
    # 인코딩이 틀렸다면 테마명이 깨지고 여기서 슬롯 수/상태가 어긋난다.
    assert len(result.by_status(SlotStatus.SOLD_OUT)) == 4
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 1


def test_both_available_and_sold_out_are_detected() -> None:
    result = FakeGridAdapter().parse(CAFE, [fixture_response("fake_grid", "open-day")], OPEN_DAY)
    statuses = {s.status for s in result.slots}
    assert SlotStatus.AVAILABLE in statuses
    assert SlotStatus.SOLD_OUT in statuses


def test_empty_page_yields_warning_not_exception() -> None:
    result = FakeGridAdapter().parse(CAFE, [fixture_response("fake_grid", "empty")], OPEN_DAY)
    assert result.is_empty
    assert result.warnings


def test_broken_html_does_not_raise() -> None:
    result = FakeGridAdapter().parse(CAFE, [fixture_response("fake_grid", "broken")], OPEN_DAY)
    assert result.is_empty
    assert any("unparsable time" in w for w in result.warnings)


def test_edge_cases() -> None:
    assert_edge_cases(FakeGridAdapter(), CAFE, OPEN_DAY)
