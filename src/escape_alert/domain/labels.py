"""사이트 문자열 → 도메인 값 변환 primitive.

세 사이트 모두 결국 "날짜 · 시각 · 상태 라벨"을 화면에서 읽는다.
표기만 제각각이므로 변환 규칙은 여기 한 곳에 모으고, 어댑터는 이 함수들을 재사용한다.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, time

from escape_alert.domain.models import SlotStatus

_WS = re.compile(r"\s+")

# 순서가 중요하다. "예약완료"는 "예약"을 포함하므로 SOLD_OUT 패턴을 먼저 본다.
_SOLD_OUT = re.compile(
    r"(예약\s*완료|예약\s*마감|마감|매진|불가|완료|모두\s*예약|soldout|sold\s*out|closed\s*out)",
    re.IGNORECASE,
)
_CLOSED = re.compile(
    r"(휴무|미운영|운영\s*종료|예약\s*종료|종료|준비\s*중|점검|오픈\s*예정|미오픈)",
    re.IGNORECASE,
)
# "잔여 0석"은 AVAILABLE 패턴("잔여")과 겹치지만 실제로는 매진이다.
# 이걸 놓치면 매진 슬롯이 매 주기마다 취소 알림으로 나간다.
_ZERO_REMAINING = re.compile(
    r"(?:잔여|남은|여석)\s*:?\s*0(?!\d)"
    r"|(?<!\d)0\s*(?:석|자리|명)(?!\d)",
    re.IGNORECASE,
)
_AVAILABLE = re.compile(
    r"(예약\s*가능|예약\s*하기|가능|잔여|남은|여석|여유|available|book|reserve"
    r"|^예약$|^○$|^ㅇ$|^o$)",
    re.IGNORECASE,
)

_DATE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?P<y>\d{4})\s*[-./]\s*(?P<m>\d{1,2})\s*[-./]\s*(?P<d>\d{1,2})"),
    re.compile(r"(?P<y>\d{4})\s*년\s*(?P<m>\d{1,2})\s*월\s*(?P<d>\d{1,2})\s*일"),
    re.compile(r"^(?P<y>\d{4})(?P<m>\d{2})(?P<d>\d{2})$"),
)
_DATE_NO_YEAR: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?P<m>\d{1,2})\s*월\s*(?P<d>\d{1,2})\s*일"),
    re.compile(r"^(?P<m>\d{1,2})\s*[-./]\s*(?P<d>\d{1,2})$"),
)

_TIME_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?P<h>\d{1,2})\s*:\s*(?P<mi>\d{2})"),
    re.compile(r"(?P<h>\d{1,2})\s*시\s*(?:(?P<mi>\d{1,2})\s*분)?"),
    re.compile(r"^(?P<h>\d{2})(?P<mi>\d{2})$"),
)
_MERIDIEM_PM = re.compile(r"(오후|pm|p\.m\.)", re.IGNORECASE)
_MERIDIEM_AM = re.compile(r"(오전|am|a\.m\.)", re.IGNORECASE)


def normalize(text: str) -> str:
    """전각/공백/제로폭 문자를 정리한 비교용 문자열."""
    cleaned = unicodedata.normalize("NFKC", text).replace("\u200b", "").replace("\xa0", " ")
    return _WS.sub(" ", cleaned).strip()


def map_status(label: str) -> SlotStatus:
    """화면 라벨을 슬롯 상태로 변환한다. 판단 불가면 UNKNOWN."""
    text = normalize(label)
    if not text:
        return SlotStatus.UNKNOWN
    if _ZERO_REMAINING.search(text) or _SOLD_OUT.search(text):
        return SlotStatus.SOLD_OUT
    if _CLOSED.search(text):
        return SlotStatus.CLOSED
    if _AVAILABLE.search(text):
        return SlotStatus.AVAILABLE
    return SlotStatus.UNKNOWN


def parse_date(text: str, *, reference: date | None = None) -> date | None:
    """날짜 문자열을 파싱한다.

    연도가 없는 표기("8월 23일", "08/23")는 ``reference`` 기준으로 연도를 보정한다.
    12월→1월처럼 해가 바뀌는 경우를 위해 6개월 이상 과거면 다음 해로 본다.
    """
    cleaned = normalize(text)
    if not cleaned:
        return None

    for pattern in _DATE_PATTERNS:
        m = pattern.search(cleaned)
        if m:
            return _safe_date(int(m.group("y")), int(m.group("m")), int(m.group("d")))

    base = reference or date.today()
    for pattern in _DATE_NO_YEAR:
        m = pattern.search(cleaned)
        if m:
            month, day = int(m.group("m")), int(m.group("d"))
            candidate = _safe_date(base.year, month, day)
            if candidate is None:
                return None
            if (base - candidate).days > 180:
                return _safe_date(base.year + 1, month, day)
            return candidate
    return None


def parse_time(text: str) -> time | None:
    """시각 문자열을 파싱한다. 오전/오후·AM/PM 표기를 반영한다."""
    cleaned = normalize(text)
    if not cleaned:
        return None

    for pattern in _TIME_PATTERNS:
        m = pattern.search(cleaned)
        if not m:
            continue
        hour = int(m.group("h"))
        minute = int(m.group("mi") or 0)
        if minute > 59:
            return None
        if _MERIDIEM_PM.search(cleaned) and hour < 12:
            hour += 12
        elif _MERIDIEM_AM.search(cleaned) and hour == 12:
            hour = 0
        # 방탈출은 자정 넘는 회차를 24시·25시로 적기도 한다.
        if 24 <= hour <= 29:
            hour -= 24
        if hour > 23:
            return None
        return time(hour=hour, minute=minute)
    return None


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None
