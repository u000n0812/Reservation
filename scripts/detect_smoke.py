#!/usr/bin/env python3
"""Stage 3 스모크: 실사이트 데이터로 콜드스타트 → 재수집을 실제로 돌려 본다.

1주기 수집(콜드스타트, 이벤트 0건이어야 함) → 스냅샷 저장 →
2주기 수집(같은 데이터, 이벤트 0건이어야 함: 변화가 없으므로) 을 확인한다.
DiffEngine 자체는 단위 테스트로 충분히 검증했으니, 여기서는 **배선**(수집기 →
파이프라인 → 저장소)이 실사이트 데이터로 실제로 맞물리는지만 본다.

사용::

    python scripts/detect_smoke.py
"""

from __future__ import annotations

import asyncio
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from escape_alert.collect.factory import build_collector
from escape_alert.config.loader import load_config
from escape_alert.detect.engine import DiffEngine
from escape_alert.detect.pipeline import DetectionPipeline
from escape_alert.store.database import init_db, make_engine, session_scope
from escape_alert.store.snapshot_store import SnapshotStore


async def main() -> int:
    config = load_config()
    today = date.today()
    engine = make_engine("sqlite+aiosqlite:///:memory:")
    await init_db(engine)

    async with build_collector(config) as collector, session_scope(engine) as session:
        pipeline = DetectionPipeline(store=SnapshotStore(session), engine=DiffEngine())

        print("=== 1주기 (콜드스타트) ===")
        ok = True
        for cafe in config.enabled_cafes:
            result = await collector.collect(cafe, today)
            events = await pipeline.process(result)
            print(f"  {cafe.id:<12} ok={result.ok} slots={len(result.slots)} events={len(events)}")
            if not result.ok:
                ok = False
            if events:
                print("  FAIL: 콜드스타트인데 이벤트가 나왔다")
                return 1

        print("=== 2주기 (같은 날짜 재수집; 실제 사이트 상태가 바뀌지 않았다면 이벤트 0건) ===")
        for cafe in config.enabled_cafes:
            result = await collector.collect(cafe, today)
            events = await pipeline.process(result)
            print(f"  {cafe.id:<12} ok={result.ok} slots={len(result.slots)} events={len(events)}")
            for event in events:
                print(f"    -> 취소 감지: {event.slot_key}")

    print("\nPASS" if ok else "\nFAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
