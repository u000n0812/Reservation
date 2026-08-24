"""T2/T3/T4/T5 — 텔레그램 클라이언트: 발송 · 429 · 5xx · 4xx."""

from __future__ import annotations

import httpx
import pytest
import respx

from escape_alert.notify.telegram_client import DryRunTelegramClient, TelegramClient

BOT_TOKEN = "123:abc"
URL = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"


class FakeSleeper:
    def __init__(self) -> None:
        self.slept: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.slept.append(seconds)


def make_client(**kwargs: object) -> tuple[TelegramClient, FakeSleeper]:
    sleeper = FakeSleeper()
    client = TelegramClient(
        client=httpx.AsyncClient(),
        bot_token=BOT_TOKEN,
        sleeper=sleeper,
        **kwargs,  # type: ignore[arg-type]
    )
    return client, sleeper


@respx.mock
async def test_successful_send() -> None:
    route = respx.post(URL).respond(200, json={"ok": True})
    client, _ = make_client()

    result = await client.send_message("42", "hello")

    assert result.ok is True
    assert result.attempts == 1
    body = route.calls.last.request.content
    assert b'"chat_id":"42"' in body
    assert b'"text":"hello"' in body


@respx.mock
async def test_rate_limit_waits_the_retry_after_value_then_succeeds() -> None:
    route = respx.post(URL).mock(
        side_effect=[
            httpx.Response(429, json={"parameters": {"retry_after": 3}}),
            httpx.Response(200, json={"ok": True}),
        ]
    )
    client, sleeper = make_client(max_attempts=3)

    result = await client.send_message("42", "hi")

    assert result.ok is True
    assert route.call_count == 2
    assert sleeper.slept == [3.0]


@respx.mock
async def test_rate_limit_exhausting_attempts_fails() -> None:
    respx.post(URL).respond(429, json={"parameters": {"retry_after": 1}})
    client, _ = make_client(max_attempts=2)

    result = await client.send_message("42", "hi")

    assert result.ok is False
    assert "429" in result.error or "rate limited" in result.error


@respx.mock
async def test_server_error_is_retried_then_recovers() -> None:
    respx.post(URL).mock(side_effect=[httpx.Response(500), httpx.Response(200, json={"ok": True})])
    client, sleeper = make_client(max_attempts=3)

    result = await client.send_message("42", "hi")

    assert result.ok is True
    assert sleeper.slept, "5xx 사이에는 백오프가 있어야 한다"


@respx.mock
async def test_network_error_is_retried_then_reported() -> None:
    route = respx.post(URL).mock(side_effect=httpx.ConnectError("boom"))
    client, _ = make_client(max_attempts=2)

    result = await client.send_message("42", "hi")

    assert route.call_count == 2
    assert result.ok is False
    assert "ConnectError" in result.error


@respx.mock
@pytest.mark.parametrize("status", [400, 401, 403, 404])
async def test_client_errors_are_not_retried(status: int) -> None:
    route = respx.post(URL).respond(status, json={"description": "bad request"})
    client, _ = make_client(max_attempts=3)

    result = await client.send_message("42", "hi")

    assert route.call_count == 1
    assert result.ok is False
    assert str(status) in result.error


@respx.mock
async def test_wrong_chat_id_fails_with_a_readable_error() -> None:
    respx.post(URL).respond(400, json={"ok": False, "description": "Bad Request: chat not found"})
    client, _ = make_client()

    result = await client.send_message("nope", "hi")

    assert result.ok is False
    assert "chat not found" in result.error


def test_invalid_max_attempts_is_rejected() -> None:
    with pytest.raises(ValueError):
        TelegramClient(client=httpx.AsyncClient(), bot_token=BOT_TOKEN, max_attempts=0)


async def test_dry_run_client_never_hits_the_network_and_records_messages() -> None:
    client = DryRunTelegramClient()
    result = await client.send_message("42", "hello")
    assert result.ok is True
    assert client.sent == [("42", "hello")]


@respx.mock
async def test_retry_after_falls_back_to_header_when_body_has_none() -> None:
    from escape_alert.notify.telegram_client import _retry_after_seconds

    response = httpx.Response(429, headers={"Retry-After": "7"}, json={})
    assert _retry_after_seconds(response) == 7.0


def test_retry_after_defaults_to_one_second_with_no_signal() -> None:
    from escape_alert.notify.telegram_client import _retry_after_seconds

    response = httpx.Response(429, content=b"not json")
    assert _retry_after_seconds(response) == 1.0


def test_error_detail_falls_back_to_bare_status_when_body_has_no_description() -> None:
    from escape_alert.notify.telegram_client import _error_detail

    assert _error_detail(httpx.Response(400, content=b"not json")) == "http 400"
    assert _error_detail(httpx.Response(403, json={})) == "http 403"
