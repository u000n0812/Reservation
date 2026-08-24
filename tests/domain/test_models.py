"""T1 — 도메인 모델 단위 테스트."""

from __future__ import annotations

from datetime import UTC, date, datetime, time

import pytest
from pydantic import ValidationError

from escape_alert.domain.models import (
    KST,
    Cafe,
    CancellationEvent,
    ParseResult,
    RawResponse,
    Region,
    Slot,
    SlotKey,
    SlotStatus,
    Theme,
)

KEY = SlotKey(cafe_id="c1", theme_id="t1", date=date(2026, 8, 23), start_time=time(13, 0))


def test_slot_key_is_hashable_and_value_equal() -> None:
    same = SlotKey(cafe_id="c1", theme_id="t1", date=date(2026, 8, 23), start_time=time(13, 0))
    other = SlotKey(cafe_id="c1", theme_id="t1", date=date(2026, 8, 23), start_time=time(13, 30))
    assert same == KEY
    assert hash(KEY) == hash(same)
    assert len({KEY, same, other}) == 2


def test_slot_key_str_and_starts_at() -> None:
    assert str(KEY) == "c1/t1@2026-08-23T13:00"
    assert KEY.starts_at() == datetime(2026, 8, 23, 13, 0, tzinfo=KST)


def test_models_are_frozen() -> None:
    slot = Slot(key=KEY, status=SlotStatus.AVAILABLE)
    with pytest.raises(ValidationError):
        slot.status = SlotStatus.SOLD_OUT  # type: ignore[misc]


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Slot(key=KEY, status=SlotStatus.AVAILABLE, oops=1)  # type: ignore[call-arg]


def test_empty_identifiers_are_rejected() -> None:
    with pytest.raises(ValidationError):
        SlotKey(cafe_id="", theme_id="t1", date=date(2026, 8, 23), start_time=time(13, 0))


def test_negative_price_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Slot(key=KEY, status=SlotStatus.AVAILABLE, price=-1)


def test_cafe_and_theme_round_trip() -> None:
    cafe = Cafe(
        id="c1",
        name="지구별방탈출",
        region=Region.GANGNAM,
        base_url="https://example.test/",
        adapter_id="c1",
    )
    theme = Theme(id="t1", cafe_id=cafe.id, name="비밀의 방")
    assert cafe.region is Region.GANGNAM
    assert cafe.enabled is True
    assert theme.booking_url is None


def test_parse_result_rejects_duplicate_slot_keys() -> None:
    dup = (Slot(key=KEY, status=SlotStatus.AVAILABLE), Slot(key=KEY, status=SlotStatus.SOLD_OUT))
    with pytest.raises(ValidationError, match="duplicate slot key"):
        ParseResult(cafe_id="c1", slots=dup)


def test_parse_result_rejects_slots_from_another_cafe() -> None:
    with pytest.raises(ValidationError, match="do not belong to cafe"):
        ParseResult(cafe_id="c2", slots=(Slot(key=KEY, status=SlotStatus.AVAILABLE),))


def test_parse_result_helpers() -> None:
    other = SlotKey(cafe_id="c1", theme_id="t1", date=date(2026, 8, 23), start_time=time(15, 0))
    result = ParseResult(
        cafe_id="c1",
        slots=[
            Slot(key=KEY, status=SlotStatus.AVAILABLE),
            Slot(key=other, status=SlotStatus.SOLD_OUT),
        ],
        warnings=["w"],
    )
    assert result.is_empty is False
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 1
    assert result.slots[0].is_available is True
    assert isinstance(result.slots, tuple)
    assert isinstance(result.warnings, tuple)


def test_empty_parse_result_is_empty() -> None:
    assert ParseResult(cafe_id="c1").is_empty is True


@pytest.mark.parametrize(
    ("code", "expected"), [(200, True), (204, True), (404, False), (500, False)]
)
def test_raw_response_ok(code: int, expected: bool) -> None:
    response = RawResponse(
        url="https://example.test/",
        status_code=code,
        text="",
        fetched_at=datetime(2026, 8, 23, tzinfo=UTC),
    )
    assert response.ok is expected


def test_cafe_options_accept_scalars_and_lists() -> None:
    cafe = Cafe.model_validate(
        {
            "id": "c",
            "name": "C",
            "region": "hongdae",
            "base_url": "https://c.test/",
            "adapter_id": "a",
            "options": {"path": "/home.php", "branches": ["1", "2"]},
        }
    )
    assert cafe.option("path") == "/home.php"
    assert cafe.option_list("branches") == ("1", "2")


def test_cafe_option_lookups_fall_back_to_defaults() -> None:
    cafe = Cafe(
        id="c",
        name="C",
        region=Region.OTHER,
        base_url="https://c.test/",
        adapter_id="a",
    )
    assert cafe.option("missing", "fallback") == "fallback"
    assert cafe.option_list("missing", ("x",)) == ("x",)


def test_cafe_options_passthrough_for_non_mapping() -> None:
    cafe = Cafe.model_validate(
        {
            "id": "c",
            "name": "C",
            "region": "other",
            "base_url": "https://c.test/",
            "adapter_id": "a",
            "options": (("k", ("v",)),),
        }
    )
    assert cafe.option("k") == "v"


def test_cancellation_event_requires_matching_cafe_id() -> None:
    with pytest.raises(ValidationError, match="cafe_id"):
        CancellationEvent(
            cafe_id="other",
            slot_key=KEY,
            detected_at=datetime(2026, 8, 23, tzinfo=UTC),
            previous_status=SlotStatus.SOLD_OUT,
        )


def test_cancellation_event_requires_previous_status_sold_out() -> None:
    with pytest.raises(ValidationError, match="SOLD_OUT"):
        CancellationEvent(
            cafe_id="c1",
            slot_key=KEY,
            detected_at=datetime(2026, 8, 23, tzinfo=UTC),
            previous_status=SlotStatus.AVAILABLE,
        )
