"""T6/T7/T8 — 다건 발송, 부분 실패, 중복 차단 통합."""

from __future__ import annotations

from tests.notify.conftest import CAFE, event

from escape_alert.notify.dispatcher import Dispatcher
from escape_alert.notify.telegram_client import SendResult
from escape_alert.store.notification_store import NotificationStore


class RecordingClient:
    def __init__(self, results: list[SendResult] | None = None) -> None:
        self.calls: list[tuple[str, str]] = []
        self._results = results

    async def send_message(self, chat_id: str, text: str) -> SendResult:
        self.calls.append((chat_id, text))
        if self._results:
            return self._results[len(self.calls) - 1]
        return SendResult(ok=True, status_code=200)


def make_dispatcher(client: RecordingClient, session) -> Dispatcher:
    return Dispatcher(
        client=client, store=NotificationStore(session), chat_id="42", cafes={CAFE.id: CAFE}
    )


async def test_single_event_is_sent(session) -> None:
    client = RecordingClient()
    outcomes = await make_dispatcher(client, session).dispatch([event()])
    assert len(client.calls) == 1
    assert outcomes[0].sent is True
    assert client.calls[0][0] == "42"


async def test_multiple_events_are_all_sent(session) -> None:
    client = RecordingClient()
    events = [event(theme_id=f"1:방{i}") for i in range(3)]
    outcomes = await make_dispatcher(client, session).dispatch(events)
    assert len(client.calls) == 3
    assert all(o.sent for o in outcomes)


async def test_one_failure_does_not_stop_the_rest(session) -> None:
    client = RecordingClient(
        [
            SendResult(ok=True, status_code=200),
            SendResult(ok=False, error="boom"),
            SendResult(ok=True, status_code=200),
        ]
    )
    events = [event(theme_id=f"1:방{i}") for i in range(3)]
    outcomes = await make_dispatcher(client, session).dispatch(events)
    assert len(client.calls) == 3, "하나 실패해도 나머지는 계속 시도해야 한다"
    assert [o.sent for o in outcomes] == [True, False, True]


async def test_already_sent_event_is_skipped_without_calling_the_client(session) -> None:
    client = RecordingClient()
    dispatcher = make_dispatcher(client, session)
    e = event()

    await dispatcher.dispatch([e])
    outcomes = await dispatcher.dispatch([e])

    assert len(client.calls) == 1, "중복 이벤트는 재발송하면 안 된다"
    assert outcomes[0].skipped_duplicate is True
    assert outcomes[0].sent is False


async def test_failed_event_is_retried_on_the_next_dispatch(session) -> None:
    client = RecordingClient(
        [SendResult(ok=False, error="boom"), SendResult(ok=True, status_code=200)]
    )
    dispatcher = make_dispatcher(client, session)
    e = event()

    first = await dispatcher.dispatch([e])
    second = await dispatcher.dispatch([e])

    assert first[0].sent is False
    assert second[0].sent is True
    assert len(client.calls) == 2


async def test_unknown_cafe_is_reported_without_crashing(session) -> None:
    client = RecordingClient()
    dispatcher = Dispatcher(client=client, store=NotificationStore(session), chat_id="42", cafes={})

    outcomes = await dispatcher.dispatch([event()])

    assert outcomes[0].sent is False
    assert "unknown cafe" in outcomes[0].error
    assert client.calls == []


async def test_empty_event_list_sends_nothing(session) -> None:
    client = RecordingClient()
    outcomes = await make_dispatcher(client, session).dispatch([])
    assert outcomes == []
    assert client.calls == []
