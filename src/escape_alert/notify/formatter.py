"""취소 이벤트 -> 텔레그램 메시지 텍스트.

`SlotKey.theme_id` 는 파서가 "{지점}:{테마명-공백을-하이픈으로}" 형태로 만든
슬러그다(도메인 모델에 표시용 테마명 필드가 따로 없다). 여기서 지점 접두어를
떼고 하이픈을 공백으로 되돌려 사람이 읽을 이름으로 되돌린다. 완벽하진 않지만
Stage 1 의 데이터 계약을 다시 여는 것보다 낫다.
"""

from __future__ import annotations

from escape_alert.domain.models import Cafe, CancellationEvent

_WEEKDAYS_KO = ("월", "화", "수", "목", "금", "토", "일")


def theme_display_name(theme_id: str) -> str:
    _, _, name = theme_id.partition(":")
    name = name or theme_id
    return name.replace("-", " ").strip()


def format_cancellation_message(event: CancellationEvent, cafe: Cafe) -> str:
    key = event.slot_key
    weekday = _WEEKDAYS_KO[key.date.weekday()]
    theme = theme_display_name(key.theme_id)

    lines = [
        "🎉 예약 취소 감지",
        "",
        f"카페: {cafe.name}",
        f"테마: {theme}",
        f"일시: {key.date.isoformat()}({weekday}) {key.start_time.strftime('%H:%M')}",
    ]
    if event.booking_url is not None:
        lines.append(f"예약: {event.booking_url}")
    return "\n".join(lines)
