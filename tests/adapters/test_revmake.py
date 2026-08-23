"""`?go=rev.make` 레거시 솔루션 어댑터.

fixture 는 실사이트 캡처가 아니라 재구성본이다 (`tests/fixtures/README.md`).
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

from escape_alert.adapters.revmake import RevMakeAdapter
from escape_alert.config.loader import load_config
from escape_alert.domain.models import SlotStatus

TARGET = date(2026, 8, 24)
DOOM = load_config().cafe("doomescape")
ROOML = load_config().cafe("roomlescape")


def test_request_contract() -> None:
    assert_request_contract(RevMakeAdapter(), DOOM, TARGET)


def test_doomescape_request_matches_the_documented_url_shape() -> None:
    specs = RevMakeAdapter().target_requests(DOOM, TARGET)
    assert len(specs) == 2, "1호점·2호점 두 지점"
    assert specs[0].url == "https://doomescape.com/layout/res/home.php"
    assert specs[0].params_dict() == {
        "go": "rev.make",
        "s_zizum": "1",
        "rev_days": "2026-08-24",
    }
    assert specs[0].label == "1"


def test_roomlescape_uses_its_own_path_and_param() -> None:
    specs = RevMakeAdapter().target_requests(ROOML, TARGET)
    assert specs[0].url == "http://www.roomlescape.com/home.php"
    assert specs[0].params_dict() == {
        "go": "rev.make",
        "themeSeq": "5",
        "rev_days": "2026-08-24",
    }


def test_theme_box_layout_is_parsed() -> None:
    result = assert_parse_contract(
        RevMakeAdapter(),
        DOOM,
        [fixture_response("revmake", "themebox-branch1", label="1")],
        TARGET,
    )
    assert len(result.slots) == 5
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 2
    assert len(result.by_status(SlotStatus.SOLD_OUT)) == 3


def test_sold_out_is_driven_by_the_end_class() -> None:
    result = RevMakeAdapter().parse(
        DOOM, [fixture_response("revmake", "themebox-branch1", label="1")], TARGET
    )
    by_time = {s.key.start_time: s for s in result.slots}
    assert by_time[time(13, 0)].status is SlotStatus.AVAILABLE
    assert by_time[time(15, 20)].status is SlotStatus.SOLD_OUT


def test_theme_id_includes_the_branch() -> None:
    # 지점이 다르면 테마명이 같아도 다른 슬롯이어야 한다.
    result = RevMakeAdapter().parse(
        DOOM, [fixture_response("revmake", "themebox-branch1", label="2")], TARGET
    )
    assert all(s.key.theme_id.startswith("2:") for s in result.slots)


def test_theme_name_parentheses_are_stripped() -> None:
    result = RevMakeAdapter().parse(
        DOOM, [fixture_response("revmake", "themebox-branch1", label="1")], TARGET
    )
    ids = {s.key.theme_id for s in result.slots}
    assert any("열쇠공의-이중생활" in i for i in ids)
    assert not any("2인" in i for i in ids)


def test_h3_fallback_layout_in_cp949_is_parsed() -> None:
    # 레거시 PHP 배포본은 .theme_box 없이 h3 형제 노드에 회차를 두고, 본문이 EUC-KR 이다.
    result = assert_parse_contract(
        RevMakeAdapter(),
        ROOML,
        [fixture_response("revmake", "h3-fallback-cp949", label="5")],
        TARGET,
    )
    assert len(result.slots) == 4
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 2
    themes = {s.key.theme_id for s in result.slots}
    assert themes == {"5:베니", "5:샤인"}


def test_fallback_does_not_bleed_slots_across_themes() -> None:
    result = RevMakeAdapter().parse(
        ROOML, [fixture_response("revmake", "h3-fallback-cp949", label="5")], TARGET
    )
    per_theme: dict[str, int] = {}
    for slot in result.slots:
        per_theme[slot.key.theme_id] = per_theme.get(slot.key.theme_id, 0) + 1
    assert per_theme == {"5:베니": 2, "5:샤인": 2}


def test_page_without_themes_warns() -> None:
    result = RevMakeAdapter().parse(DOOM, [fixture_response("revmake", "empty", label="1")], TARGET)
    assert result.is_empty
    assert result.warnings


def test_error_response_is_reported_not_raised() -> None:
    result = RevMakeAdapter().parse(
        DOOM,
        [fixture_response("revmake", "themebox-branch1", label="1", status_code=503)],
        TARGET,
    )
    assert result.is_empty
    assert any("503" in w for w in result.warnings)


@pytest.mark.parametrize("cafe_id", ["doomescape", "roomlescape"])
def test_edge_cases(cafe_id: str) -> None:
    assert_edge_cases(RevMakeAdapter(), load_config().cafe(cafe_id), TARGET)


def test_malformed_cells_are_skipped_with_warnings() -> None:
    result = RevMakeAdapter().parse(
        DOOM, [fixture_response("revmake", "malformed", label="1")], TARGET
    )
    # 이름 없는 테마는 통째로 건너뛰고, 읽을 수 없는 시각은 경고만 남긴다.
    assert {s.key.theme_id for s in result.slots} == {"1:이상한-방"}
    # 같은 테마·같은 시각이 두 번 나오면 먼저 읽은 것만 남는다 (이중 알림 방지).
    assert len(result.slots) == 1
    assert result.slots[0].status is SlotStatus.AVAILABLE
    assert any("unparsable time" in w for w in result.warnings)


def test_fallback_skips_empty_heading() -> None:
    result = RevMakeAdapter().parse(
        ROOML, [fixture_response("revmake", "h3-empty-heading", label="5")], TARGET
    )
    assert result.is_empty
    assert result.warnings


def test_sold_out_class_as_plain_string_attribute() -> None:
    # 파서에 따라 class 를 리스트가 아닌 문자열로 돌려주는 경우에 대한 방어.
    from bs4 import BeautifulSoup

    from escape_alert.adapters.revmake import _cell_status

    tag = BeautifulSoup('<a><span class="time">13:00</span></a>', "lxml").select_one("a")
    assert tag is not None
    tag["class"] = "end"
    assert _cell_status(tag) is SlotStatus.SOLD_OUT
