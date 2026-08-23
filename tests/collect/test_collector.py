"""T9 — 수집 오케스트레이션.

가장 중요한 규칙: **부분 실패는 전체 실패다.**
한 지점만 실패했는데 나머지로 스냅샷을 갱신하면, 다음 주기에 그 지점 슬롯이
"사라졌다 다시 나타나는" 모양이 되어 Stage 3 에서 허위 취소 알림이 된다.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime

import pytest
from tests.collect.conftest import FakeClock

from escape_alert.adapters.base import RequestSpec
from escape_alert.adapters.registry import AdapterRegistry
from escape_alert.collect.circuit import CircuitBreaker
from escape_alert.collect.collector import Collector
from escape_alert.collect.sweep import SweepPlanner
from escape_alert.config.loader import AppConfig, Settings
from escape_alert.domain.models import (
    Cafe,
    ParseResult,
    RawResponse,
    Region,
    Slot,
    SlotKey,
    SlotStatus,
)

NOW = datetime(2026, 8, 26, 9, 0, tzinfo=UTC)
TODAY = date(2026, 8, 26)

CAFE = Cafe(
    id="doom",
    name="둠",
    region=Region.OTHER,
    base_url="https://doom.test/",
    adapter_id="stub",
)


def slot(theme: str, hour: int, status: SlotStatus = SlotStatus.AVAILABLE) -> Slot:
    from datetime import time

    return Slot(
        key=SlotKey(cafe_id="doom", theme_id=theme, date=TODAY, start_time=time(hour, 0)),
        status=status,
    )


class StubAdapter:
    """요청 수와 파싱 결과를 테스트가 직접 정하는 어댑터."""

    site_id = "stub"

    def __init__(self, *, request_count: int = 2, result: ParseResult | None = None) -> None:
        self.request_count = request_count
        self.result = result
        self.parse_error: Exception | None = None
        self.parsed_with: list[Sequence[RawResponse]] = []

    def target_requests(self, cafe: Cafe, target_date: date) -> Sequence[RequestSpec]:
        return tuple(
            RequestSpec(
                url=f"{cafe.base_url}r",
                params=(("d", target_date.isoformat()),),
                label=str(i),
            )
            for i in range(self.request_count)
        )

    def parse(self, cafe: Cafe, responses: Sequence[RawResponse], target_date: date) -> ParseResult:
        self.parsed_with.append(responses)
        if self.parse_error is not None:
            raise self.parse_error
        return self.result or ParseResult(cafe_id=cafe.id, slots=(slot("t1", 13),))


class StubFetcher:
    """미리 정해 둔 응답을 순서대로 돌려준다."""

    def __init__(self, responses: list[RawResponse]) -> None:
        self._responses = responses
        self.calls = 0

    async def fetch_all(self, specs: Sequence[RequestSpec]) -> list[RawResponse]:
        self.calls += 1
        return self._responses[: len(specs)]


def ok_response(label: str) -> RawResponse:
    return RawResponse(
        url="https://doom.test/r", status_code=200, text="<p>ok</p>", fetched_at=NOW, label=label
    )


def bad_response(label: str, status: int = 500) -> RawResponse:
    return RawResponse(
        url="https://doom.test/r", status_code=status, text="fail", fetched_at=NOW, label=label
    )


def make_collector(
    adapter: StubAdapter, responses: list[RawResponse], **kwargs: object
) -> Collector:
    registry = AdapterRegistry()
    registry.register(adapter)
    return Collector(
        config=AppConfig(settings=Settings(lookahead_days=30), cafes=(CAFE,)),
        registry=registry,
        fetcher=StubFetcher(responses),  # type: ignore[arg-type]
        now=lambda: NOW,
        **kwargs,  # type: ignore[arg-type]
    )


async def test_successful_collection_carries_slots() -> None:
    collector = make_collector(StubAdapter(), [ok_response("0"), ok_response("1")])
    result = await collector.collect(CAFE, TODAY)
    assert result.ok is True
    assert len(result.slots) == 1
    assert result.target_date == TODAY
    assert result.fetched_at == NOW
    assert result.error == ""


async def test_partial_failure_fails_the_whole_collection() -> None:
    collector = make_collector(StubAdapter(), [ok_response("0"), bad_response("1")])
    result = await collector.collect(CAFE, TODAY)
    assert result.ok is False
    assert result.slots == (), "실패한 수집의 슬롯이 새어 나가면 스냅샷이 오염된다"
    assert "1/2 requests failed" in result.error


async def test_every_request_failing_is_reported() -> None:
    collector = make_collector(StubAdapter(), [bad_response("0"), bad_response("1")])
    result = await collector.collect(CAFE, TODAY)
    assert result.ok is False
    assert "2/2 requests failed" in result.error


async def test_parse_exception_does_not_escape() -> None:
    adapter = StubAdapter()
    adapter.parse_error = ValueError("site changed")
    collector = make_collector(adapter, [ok_response("0"), ok_response("1")])
    result = await collector.collect(CAFE, TODAY)
    assert result.ok is False
    assert "parse failed" in result.error
    assert "site changed" in result.error


async def test_recognized_page_with_no_slots_is_a_valid_empty_result() -> None:
    # 실측: 둠이스케이프는 예약가능일이 아닌 날에 "예약가능일이 아닙니다" 만 보여 준다.
    # 이건 사이트가 깨진 게 아니라 그날 운영을 안 하는 정상 상태다.
    adapter = StubAdapter(
        result=ParseResult(cafe_id="doom", warnings=("no theme section",), page_recognized=True)
    )
    collector = make_collector(adapter, [ok_response("0"), ok_response("1")])
    result = await collector.collect(CAFE, TODAY)
    assert result.ok is True
    assert result.slots == ()
    assert "no theme section" in result.warnings


async def test_unrecognized_page_is_treated_as_failure() -> None:
    # 예약 화면조차 못 알아봤다면 사이트가 바뀐 것이다. 스냅샷을 덮어쓰면
    # 복구된 뒤 전부 콜드스타트가 되어 그 사이의 진짜 취소를 놓친다.
    adapter = StubAdapter(result=ParseResult(cafe_id="doom", page_recognized=False))
    collector = make_collector(adapter, [ok_response("0"), ok_response("1")])
    result = await collector.collect(CAFE, TODAY)
    assert result.ok is False
    assert "not recognized" in result.error


async def test_recognized_empty_result_does_not_open_the_circuit() -> None:
    adapter = StubAdapter(result=ParseResult(cafe_id="doom", page_recognized=True))
    collector = make_collector(adapter, [ok_response("0"), ok_response("1")])
    for _ in range(5):
        assert (await collector.collect(CAFE, TODAY)).ok is True
    assert collector.breaker.allows(CAFE.id) is True


async def test_unknown_adapter_is_reported_without_opening_the_circuit() -> None:
    registry = AdapterRegistry()
    collector = Collector(
        config=AppConfig(cafes=(CAFE,)),
        registry=registry,
        fetcher=StubFetcher([]),  # type: ignore[arg-type]
        now=lambda: NOW,
    )
    result = await collector.collect(CAFE, TODAY)
    assert result.ok is False
    assert "unknown adapter" in result.error
    assert collector.breaker.allows(CAFE.id) is True


async def test_adapter_producing_no_request_is_reported() -> None:
    collector = make_collector(StubAdapter(request_count=0), [])
    result = await collector.collect(CAFE, TODAY)
    assert result.ok is False
    assert "no request" in result.error


async def test_repeated_failures_open_the_circuit_and_stop_fetching() -> None:
    clock = FakeClock()
    adapter = StubAdapter()
    fetcher = StubFetcher([bad_response("0"), bad_response("1")])
    registry = AdapterRegistry()
    registry.register(adapter)
    collector = Collector(
        config=AppConfig(cafes=(CAFE,)),
        registry=registry,
        fetcher=fetcher,  # type: ignore[arg-type]
        breaker=CircuitBreaker(failure_threshold=2, cooldown=300.0, clock=clock.time),
        now=lambda: NOW,
    )

    await collector.collect(CAFE, TODAY)
    await collector.collect(CAFE, TODAY)
    calls_before = fetcher.calls
    result = await collector.collect(CAFE, TODAY)

    assert result.ok is False
    assert "circuit open" in result.error
    assert fetcher.calls == calls_before, "서킷이 열렸는데 요청을 또 보내면 안 된다"


async def test_circuit_closes_again_after_a_successful_probe() -> None:
    clock = FakeClock()
    adapter = StubAdapter()
    registry = AdapterRegistry()
    registry.register(adapter)
    failing = StubFetcher([bad_response("0"), bad_response("1")])
    collector = Collector(
        config=AppConfig(cafes=(CAFE,)),
        registry=registry,
        fetcher=failing,  # type: ignore[arg-type]
        breaker=CircuitBreaker(failure_threshold=1, cooldown=100.0, clock=clock.time),
        now=lambda: NOW,
    )
    await collector.collect(CAFE, TODAY)
    assert (await collector.collect(CAFE, TODAY)).error.startswith("circuit open")

    clock.advance(100.0)
    collector.fetcher = StubFetcher([ok_response("0"), ok_response("1")])  # type: ignore[assignment]
    result = await collector.collect(CAFE, TODAY)

    assert result.ok is True
    assert collector.breaker.allows(CAFE.id) is True


async def test_success_after_failures_resets_the_counter() -> None:
    adapter = StubAdapter()
    registry = AdapterRegistry()
    registry.register(adapter)
    collector = Collector(
        config=AppConfig(cafes=(CAFE,)),
        registry=registry,
        fetcher=StubFetcher([bad_response("0"), bad_response("1")]),  # type: ignore[arg-type]
        breaker=CircuitBreaker(failure_threshold=3),
        now=lambda: NOW,
    )
    await collector.collect(CAFE, TODAY)
    collector.fetcher = StubFetcher([ok_response("0"), ok_response("1")])  # type: ignore[assignment]
    await collector.collect(CAFE, TODAY)
    collector.fetcher = StubFetcher([bad_response("0"), bad_response("1")])  # type: ignore[assignment]
    await collector.collect(CAFE, TODAY)
    assert collector.breaker.allows(CAFE.id) is True


async def test_cycle_covers_every_planned_date_for_every_cafe() -> None:
    adapter = StubAdapter()
    registry = AdapterRegistry()
    registry.register(adapter)
    planner = SweepPlanner(lookahead_days=30, hot_window_days=3, batch_size=3)
    collector = Collector(
        config=AppConfig(cafes=(CAFE,)),
        registry=registry,
        fetcher=StubFetcher([ok_response("0"), ok_response("1")]),  # type: ignore[arg-type]
        planner=planner,
        now=lambda: NOW,
    )

    results = await collector.collect_cycle(0, TODAY)

    assert len(results) == len(planner.plan(0, TODAY))
    assert {r.target_date for r in results} == set(planner.plan(0, TODAY))
    assert all(r.ok for r in results)


async def test_request_budget_stays_within_the_polling_interval() -> None:
    adapter = StubAdapter(request_count=2)
    collector = make_collector(
        adapter,
        [ok_response("0"), ok_response("1")],
        planner=SweepPlanner(lookahead_days=30, hot_window_days=3, batch_size=3),
    )
    budget = collector.requests_per_cycle(TODAY)
    # 카페 1곳 x 7날짜 x 2요청 = 14. 30초 주기면 초당 0.5 미만이다.
    assert budget == 14
    assert budget / 30 < 1.0


def test_planner_defaults_to_the_configured_lookahead() -> None:
    collector = make_collector(StubAdapter(), [])
    assert collector.planner is not None
    assert collector.planner.lookahead_days == 30


async def test_failed_result_cannot_be_built_with_slots() -> None:
    from escape_alert.domain.models import FetchResult

    with pytest.raises(ValueError, match="must not carry slots"):
        FetchResult(
            cafe_id="doom",
            target_date=TODAY,
            fetched_at=NOW,
            ok=False,
            slots=(slot("t1", 13),),
        )


async def test_cycle_runs_cafes_concurrently() -> None:
    """카페가 다르면 호스트도 다르다. 순서대로 돌면 주기 안에 못 끝난다."""
    import asyncio

    other = CAFE.model_copy(update={"id": "second", "base_url": "https://second.test/"})
    adapter = StubAdapter()
    registry = AdapterRegistry()
    registry.register(adapter)

    live = 0
    peak = 0

    class SlowFetcher:
        async def fetch_all(self, specs: Sequence[RequestSpec]) -> list[RawResponse]:
            nonlocal live, peak
            live += 1
            peak = max(peak, live)
            await asyncio.sleep(0)
            live -= 1
            return [ok_response(str(i)) for i in range(len(specs))]

    collector = Collector(
        config=AppConfig(cafes=(CAFE, other)),
        registry=registry,
        fetcher=SlowFetcher(),  # type: ignore[arg-type]
        planner=SweepPlanner(lookahead_days=0),
        now=lambda: NOW,
    )
    await collector.collect_cycle(0, TODAY)
    assert peak == 2, "두 카페가 동시에 수집되어야 한다"


async def test_dates_within_one_cafe_stay_sequential() -> None:
    """같은 카페의 날짜를 한꺼번에 던지면 한 서버에 몰린다."""
    import asyncio

    adapter = StubAdapter()
    registry = AdapterRegistry()
    registry.register(adapter)

    live = 0
    peak = 0

    class SlowFetcher:
        async def fetch_all(self, specs: Sequence[RequestSpec]) -> list[RawResponse]:
            nonlocal live, peak
            live += 1
            peak = max(peak, live)
            await asyncio.sleep(0)
            live -= 1
            return [ok_response(str(i)) for i in range(len(specs))]

    collector = Collector(
        config=AppConfig(cafes=(CAFE,)),
        registry=registry,
        fetcher=SlowFetcher(),  # type: ignore[arg-type]
        planner=SweepPlanner(lookahead_days=6, hot_window_days=6),
        now=lambda: NOW,
    )
    await collector.collect_cycle(0, TODAY)
    assert peak == 1


async def test_budget_skips_cafes_with_an_unknown_adapter() -> None:
    # 설정에 오타가 있어도 예산 계산이 죽으면 안 된다.
    broken = CAFE.model_copy(update={"id": "broken", "adapter_id": "nope"})
    adapter = StubAdapter()
    registry = AdapterRegistry()
    registry.register(adapter)
    collector = Collector(
        config=AppConfig(cafes=(CAFE, broken)),
        registry=registry,
        fetcher=StubFetcher([]),  # type: ignore[arg-type]
        planner=SweepPlanner(lookahead_days=0),
        now=lambda: NOW,
    )
    assert collector.requests_per_cycle(TODAY) == 2


async def test_fetch_result_counts_by_status() -> None:
    adapter = StubAdapter(
        result=ParseResult(
            cafe_id="doom",
            slots=(slot("t1", 13), slot("t1", 15, SlotStatus.SOLD_OUT)),
        )
    )
    collector = make_collector(adapter, [ok_response("0"), ok_response("1")])
    result = await collector.collect(CAFE, TODAY)
    assert len(result.by_status(SlotStatus.AVAILABLE)) == 1
    assert len(result.by_status(SlotStatus.SOLD_OUT)) == 1
