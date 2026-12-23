"""A fake Ollama server for the evaluation harness's tests: no network, no real model.

It answers the four allowed endpoints as Ollama 0.40 does, records every request, and fails any other path
loudly, so a test notices if the client ever sends one.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kglab.eval import guard, models
from kglab.eval.ollama import ChatOptions, Client

PINS = models.load()
QWEN = PINS.get("qwen3:8b")
OPTIONS = ChatOptions(seed=42, num_ctx=4096, num_predict=256)
FROZEN = "f" * 64  # the frozen settings hash sealed_repo gives by default
GOOD = {"answer": ["Rwanda"], "abstain": False, "citations": [], "quotes": []}


def tags_answer(digests: dict[str, str] | None = None) -> dict[str, Any]:
    digests = digests if digests is not None else {m.name: m.digest for m in PINS.models}
    return {"models": [{"name": n, "model": n, "digest": d, "size": 1} for n, d in digests.items()]}


@dataclass
class FakeOllama:
    """``answer(model, messages) -> content`` decides what the model writes."""

    answer: Callable[[str, list[dict[str, str]]], str] = lambda _m, _msgs: json.dumps(GOOD)
    digests: dict[str, str] | None = None
    version: str = "0.40.22"
    size: int = 6_000_000_000
    size_vram: int = 6_000_000_000
    fail_after: int | None = None  # chat calls that succeed before the server "crashes"
    requests: list[tuple[str, str, dict[str, Any] | None]] = field(default_factory=list)

    @property
    def chats(self) -> list[dict[str, Any]]:
        return [body for method, path, body in self.requests if path == "/api/chat" and body is not None]

    def __call__(self, method: str, url: str, body: bytes | None, timeout: float) -> bytes:
        path = "/" + url.split("/", 3)[3]
        payload = None if body is None else json.loads(body)
        self.requests.append((method, path, payload))
        if (method, path) == ("GET", "/api/version"):
            return json.dumps({"version": self.version}).encode()
        if (method, path) == ("GET", "/api/tags"):
            return json.dumps(tags_answer(self.digests)).encode()
        if (method, path) == ("GET", "/api/ps"):
            loaded = {"name": QWEN.name, "model": QWEN.name, "digest": QWEN.digest, "size": self.size}
            return json.dumps({"models": [{**loaded, "size_vram": self.size_vram}]}).encode()
        if (method, path) == ("POST", "/api/chat"):
            assert payload is not None
            if self.fail_after is not None and len(self.chats) > self.fail_after:
                raise ConnectionResetError("the fake server went away")
            content = self.answer(payload["model"], payload["messages"])
            n = len(self.chats)
            return json.dumps(
                {
                    "model": payload["model"],
                    "message": {"role": "assistant", "content": content},
                    "done": True,
                    "done_reason": "stop",
                    "total_duration": 2_000_000_000 + n,
                    "load_duration": 100_000_000,
                    "prompt_eval_count": 120,
                    "prompt_eval_duration": 400_000_000,
                    "eval_count": 30,
                    "eval_duration": 1_500_000_000,
                }
            ).encode()
        msg = f"the fake server was sent {method} {path}"
        raise AssertionError(msg)

    def client(self) -> Client:
        return Client(base="http://fake.invalid:11434", transport=self)


def write_questions(path: Path, n: int, split: str = "dev", **extra: Any) -> Path:
    rows = [
        {
            "id": f"q{i:03d}",
            "split": split,
            "category": "a",
            "family": f"a-fam-{i % 3}",
            "template": f"a-t{i}",
            "question": f"Which country is project P{i:06d} in?",
            **extra,
        }
        for i in range(n)
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def git(repo: Path, *args: str) -> str:
    """git in a throwaway test repository, with a fixed identity, no signing and no hooks."""
    hooks = repo.parent / "no-hooks"
    hooks.mkdir(exist_ok=True)
    config = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
    config += ["-c", "tag.gpgsign=false", "-c", f"core.hooksPath={hooks}", "-c", "init.defaultBranch=main"]
    done = subprocess.run(["git", *config, *args], cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def commit(repo: Path, name: str) -> None:
    (repo / name).write_text(name, encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", name)


def sealed_repo(root: Path, questions: str, frozen: Mapping[str, str] | None = None) -> Path:
    """A clean checkout where the test split may run: prereg-v1 an ancestor of HEAD, the questions sealed in
    acceptance.yaml, the settings hashes of ``frozen`` (by ``frozen.<arm>.<model>`` key; by default
    :data:`FROZEN` for closed_book with both pinned models), no ledger. The sealed file is
    ``test-questions.jsonl``, git-ignored as the real one is."""
    root.mkdir()
    git(root, "init", "-q")
    commit(root, "design.md")
    git(root, "tag", guard.TAG)
    commit(root, "runner.py")
    (root / ".gitignore").write_text("test-questions.jsonl\n", encoding="utf-8")
    frozen = (
        frozen
        if frozen is not None
        else {guard.frozen_key("closed_book", m): FROZEN for m in ("qwen3:8b", "qwen2.5:3b")}
    )
    sealed = root / "test-questions.jsonl"
    sealed.write_text(questions, encoding="utf-8")
    sha = hashlib.sha256(sealed.read_bytes()).hexdigest()
    (root / "acceptance.yaml").write_text(
        "# frozen at prereg-v1\n"
        "version: 1\n"
        "hypotheses:\n"
        "  - id: C1\n"
        "    sealed: not this one\n"
        "notes: |\n"
        "  sealed:\n"
        "    test_questions_sha256: not this one either\n"
        "sealed:\n"
        "  test_questions: test-questions.jsonl  # git-ignored\n"
        f'  test_questions_sha256: "{sha}"\n'
        "  test_gold_sha256: abc\n" + "".join(f"{k}: {v}\n" for k, v in frozen.items()),
        encoding="utf-8",
    )
    git(root, "add", ".gitignore", "acceptance.yaml")
    git(root, "commit", "-q", "-m", "freeze")
    return root


# ------------------------------------------------------------------------------------------------- kg_sparql

GENERATE_START = "This step writes a query"
RETRY_START = "The query failed a check"
VERBALISE_START = "Your source is the result of a query"


def stage_of(messages: list[dict[str, str]]) -> str:
    """Which ``kg_sparql`` call a request is, from its last user message."""
    last = messages[-1]["content"]
    starts = {"generate": GENERATE_START, "retry": RETRY_START, "verbalise": VERBALISE_START}
    for stage, start in starts.items():
        if last.startswith(start):
            return stage
    msg = "not a kg_sparql request"
    raise AssertionError(msg)


def asked(messages: list[dict[str, str]]) -> str:
    """The question of a ``kg_sparql`` request (the generation message's, or the verbaliser's, last line)."""
    for m in messages:
        if m["role"] == "user" and (
            m["content"].startswith(GENERATE_START) or m["content"].startswith(VERBALISE_START)
        ):
            return m["content"].rstrip("\n").rsplit("\n", 1)[-1].removeprefix("Question: ")
    msg = "no question in the request"
    raise AssertionError(msg)


@dataclass
class KgScript:
    """A fake model for ``kg_sparql``: per question, the queries it writes (generation, then retry) and the
    answer it verbalises. A query of ``None`` is a reply that is not JSON."""

    queries: dict[str, list[str | None]]
    answers: dict[str, list[str]] = field(default_factory=dict)
    seen: list[tuple[str, list[dict[str, str]]]] = field(default_factory=list)

    def __call__(self, _model: str, messages: list[dict[str, str]]) -> str:
        stage = stage_of(messages)
        self.seen.append((stage, messages))
        question = asked(messages)
        if stage == "verbalise":
            return json.dumps(GOOD | {"answer": self.answers.get(question, ["x"])})
        query = self.queries[question][0 if stage == "generate" else 1]
        return "not json" if query is None else json.dumps({"sparql": query})
