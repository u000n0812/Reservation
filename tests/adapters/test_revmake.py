"""`?go=rev.make` 계열 어댑터.

둠이스케이프 fixture 는 **실사이트 원문**이다.
`layout-theme-box*` / `h3-*` 는 같은 솔루션의 다른 배포본 마크업 재구성본으로,
폴백 경로와 EUC-KR 처리를 지키기 위해 남겨 둔다 (`tests/fixtures/README.md`).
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
from escape_alert.domain.models import Cafe, Region, SlotStatus

TARGET = date(2026, 8, 24)
DOOM = load_config().cafe("doomescape")

# 같은 솔루션의 다른 배포본을 흉내 내는 카페. 설정 파일과 무관하게 테스트에서 만든다.
# 이 어댑터가 둠이스케이프 전용이 아니라 솔루션 계열용임을 지킨다.
OTHER = Cafe.model_validate(
    {
        "id": "othercafe",
        "name": "다른카페",
        "region": Region.OTHER,
        "base_url": "https://other.test/",
        "adapter_id": "revmake",
        "options": {
            "reservation_path": "/home.php",
            "branch_param": "themeSeq",
            "date_param": "rev_days",
            "branches": ["5"],
        },
    }
)


def live(branch: str) -> object:
    return fixture_response("revmake", f"doomescape-{branch}-live", label=branch)


def test_request_contract() -> None:
    assert_request_contract(RevMakeAdapter(), DOOM, TARGET)


def test_doomescape_request_shape() -> None:
    specs = RevMakeAdapter().target_requests(DOOM, TARGET)
    assert len(specs) == 2, "1호점·2호점"
    assert specs[0].url == "https://doomescape.com/layout/res/home.php"
    assert specs[0].params_dict() == {"go": "rev.make", "s_zizum": "1", "rev_days": "2026-08-24"}


def test_another_deployment_uses_its_own_path_and_param() -> None:
    # 경로와 지점 파라미터명을 설정으로 바꿀 수 있어야 카페를 늘릴 수 있다.
    specs = RevMakeAdapter().target_requests(OTHER, TARGET)
    assert specs[0].url == "https://other.test/home.php"
    assert specs[0].params_dict() == {"go": "rev.make", "themeSeq": "5", "rev_days": "2026-08-24"}


def test_live_branch_page_is_parsed() -> None:
    result = assert_parse_contract(RevMakeAdapter(), DOOM, [live("1")], TARGET)
    assert len(result.slots) == 36
    assert {s.key.theme_id for s in result.slots} == {
        "1:나폴리탄",
        "1:Rendering",
        "1:기담정",
        "1:인앤아웃",
    }


def test_live_page_yields_both_statuses() -> None:
    result = RevMakeAdapter().parse(DOOM, [live("1")], TARGET)
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 22
    assert len(result.by_status(SlotStatus.SOLD_OUT)) == 14
    assert not result.by_status(SlotStatus.UNKNOWN)


def test_status_comes_from_the_visible_label() -> None:
    # 클래스명은 배포마다 바뀌지만 "예약가능/예약마감" 문구는 안정적이다.
    result = RevMakeAdapter().parse(DOOM, [live("1")], TARGET)
    assert {s.raw_label for s in result.slots} == {"예약가능", "예약마감"}
    by_key = {(s.key.theme_id, s.key.start_time): s for s in result.slots}
    assert by_key[("1:나폴리탄", time(11, 0))].status is SlotStatus.AVAILABLE
    assert by_key[("1:나폴리탄", time(12, 30))].status is SlotStatus.SOLD_OUT


def test_available_slots_carry_a_booking_link() -> None:
    result = RevMakeAdapter().parse(DOOM, [live("1")], TARGET)
    available = result.by_status(SlotStatus.AVAILABLE)
    assert all(s.booking_url is not None for s in available)
    assert "rev.make.input" in str(available[0].booking_url)
    # 마감 회차에는 링크가 없다.
    assert all(s.booking_url is None for s in result.by_status(SlotStatus.SOLD_OUT))


def test_both_branches_stay_separate() -> None:
    result = RevMakeAdapter().parse(DOOM, [live("1"), live("2")], TARGET)
    assert len(result.slots) == 68
    assert {s.key.theme_id.split(":", 1)[0] for s in result.slots} == {"1", "2"}


def test_theme_box_layout_still_works() -> None:
    # 같은 솔루션의 구형 배포본(포인트나인·황금열쇠 계열).
    result = assert_parse_contract(
        RevMakeAdapter(), DOOM, [fixture_response("revmake", "layout-theme-box", label="1")], TARGET
    )
    assert len(result.slots) == 5
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 2
    assert len(result.by_status(SlotStatus.SOLD_OUT)) == 3


def test_h3_fallback_layout_in_cp949() -> None:
    # 인코딩이 틀리면 테마명이 깨져 SlotKey 가 매번 달라진다.
    result = assert_parse_contract(
        RevMakeAdapter(),
        OTHER,
        [fixture_response("revmake", "h3-fallback-cp949", label="5")],
        TARGET,
    )
    assert {s.key.theme_id for s in result.slots} == {"5:베니", "5:샤인"}
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 2


def test_fallback_does_not_bleed_slots_across_themes() -> None:
    result = RevMakeAdapter().parse(
        OTHER, [fixture_response("revmake", "h3-fallback-cp949", label="5")], TARGET
    )
    per_theme: dict[str, int] = {}
    for slot in result.slots:
        per_theme[slot.key.theme_id] = per_theme.get(slot.key.theme_id, 0) + 1
    assert per_theme == {"5:베니": 2, "5:샤인": 2}


def test_fallback_skips_empty_heading() -> None:
    result = RevMakeAdapter().parse(
        OTHER, [fixture_response("revmake", "h3-empty-heading", label="5")], TARGET
    )
    assert result.is_empty
    assert result.warnings


def test_theme_name_parentheses_are_stripped() -> None:
    result = RevMakeAdapter().parse(
        DOOM, [fixture_response("revmake", "layout-theme-box", label="1")], TARGET
    )
    ids = {s.key.theme_id for s in result.slots}
    assert any("열쇠공의-이중생활" in i for i in ids)
    assert not any("2인" in i for i in ids)


def test_malformed_cells_are_skipped_with_warnings() -> None:
    result = RevMakeAdapter().parse(
        DOOM, [fixture_response("revmake", "layout-theme-box-malformed", label="1")], TARGET
    )
    assert {s.key.theme_id for s in result.slots} == {"1:이상한-방"}
    assert len(result.slots) == 1
    assert any("unparsable time" in w for w in result.warnings)


def test_page_without_themes_warns() -> None:
    result = RevMakeAdapter().parse(DOOM, [fixture_response("revmake", "empty", label="1")], TARGET)
    assert result.is_empty
    assert result.warnings


def test_error_response_is_reported_not_raised() -> None:
    result = RevMakeAdapter().parse(
        DOOM,
        [fixture_response("revmake", "doomescape-1-live", label="1", status_code=503)],
        TARGET,
    )
    assert result.is_empty
    assert any("503" in w for w in result.warnings)


@pytest.mark.parametrize("cafe", [DOOM, OTHER], ids=["doomescape", "other-deployment"])
def test_edge_cases(cafe: Cafe) -> None:
    assert_edge_cases(RevMakeAdapter(), cafe, TARGET)


def test_class_only_layout_infers_status_from_classes() -> None:
    # 상태 문구 없이 li.on / li.end 로만 표시하는 배포본.
    result = RevMakeAdapter().parse(
        DOOM, [fixture_response("revmake", "layout-class-only", label="1")], TARGET
    )
    by_key = {(s.key.theme_id, s.key.start_time): s for s in result.slots}
    assert by_key[("1:클래스형-방", time(13, 0))].status is SlotStatus.AVAILABLE
    assert by_key[("1:클래스형-방", time(15, 20))].status is SlotStatus.SOLD_OUT


def test_status_falls_back_to_the_cell_text() -> None:
    # 문구가 셀 본문에만 있고 별도 span 이 없는 배포본.
    result = RevMakeAdapter().parse(
        DOOM, [fixture_response("revmake", "layout-class-only", label="1")], TARGET
    )
    by_key = {(s.key.theme_id, s.key.start_time): s for s in result.slots}
    assert by_key[("1:평문형-방", time(14, 0))].status is SlotStatus.SOLD_OUT
    assert by_key[("1:평문형-방", time(16, 0))].status is SlotStatus.AVAILABLE


def test_non_http_hrefs_never_become_booking_links() -> None:
    # javascript:; 나 빈 href 를 그대로 넣으면 모델 검증에서 파싱 전체가 터진다.
    result = RevMakeAdapter().parse(
        DOOM, [fixture_response("revmake", "layout-class-only", label="1")], TARGET
    )
    by_key = {(s.key.theme_id, s.key.start_time): s for s in result.slots}
    assert by_key[("1:클래스형-방", time(17, 40))].booking_url is None
    assert by_key[("1:평문형-방", time(16, 0))].booking_url is None
    assert str(by_key[("1:클래스형-방", time(13, 0))].booking_url).endswith("/book?t=1")


def test_class_lookup_handles_missing_tag_and_string_attribute() -> None:
    from bs4 import BeautifulSoup

    from escape_alert.adapters.revmake import _classes

    assert _classes(None) == set()
    tag = BeautifulSoup("<a>x</a>", "lxml").select_one("a")
    assert tag is not None
    tag["class"] = "end on"
    assert _classes(tag) == {"end", "on"}
