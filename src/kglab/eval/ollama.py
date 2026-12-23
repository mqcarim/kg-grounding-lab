"""A minimal Ollama client that can read the server's state and chat, and nothing else.

It may call only ``GET /api/version``, ``GET /api/tags``, ``GET /api/ps`` and ``POST /api/chat`` (with
``stream`` false). Every other method or path is refused before anything is sent, so the harness cannot
pull, delete, create, copy or push a model, and redirects are refused rather than followed, so the server
cannot send a request somewhere else. The server is ``$KGLAB_OLLAMA`` if set, else ``http://localhost:11434``.
Proxies from the environment are ignored: the server is a local one.

The model's output is fixed as far as the server allows: ``think`` false, temperature 0, a fixed seed, and the
answer constrained to one JSON schema (``format``) (EVAL_DESIGN section 1).
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from kglab.eval import EvalError

DEFAULT_URL = "http://localhost:11434"
ALLOWED = frozenset(
    {("GET", "/api/version"), ("GET", "/api/tags"), ("GET", "/api/ps"), ("POST", "/api/chat")}
)
DURATIONS = ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration")

# (method, url, JSON body or None, timeout in seconds) -> the response body. Raises OllamaError.
Transport = Callable[[str, str, bytes | None, float], bytes]
Message = Mapping[str, str]


class OllamaError(EvalError):
    """The server could not be reached, refused a request, or answered with something unexpected."""


class RepeatLimitError(OllamaError):
    """The server stopped a reply that kept repeating itself (its token repeat limit): an outcome of the
    model's, which the same call meets again, not a failure of the server."""


REPEAT_LIMIT = "token repeat limit reached"  # the server's HTTP 500 message for it


class ForbiddenEndpointError(OllamaError):
    """A request to a path the harness may not call (anything that could change the server's models)."""


def base_url() -> str:
    """The server: ``$KGLAB_OLLAMA``, else the local default. Only scheme, host and port are accepted."""
    url = os.environ.get("KGLAB_OLLAMA") or DEFAULT_URL
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        msg = f"KGLAB_OLLAMA must be an http(s) URL, got {url!r}"
        raise OllamaError(msg)
    if parts.path not in ("", "/") or parts.query or parts.fragment:
        msg = f"KGLAB_OLLAMA must name only a scheme, host and port, got {url!r}"
        raise OllamaError(msg)
    return f"{parts.scheme}://{parts.netloc}"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        req, _fp, code, _msg, _headers, newurl = args
        msg = f"the server redirected {req.full_url} to {newurl} (HTTP {code}); redirects are refused"
        raise OllamaError(msg)


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


def urllib_transport(method: str, url: str, body: bytes | None, timeout: float) -> bytes:
    """The real transport: stdlib urllib, no proxies, no redirects, clear errors."""
    headers = {"Content-Type": "application/json"} if body is not None else {}
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with _OPENER.open(request, timeout=timeout) as response:
            data: bytes = response.read()
            return data
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:300].decode("utf-8", errors="replace").strip()
        msg = f"{method} {url}: HTTP {exc.code}" + (f": {detail}" if detail else "")
        raise OllamaError(msg) from exc
    except TimeoutError as exc:
        msg = f"{method} {url}: no answer within {timeout:g} s"
        raise OllamaError(msg) from exc
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            msg = f"{method} {url}: no answer within {timeout:g} s"
        else:
            msg = f"{method} {url}: cannot reach the Ollama server ({exc.reason}); is it running?"
        raise OllamaError(msg) from exc


@dataclass(frozen=True)
class ChatOptions:
    """The sampling options of every call. Temperature is always 0 (EVAL_DESIGN section 1)."""

    seed: int
    num_ctx: int
    num_predict: int

    def as_dict(self) -> dict[str, int | float]:
        return {"temperature": 0, "seed": self.seed, "num_ctx": self.num_ctx, "num_predict": self.num_predict}


@dataclass(frozen=True)
class ChatResult:
    """One answer: the content, the token counts and the server's four durations (nanoseconds)."""

    content: str
    done_reason: str
    prompt_eval_count: int
    eval_count: int
    total_duration: int
    load_duration: int
    prompt_eval_duration: int
    eval_duration: int


@dataclass(frozen=True)
class LoadedModel:
    """A model the server holds in memory, from ``/api/ps``: its size and how much of it is in VRAM."""

    name: str
    digest: str
    size: int
    size_vram: int

    @property
    def processor(self) -> str:
        """The split as ``ollama ps`` prints it: ``100% GPU``, ``100% CPU`` or ``48%/52% CPU/GPU``."""
        if self.size <= 0 or self.size_vram <= 0:
            return "100% CPU"
        if self.size_vram >= self.size:
            return "100% GPU"
        cpu = round((self.size - self.size_vram) / self.size * 100)
        return f"{cpu}%/{100 - cpu}% CPU/GPU"


def _int(data: Mapping[str, Any], key: str) -> int:
    value = data.get(key, 0)
    if not isinstance(value, int) or isinstance(value, bool):
        msg = f"the server's {key} is not an integer: {value!r}"
        raise OllamaError(msg)
    return value


@dataclass
class Client:
    """The only way the harness talks to Ollama. ``transport`` is replaced by a fake in tests."""

    base: str = field(default_factory=base_url)
    timeout: float = 900.0  # one chat call; a CPU-bound 8B model can be slow
    meta_timeout: float = 15.0  # version, tags, ps
    transport: Transport = urllib_transport

    def _call(self, method: str, path: str, payload: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if (method, path) not in ALLOWED:
            msg = f"{method} {path} is not an allowed Ollama endpoint (only {sorted(ALLOWED)})"
            raise ForbiddenEndpointError(msg)
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        timeout = self.timeout if path == "/api/chat" else self.meta_timeout
        raw = self.transport(method, self.base.rstrip("/") + path, body, timeout)
        try:
            data = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            msg = f"{method} {path}: the server's answer is not JSON"
            raise OllamaError(msg) from exc
        if not isinstance(data, dict):
            msg = f"{method} {path}: the server's answer is not a JSON object"
            raise OllamaError(msg)
        if "error" in data:
            msg = f"{method} {path}: the server says: {data['error']}"
            raise OllamaError(msg)
        return data

    def version(self) -> str:
        return str(self._call("GET", "/api/version").get("version", ""))

    def tags(self) -> dict[str, Any]:
        """The models the server has, with their digests (read-only)."""
        return self._call("GET", "/api/tags")

    def ps(self) -> list[LoadedModel]:
        """The models loaded now, each with its size and the part of it in VRAM."""
        return [
            LoadedModel(
                name=str(m.get("name") or m.get("model") or ""),
                digest=str(m.get("digest", "")).removeprefix("sha256:"),
                size=_int(m, "size"),
                size_vram=_int(m, "size_vram"),
            )
            for m in self._call("GET", "/api/ps").get("models") or []
        ]

    def chat(
        self,
        model: str,
        messages: Sequence[Message],
        *,
        options: ChatOptions,
        schema: Mapping[str, Any],
    ) -> ChatResult:
        """One non-streamed chat call with thinking off and the answer held to ``schema``."""
        payload = {
            "model": model,
            "messages": [dict(m) for m in messages],
            "stream": False,
            "think": False,
            "format": dict(schema),
            "options": options.as_dict(),
        }
        try:
            data = self._call("POST", "/api/chat", payload)
        except OllamaError as exc:
            if REPEAT_LIMIT in str(exc):
                msg = f"POST /api/chat: the server stopped a repeating reply of {model} ({REPEAT_LIMIT})"
                raise RepeatLimitError(msg) from exc
            raise
        message = data.get("message")
        if (
            not data.get("done")
            or not isinstance(message, dict)
            or not isinstance(message.get("content"), str)
        ):
            msg = f"POST /api/chat: an incomplete answer from the server for {model}"
            raise OllamaError(msg)
        return ChatResult(
            content=message["content"],
            done_reason=str(data.get("done_reason", "")),
            prompt_eval_count=_int(data, "prompt_eval_count"),
            eval_count=_int(data, "eval_count"),
            total_duration=_int(data, "total_duration"),
            load_duration=_int(data, "load_duration"),
            prompt_eval_duration=_int(data, "prompt_eval_duration"),
            eval_duration=_int(data, "eval_duration"),
        )
