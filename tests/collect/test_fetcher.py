"""T1/T2/T3 — HTTP 수집기: 정상 수집 · 재시도 · 인코딩."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
import respx
from tests.collect.conftest import FakeClock

from escape_alert.adapters.base import RequestSpec
from escape_alert.collect.fetcher import BrowserFetcher, HttpFetcher
from escape_alert.collect.politeness import HostThrottle, RobotsPolicy
from escape_alert.domain.models import RawResponse

NOW = datetime(2026, 8, 26, 9, 0, tzinfo=UTC)
ROBOTS_ALLOW = "User-agent: *\nDisallow:\n"


def make_fetcher(**kwargs: object) -> tuple[HttpFetcher, FakeClock]:
    clock = FakeClock()
    fetcher = HttpFetcher(
        client=httpx.AsyncClient(),
        throttle=HostThrottle(min_interval=0.0, clock=clock.time, sleeper=clock.sleep, jitter=0.0),
        robots=RobotsPolicy(user_agent="escape-alert", clock=clock.time),
        sleeper=clock.sleep,
        now=lambda: NOW,
        **kwargs,  # type: ignore[arg-type]
    )
    return fetcher, clock


SPEC = RequestSpec(url="https://a.test/reserve", params=(("date", "2026-08-26"),), label="1")


@respx.mock
async def test_successful_fetch_returns_a_raw_response() -> None:
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    respx.get("https://a.test/reserve").respond(200, html="<p>예약가능</p>")
    fetcher, _ = make_fetcher()

    response = await fetcher.fetch(SPEC)

    assert response.ok
    assert response.status_code == 200
    assert "예약가능" in response.text
    assert response.label == "1", "라벨은 파서가 지점을 알아내는 유일한 단서다"
    assert response.fetched_at == NOW


@respx.mock
async def test_query_parameters_are_sent() -> None:
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    route = respx.get("https://a.test/reserve", params={"date": "2026-08-26"}).respond(200)
    fetcher, _ = make_fetcher()
    await fetcher.fetch(SPEC)
    assert route.called


@respx.mock
async def test_user_agent_is_sent() -> None:
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    route = respx.get("https://a.test/reserve").respond(200)
    fetcher, _ = make_fetcher(user_agent="escape-alert/test")
    await fetcher.fetch(SPEC)
    assert route.calls.last.request.headers["user-agent"] == "escape-alert/test"


@respx.mock
async def test_euc_kr_body_is_decoded() -> None:
    body = (
        '<html><head><meta http-equiv="Content-Type" content="text/html; charset=euc-kr">'
        "</head><body><h3>지하 실험실</h3></body></html>"
    ).encode("cp949")
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    respx.get("https://a.test/reserve").respond(200, content=body)
    fetcher, _ = make_fetcher()

    response = await fetcher.fetch(SPEC)

    assert response.encoding == "cp949"
    assert "지하 실험실" in response.text


@respx.mock
async def test_network_error_becomes_a_failed_response_not_an_exception() -> None:
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    respx.get("https://a.test/reserve").mock(side_effect=httpx.ConnectError("boom"))
    fetcher, _ = make_fetcher(max_attempts=2)

    response = await fetcher.fetch(SPEC)

    assert response.ok is False
    assert response.status_code == 0
    assert "ConnectError" in response.text


@respx.mock
async def test_timeout_is_retried_then_reported() -> None:
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    route = respx.get("https://a.test/reserve").mock(side_effect=httpx.ReadTimeout("slow"))
    fetcher, clock = make_fetcher(max_attempts=3)

    response = await fetcher.fetch(SPEC)

    assert route.call_count == 3
    assert response.status_code == 0
    assert clock.total_slept > 0, "재시도 사이에는 백오프가 있어야 한다"


@respx.mock
async def test_transient_error_recovers_on_retry() -> None:
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    respx.get("https://a.test/reserve").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, html="<p>ok</p>")]
    )
    fetcher, _ = make_fetcher(max_attempts=3)

    response = await fetcher.fetch(SPEC)

    assert response.status_code == 200


@respx.mock
@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
async def test_retryable_statuses_are_retried(status: int) -> None:
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    route = respx.get("https://a.test/reserve").respond(status)
    fetcher, _ = make_fetcher(max_attempts=3)

    response = await fetcher.fetch(SPEC)

    assert route.call_count == 3
    assert response.status_code == status


@respx.mock
@pytest.mark.parametrize("status", [400, 403, 404, 410])
async def test_client_errors_are_not_retried(status: int) -> None:
    # 404 를 세 번 더 부른다고 200 이 되지 않는다. 상대 서버만 괴롭힌다.
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    route = respx.get("https://a.test/reserve").respond(status)
    fetcher, _ = make_fetcher(max_attempts=3)

    response = await fetcher.fetch(SPEC)

    assert route.call_count == 1
    assert response.status_code == status
    assert response.ok is False


@respx.mock
async def test_backoff_grows_between_attempts() -> None:
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    respx.get("https://a.test/reserve").respond(503)
    fetcher, clock = make_fetcher(max_attempts=3, backoff_base=1.0)

    await fetcher.fetch(SPEC)

    assert len(clock.slept) == 2
    assert clock.slept[1] > clock.slept[0]


@respx.mock
async def test_robots_disallow_skips_the_request_entirely() -> None:
    respx.get("https://a.test/robots.txt").respond(200, text="User-agent: *\nDisallow: /reserve\n")
    route = respx.get("https://a.test/reserve").respond(200)
    fetcher, _ = make_fetcher()

    response = await fetcher.fetch(SPEC)

    assert route.called is False, "금지된 경로는 요청조차 하면 안 된다"
    assert response.ok is False
    assert "robots.txt" in response.text


@respx.mock
async def test_robots_is_fetched_once_per_host() -> None:
    robots = respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    respx.get("https://a.test/reserve").respond(200)
    fetcher, _ = make_fetcher()

    await fetcher.fetch(SPEC)
    await fetcher.fetch(SPEC)

    assert robots.call_count == 1


@respx.mock
async def test_unreachable_robots_does_not_block_collection() -> None:
    respx.get("https://a.test/robots.txt").mock(side_effect=httpx.ConnectError("no"))
    respx.get("https://a.test/reserve").respond(200, html="<p>ok</p>")
    fetcher, _ = make_fetcher()

    assert (await fetcher.fetch(SPEC)).status_code == 200


@respx.mock
async def test_fetch_all_preserves_order_and_labels() -> None:
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    respx.get("https://a.test/reserve").respond(200)
    fetcher, _ = make_fetcher()

    specs = [SPEC.model_copy(update={"label": str(i)}) for i in range(3)]
    responses = await fetcher.fetch_all(specs)

    assert [r.label for r in responses] == ["0", "1", "2"]


async def test_requires_js_without_a_browser_fetcher_fails_clearly() -> None:
    fetcher, _ = make_fetcher()
    response = await fetcher.fetch(SPEC.model_copy(update={"requires_js": True}))
    assert response.ok is False
    assert "browser fetcher" in response.text


async def test_requires_js_is_delegated_to_the_browser_fetcher() -> None:
    class Fake(BrowserFetcher):
        async def fetch(self, spec: RequestSpec) -> RawResponse:
            return RawResponse(
                url=spec.url,
                status_code=200,
                text="<p>rendered</p>",
                fetched_at=NOW,
                label=spec.label,
            )

    fetcher, _ = make_fetcher(browser_fetcher=Fake())
    response = await fetcher.fetch(SPEC.model_copy(update={"requires_js": True}))
    assert response.status_code == 200
    assert "rendered" in response.text


async def test_browser_fetcher_failure_becomes_a_value() -> None:
    class Broken(BrowserFetcher):
        async def fetch(self, spec: RequestSpec) -> RawResponse:
            raise RuntimeError("chromium died")

    fetcher, _ = make_fetcher(browser_fetcher=Broken())
    response = await fetcher.fetch(SPEC.model_copy(update={"requires_js": True}))
    assert response.ok is False
    assert "chromium died" in response.text


def test_invalid_max_attempts_is_rejected() -> None:
    with pytest.raises(ValueError):
        make_fetcher(max_attempts=0)


@respx.mock
async def test_request_without_params_keeps_the_bare_url() -> None:
    respx.get("https://a.test/robots.txt").respond(200, text=ROBOTS_ALLOW)
    respx.get("https://a.test/plain").respond(404)
    fetcher, _ = make_fetcher()

    response = await fetcher.fetch(RequestSpec(url="https://a.test/plain", label="x"))

    assert response.url == "https://a.test/plain"
    assert response.ok is False
