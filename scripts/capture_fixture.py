#!/usr/bin/env python3
"""사이트 원문을 테스트 fixture 로 저장하는 일회성 스크립트.

Stage 1 의 파서는 저장된 fixture 로만 검증한다. 이 스크립트로 원문을 받아 두면
이후 사이트가 바뀌어도 회귀 테스트가 계속 성립한다.

사용:
    python scripts/capture_fixture.py --site doomescape --name 2026-08-23 \
        "https://doomescape.com/layout/res/home.php?go=main"

원문 바이트를 **디코딩하지 않고 그대로** 저장한다(인코딩 판별도 테스트 대상이므로).
같은 이름의 .meta.json 에 수집 정보를 남긴다.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
DEFAULT_UA = "escape-alert/0.1 (fixture capture; contact: repository owner)"


def capture(site: str, name: str, url: str, user_agent: str = DEFAULT_UA) -> Path:
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            status = response.status
            declared = response.headers.get_content_charset()
            final_url = response.geturl()
    except urllib.error.HTTPError as exc:
        raw, status, declared, final_url = exc.read(), exc.code, None, url

    out_dir = FIXTURE_ROOT / site
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / f"{name}.html"
    html_path.write_bytes(raw)
    (out_dir / f"{name}.meta.json").write_text(
        json.dumps(
            {
                "url": url,
                "final_url": final_url,
                "status_code": status,
                "declared_encoding": declared,
                "captured_at": datetime.now(UTC).isoformat(),
                "bytes": len(raw),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return html_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", required=True, help="site_id (fixture 하위 폴더명)")
    parser.add_argument("--name", required=True, help="fixture 파일명 (확장자 제외)")
    parser.add_argument("--user-agent", default=DEFAULT_UA)
    parser.add_argument("url")
    args = parser.parse_args(argv)

    path = capture(args.site, args.name, args.url, args.user_agent)
    print(f"saved: {path} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
