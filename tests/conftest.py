"""테스트 공통 fixture 로더.

Stage 1 테스트는 네트워크에 접속하지 않는다. 저장된 원문 바이트만 사용한다.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from escape_alert.adapters.encoding import decode_html
from escape_alert.domain.models import RawResponse
from escape_alert.store.database import init_db, make_engine, session_scope

FIXTURE_ROOT = Path(__file__).parent / "fixtures"


def fixture_bytes(site: str, name: str) -> bytes:
    path = FIXTURE_ROOT / site / f"{name}.html"
    if not path.exists():
        pytest.skip(f"fixture not captured yet: {path.relative_to(FIXTURE_ROOT.parent)}")
    return path.read_bytes()


def fixture_response(
    site: str,
    name: str,
    *,
    url: str = "https://example.test/reserve",
    status_code: int = 200,
    declared: str | None = None,
    label: str | None = None,
) -> RawResponse:
    """fixture 원문을 수집기가 만들어 줄 형태(RawResponse)로 감싼다.

    ``label`` 은 수집기가 ``RequestSpec.label`` 을 그대로 실어 주는 값이다.
    어떤 어댑터는 이 값으로만 응답이 어느 지점·테마의 것인지 알 수 있다.
    """
    raw = fixture_bytes(site, name)
    text, encoding = decode_html(raw, declared)
    return RawResponse(
        url=url,
        status_code=status_code,
        text=text,
        encoding=encoding,
        fetched_at=datetime(2026, 8, 23, 9, 0, tzinfo=UTC),
        label=name if label is None else label,
    )


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    """인메모리 SQLite 세션. `tests/store`, `tests/detect` 가 함께 쓴다."""
    engine = make_engine("sqlite+aiosqlite:///:memory:")
    await init_db(engine)
    async with session_scope(engine) as s:
        yield s
    await engine.dispose()
