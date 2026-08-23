#!/usr/bin/env python3
"""새 방탈출 카페를 붙일 때 쓰는 도우미.

예약 현황 URL 하나를 주면

1. 페이지를 받아 오고,
2. 등록된 어댑터를 차례로 시험해 어느 것이 맞는지 찾고,
3. 맞는 것이 없으면 흔한 마크업 패턴으로 CSS 셀렉터를 **추정**하고,
4. ``cafes.yaml`` 에 붙여 넣을 YAML 블록을 출력한다.

사용::

    python scripts/add_cafe.py "https://example.com/reservation?date=2026-09-01"
    python scripts/add_cafe.py --id somecafe --name 어떤방탈출 --region gangnam "<URL>"
    python scripts/add_cafe.py --save-fixture "<URL>"

출력된 YAML 을 ``config/cafes.yaml`` 의 ``cafes:`` 아래에 붙여 넣고
``python scripts/verify_live.py --cafe <id>`` 로 확인하면 끝난다.
추정이 빗나가면 셀렉터만 손으로 고치면 된다. 파이썬 코드는 건드릴 필요가 없다.
"""

from __future__ import annotations

import argparse
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bs4 import BeautifulSoup, Tag

from escape_alert.adapters import registry
from escape_alert.adapters.declarative import SITE_ID as DECLARATIVE_ID
from escape_alert.adapters.encoding import decode_html
from escape_alert.domain.models import Cafe, RawResponse, Region, SlotStatus

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
USER_AGENT = "escape-alert/0.1 (reservation cancellation notifier)"

#: 테마 구획 후보. 국내 방탈출 예약 페이지에서 흔한 순서대로.
_THEME_CANDIDATES = (
    ".info_box",
    ".res-item",
    ".theme_box",
    ".theme-box",
    ".theme",
    ".room",
    ".tm_box",
)
#: 회차 후보.
_SLOT_CANDIDATES = (".time li", ".res-times li", ".times li", ".reserve_Time li", "li")
_TIME_CANDIDATES = ("span.num", "span.time", ".time", "span")
_STATUS_CANDIDATES = ("span.txt", "label", ".label", ".txt", ".state")
_NAME_CANDIDATES = ("h2", "h3", ".name", ".tit .name", ".h3_theme", "h4")
_TIME_RE = re.compile(r"\b([01]?\d|2[0-3])\s*[:시]\s*[0-5]\d\b")


def fetch(url: str) -> tuple[RawResponse, bytes]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw, status = response.read(), response.status
        declared = response.headers.get_content_charset()
    text, encoding = decode_html(raw, declared)
    return (
        RawResponse(
            url=url,
            status_code=status,
            text=text,
            encoding=encoding,
            fetched_at=datetime.now(UTC),
        ),
        raw,
    )


def probe_known_adapters(cafe: Cafe, response: RawResponse, target: date) -> str | None:
    """등록된 어댑터를 그대로 시험해 본다. 슬롯이 나오면 그 어댑터를 쓰면 된다."""
    for adapter in registry.all():
        if adapter.site_id == DECLARATIVE_ID:
            continue
        probe = cafe.model_copy(update={"adapter_id": adapter.site_id})
        try:
            result = adapter.parse(probe, [response], target)
        except Exception as exc:  # 낯선 마크업에서 죽어도 다음 후보로 넘어간다
            print(f"  {adapter.site_id:<12} 예외: {type(exc).__name__}")
            continue
        if result.slots:
            statuses = {s.status for s in result.slots}
            print(
                f"  {adapter.site_id:<12} 슬롯 {len(result.slots)}개, "
                f"상태 {sorted(s.value for s in statuses)}  <-- 사용 가능"
            )
            return adapter.site_id
        print(f"  {adapter.site_id:<12} 슬롯 0개")
    return None


def guess_selectors(soup: BeautifulSoup) -> dict[str, str]:
    """흔한 패턴으로 셀렉터를 추정한다. 맞으면 좋고, 아니면 출발점이 된다."""
    guess: dict[str, str] = {}
    for theme_sel in _THEME_CANDIDATES:
        blocks = [b for b in soup.select(theme_sel) if _TIME_RE.search(b.get_text(" ", strip=True))]
        if not blocks:
            continue
        block = blocks[0]
        slot_sel = _first_match(block, _SLOT_CANDIDATES, want_time=True)
        if not slot_sel:
            continue
        guess["theme_selector"] = theme_sel
        guess["slot_selector"] = slot_sel
        name_sel = _first_match(block, _NAME_CANDIDATES)
        if name_sel:
            guess["theme_name_selector"] = name_sel
        cell = block.select_one(slot_sel)
        if cell is not None:
            time_sel = _first_match(cell, _TIME_CANDIDATES, want_time=True)
            if time_sel:
                guess["time_selector"] = time_sel
            status_sel = _first_match(cell, _STATUS_CANDIDATES, want_status=True)
            if status_sel:
                guess["status_selector"] = status_sel
        classes = _sold_out_class(block, slot_sel)
        if classes:
            guess["sold_out_class"] = classes
        break
    return guess


def _first_match(
    scope: Tag, candidates: Sequence[str], *, want_time: bool = False, want_status: bool = False
) -> str:
    for selector in candidates:
        for node in scope.select(selector):
            text = node.get_text(" ", strip=True)
            if not text:
                continue
            if want_time and not _TIME_RE.search(text):
                continue
            if want_status and labels_unknown(text):
                continue
            return selector
    return ""


def labels_unknown(text: str) -> bool:
    from escape_alert.domain import labels

    return labels.map_status(text) is SlotStatus.UNKNOWN


def _sold_out_class(block: Tag, slot_selector: str) -> str:
    """회차 중 일부에만 붙은 클래스를 마감 표시로 추정한다."""
    from escape_alert.domain import labels

    counts: dict[str, int] = {}
    cells = block.select(slot_selector)
    for cell in cells:
        for tag in (cell, cell.select_one("a")):
            if tag is None:
                continue
            raw = tag.get("class")
            names = raw.split() if isinstance(raw, str) else [str(c) for c in (raw or [])]
            for name in names:
                counts[name] = counts.get(name, 0) + 1
    for name in ("end", "off", "disabled", "soldout", "close"):
        if 0 < counts.get(name, 0) < len(cells):
            return name
    # 마감 문구가 있는 회차에만 붙은 클래스가 있으면 그것으로 본다.
    for cell in cells:
        if labels.map_status(cell.get_text(" ", strip=True)) is SlotStatus.SOLD_OUT:
            raw = cell.get("class")
            names = raw.split() if isinstance(raw, str) else [str(c) for c in (raw or [])]
            if names:
                return names[0]
    return ""


def render_yaml(
    *,
    cafe_id: str,
    name: str,
    region: str,
    base_url: str,
    adapter_id: str,
    path: str,
    params: dict[str, str],
    guess: dict[str, str],
) -> str:
    lines = [
        f"  - id: {cafe_id}",
        f"    name: {name}",
        f"    region: {region}",
        f'    base_url: "{base_url}"',
        f"    adapter_id: {adapter_id}",
        "    enabled: true",
        "    options:",
        f"      reservation_path: {path}",
    ]
    if adapter_id == DECLARATIVE_ID:
        rendered = [
            f'"{k}={{date}}"' if _looks_like_date(v) else f'"{k}={v}"' for k, v in params.items()
        ]
        lines.append(f"      params: [{', '.join(rendered)}]")
        lines.append(
            '      branches: [""]        # 지점이 여러 개면 여기에 나열하고 params 에 {branch}'
        )
        for key in (
            "theme_selector",
            "theme_name_selector",
            "slot_selector",
            "time_selector",
            "status_selector",
            "sold_out_class",
        ):
            if key in guess:
                lines.append(f'      {key}: "{guess[key]}"')
            elif key in ("theme_selector", "slot_selector"):
                lines.append(f'      {key}: ""        # !! 필수. 직접 채운다')
    else:
        lines.append('      branches: [""]        # 지점 파라미터 값을 나열')
    return "\n".join(lines)


def _looks_like_date(value: str) -> bool:
    return bool(re.fullmatch(r"\d{4}[-./]?\d{2}[-./]?\d{2}", value))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="예약 현황 페이지 URL (날짜 파라미터 포함)")
    parser.add_argument("--id", default=None, help="카페 id (기본: 도메인에서 추정)")
    parser.add_argument("--name", default=None, help="카페 이름 (기본: 페이지 title)")
    parser.add_argument("--region", default="other", choices=[r.value for r in Region])
    parser.add_argument("--save-fixture", action="store_true", help="원문을 fixture 로 저장")
    args = parser.parse_args(argv)

    parsed = urllib.parse.urlsplit(args.url)
    if parsed.scheme != "https":
        print("주의: https 로 요청해야 한다. 허용 목록은 HTTPS 기준이다.", file=sys.stderr)
    base_url = f"{parsed.scheme}://{parsed.netloc}/"
    params = dict(urllib.parse.parse_qsl(parsed.query))
    cafe_id = args.id or re.sub(r"[^0-9a-z]+", "", parsed.netloc.split(".")[-2].lower())

    try:
        response, raw = fetch(args.url)
    except (urllib.error.URLError, OSError) as exc:
        print(f"가져오기 실패: {exc}", file=sys.stderr)
        return 1
    print(f"http={response.status_code} bytes={len(raw)} encoding={response.encoding}")
    if not response.ok:
        print("2xx 응답이 아니다. URL 을 확인하라.", file=sys.stderr)
        return 1

    soup = BeautifulSoup(response.text, "lxml")
    title = soup.select_one("title")
    name = args.name or (title.get_text(strip=True) if title else cafe_id)

    probe = Cafe(
        id=cafe_id, name=name, region=Region(args.region), base_url=base_url, adapter_id="probe"
    )
    print("\n기존 어댑터 검사:")
    adapter_id = probe_known_adapters(probe, response, date.today())

    guess: dict[str, str] = {}
    if adapter_id is None:
        adapter_id = DECLARATIVE_ID
        guess = guess_selectors(soup)
        print("\n맞는 어댑터가 없어 declarative 로 셀렉터를 추정했다:")
        for key, value in guess.items() or {"(없음)": ""}.items():
            print(f"  {key}: {value}")
        if not guess:
            print("  추정 실패. 브라우저 개발자도구로 셀렉터를 직접 확인해야 한다.")

    if args.save_fixture:
        out = FIXTURE_ROOT / adapter_id
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{cafe_id}-live.html").write_bytes(raw)
        print(f"\nfixture 저장: tests/fixtures/{adapter_id}/{cafe_id}-live.html")

    print("\n=== config/cafes.yaml 의 cafes: 아래에 붙여 넣기 ===\n")
    print(
        render_yaml(
            cafe_id=cafe_id,
            name=name,
            region=args.region,
            base_url=base_url,
            adapter_id=adapter_id,
            path=parsed.path or "/",
            params=params,
            guess=guess,
        )
    )
    print(f"\n붙여 넣은 뒤: python scripts/verify_live.py --cafe {cafe_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
