"""설정만으로 붙이는 선언형 어댑터.

새 카페를 코드 수정 없이 추가할 수 있어야 한다는 요구사항을 지키는 테스트.
"""

from __future__ import annotations

from datetime import date, time

import pytest
from tests.adapters.contract import (
    assert_edge_cases,
    assert_parse_contract,
    assert_request_contract,
)
from tests.conftest import fixture_response

from escape_alert.adapters.declarative import DeclarativeAdapter
from escape_alert.domain.models import Cafe, ParseResult, Region, SlotStatus

TARGET = date(2026, 8, 24)

OPTIONS = {
    "reservation_path": "/reservation",
    "params": ["date={date}", "branch={branch}"],
    "branches": ["1", "2"],
    "theme_selector": "section.room",
    "theme_name_selector": ".room-name",
    "slot_selector": ".times li",
    "time_selector": ".hhmm",
    "status_selector": ".state",
    "sold_out_class": "off",
}


def make_cafe(**overrides: object) -> Cafe:
    options = {**OPTIONS, **overrides.pop("options", {})}  # type: ignore[dict-item]
    return Cafe.model_validate(
        {
            "id": "somecafe",
            "name": "어떤방탈출",
            "region": Region.GANGNAM,
            "base_url": "https://example.test/",
            "adapter_id": "declarative",
            "options": options,
            **overrides,
        }
    )


CAFE = make_cafe()


def test_request_contract() -> None:
    assert_request_contract(DeclarativeAdapter(), CAFE, TARGET)


def test_params_render_date_and_branch() -> None:
    specs = DeclarativeAdapter().target_requests(CAFE, TARGET)
    assert len(specs) == 2
    assert specs[0].url == "https://example.test/reservation"
    assert specs[0].params_dict() == {"date": "2026-08-24", "branch": "1"}
    assert specs[1].params_dict()["branch"] == "2"
    assert [s.label for s in specs] == ["1", "2"]


def test_custom_date_format() -> None:
    cafe = make_cafe(options={"date_format": "%Y%m%d", "params": ["d={date}"]})
    assert DeclarativeAdapter().target_requests(cafe, TARGET)[0].params_dict() == {"d": "20260824"}


def test_requires_js_is_passed_through() -> None:
    cafe = make_cafe(options={"requires_js": "true"})
    assert DeclarativeAdapter().target_requests(cafe, TARGET)[0].requires_js is True


def test_generic_page_is_parsed_from_config_alone() -> None:
    result = assert_parse_contract(
        DeclarativeAdapter(), CAFE, [fixture_response("declarative", "generic", label="1")], TARGET
    )
    assert len(result.slots) == 5
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 2
    assert len(result.by_status(SlotStatus.SOLD_OUT)) == 3
    assert {s.key.theme_id for s in result.slots} == {"1:첫번째-방", "1:두번째-방"}


def test_status_and_time_come_from_the_configured_selectors() -> None:
    result = DeclarativeAdapter().parse(
        CAFE, [fixture_response("declarative", "generic", label="1")], TARGET
    )
    by_key = {(s.key.theme_id, s.key.start_time): s for s in result.slots}
    assert by_key[("1:첫번째-방", time(13, 0))].status is SlotStatus.AVAILABLE
    assert by_key[("1:첫번째-방", time(15, 20))].status is SlotStatus.SOLD_OUT
    assert by_key[("1:첫번째-방", time(13, 0))].raw_label == "예약가능"
    assert str(by_key[("1:첫번째-방", time(13, 0))].booking_url).endswith("/book?t=1300")


def test_class_only_site_uses_the_configured_sold_out_class() -> None:
    cafe = make_cafe(options={"status_selector": ""})
    result = DeclarativeAdapter().parse(
        cafe, [fixture_response("declarative", "class-only", label="1")], TARGET
    )
    by_time = {s.key.start_time: s for s in result.slots}
    assert by_time[time(13, 0)].status is SlotStatus.AVAILABLE
    assert by_time[time(15, 20)].status is SlotStatus.SOLD_OUT


def test_branch_keeps_themes_apart() -> None:
    result = DeclarativeAdapter().parse(
        CAFE,
        [
            fixture_response("declarative", "generic", label="1"),
            fixture_response("declarative", "generic", label="2"),
        ],
        TARGET,
    )
    assert len(result.slots) == 10
    assert {s.key.theme_id.split(":", 1)[0] for s in result.slots} == {"1", "2"}


@pytest.mark.parametrize("missing", ["theme_selector", "slot_selector"])
def test_missing_required_option_is_reported_not_crashed(missing: str) -> None:
    cafe = make_cafe(options={missing: ""})
    problems = DeclarativeAdapter().validate(cafe)
    assert any(missing in p for p in problems)
    result = DeclarativeAdapter().parse(
        cafe, [fixture_response("declarative", "generic", label="1")], TARGET
    )
    assert isinstance(result, ParseResult)
    assert result.is_empty
    assert any(missing in w for w in result.warnings)


def test_valid_config_reports_no_problems() -> None:
    assert DeclarativeAdapter().validate(CAFE) == []


def test_selector_that_matches_nothing_warns() -> None:
    result = DeclarativeAdapter().parse(
        CAFE, [fixture_response("declarative", "no-match", label="1")], TARGET
    )
    assert result.is_empty
    assert any("matched nothing" in w for w in result.warnings)


def test_theme_without_slots_warns() -> None:
    cafe = make_cafe(options={"slot_selector": ".nope"})
    result = DeclarativeAdapter().parse(
        cafe, [fixture_response("declarative", "generic", label="1")], TARGET
    )
    assert result.is_empty
    assert any("no slots for theme" in w for w in result.warnings)


def test_error_response_is_reported_not_raised() -> None:
    result = DeclarativeAdapter().parse(
        CAFE,
        [fixture_response("declarative", "generic", label="1", status_code=500)],
        TARGET,
    )
    assert result.is_empty
    assert any("500" in w for w in result.warnings)


def test_edge_cases() -> None:
    assert_edge_cases(DeclarativeAdapter(), CAFE, TARGET)


def test_theme_without_a_name_and_unparsable_time_are_skipped() -> None:
    result = DeclarativeAdapter().parse(
        CAFE, [fixture_response("declarative", "edge", label="1")], TARGET
    )
    # 이름 없는 테마는 통째로 건너뛰고, 읽을 수 없는 시각은 경고만 남긴다.
    assert {s.key.theme_id for s in result.slots} == {"1:엣지-방"}
    # 같은 시각이 두 번 나오면 먼저 읽은 것만 남는다 (이중 알림 방지).
    assert len(result.slots) == 1
    assert result.slots[0].status is SlotStatus.AVAILABLE
    assert any("without a name" in w for w in result.warnings)
    assert any("unparsable time" in w for w in result.warnings)


def test_non_http_href_never_becomes_a_booking_link() -> None:
    result = DeclarativeAdapter().parse(
        CAFE, [fixture_response("declarative", "edge", label="1")], TARGET
    )
    assert result.slots[0].booking_url is None


def test_available_class_marks_a_slot_available() -> None:
    cafe = make_cafe(
        options={"status_selector": "", "sold_out_class": "off", "available_class": "on"}
    )
    result = DeclarativeAdapter().parse(
        cafe, [fixture_response("declarative", "class-available", label="1")], TARGET
    )
    by_time = {s.key.start_time: s for s in result.slots}
    assert by_time[time(13, 0)].status is SlotStatus.AVAILABLE
    assert by_time[time(15, 20)].status is SlotStatus.SOLD_OUT


def test_status_falls_back_to_the_whole_cell_text() -> None:
    # 상태 셀렉터도 클래스 규칙도 없을 때, 회차 본문 문구로 판정한다.
    cafe = make_cafe(options={"status_selector": "", "sold_out_class": ""})
    result = DeclarativeAdapter().parse(
        cafe, [fixture_response("declarative", "generic", label="1")], TARGET
    )
    by_key = {(s.key.theme_id, s.key.start_time): s for s in result.slots}
    assert by_key[("1:첫번째-방", time(13, 0))].status is SlotStatus.AVAILABLE
    assert by_key[("1:첫번째-방", time(15, 20))].status is SlotStatus.SOLD_OUT


def test_time_is_read_from_the_cell_text_without_a_time_selector() -> None:
    cafe = make_cafe(options={"time_selector": ""})
    result = DeclarativeAdapter().parse(
        cafe, [fixture_response("declarative", "generic", label="1")], TARGET
    )
    assert {s.key.start_time for s in result.slots} >= {time(13, 0), time(15, 20), time(17, 40)}


def test_time_is_read_without_either_selector() -> None:
    cafe = make_cafe(options={"time_selector": "", "status_selector": ""})
    result = DeclarativeAdapter().parse(
        cafe, [fixture_response("declarative", "class-available", label="1")], TARGET
    )
    assert {s.key.start_time for s in result.slots} == {time(13, 0), time(15, 20)}


def test_class_lookup_handles_string_attributes() -> None:
    from bs4 import BeautifulSoup

    from escape_alert.adapters.declarative import _cell_classes

    tag = BeautifulSoup("<li><span>x</span></li>", "lxml").select_one("li")
    assert tag is not None
    tag["class"] = "off soldout"
    assert _cell_classes(tag) == {"off", "soldout"}


def test_empty_href_is_not_a_booking_link() -> None:
    from bs4 import BeautifulSoup

    from escape_alert.adapters.declarative import _booking_url

    cell = BeautifulSoup('<li><a href="">13:00</a></li>', "lxml").select_one("li")
    assert cell is not None
    assert _booking_url(cell, "https://example.test/reserve") is None
