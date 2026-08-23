"""T5/T6 — 모든 사이트 어댑터가 지켜야 하는 공통 계약.

새 어댑터를 추가하면 이 두 함수만 호출하면 된다.
사이트별 파싱 결과가 아무리 달라도, 아래 계약이 깨지면 이후 Stage(감지·알림)가 오작동한다.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime

from escape_alert.adapters.base import RequestSpec, SiteAdapter
from escape_alert.domain.models import Cafe, ParseResult, RawResponse, SlotKey, SlotStatus


def assert_request_contract(adapter: SiteAdapter, cafe: Cafe, target_date: date) -> None:
    """``target_requests`` 는 네트워크 없이 요청 명세만 돌려준다."""
    requests = adapter.target_requests(cafe, target_date)
    assert len(requests) >= 1, "at least one request is required to read a day's availability"
    for spec in requests:
        assert isinstance(spec, RequestSpec)
        assert spec.url.startswith(("http://", "https://")), spec.url
        assert spec.method in {"GET", "POST"}


def assert_parse_contract(
    adapter: SiteAdapter,
    cafe: Cafe,
    responses: Sequence[RawResponse],
    target_date: date,
    *,
    expect_slots: bool = True,
) -> ParseResult:
    result = adapter.parse(cafe, responses, target_date)

    assert isinstance(result, ParseResult)
    assert result.cafe_id == cafe.id

    if expect_slots:
        assert result.slots, "adapter parsed zero slots from a fixture that has slots"

    keys: set[SlotKey] = set()
    for slot in result.slots:
        assert slot.key.cafe_id == cafe.id
        assert slot.key.theme_id, "theme_id must not be empty"
        assert isinstance(slot.status, SlotStatus)
        assert slot.key not in keys, f"duplicate slot key: {slot.key}"
        keys.add(slot.key)
        assert slot.key.date == target_date, (
            f"slot date {slot.key.date} does not match requested {target_date}"
        )
    return result


def assert_edge_cases(adapter: SiteAdapter, cafe: Cafe, target_date: date) -> None:
    """빈 입력·에러 응답·쓰레기 본문에서 예외 대신 빈 결과를 돌려주는지 확인한다.

    수집 실패가 예외로 터지면 Stage 3 의 diff 가드가 동작할 기회조차 없어진다.
    """
    empty = adapter.parse(cafe, [], target_date)
    assert empty.is_empty

    for body, status in (("", 200), ("<html></html>", 200), ("not found", 404), ("{}", 500)):
        result = adapter.parse(cafe, [_response(body, status)], target_date)
        assert isinstance(result, ParseResult)
        assert result.is_empty, f"garbage input produced slots: status={status}"
        assert result.warnings, f"garbage input produced no warning: status={status}"


def _response(text: str, status_code: int) -> RawResponse:
    return RawResponse(
        url="https://example.test/reserve",
        status_code=status_code,
        text=text,
        fetched_at=datetime(2026, 8, 23, tzinfo=UTC),
    )
