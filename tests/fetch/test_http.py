"""The polite HTTP client: robots.txt, rate limits, Retry-After, blocks recorded and never worked around."""

from __future__ import annotations

import itertools
from collections.abc import Callable
from datetime import UTC, datetime

import httpx
import pytest

from kglab.fetch.http import (
    USER_AGENT,
    FetchBlockedError,
    FetchError,
    NotFoundError,
    PoliteClient,
    _retry_after_seconds,
)


class FakeClock:
    """Deterministic monotonic clock; sleep() advances it."""

    def __init__(self) -> None:
        self.t = 1000.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds


Handler = Callable[[httpx.Request], httpx.Response]


def make_client(handler: Handler, clock: FakeClock, **kwargs: float) -> PoliteClient:
    return PoliteClient(
        transport=httpx.MockTransport(handler),
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        **kwargs,  # type: ignore[arg-type]
    )


def robots(body: str | None, status: int = 200) -> Handler:
    """A site whose robots.txt is `body` (or `status`), and whose other paths return 200 'ok'."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(status, text=body or "")
        return httpx.Response(200, content=b"ok", headers={"content-type": "text/plain"})

    return handler


def test_sends_honest_user_agent_and_returns_checksummed_body() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["user-agent"])
        return robots(None, 404)(request)

    clock = FakeClock()
    response = make_client(handler, clock).get("https://example.org/data.json")
    assert response.status == 200
    assert response.body == b"ok"
    assert response.sha256 == "2689367b205c16ce32ed4200942b8b8b1e262dfc70d9bc9fbc77c49699a4f1df"
    assert set(seen) == {USER_AGENT}
    assert "Mozilla" not in USER_AGENT


def test_robots_disallow_blocks_without_requesting_the_resource() -> None:
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.path)
        return robots("User-agent: *\nDisallow: /private/\n")(request)

    client = make_client(handler, FakeClock())
    with pytest.raises(FetchBlockedError, match=r"robots\.txt"):
        client.get("https://example.org/private/x")
    assert requested == ["/robots.txt"]
    assert client.blocks[0].reason.startswith("robots.txt")
    client.get("https://example.org/public/x")  # other paths stay allowed


@pytest.mark.parametrize("status", [401, 403])
def test_robots_txt_behind_access_control_is_treated_as_disallow_all(status: int) -> None:
    """Stricter than RFC 9309 (which allows on 4xx): an access-controlled robots.txt is a block (D-005)."""
    client = make_client(robots(None, status), FakeClock())
    with pytest.raises(FetchBlockedError):
        client.get("https://example.org/data")


def test_robots_txt_server_error_is_treated_as_disallow_all() -> None:
    """RFC 9309 §2.3.1.4: an unreachable robots.txt means complete disallow."""
    client = make_client(robots(None, 503), FakeClock())
    with pytest.raises(FetchBlockedError):
        client.get("https://example.org/data")


def test_missing_robots_txt_allows_everything() -> None:
    assert make_client(robots(None, 404), FakeClock()).get("https://example.org/x").status == 200


@pytest.mark.parametrize("status", [401, 403, 451])
def test_access_controlled_resource_is_a_block_and_is_never_retried(status: int) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        calls.append(request.url.path)
        return httpx.Response(status)

    client = make_client(handler, FakeClock())
    with pytest.raises(FetchBlockedError):
        client.get("https://example.org/x")
    assert calls == ["/x"]
    assert client.blocks[0].status == status


def test_not_found_is_distinct_from_a_block() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    client = make_client(handler, FakeClock())
    with pytest.raises(NotFoundError):
        client.get("https://example.org/x")
    assert client.blocks == []


def test_requests_to_one_host_are_spaced_by_the_minimum_interval() -> None:
    clock = FakeClock()
    client = make_client(robots(None, 404), clock, min_interval=1.0)
    starts: list[float] = []
    original = client._send

    def spy(url: str, params: dict[str, str] | None) -> httpx.Response:
        starts.append(clock.t)
        return original(url, params)

    client._send = spy  # type: ignore[method-assign]
    for _ in range(3):
        client.get("https://example.org/x")
    gaps = [b - a for a, b in itertools.pairwise(starts)]
    assert all(g >= 1.0 for g in gaps)


def test_crawl_delay_raises_the_interval() -> None:
    clock = FakeClock()
    client = make_client(robots("User-agent: *\nCrawl-delay: 5\n"), clock, min_interval=1.0)
    client.get("https://example.org/a")
    t0 = clock.t
    client.get("https://example.org/b")
    assert clock.t - t0 >= 5.0


def test_retry_after_is_honoured_then_succeeds() -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        attempts["n"] += 1
        if attempts["n"] == 1:
            return httpx.Response(429, headers={"retry-after": "7"})
        return httpx.Response(200, content=b"ok")

    clock = FakeClock()
    assert make_client(handler, clock).get("https://example.org/x").body == b"ok"
    assert 7.0 in clock.sleeps


@pytest.mark.parametrize("wait", ["121", "100000"])
def test_retry_after_beyond_the_cap_gives_up_rather_than_hammering(wait: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(429, headers={"retry-after": wait})

    clock = FakeClock()
    client = make_client(handler, clock, max_retry_after=120.0)
    with pytest.raises(FetchBlockedError, match=r"Retry-After \d+s exceeds the 120s cap"):
        client.get("https://example.org/x")
    assert float(wait) not in clock.sleeps


def test_retry_after_exactly_at_the_cap_is_honoured() -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        attempts["n"] += 1
        if attempts["n"] == 1:
            return httpx.Response(429, headers={"retry-after": "120"})
        return httpx.Response(200)

    clock = FakeClock()
    make_client(handler, clock, max_retry_after=120.0).get("https://example.org/x")
    assert 120.0 in clock.sleeps


def test_server_errors_are_retried_a_bounded_number_of_times() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        calls["n"] += 1
        return httpx.Response(502)

    client = make_client(handler, FakeClock(), max_retries=3)
    with pytest.raises(FetchError):
        client.get("https://example.org/x")
    assert calls["n"] == 4  # first try + 3 retries


def test_redirect_to_another_host_is_checked_against_that_hosts_robots() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "a.example.org":
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            return httpx.Response(301, headers={"location": "https://b.example.org/secret/x"})
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /secret/\n")
        return httpx.Response(200, content=b"should not be fetched")

    client = make_client(handler, FakeClock())
    with pytest.raises(FetchBlockedError, match=r"robots\.txt"):
        client.get("https://a.example.org/x")


# --------------------------------------------------------------------------------------------- edge cases


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        (None, None),
        ("30", 30.0),
        (" 7 ", 7.0),
        ("Wed, 14 Dec 2026 10:01:00 GMT", 60.0),
        ("Wed, 14 Dec 2026 09:59:00 GMT", 0.0),
        ("soon", None),
    ],
)
def test_retry_after_parses_seconds_and_http_dates(header: str | None, expected: float | None) -> None:
    now = datetime(2026, 12, 14, 10, 0, 0, tzinfo=UTC)
    assert _retry_after_seconds(header, now) == expected


def test_rate_limit_without_retry_after_backs_off_then_gives_up() -> None:
    clock = FakeClock()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(429)

    client = make_client(handler, clock, max_retries=2)
    with pytest.raises(FetchBlockedError, match="rate limited after retries"):
        client.get("https://example.org/x")
    assert [s for s in clock.sleeps if s >= 2.0] == [2.0, 4.0]


def test_redirect_loop_is_an_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(302, headers={"location": "/loop"})

    with pytest.raises(FetchError, match="too many redirects"):
        make_client(handler, FakeClock()).get("https://example.org/start")


def test_network_errors_surface_as_fetch_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(FetchError, match="network error"):
        make_client(handler, FakeClock()).get("https://example.org/x")


def test_close_closes_the_connection_pool() -> None:
    client = make_client(lambda _r: httpx.Response(404), FakeClock())
    client.close()
    assert client._client.is_closed


@pytest.mark.parametrize(
    ("status", "headers"),
    [(400, {}), (405, {}), (408, {}), (409, {}), (422, {}), (204, {}), (206, {}), (302, {}), (304, {})],
)
def test_any_other_final_status_than_200_is_an_error_never_a_body(
    status: int, headers: dict[str, str]
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(status, content=b"<html>Bad Request: maintenance</html>", headers=headers)

    client = make_client(handler, FakeClock())
    with pytest.raises(FetchError, match=f"unexpected HTTP {status}") as caught:
        client.get("https://example.org/x")
    assert not isinstance(caught.value, (FetchBlockedError, NotFoundError))
    assert client.blocks == []
