"""텔레그램 Bot API 클라이언트.

`sendMessage` 만 httpx 로 직접 부른다. python-telegram-bot 같은 전용 라이브러리
대신인 이유는 두 가지다: 이 코드베이스는 이미 httpx 기반이라 새 HTTP 스택을
늘리지 않고, `respx` 로 목을 만드는 방식도 Stage 2 의 수집기 테스트와 동일해서
테스트 패턴이 하나로 유지된다.

**실패를 예외로 올리지 않는다.** Stage 2 의 수집기와 같은 원칙이다 — 발송
실패가 예외로 터지면 다건 발송 중 하나가 죽었을 때 나머지를 시도할 기회가
없어진다.
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

Sleeper = Callable[[float], Awaitable[None]]

_API_ROOT = "https://api.telegram.org"


@dataclass(frozen=True)
class SendResult:
    ok: bool
    status_code: int = 0
    error: str = ""
    attempts: int = 0


@dataclass
class TelegramClient:
    client: httpx.AsyncClient
    bot_token: str
    max_attempts: int = 3
    backoff_base: float = 0.5
    backoff_cap: float = 8.0
    sleeper: Sleeper = asyncio.sleep

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")

    async def send_message(self, chat_id: str, text: str) -> SendResult:
        url = f"{_API_ROOT}/bot{self.bot_token}/sendMessage"
        last_error = ""

        for attempt in range(1, self.max_attempts + 1):
            try:
                response = await self.client.post(
                    url, json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
                )
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt == self.max_attempts:
                    break
                await self._backoff(attempt)
                continue

            if response.status_code == 200:
                return SendResult(ok=True, status_code=200, attempts=attempt)

            if response.status_code == 429:
                if attempt == self.max_attempts:
                    last_error = "rate limited (429), attempts exhausted"
                    break
                retry_after = _retry_after_seconds(response)
                await self.sleeper(retry_after)
                continue

            if response.status_code >= 500 and attempt < self.max_attempts:
                last_error = f"http {response.status_code}"
                await self._backoff(attempt)
                continue

            # 4xx(429 제외)는 재시도해도 결과가 같다. 즉시 실패로 기록한다.
            return SendResult(
                ok=False,
                status_code=response.status_code,
                error=_error_detail(response),
                attempts=attempt,
            )

        return SendResult(ok=False, error=last_error or "send failed", attempts=self.max_attempts)

    async def _backoff(self, attempt: int) -> None:
        delay = min(self.backoff_cap, self.backoff_base * (2 ** (attempt - 1)))
        await self.sleeper(delay + random.uniform(0, self.backoff_base))


def _retry_after_seconds(response: httpx.Response) -> float:
    try:
        body = response.json()
        value = body.get("parameters", {}).get("retry_after")
        if value is not None:
            return float(value)
    except ValueError:
        pass
    header = response.headers.get("Retry-After")
    return float(header) if header else 1.0


def _error_detail(response: httpx.Response) -> str:
    try:
        body = response.json()
        description = body.get("description")
        if description:
            return f"http {response.status_code}: {description}"
    except ValueError:
        pass
    return f"http {response.status_code}"


class DryRunTelegramClient:
    """실제 발송 대신 메시지를 기록만 한다. 토큰이 없거나 드라이런 설정일 때 쓴다."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def send_message(self, chat_id: str, text: str) -> SendResult:
        self.sent.append((chat_id, text))
        return SendResult(ok=True, status_code=0, attempts=1)
