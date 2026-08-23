"""수집 오케스트레이션.

``adapter.target_requests()`` → 수집 → ``adapter.parse()`` → ``FetchResult``.

**부분 실패는 전체 실패로 다룬다.** 한 지점만 실패했는데 나머지로 스냅샷을
갱신하면, 다음 주기에 그 지점 슬롯이 "사라졌다 다시 나타나는" 모양이 되어
Stage 3 에서 허위 취소 알림이 된다. 슬롯 하나를 늦게 아는 것보다 그쪽이 훨씬 나쁘다.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from escape_alert.adapters.registry import AdapterRegistry, UnknownAdapterError
from escape_alert.collect.circuit import CircuitBreaker
from escape_alert.collect.fetcher import HttpFetcher
from escape_alert.collect.sweep import SweepPlanner
from escape_alert.config.loader import AppConfig
from escape_alert.domain.models import Cafe, FetchResult

NowFn = Callable[[], datetime]


@dataclass
class Collector:
    config: AppConfig
    registry: AdapterRegistry
    fetcher: HttpFetcher
    breaker: CircuitBreaker = field(default_factory=CircuitBreaker)
    planner: SweepPlanner | None = None
    now: NowFn = lambda: datetime.now(UTC)

    def __post_init__(self) -> None:
        if self.planner is None:
            settings = self.config.settings
            self.planner = SweepPlanner(
                lookahead_days=settings.lookahead_days,
                hot_window_days=settings.hot_window_days,
                batch_size=settings.sweep_batch_size,
            )

    async def collect(self, cafe: Cafe, target_date: date) -> FetchResult:
        fetched_at = self.now()

        if not self.breaker.allows(cafe.id):
            return FetchResult.failure(
                cafe_id=cafe.id,
                target_date=target_date,
                fetched_at=fetched_at,
                error=(
                    f"circuit open for {cafe.id}; retry in {self.breaker.retry_after(cafe.id):.0f}s"
                ),
            )

        try:
            adapter = self.registry.get(cafe.adapter_id)
        except UnknownAdapterError as exc:
            # 설정 오류다. 서킷을 열 일이 아니라 사람이 고쳐야 한다.
            return FetchResult.failure(
                cafe_id=cafe.id, target_date=target_date, fetched_at=fetched_at, error=str(exc)
            )

        specs = adapter.target_requests(cafe, target_date)
        if not specs:
            return FetchResult.failure(
                cafe_id=cafe.id,
                target_date=target_date,
                fetched_at=fetched_at,
                error="adapter produced no request",
            )

        responses = await self.fetcher.fetch_all(specs)
        failed = [r for r in responses if not r.ok]
        if failed:
            self.breaker.record_failure(cafe.id)
            detail = "; ".join(f"{r.label or '-'}: {r.status_code or 'error'}" for r in failed[:3])
            return FetchResult.failure(
                cafe_id=cafe.id,
                target_date=target_date,
                fetched_at=fetched_at,
                error=f"{len(failed)}/{len(responses)} requests failed ({detail})",
                warnings=tuple(r.text[:200] for r in failed if r.status_code == 0),
            )

        try:
            parsed = adapter.parse(cafe, responses, target_date)
        except Exception as exc:
            # 사이트 개편으로 파서가 죽어도 프로세스는 살아 있어야 한다.
            self.breaker.record_failure(cafe.id)
            return FetchResult.failure(
                cafe_id=cafe.id,
                target_date=target_date,
                fetched_at=fetched_at,
                error=f"parse failed: {type(exc).__name__}: {exc}",
            )

        if not parsed.slots and not parsed.page_recognized:
            # 예약 화면조차 못 알아봤다. 사이트가 바뀐 것으로 본다.
            # 이 상태로 스냅샷을 덮어쓰면 복구된 뒤 전부 콜드스타트가 되어
            # 그 사이에 일어난 진짜 취소를 놓친다.
            self.breaker.record_failure(cafe.id)
            return FetchResult.failure(
                cafe_id=cafe.id,
                target_date=target_date,
                fetched_at=fetched_at,
                error="page not recognized (site layout may have changed)",
                warnings=parsed.warnings,
            )

        # 슬롯이 0건이어도 예약 화면을 알아봤다면 정상이다.
        # "그날은 운영하지 않는다"도 엄연히 아는 상태이며, 알림 대상이 없을 뿐이다.

        self.breaker.record_success(cafe.id)
        return FetchResult(
            cafe_id=cafe.id,
            target_date=target_date,
            fetched_at=fetched_at,
            ok=True,
            slots=parsed.slots,
            warnings=parsed.warnings,
        )

    async def collect_cycle(self, cycle: int, today: date) -> list[FetchResult]:
        """한 주기에 조회할 카페-날짜 조합 전부를 수집한다.

        **카페끼리는 동시에, 한 카페 안에서는 순서대로.**
        카페가 다르면 호스트가 다르므로 동시에 붙어도 상대에게 부담이 되지 않는다.
        같은 카페의 날짜들을 동시에 던지면 한 서버에 몰리므로 순서대로 간다
        (`HostThrottle` 이 어차피 막지만, 굳이 대기줄을 만들 이유가 없다).
        """
        assert self.planner is not None
        dates = self.planner.plan(cycle, today)

        async def collect_cafe(cafe: Cafe) -> list[FetchResult]:
            return [await self.collect(cafe, target_date) for target_date in dates]

        per_cafe = await asyncio.gather(*(collect_cafe(cafe) for cafe in self.config.enabled_cafes))
        return [result for cafe_results in per_cafe for result in cafe_results]

    def requests_per_cycle(self, today: date) -> int:
        """주기당 총 요청 수. 요청 예산을 눈으로 확인할 때 쓴다."""
        assert self.planner is not None
        dates = self.planner.plan(0, today)
        total = 0
        for cafe in self.config.enabled_cafes:
            try:
                adapter = self.registry.get(cafe.adapter_id)
            except UnknownAdapterError:
                continue
            total += len(adapter.target_requests(cafe, dates[0])) * len(dates)
        return total
