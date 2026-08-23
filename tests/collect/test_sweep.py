"""T8 — 날짜 스윕 분산."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from escape_alert.collect.sweep import SweepPlanner

TODAY = date(2026, 8, 26)


def test_hot_window_is_fetched_every_cycle() -> None:
    planner = SweepPlanner(lookahead_days=30, hot_window_days=3, batch_size=3)
    hot = {TODAY + timedelta(days=i) for i in range(4)}
    for cycle in range(12):
        assert hot <= set(planner.plan(cycle, TODAY)), f"cycle {cycle} skipped the hot window"


def test_every_date_is_covered_within_one_full_sweep() -> None:
    planner = SweepPlanner(lookahead_days=30, hot_window_days=3, batch_size=3)
    seen: set[date] = set()
    for cycle in range(planner.cycles_per_full_sweep):
        seen |= set(planner.plan(cycle, TODAY))
    assert seen == {TODAY + timedelta(days=i) for i in range(31)}


def test_cold_dates_rotate_rather_than_repeat() -> None:
    planner = SweepPlanner(lookahead_days=30, hot_window_days=3, batch_size=3)
    cold_0 = set(planner.plan(0, TODAY)) - set(planner.plan(1, TODAY))
    assert cold_0, "연속한 두 주기가 같은 먼 날짜만 본다면 순환이 아니다"


def test_plan_is_sorted_and_unique() -> None:
    planner = SweepPlanner(lookahead_days=30)
    plan = planner.plan(5, TODAY)
    assert plan == sorted(plan)
    assert len(plan) == len(set(plan))


def test_short_range_needs_no_rotation() -> None:
    planner = SweepPlanner(lookahead_days=2, hot_window_days=3, batch_size=3)
    assert planner.cold_count == 0
    assert planner.cycles_per_full_sweep == 1
    assert planner.plan(7, TODAY) == [TODAY, TODAY + timedelta(days=1), TODAY + timedelta(days=2)]


def test_request_budget_is_visible() -> None:
    planner = SweepPlanner(lookahead_days=30, hot_window_days=3, batch_size=3)
    # 하루치 2요청인 카페면 주기당 14요청. 30초 주기로 초당 0.5 미만.
    assert planner.requests_per_cycle(2) == 14


def test_a_full_sweep_finishes_within_a_reasonable_time() -> None:
    planner = SweepPlanner(lookahead_days=30, hot_window_days=3, batch_size=3)
    # 30초 주기 x 9주기 = 4.5분이면 먼 날짜까지 한 바퀴 돈다.
    assert planner.cycles_per_full_sweep * 30 <= 10 * 60


@pytest.mark.parametrize(
    "kwargs",
    [
        {"lookahead_days": -1},
        {"hot_window_days": -1},
        {"batch_size": 0},
    ],
)
def test_invalid_settings_are_rejected(kwargs: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        SweepPlanner(**kwargs)


def test_negative_cycle_is_rejected() -> None:
    with pytest.raises(ValueError):
        SweepPlanner().plan(-1, TODAY)
