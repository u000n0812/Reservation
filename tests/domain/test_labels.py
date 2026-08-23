"""T3 — 상태 라벨 매핑, 날짜/시각 파싱."""

from __future__ import annotations

from datetime import date, time

import pytest

from escape_alert.domain import labels
from escape_alert.domain.models import SlotStatus


@pytest.mark.parametrize(
    "label",
    ["예약가능", "예약 가능", "가능", "예약하기", "잔여 1", "여유", "○", "Available", "BOOK"],
)
def test_available_labels(label: str) -> None:
    assert labels.map_status(label) is SlotStatus.AVAILABLE


@pytest.mark.parametrize(
    "label",
    ["마감", "예약마감", "예약완료", "예약 완료", "매진", "불가", "SOLD OUT", "soldout"],
)
def test_sold_out_labels(label: str) -> None:
    assert labels.map_status(label) is SlotStatus.SOLD_OUT


@pytest.mark.parametrize("label", ["휴무", "미운영", "운영종료", "준비중", "점검", "오픈예정"])
def test_closed_labels(label: str) -> None:
    assert labels.map_status(label) is SlotStatus.CLOSED


@pytest.mark.parametrize("label", ["", "   ", "???", "13:00"])
def test_unknown_labels(label: str) -> None:
    assert labels.map_status(label) is SlotStatus.UNKNOWN


def test_sold_out_wins_over_available_substring() -> None:
    # "예약완료"에는 "예약"이 들어 있다. 매진을 예약가능으로 읽으면 오탐 알림이 된다.
    assert labels.map_status("예약완료") is SlotStatus.SOLD_OUT


@pytest.mark.parametrize("label", ["마감 예약하기", "예약하기 마감", "가능 / 예약완료"])
def test_sold_out_wins_when_both_patterns_appear(label: str) -> None:
    # 한 셀에 두 라벨이 함께 나오는 사이트가 있다. 판정 순서가 뒤집히면 매진이 취소로 둔갑한다.
    assert labels.map_status(label) is SlotStatus.SOLD_OUT


@pytest.mark.parametrize("label", ["잔여 0", "잔여 0석", "잔여: 0석", "0석", "남은 0자리"])
def test_zero_remaining_is_sold_out(label: str) -> None:
    assert labels.map_status(label) is SlotStatus.SOLD_OUT


@pytest.mark.parametrize("label", ["잔여 1", "잔여 2석", "남은 3자리", "잔여 10석"])
def test_nonzero_remaining_is_available(label: str) -> None:
    assert labels.map_status(label) is SlotStatus.AVAILABLE


def test_normalize_strips_fullwidth_and_zero_width() -> None:
    assert labels.normalize("예약​ 가능\xa0") == "예약 가능"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-08-23", date(2026, 8, 23)),
        ("2026.08.23", date(2026, 8, 23)),
        ("2026/8/3", date(2026, 8, 3)),
        ("2026년 8월 23일", date(2026, 8, 23)),
        ("20260823", date(2026, 8, 23)),
    ],
)
def test_parse_date_with_year(text: str, expected: date) -> None:
    assert labels.parse_date(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("8월 23일", date(2026, 8, 23)), ("08/23", date(2026, 8, 23))],
)
def test_parse_date_without_year_uses_reference(text: str, expected: date) -> None:
    assert labels.parse_date(text, reference=date(2026, 8, 1)) == expected


def test_parse_date_without_year_rolls_over_the_new_year() -> None:
    # 12월에 보는 "1월 5일"은 내년이다.
    assert labels.parse_date("1월 5일", reference=date(2026, 12, 20)) == date(2027, 1, 5)


@pytest.mark.parametrize("text", ["", "내일", "2026-13-45", "2026-02-30"])
def test_parse_date_returns_none_when_unparsable(text: str) -> None:
    assert labels.parse_date(text) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("13:20", time(13, 20)),
        ("9:05", time(9, 5)),
        ("13시 20분", time(13, 20)),
        ("21시", time(21, 0)),
        ("0920", time(9, 20)),
        ("오후 1:20", time(13, 20)),
        ("1:20 PM", time(13, 20)),
        ("오전 12:30", time(0, 30)),
        ("오후 12:30", time(12, 30)),
    ],
)
def test_parse_time(text: str, expected: time) -> None:
    assert labels.parse_time(text) == expected


def test_parse_time_handles_after_midnight_notation() -> None:
    # 방탈출은 심야 회차를 24시/25시로 적기도 한다.
    assert labels.parse_time("24:30") == time(0, 30)
    assert labels.parse_time("25:10") == time(1, 10)


@pytest.mark.parametrize("text", ["", "이상한값", "13:99", "99:00"])
def test_parse_time_returns_none_when_unparsable(text: str) -> None:
    assert labels.parse_time(text) is None


def test_parse_date_without_year_rejects_impossible_day() -> None:
    assert labels.parse_date("2월 30일", reference=date(2026, 8, 1)) is None
