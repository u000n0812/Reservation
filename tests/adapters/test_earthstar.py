"""지구별 `/reservation` 어댑터.

주 fixture 는 **실사이트에서 받은 원문**이다 (`tests/fixtures/README.md`).
"""

from __future__ import annotations

from datetime import date, time

from tests.adapters.contract import (
    assert_edge_cases,
    assert_parse_contract,
    assert_request_contract,
)
from tests.conftest import fixture_response

from escape_alert.adapters.earthstar import EarthStarAdapter
from escape_alert.config.loader import load_config
from escape_alert.domain.models import SlotStatus

# 실사이트 fixture 를 캡처한 날짜.
TARGET = date(2026, 8, 24)
CAFE = load_config().cafe("jigubyeol")


def live(branch: str) -> object:
    return fixture_response("earthstar", f"jigubyeol-{branch}-live", label=branch)


def test_request_contract() -> None:
    assert_request_contract(EarthStarAdapter(), CAFE, TARGET)


def test_one_request_per_branch_with_all_themes() -> None:
    # 테마별로 나눠 요청하면 30초 주기를 감당할 수 없다. 지점당 한 번만 부른다.
    specs = EarthStarAdapter().target_requests(CAFE, TARGET)
    assert len(specs) == 2
    assert specs[0].url == "https://www.xn--2e0b040a4xj.com/reservation"
    assert specs[0].params_dict() == {"branch": "2", "theme": "", "date": "2026-08-24"}
    assert [s.label for s in specs] == ["2", "4"]


def test_live_branch_page_is_parsed() -> None:
    result = assert_parse_contract(EarthStarAdapter(), CAFE, [live("2")], TARGET)
    assert len(result.slots) == 59
    themes = {s.key.theme_id for s in result.slots}
    assert len(themes) == 6
    assert "2:PINOCCHIO(피노키오)" in themes
    assert "2:지난날을-잊었다" in themes


def test_live_page_yields_both_statuses() -> None:
    result = EarthStarAdapter().parse(CAFE, [live("2")], TARGET)
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 36
    assert len(result.by_status(SlotStatus.SOLD_OUT)) == 23
    assert not result.by_status(SlotStatus.UNKNOWN)


def test_unavailable_label_maps_to_sold_out() -> None:
    # 이 사이트는 "예약마감" 이 아니라 "예약불가" 로 표기한다.
    result = EarthStarAdapter().parse(CAFE, [live("2")], TARGET)
    labels = {s.raw_label for s in result.slots}
    assert labels == {"예약가능", "예약불가"}
    unavailable = next(s for s in result.slots if s.raw_label == "예약불가")
    assert unavailable.status is SlotStatus.SOLD_OUT


def test_specific_live_slot() -> None:
    result = EarthStarAdapter().parse(CAFE, [live("2")], TARGET)
    slot = next(
        s
        for s in result.slots
        if s.key.theme_id == "2:PINOCCHIO(피노키오)" and s.key.start_time == time(10, 20)
    )
    assert slot.status is SlotStatus.SOLD_OUT
    assert slot.key.date == TARGET


def test_both_branches_stay_separate() -> None:
    result = EarthStarAdapter().parse(CAFE, [live("2"), live("4")], TARGET)
    branches = {s.key.theme_id.split(":", 1)[0] for s in result.slots}
    assert branches == {"2", "4"}
    assert len(result.slots) == 143


def test_theme_list_comes_from_the_page_not_config() -> None:
    # 카페가 테마를 교체해도 설정을 고칠 필요가 없어야 한다.
    result = EarthStarAdapter().parse(CAFE, [live("4")], TARGET)
    themes = {s.key.theme_id for s in result.slots}
    assert "4:라스트코어" in themes, "페이지에 새로 생긴 테마가 반영되지 않았다"
    assert len(themes) == 8


def test_theme_without_times_warns_but_keeps_others() -> None:
    result = EarthStarAdapter().parse(CAFE, [fixture_response("earthstar", "no-times")], TARGET)
    assert result.is_empty
    assert any("no time buttons" in w for w in result.warnings)


def test_page_without_sections_warns() -> None:
    result = EarthStarAdapter().parse(CAFE, [fixture_response("earthstar", "no-sections")], TARGET)
    assert result.is_empty
    assert any("no theme section" in w for w in result.warnings)


def test_malformed_sections_are_skipped_with_warnings() -> None:
    result = EarthStarAdapter().parse(
        CAFE, [fixture_response("earthstar", "malformed", label="2")], TARGET
    )
    assert {s.key.theme_id for s in result.slots} == {"2:이상한-방"}
    assert len(result.slots) == 1
    assert any("without a name" in w for w in result.warnings)
    assert any("unparsable time" in w for w in result.warnings)


def test_error_response_is_reported_not_raised() -> None:
    result = EarthStarAdapter().parse(
        CAFE,
        [fixture_response("earthstar", "jigubyeol-2-live", label="2", status_code=502)],
        TARGET,
    )
    assert result.is_empty
    assert any("502" in w for w in result.warnings)


def test_edge_cases() -> None:
    assert_edge_cases(EarthStarAdapter(), CAFE, TARGET)
