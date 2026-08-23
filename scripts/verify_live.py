#!/usr/bin/env python3
"""실사이트로 어댑터를 검증한다. Stage 1 Gate 를 닫는 마지막 한 걸음.

이 세션의 클라우드 환경은 network access 가 ``Trusted`` 라서 대상 사이트에 나갈 수
없다. 허용 도메인을 추가한 뒤(README 의 "네트워크 차단 해소" 참고) 이 스크립트를
실행하면, 설정된 모든 카페에 대해 실제 응답으로 파서를 돌려 결과를 표로 보여 준다.

사용:
    python scripts/verify_live.py                 # 오늘 날짜로 전체 카페 검증
    python scripts/verify_live.py --date 2026-09-01
    python scripts/verify_live.py --cafe doomescape --save-fixtures

``--save-fixtures`` 를 주면 받은 원문을 ``tests/fixtures/<adapter>/`` 에 저장해
재구성 fixture 를 실물로 교체할 수 있다.

종료 코드:
    0  모든 카페에서 슬롯을 하나 이상 파싱
    1  한 곳 이상 실패 (그 차이가 곧 실측 결과다)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from escape_alert.adapters import registry
from escape_alert.adapters.base import RequestSpec
from escape_alert.adapters.encoding import decode_html
from escape_alert.config.loader import load_config
from escape_alert.domain.models import Cafe, RawResponse, SlotStatus

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
# 실사이트에 예의를 지킨다. 검증은 급할 이유가 없다.
DELAY_SECONDS = 1.5


def fetch(spec: RequestSpec, user_agent: str, timeout: int) -> tuple[RawResponse, bytes]:
    url = spec.url
    if spec.params:
        url = f"{url}?{urllib.parse.urlencode(spec.params_dict())}"
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw, status = response.read(), response.status
            declared = response.headers.get_content_charset()
    except urllib.error.HTTPError as exc:
        raw, status, declared = exc.read(), exc.code, None
    except OSError as exc:
        return (
            RawResponse(
                url=url,
                status_code=0,
                text="",
                fetched_at=datetime.now(UTC),
                label=spec.label,
            ),
            f"{type(exc).__name__}: {exc}".encode(),
        )

    text, encoding = decode_html(raw, declared)
    return (
        RawResponse(
            url=url,
            status_code=status,
            text=text,
            encoding=encoding,
            fetched_at=datetime.now(UTC),
            label=spec.label,
        ),
        raw,
    )


def verify(cafe: Cafe, target: date, *, save_fixtures: bool, user_agent: str, timeout: int) -> bool:
    adapter = registry.get(cafe.adapter_id)
    specs = adapter.target_requests(cafe, target)
    print(f"\n=== {cafe.name} ({cafe.id}) · adapter={cafe.adapter_id} · {len(specs)} requests ===")

    responses: list[RawResponse] = []
    for index, spec in enumerate(specs):
        if index:
            time.sleep(DELAY_SECONDS)
        response, raw = fetch(spec, user_agent, timeout)
        responses.append(response)
        note = "" if response.status_code else f"  ({raw.decode('utf-8', 'replace')})"
        print(
            f"  [{spec.label or '-':>10}] http={response.status_code or 'ERR':<4}"
            f" bytes={len(raw):<7} enc={response.encoding}{note}"
        )
        if save_fixtures and response.status_code:
            out = FIXTURE_ROOT / cafe.adapter_id
            out.mkdir(parents=True, exist_ok=True)
            safe_label = re.sub(r"[^0-9A-Za-z_.-]+", "_", spec.label) or "default"
            name = f"{cafe.id}-{safe_label}-live"
            (out / f"{name}.html").write_bytes(raw)
            (out / f"{name}.meta.json").write_text(
                json.dumps(
                    {
                        "url": response.url,
                        "status_code": response.status_code,
                        "encoding": response.encoding,
                        "label": spec.label,
                        "captured_at": response.fetched_at.isoformat(),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            print(f"               saved fixture: {name}.html")

    result = adapter.parse(cafe, responses, target)
    available = len(result.by_status(SlotStatus.AVAILABLE))
    sold_out = len(result.by_status(SlotStatus.SOLD_OUT))
    themes = sorted({s.key.theme_id for s in result.slots})

    print(f"  -> slots={len(result.slots)} available={available} sold_out={sold_out}")
    print(f"  -> themes={themes if themes else '(none)'}")
    for warning in result.warnings:
        print(f"  !  {warning}")

    ok = bool(result.slots)
    if not ok:
        print("  FAIL: 슬롯을 하나도 파싱하지 못했다. 실제 구조가 예상과 다르다.")
    elif not available and not sold_out:
        print("  WARN: 슬롯은 읽었으나 예약가능/마감을 판정하지 못했다. 상태 라벨 매핑 확인 필요.")
    return ok


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=None, help="조회 날짜 (기본: 오늘)")
    parser.add_argument("--cafe", action="append", help="특정 카페만 (여러 번 지정 가능)")
    parser.add_argument("--save-fixtures", action="store_true", help="원문을 fixture 로 저장")
    args = parser.parse_args(argv)

    config = load_config()
    target = date.fromisoformat(args.date) if args.date else date.today()
    cafes = [c for c in config.enabled_cafes if not args.cafe or c.id in args.cafe]
    if not cafes:
        print("검증할 카페가 없다.", file=sys.stderr)
        return 1

    print(f"target date: {target.isoformat()}")
    results = {
        cafe.id: verify(
            cafe,
            target,
            save_fixtures=args.save_fixtures,
            user_agent=config.settings.user_agent,
            timeout=config.settings.request_timeout_seconds,
        )
        for cafe in cafes
    }

    print("\n=== 요약 ===")
    for cafe_id, ok in results.items():
        print(f"  {'PASS' if ok else 'FAIL'}  {cafe_id}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
