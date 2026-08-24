#!/usr/bin/env python3
"""텔레그램 봇으로 테스트 메시지 1건을 실제로 보낸다 (Stage 4 Gate 의 수동 확인 항목).

환경변수 TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID 가 필요하다. 둘 다 없으면
드라이런으로 동작하고 실제로는 아무것도 보내지 않는다.

chat_id 를 모르면: 봇에게 아무 메시지나 보낸 뒤
    https://api.telegram.org/bot<TOKEN>/getUpdates
를 열어 "chat":{"id": ...} 값을 읽으면 된다.

사용::

    export TELEGRAM_BOT_TOKEN="123456:AAA..."
    export TELEGRAM_CHAT_ID="123456789"
    python scripts/send_test_message.py
"""

from __future__ import annotations

import asyncio
import sys
from datetime import UTC, date, datetime, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import httpx

from escape_alert.config.loader import load_config
from escape_alert.domain.models import (
    CancellationEvent,
    Region,
    SlotKey,
    SlotStatus,
)
from escape_alert.notify.formatter import format_cancellation_message
from escape_alert.notify.telegram_client import DryRunTelegramClient, TelegramClient


async def main() -> int:
    config = load_config()
    telegram = config.telegram

    sample_cafe = next(iter(config.cafes), None)
    if sample_cafe is None:
        sample_cafe = config.cafes[0] if config.cafes else None
    if sample_cafe is None:
        from escape_alert.domain.models import Cafe

        sample_cafe = Cafe(
            id="sample",
            name="샘플카페",
            region=Region.OTHER,
            base_url="https://example.test/",
            adapter_id="revmake",
        )

    key = SlotKey(
        cafe_id=sample_cafe.id, theme_id="1:테스트 테마", date=date.today(), start_time=time(20, 0)
    )
    event = CancellationEvent(
        cafe_id=sample_cafe.id,
        slot_key=key,
        detected_at=datetime.now(UTC),
        previous_status=SlotStatus.SOLD_OUT,
    )
    text = format_cancellation_message(event, sample_cafe) + "\n\n(테스트 발송입니다)"

    if not telegram.configured:
        print("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID 가 없어 드라이런으로 동작합니다.")
        result = await DryRunTelegramClient().send_message("dry-run", text)
        print("--- 보낼 메시지 ---")
        print(text)
        print(f"\nresult: {result}")
        return 0

    async with httpx.AsyncClient(timeout=15) as http_client:
        client = TelegramClient(client=http_client, bot_token=telegram.bot_token)
        result = await client.send_message(telegram.chat_id, text)

    print(f"ok={result.ok} status={result.status_code} attempts={result.attempts}")
    if not result.ok:
        print(f"error: {result.error}")
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
