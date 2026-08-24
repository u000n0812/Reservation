"""T1 — 메시지 포맷."""

from __future__ import annotations

from tests.notify.conftest import CAFE, event

from escape_alert.notify.formatter import format_cancellation_message, theme_display_name


def test_message_contains_cafe_theme_date_time() -> None:
    text = format_cancellation_message(event(), CAFE)
    assert "둠이스케이프" in text
    assert "나폴리탄" in text
    assert "2026-08-26" in text
    assert "20:00" in text


def test_message_includes_weekday() -> None:
    # 2026-08-26 은 수요일
    text = format_cancellation_message(event(), CAFE)
    assert "수" in text


def test_message_includes_booking_url_when_present() -> None:
    text = format_cancellation_message(event(booking_url="https://doomescape.com/x"), CAFE)
    assert "https://doomescape.com/x" in text


def test_message_omits_booking_url_when_absent() -> None:
    text = format_cancellation_message(event(booking_url=None), CAFE)
    assert "예약:" not in text


def test_theme_display_name_strips_branch_prefix_and_restores_spaces() -> None:
    assert theme_display_name("2:PINOCCHIO-피노키오") == "PINOCCHIO 피노키오"
    assert theme_display_name("1:나폴리탄") == "나폴리탄"


def test_theme_display_name_without_branch_prefix() -> None:
    assert theme_display_name("나폴리탄") == "나폴리탄"
