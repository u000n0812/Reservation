"""HTTP 수집기.

**실패를 예외로 올리지 않는다.** 네트워크 오류도 ``RawResponse(status_code=0)`` 으로
돌려준다. 수집 실패가 예외로 터지면 Stage 3 의 diff 가드가 동작할 기회조차 없다.
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime

import httpx

from escape_alert.adapters.base import RequestSpec
from escape_alert.adapters.encoding import decode_html
from escape_alert.collect.politeness import HostThrottle, RobotsPolicy, host_of
from escape_alert.domain.models import RawResponse

Sleeper = Callable[[float], Awaitable[None]]
NowFn = Callable[[], datetime]

#: 다시 시도할 만한 상태 코드. 나머지 4xx 는 재시도해도 그대로다.
_RETRY_STATUSES = frozenset({408, 425, 429, 500, 502, 503, 504})


class BrowserFetcher:
    """JS 렌더링이 필요한 요청을 처리하는 자리(seam).

    현재 대상 카페 중 필요한 곳이 없어 구현체를 넣지 않았다.
    JS 가 필요한 카페를 추가할 때 이 인터페이스로 Playwright 구현을 끼운다.
    """

    async def fetch(self, spec: RequestSpec) -> RawResponse:  # pragma: no cover - 인터페이스
        raise NotImplementedError


@dataclass
class HttpFetcher:
    client: httpx.AsyncClient
    throttle: HostThrottle
    robots: RobotsPolicy
    user_agent: str = "escape-alert/0.1"
    max_attempts: int = 3
    backoff_base: float = 0.5
    backoff_cap: float = 8.0
    sleeper: Sleeper = asyncio.sleep
    now: NowFn = lambda: datetime.now(UTC)
    browser_fetcher: BrowserFetcher | None = None
    attempts_made: list[str] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")

    async def fetch_all(self, specs: Sequence[RequestSpec]) -> list[RawResponse]:
        results: list[RawResponse] = []
        for spec in specs:
            results.append(await self.fetch(spec))
        return results

    async def fetch(self, spec: RequestSpec) -> RawResponse:
        if spec.requires_js:
            if self.browser_fetcher is None:
                return self._failure(
                    spec, "requires_js is set but no browser fetcher is configured"
                )
            try:
                return await self.browser_fetcher.fetch(spec)
            except Exception as exc:  # 브라우저 실패도 값으로 돌려준다
                return self._failure(spec, f"browser fetch failed: {type(exc).__name__}: {exc}")

        url = self._absolute_url(spec)
        await self._ensure_robots(url)
        if not self.robots.allows(url):
            return self._failure(spec, f"blocked by robots.txt: {url}")

        host = host_of(url)
        last_error = ""
        for attempt in range(1, self.max_attempts + 1):
            await self.throttle.wait(host)
            async with self.throttle.semaphore(host):
                self.attempts_made.append(url)
                try:
                    response = await self.client.request(
                        spec.method,
                        spec.url,
                        params=spec.params_dict() or None,
                        data=dict(spec.data) or None,
                        headers={"User-Agent": self.user_agent, **dict(spec.headers)},
                    )
                except httpx.HTTPError as exc:
                    last_error = f"{type(exc).__name__}: {exc}"
                    if attempt == self.max_attempts:
                        break
                    await self._backoff(attempt)
                    continue

            if response.status_code in _RETRY_STATUSES and attempt < self.max_attempts:
                last_error = f"http {response.status_code}"
                await self._backoff(attempt)
                continue
            return self._to_raw_response(spec, response)

        return self._failure(spec, last_error or "request failed")

    async def _backoff(self, attempt: int) -> None:
        delay = min(self.backoff_cap, self.backoff_base * (2 ** (attempt - 1)))
        await self.sleeper(delay + random.uniform(0, self.backoff_base))

    async def _ensure_robots(self, url: str) -> None:
        host = host_of(url)
        if self.robots.is_cached(host):
            return
        robots_url = f"{url.split('://', 1)[0]}://{host}/robots.txt"
        try:
            response = await self.client.get(robots_url, headers={"User-Agent": self.user_agent})
        except httpx.HTTPError:
            self.robots.remember(host, None, 0)
            return
        text, _ = decode_html(response.content, response.charset_encoding)
        self.robots.remember(host, text, response.status_code)

    def _to_raw_response(self, spec: RequestSpec, response: httpx.Response) -> RawResponse:
        text, encoding = decode_html(response.content, response.charset_encoding)
        return RawResponse(
            url=str(response.url),
            status_code=response.status_code,
            text=text,
            encoding=encoding,
            fetched_at=self.now(),
            label=spec.label,
        )

    def _failure(self, spec: RequestSpec, error: str) -> RawResponse:
        return RawResponse(
            url=self._absolute_url(spec),
            status_code=0,
            text=error,
            encoding="utf-8",
            fetched_at=self.now(),
            label=spec.label,
        )

    def _absolute_url(self, spec: RequestSpec) -> str:
        params = spec.params_dict()
        if not params:
            return spec.url
        return str(httpx.URL(spec.url, params=params))
