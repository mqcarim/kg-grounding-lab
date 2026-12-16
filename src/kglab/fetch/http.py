"""A polite, honest HTTP client for public data sources.

Rules (DATA_SOURCES.md §3, decision D-005), all enforced here and tested:

- An honest, generic User-Agent; never a browser string.
- robots.txt is read for every host before the first request to it. ``Disallow`` and ``Crawl-delay``
  are honoured.
  An unreachable robots.txt (5xx) means complete disallow (RFC 9309 §2.3.1.4). A robots.txt behind access
  control (401/403) is also treated as disallow-all, which is stricter than RFC 9309.
- Requests to one host are spaced by at least ``min_interval`` seconds (default 1 s).
- 401, 403 and 451 are blocks: recorded, raised, and never retried or worked around.
- 429 and 503 honour ``Retry-After`` up to a cap. Beyond the cap the source counts as blocked for this run.
- Other 5xx responses get a bounded number of retries with backoff.
- Redirects are followed by hand, so that each hop is checked against its own host's robots.txt and interval.
- Any other final status than 200 is a ``FetchError``: an error page (a 400, a 204, a 3xx without a
  location) is never returned, so it can never be cached as data.
"""

from __future__ import annotations

import email.utils
import hashlib
import time
import urllib.robotparser
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.parse import urljoin, urlsplit

import httpx

from kglab import __version__

USER_AGENT = (
    f"kg-grounding-lab/{__version__} (non-commercial research; +https://github.com/mqcarim/kg-grounding-lab)"
)
BLOCK_STATUSES = frozenset({401, 403, 451})
RETRY_AFTER_STATUSES = frozenset({429, 503})
MAX_REDIRECTS = 5


class FetchError(Exception):
    """A request failed for a reason other than a block or a missing resource."""


class NotFoundError(FetchError):
    """The resource does not exist (404/410)."""


class FetchBlockedError(FetchError):
    """The source refused access, so the lab does not proceed. Recorded in ``PoliteClient.blocks``."""


@dataclass(frozen=True)
class BlockRecord:
    url: str
    status: int | None
    reason: str
    at: str


@dataclass(frozen=True)
class Response:
    url: str
    status: int
    body: bytes
    content_type: str
    sha256: str
    retrieved_at: str


@dataclass
class _HostState:
    robots: urllib.robotparser.RobotFileParser | None = None
    disallow_all: bool = False
    interval: float = 1.0
    last_request: float | None = None


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _retry_after_seconds(value: str | None, now: datetime) -> float | None:
    if value is None:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, (when - now).total_seconds())


@dataclass
class PoliteClient:
    transport: httpx.BaseTransport | None = None
    user_agent: str = USER_AGENT
    min_interval: float = 1.0
    max_retries: int = 3
    max_retry_after: float = 120.0
    timeout: float = 120.0
    monotonic: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    blocks: list[BlockRecord] = field(default_factory=list)
    _hosts: dict[str, _HostState] = field(default_factory=dict, repr=False)
    _client: httpx.Client = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._client = httpx.Client(
            transport=self.transport,
            headers={"User-Agent": self.user_agent},
            follow_redirects=False,
            timeout=self.timeout,
        )

    # ------------------------------------------------------------------ public API

    def get(self, url: str, params: dict[str, str] | None = None) -> Response:
        """GET ``url``, following redirects politely. Raises on blocks, 404s, exhausted retries and any other
        final status than 200."""
        current, current_params = url, params
        for _ in range(MAX_REDIRECTS + 1):
            self._check_robots(current)
            response = self._get_with_retries(current, current_params)
            if response.is_redirect and "location" in response.headers:
                current = urljoin(str(response.url), response.headers["location"])
                current_params = None
                continue
            if response.status_code != 200:
                msg = f"unexpected HTTP {response.status_code}: {current}"
                raise FetchError(msg)
            body = response.content
            return Response(
                url=str(response.url),
                status=response.status_code,
                body=body,
                content_type=response.headers.get("content-type", ""),
                sha256=hashlib.sha256(body).hexdigest(),
                retrieved_at=_now(),
            )
        msg = f"too many redirects from {url}"
        raise FetchError(msg)

    def close(self) -> None:
        self._client.close()

    # ------------------------------------------------------------------ internals

    def _host(self, url: str) -> tuple[str, _HostState]:
        parts = urlsplit(url)
        key = f"{parts.scheme}://{parts.netloc}"
        if key not in self._hosts:
            self._hosts[key] = _HostState(interval=self.min_interval)
        return key, self._hosts[key]

    def _block(self, url: str, status: int | None, reason: str) -> FetchBlockedError:
        self.blocks.append(BlockRecord(url=url, status=status, reason=reason, at=_now()))
        return FetchBlockedError(f"{reason}: {url}" + (f" (HTTP {status})" if status else ""))

    def _check_robots(self, url: str) -> None:
        origin, state = self._host(url)
        if state.robots is None and not state.disallow_all:
            self._load_robots(origin, state)
        if state.disallow_all:
            raise self._block(
                url, None, "robots.txt unavailable or access-controlled; treated as disallow-all"
            )
        assert state.robots is not None
        if not state.robots.can_fetch(self.user_agent, url):
            raise self._block(url, None, "robots.txt disallows this path")

    def _load_robots(self, origin: str, state: _HostState) -> None:
        robots_url = f"{origin}/robots.txt"
        response = self._send_spaced(robots_url, None)
        parser = urllib.robotparser.RobotFileParser(robots_url)
        status = response.status_code
        if status in BLOCK_STATUSES or status >= 500:
            state.disallow_all = True
            self.blocks.append(BlockRecord(robots_url, status, "robots.txt refused; disallow-all", _now()))
            return
        if 200 <= status < 300:
            parser.parse(response.text.splitlines())
            delay = parser.crawl_delay(self.user_agent)
            if delay is not None:
                state.interval = max(state.interval, float(delay))
        else:  # 3xx left unfollowed for robots, 404/410 and other 4xx: no restrictions (RFC 9309)
            parser.parse([])
        state.robots = parser

    def _get_with_retries(self, url: str, params: dict[str, str] | None) -> httpx.Response:
        for attempt in range(self.max_retries + 1):
            response = self._send_spaced(url, params)
            status = response.status_code
            if status in BLOCK_STATUSES:
                raise self._block(url, status, "access refused")
            if status in (404, 410):
                raise NotFoundError(f"HTTP {status}: {url}")
            if status in RETRY_AFTER_STATUSES:
                wait = _retry_after_seconds(response.headers.get("retry-after"), datetime.now(UTC))
                if wait is not None and wait > self.max_retry_after:
                    raise self._block(
                        url, status, f"Retry-After {wait:.0f}s exceeds the {self.max_retry_after:.0f}s cap"
                    )
                if attempt < self.max_retries:
                    self.sleep(wait if wait is not None else self._backoff(attempt))
                    continue
                raise self._block(url, status, "rate limited after retries")
            if status >= 500:
                if attempt < self.max_retries:
                    self.sleep(self._backoff(attempt))
                    continue
                msg = f"HTTP {status} after {self.max_retries} retries: {url}"
                raise FetchError(msg)
            return response
        msg = f"unreachable: {url}"  # pragma: no cover
        raise FetchError(msg)

    def _backoff(self, attempt: int) -> float:
        return float(self.min_interval * 2 ** (attempt + 1))

    def _send_spaced(self, url: str, params: dict[str, str] | None) -> httpx.Response:
        _, state = self._host(url)
        if state.last_request is not None:
            wait = state.last_request + state.interval - self.monotonic()
            if wait > 0:
                self.sleep(wait)
        state.last_request = self.monotonic()
        return self._send(url, params)

    def _send(self, url: str, params: dict[str, str] | None) -> httpx.Response:
        try:
            return self._client.get(url, params=params)
        except httpx.HTTPError as exc:
            msg = f"network error for {url}: {exc}"
            raise FetchError(msg) from exc
