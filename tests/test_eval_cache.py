"""The generation cache: the D-001 key, the write-time quote caps and atomic writes."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from kglab.eval import EvalError, cache
from kglab.eval.cache import Cache, CacheCorruptError, KeyFields, QuoteCapError, Record

FIELDS = KeyFields(
    arm="closed_book",
    question_id="q-C\u00f4te",
    model="qwen3:8b@" + "5" * 64,
    params={"seed": 42, "temperature": 0, "repeat": 1},
    prompt_template_sha="ab" * 32,
    chunks=(("c1", "11" * 32), ("c2", "22" * 32)),
    corpus_manifest_sha="cd" * 32,
)
CANONICAL = (
    '{"arm":"closed_book","chunks":[["c1","' + "11" * 32 + '"],["c2","' + "22" * 32 + '"]],'
    '"corpus_manifest_sha":"' + "cd" * 32 + '","model":"qwen3:8b@' + "5" * 64 + '",'
    '"params":{"repeat":1,"seed":42,"temperature":0},"prompt_template_sha":"' + "ab" * 32 + '",'
    '"question_id":"q-C\u00f4te"}'
)
GOLDEN = "5abfd8a1b61d45237005ec0bcf33a90559d2f4934b9f9aecee39bf5eae5844ec"


def _record(answer: dict[str, object] | None = None, fields: KeyFields = FIELDS) -> Record:
    answer = (
        answer if answer is not None else {"answer": ["x"], "abstain": False, "citations": [], "quotes": []}
    )
    return Record(
        fields=fields,
        status="ok",
        answer=answer,
        error=None,
        output_sha256="0" * 64,
        output_chars=10,
        done_reason="stop",
        usage={"prompt_eval_count": 1, "eval_count": 2},
        timings={"total_duration": 3, "wall_ns": 4},
    )


def test_the_key_is_the_sha256_of_the_canonical_json_of_the_d001_fields() -> None:
    assert hashlib.sha256(CANONICAL.encode("utf-8")).hexdigest() == GOLDEN
    assert FIELDS.key == GOLDEN


def test_the_key_does_not_depend_on_dict_order_and_changes_with_every_field() -> None:
    reordered = replace(FIELDS, params={"repeat": 1, "temperature": 0, "seed": 42})
    assert reordered.key == GOLDEN
    changes = [
        replace(FIELDS, arm="vector"),
        replace(FIELDS, question_id="q-Cote"),
        replace(FIELDS, model="qwen3:8b@" + "6" * 64),
        replace(FIELDS, params={"seed": 42, "temperature": 0, "repeat": 0}),
        replace(FIELDS, prompt_template_sha="ac" * 32),
        replace(FIELDS, chunks=(("c2", "22" * 32), ("c1", "11" * 32))),  # order matters: it is the prompt's
        replace(FIELDS, chunks=(("c1", "11" * 32),)),
        replace(FIELDS, corpus_manifest_sha=None),
    ]
    assert len({c.key for c in changes} | {GOLDEN}) == len(changes) + 1


def test_a_record_holds_the_key_fields_and_no_text(tmp_path: Path) -> None:
    path = Cache(tmp_path, "run-1").put(_record())
    assert path == tmp_path / "run-1" / "cache" / GOLDEN[:2] / f"{GOLDEN}.json"
    raw = path.read_bytes()
    assert raw.endswith(b"}\n")
    assert b"\r" not in raw
    data = json.loads(raw)
    assert (
        raw.decode("utf-8")
        == json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    )
    assert set(data) == {
        "address",
        "arm",
        "question_id",
        "model",
        "params",
        "prompt_template_sha",
        "chunks",
        "corpus_manifest_sha",
        "status",
        "answer",
        "error",
        "output",
        "usage",
        "timings",
    }
    assert data["address"] == GOLDEN
    assert data["chunks"] == [["c1", "11" * 32], ["c2", "22" * 32]]


def test_get_returns_the_record_or_none(tmp_path: Path) -> None:
    store = Cache(tmp_path, "run-1")
    assert store.get(GOLDEN) is None
    store.put(_record())
    assert store.get(GOLDEN) == Record.from_dict(json.loads(store.path(GOLDEN).read_text(encoding="utf-8")))
    got = store.get(GOLDEN)
    assert got is not None
    assert got.answer == {"answer": ["x"], "abstain": False, "citations": [], "quotes": []}


def _words(n: int) -> str:
    return " ".join(f"w{i}" for i in range(n))


@pytest.mark.parametrize(
    ("quotes", "match"),
    [
        ([_words(26)], "quote 1 has 26 words"),
        ([_words(20), _words(20), _words(11)], "51 words in all"),
        (["US$1,000,000 " + _words(23)], "quote 1 has 27 words"),  # words as the leak check counts them
    ],
)
def test_a_record_over_a_quote_cap_is_refused_and_nothing_is_written(
    tmp_path: Path, quotes: list[str], match: str
) -> None:
    store = Cache(tmp_path, "run-1")
    with pytest.raises(QuoteCapError, match=match):
        store.put(_record({"answer": [], "abstain": True, "citations": [], "quotes": quotes}))
    assert not (tmp_path / "run-1").exists() or not any(p.is_file() for p in (tmp_path / "run-1").rglob("*"))


def test_quotes_at_the_caps_are_written(tmp_path: Path) -> None:
    quotes = [_words(25), _words(25)]
    assert Cache(tmp_path, "r").put(
        _record({"answer": [], "abstain": True, "citations": [], "quotes": quotes})
    )


def test_a_failed_write_leaves_neither_a_record_nor_a_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def crash(self: Path, target: Path) -> Path:
        raise OSError("disk full")

    monkeypatch.setattr(Path, "replace", crash)
    store = Cache(tmp_path, "run-1")
    with pytest.raises(OSError, match="disk full"):
        store.put(_record())
    folder = store.path(GOLDEN).parent
    assert list(folder.iterdir()) == []
    assert store.get(GOLDEN) is None


def test_the_temporary_file_is_in_the_records_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    moves: list[tuple[Path, Path]] = []
    original = Path.replace

    def spy(self: Path, target: Path) -> Path:
        moves.append((self, Path(target)))
        return original(self, target)

    monkeypatch.setattr(Path, "replace", spy)
    path = Cache(tmp_path, "run-1").put(_record())
    ((source, target),) = moves
    assert source.parent == path.parent
    assert target == path
    assert source.name.endswith(".tmp")


def test_a_record_is_never_replaced(tmp_path: Path) -> None:
    store = Cache(tmp_path, "run-1")
    store.put(_record())
    store.put(_record())  # the same bytes: a no-op
    with pytest.raises(EvalError, match="never replaced"):
        store.put(replace(_record(), output_chars=11))


def test_a_file_under_the_wrong_key_is_corrupt_not_a_miss(tmp_path: Path) -> None:
    store = Cache(tmp_path, "run-1")
    other = replace(FIELDS, question_id="q2")
    store.put(_record(fields=other))
    target = store.path(GOLDEN)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(store.path(other.key).read_bytes())
    with pytest.raises(CacheCorruptError, match="another key"):
        store.get(GOLDEN)
    target.write_text("{", encoding="utf-8")
    with pytest.raises(CacheCorruptError, match="not a cache record"):
        store.get(GOLDEN)


def test_status_and_answer_go_together() -> None:
    with pytest.raises(EvalError, match="exactly when its status is ok"):
        cache.validate(replace(_record(), status="malformed"))
    with pytest.raises(EvalError, match="unknown record status"):
        cache.validate(replace(_record(), status="maybe"))


@pytest.mark.parametrize("run_id", ["", "../up", "a/b", ".hidden", "x" * 101, "a b"])
def test_a_run_id_is_a_plain_folder_name(tmp_path: Path, run_id: str) -> None:
    with pytest.raises(EvalError, match="run id"):
        Cache(tmp_path, run_id)


def test_a_key_must_be_a_sha256(tmp_path: Path) -> None:
    with pytest.raises(EvalError, match="not a cache key"):
        Cache(tmp_path, "r").get("../../etc")
