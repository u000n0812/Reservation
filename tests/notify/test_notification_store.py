"""T6 — 발송 이력·중복 차단(프로세스 재시작 시나리오 포함)."""

from __future__ import annotations

from datetime import timedelta

from tests.notify.conftest import NOW, event

from escape_alert.notify.telegram_client import SendResult
from escape_alert.store.notification_store import NotificationStore


async def test_unsent_event_is_not_marked_sent(session) -> None:
    store = NotificationStore(session)
    assert await store.already_sent(event()) is False


async def test_successful_send_is_remembered(session) -> None:
    store = NotificationStore(session)
    e = event()
    await store.record(e, SendResult(ok=True, status_code=200), sent_at=NOW)
    assert await store.already_sent(e) is True


async def test_failed_send_allows_retry(session) -> None:
    store = NotificationStore(session)
    e = event()
    await store.record(e, SendResult(ok=False, error="boom"), sent_at=NOW)
    assert await store.already_sent(e) is False


async def test_dedup_is_reloadable_across_a_fresh_store_instance(session) -> None:
    # 프로세스가 재시작해도 DB 이력만으로 중복을 판정할 수 있어야 한다.
    e = event()
    await NotificationStore(session).record(e, SendResult(ok=True, status_code=200), sent_at=NOW)
    fresh_store = NotificationStore(session)
    assert await fresh_store.already_sent(e) is True


async def test_dedup_is_scoped_to_the_exact_event(session) -> None:
    store = NotificationStore(session)
    await store.record(event(), SendResult(ok=True, status_code=200), sent_at=NOW)

    assert await store.already_sent(event(theme_id="2:다른방")) is False
    assert await store.already_sent(event(day=NOW.date() + timedelta(days=1))) is False
    assert await store.already_sent(event(hour=13)) is False


async def test_same_slot_detected_again_later_is_a_different_event(session) -> None:
    # 쿨다운이 지나 같은 슬롯이 다시 취소로 감지되면, 그건 새 이벤트고 발송해야 한다.
    store = NotificationStore(session)
    first = event(detected_at=NOW)
    second = event(detected_at=NOW + timedelta(hours=1))
    await store.record(first, SendResult(ok=True, status_code=200), sent_at=NOW)
    assert await store.already_sent(second) is False
