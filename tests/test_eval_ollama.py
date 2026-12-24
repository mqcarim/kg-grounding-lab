"""The Ollama client may only read the server's state and chat; everything else is refused unsent."""

from __future__ import annotations

import http.server
import json
import re
import sys
import threading
import time
from collections.abc import Iterator
from typing import Any, ClassVar

import pytest

from kglab.eval import ollama, prompts
from kglab.eval.ollama import Client, ForbiddenEndpointError, LoadedModel, OllamaError, RepeatLimitError
from tests._eval_fake import OPTIONS, QWEN, FakeOllama

FORBIDDEN = [
    ("POST", "/api/pull"),
    ("POST", "/api/push"),
    ("DELETE", "/api/delete"),
    ("POST", "/api/delete"),
    ("POST", "/api/create"),
    ("POST", "/api/copy"),
    ("POST", "/api/blobs/sha256:00"),
    ("POST", "/api/generate"),
    ("POST", "/api/show"),
    ("POST", "/api/embed"),
    ("GET", "/api/chat"),
    ("POST", "/api/tags"),
    ("GET", "/api/chat/../pull"),
    ("POST", "/api/chat/../pull"),
    ("POST", "/api/chat?x=/api/pull"),
    ("POST", "//api/chat"),
    ("POST", "/API/CHAT"),
]


@pytest.mark.parametrize(("method", "path"), FORBIDDEN)
def test_only_the_four_endpoints_can_be_called(method: str, path: str) -> None:
    fake = FakeOllama()
    with pytest.raises(ForbiddenEndpointError, match="not an allowed Ollama endpoint"):
        fake.client()._call(method, path, {"model": "qwen3:8b"})
    assert fake.requests == []  # refused before anything was sent


def test_the_client_has_no_way_to_change_the_servers_models() -> None:
    public = {n for n in dir(Client) if not n.startswith("_")} - {
        "base",
        "timeout",
        "meta_timeout",
        "transport",
    }
    assert public == {"chat", "ps", "tags", "version"}
    allowed = {("GET", "/api/version"), ("GET", "/api/tags"), ("GET", "/api/ps"), ("POST", "/api/chat")}
    assert allowed == ollama.ALLOWED


def test_chat_sends_thinking_off_the_schema_and_fixed_options() -> None:
    fake = FakeOllama()
    result = fake.client().chat(
        QWEN.name, [{"role": "user", "content": "hi"}], options=OPTIONS, schema=prompts.ANSWER_SCHEMA
    )
    (body,) = fake.chats
    assert body["stream"] is False
    assert body["think"] is False
    assert body["format"] == prompts.ANSWER_SCHEMA
    assert body["options"] == {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 256}
    assert body["model"] == "qwen3:8b"
    assert json.loads(result.content)["answer"] == ["Rwanda"]
    assert (result.prompt_eval_count, result.eval_count) == (120, 30)
    assert result.total_duration == 2_000_000_001
    assert (result.load_duration, result.prompt_eval_duration, result.eval_duration) == (
        100_000_000,
        400_000_000,
        1_500_000_000,
    )
    assert result.done_reason == "stop"


def test_version_tags_and_ps() -> None:
    fake = FakeOllama(size=10, size_vram=4)
    client = fake.client()
    assert client.version() == "0.40.25"
    assert client.tags()["models"][0]["name"] == "qwen3:8b"
    (loaded,) = client.ps()
    assert loaded == LoadedModel(name="qwen3:8b", digest=QWEN.digest, size=10, size_vram=4)
    assert loaded.processor == "60%/40% CPU/GPU"
    assert [m for _, m, _ in fake.requests] == ["/api/version", "/api/tags", "/api/ps"]


@pytest.mark.parametrize(
    ("size", "vram", "expected"),
    [(100, 100, "100% GPU"), (100, 0, "100% CPU"), (100, 52, "48%/52% CPU/GPU"), (0, 0, "100% CPU")],
)
def test_the_processor_split_reads_as_ollama_ps_prints_it(size: int, vram: int, expected: str) -> None:
    assert LoadedModel("m", "d", size, vram).processor == expected


@pytest.mark.parametrize(
    ("raw", "match"),
    [
        (b"not json", "not JSON"),
        (b"[1, 2]", "not a JSON object"),
        (b'{"error": "model not found"}', "the server says: model not found"),
        (b'{"done": false, "message": {"content": "x"}}', "incomplete answer"),
        (
            b'{"done": true, "message": {"content": "x"}, "eval_count": "many"}',
            "eval_count is not an integer",
        ),
    ],
)
def test_unexpected_answers_are_clear_errors(raw: bytes, match: str) -> None:
    client = Client(base="http://fake.invalid", transport=lambda *_: raw)
    with pytest.raises(OllamaError, match=match):
        client.chat("m", [], options=OPTIONS, schema={})


def test_the_server_comes_from_kglab_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KGLAB_OLLAMA", raising=False)
    assert ollama.base_url() == "http://localhost:11434"
    monkeypatch.setenv("KGLAB_OLLAMA", "http://127.0.0.1:9999/")
    assert ollama.base_url() == "http://127.0.0.1:9999"
    assert Client().base == "http://127.0.0.1:9999"
    for bad in ("ftp://host", "http://host/api/pull", "http://host?x=1", "localhost:11434"):
        monkeypatch.setenv("KGLAB_OLLAMA", bad)
        with pytest.raises(OllamaError, match="KGLAB_OLLAMA"):
            ollama.base_url()


# ---------------------------------------------------------------- the real transport, against a local stub


class _Stub(http.server.BaseHTTPRequestHandler):
    seen: ClassVar[list[str]] = []
    delay: ClassVar[float] = 0.0

    def log_message(self, *_args: Any) -> None:
        pass

    def _send(self, status: int, body: bytes, headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        self.seen.append(f"GET {self.path}")
        if self.path == "/api/version":
            time.sleep(self.delay)
            self._send(200, b'{"version": "0.40.22"}')
        elif self.path == "/api/tags":
            self._send(302, b"", {"Location": "/api/pull"})
        else:
            self._send(500, b"boom")

    def do_POST(self) -> None:
        length = int(self.headers["Content-Length"])
        body = self.rfile.read(length).decode()
        self.seen.append(f"POST {self.path} {body}")
        if '"model": "repeats"' in body:  # the message the server sent in the step 5 incident, verbatim
            self._send(500, b'{"error":"prediction aborted, token repeat limit reached"}')
        else:
            self._send(503, b'{"error": "busy"}')


class _StubServer(http.server.ThreadingHTTPServer):
    def handle_error(self, request: Any, client_address: Any) -> None:
        """A client that gave up (the timeout test) is expected; anything else is printed as usual."""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


@pytest.fixture
def stub() -> Iterator[str]:
    _Stub.seen = []
    _Stub.delay = 0.0
    server = _StubServer(("127.0.0.1", 0), _Stub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def test_the_urllib_transport_reads_answers_and_names_errors(stub: str) -> None:
    client = Client(base=stub)
    assert client.version() == "0.40.22"
    with pytest.raises(OllamaError, match="HTTP 500: boom"):
        client.ps()
    with pytest.raises(OllamaError, match=re.escape('HTTP 503: {"error": "busy"}')):
        client.chat("m", [{"role": "user", "content": "x"}], options=OPTIONS, schema={})
    assert _Stub.seen[-1].startswith('POST /api/chat {"model": "m"')


def test_the_servers_repeat_limit_over_http_is_a_repeat_limit_error_not_a_failure(stub: str) -> None:
    client = Client(base=stub)
    with pytest.raises(RepeatLimitError, match="stopped a repeating reply of repeats"):
        client.chat("repeats", [{"role": "user", "content": "x"}], options=OPTIONS, schema={})
    with pytest.raises(OllamaError) as other:  # another HTTP error stays a plain server failure
        client.chat("m", [{"role": "user", "content": "x"}], options=OPTIONS, schema={})
    assert not isinstance(other.value, RepeatLimitError)


def test_a_redirect_is_refused_not_followed(stub: str) -> None:
    with pytest.raises(OllamaError, match="redirects are refused"):
        Client(base=stub).tags()
    assert "GET /api/pull" not in _Stub.seen


def test_an_unreachable_server_is_a_clear_error() -> None:
    with pytest.raises(OllamaError, match="cannot reach the Ollama server"):
        Client(base="http://127.0.0.1:9", meta_timeout=5).version()


def test_a_slow_server_times_out_with_a_clear_error(stub: str) -> None:
    _Stub.delay = 1.0
    with pytest.raises(OllamaError, match=r"no answer within 0.2 s"):
        Client(base=stub, meta_timeout=0.2).version()
