"""지구별 `/reservation` 어댑터.

fixture 는 실사이트 캡처가 아니라 재구성본이다 (`tests/fixtures/README.md`).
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

TARGET = date(2026, 8, 24)
CAFE = load_config().cafe("jigubyeol")


def test_request_contract() -> None:
    assert_request_contract(EarthStarAdapter(), CAFE, TARGET)


def test_one_request_per_branch_and_theme() -> None:
    specs = EarthStarAdapter().target_requests(CAFE, TARGET)
    assert len(specs) == len(CAFE.themes) == 8
    assert specs[0].url == "https://www.xn--2e0b040a4xj.com/reservation"
    assert specs[0].params_dict() == {"branch": "2", "theme": "9", "date": "2026-08-24"}
    assert specs[0].label == "2/9"


def test_every_theme_is_requested_under_its_own_branch() -> None:
    specs = EarthStarAdapter().target_requests(CAFE, TARGET)
    pairs = {(s.params_dict()["branch"], s.params_dict()["theme"]) for s in specs}
    assert ("4", "16") in pairs
    assert ("2", "9") in pairs
    # 지점이 다른 테마가 섞여 들어오면 안 된다.
    for spec in specs:
        params = spec.params_dict()
        theme = next(t for t in CAFE.themes if t.id == params["theme"])
        assert theme.branch == params["branch"]


def test_open_theme_page_is_parsed() -> None:
    result = assert_parse_contract(
        EarthStarAdapter(), CAFE, [fixture_response("earthstar", "theme-open", label="2/9")], TARGET
    )
    assert len(result.slots) == 3
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 2
    assert len(result.by_status(SlotStatus.SOLD_OUT)) == 1
    assert {s.key.theme_id for s in result.slots} == {"2:9"}


def test_status_comes_from_the_label_element() -> None:
    result = EarthStarAdapter().parse(
        CAFE, [fixture_response("earthstar", "theme-open", label="2/9")], TARGET
    )
    by_time = {s.key.start_time: s for s in result.slots}
    assert by_time[time(13, 0)].status is SlotStatus.AVAILABLE
    assert by_time[time(15, 20)].status is SlotStatus.SOLD_OUT
    assert by_time[time(13, 0)].raw_label == "예약가능"


def test_fully_booked_theme_has_no_available_slot() -> None:
    result = EarthStarAdapter().parse(
        CAFE, [fixture_response("earthstar", "theme-full", label="2/8")], TARGET
    )
    assert len(result.slots) == 2
    assert not result.by_status(SlotStatus.AVAILABLE)


def test_multiple_themes_keep_separate_keys() -> None:
    result = EarthStarAdapter().parse(
        CAFE,
        [
            fixture_response("earthstar", "theme-open", label="2/9"),
            fixture_response("earthstar", "theme-full", label="2/8"),
        ],
        TARGET,
    )
    # 두 테마가 13:00 을 공유하지만 SlotKey 는 달라야 한다.
    assert len(result.slots) == 5
    assert {s.key.theme_id for s in result.slots} == {"2:9", "2:8"}


def test_response_without_theme_label_is_rejected() -> None:
    # 테마를 알 수 없는 응답을 슬롯으로 만들면 엉뚱한 테마에 알림이 간다.
    result = EarthStarAdapter().parse(
        CAFE, [fixture_response("earthstar", "theme-open", label="")], TARGET
    )
    assert result.is_empty
    assert any("theme label" in w for w in result.warnings)


def test_page_without_time_buttons_warns() -> None:
    result = EarthStarAdapter().parse(
        CAFE, [fixture_response("earthstar", "no-times", label="2/9")], TARGET
    )
    assert result.is_empty
    assert result.warnings


def test_edge_cases() -> None:
    assert_edge_cases(EarthStarAdapter(), CAFE, TARGET)


def test_malformed_buttons_are_skipped_with_warnings() -> None:
    result = EarthStarAdapter().parse(
        CAFE, [fixture_response("earthstar", "malformed", label="2/9")], TARGET
    )
    # 읽을 수 없는 시각은 경고, 중복 시각은 먼저 읽은 것만 남는다.
    assert len(result.slots) == 1
    assert result.slots[0].status is SlotStatus.AVAILABLE
    assert any("unparsable time" in w for w in result.warnings)


def test_error_response_is_reported_not_raised() -> None:
    result = EarthStarAdapter().parse(
        CAFE,
        [fixture_response("earthstar", "theme-open", label="2/9", status_code=502)],
        TARGET,
    )
    assert result.is_empty
    assert any("502" in w for w in result.warnings)


def test_label_without_separator_is_treated_as_the_theme() -> None:
    from escape_alert.adapters.earthstar import _theme_id_from_label

    assert _theme_id_from_label("9") == "9"
    assert _theme_id_from_label("2/9") == "2:9"
    assert _theme_id_from_label("") == ""
