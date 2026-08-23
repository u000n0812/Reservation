#!/usr/bin/env python3
"""수집기를 한 주기 돌려 본다 (Stage 2 스모크).

`verify_live.py` 가 파서만 확인한다면, 이 스크립트는 **수집기 전체**를 지난다:
robots.txt 확인 · 호스트 간격 · 재시도 · 서킷 브레이커 · 날짜 스윕 · 부분 실패 판정.

사용::

    python scripts/collect_once.py                 # 오늘 기준 1주기
    python scripts/collect_once.py --cycle 3       # 3번째 주기(먼 날짜가 달라진다)
    python scripts/collect_once.py --date 2026-09-01   # 특정 날짜만

종료 코드: 0 = 모든 수집 성공, 1 = 하나라도 실패
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from escape_alert.collect.factory import build_collector
from escape_alert.config.loader import load_config
from escape_alert.domain.models import FetchResult, SlotStatus


def show(result: FetchResult) -> None:
    mark = "ok  " if result.ok else "FAIL"
    available = len(result.by_status(SlotStatus.AVAILABLE))
    sold_out = len(result.by_status(SlotStatus.SOLD_OUT))
    line = (
        f"  {mark} {result.cafe_id:<12} {result.target_date} "
        f"slots={len(result.slots):<4} available={available:<4} sold_out={sold_out}"
    )
    print(line if result.ok else f"{line}  <- {result.error}")


async def run(args: argparse.Namespace) -> int:
    config = load_config()
    today = date.fromisoformat(args.date) if args.date else date.today()

    async with build_collector(config) as collector:
        assert collector.planner is not None
        if args.date:
            dates = [today]
        else:
            dates = collector.planner.plan(args.cycle, today)
            print(
                f"cycle {args.cycle}: {len(dates)} dates "
                f"({dates[0]} … {dates[-1]}), "
                f"{collector.requests_per_cycle(today)} requests planned"
            )

        results: list[FetchResult] = []
        for cafe in config.enabled_cafes:
            for target in dates:
                result = await collector.collect(cafe, target)
                results.append(result)
                show(result)

    ok = sum(1 for r in results if r.ok)
    total_slots = sum(len(r.slots) for r in results)
    print(f"\n{ok}/{len(results)} collections succeeded, {total_slots} slots total")
    return 0 if ok == len(results) else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycle", type=int, default=0)
    parser.add_argument("--date", default=None, help="이 날짜 하나만 수집")
    return asyncio.run(run(parser.parse_args(argv)))


if __name__ == "__main__":
    sys.exit(main())
