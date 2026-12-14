from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from kglab.fetch.cache import CacheCorruptError, MissingFromCacheError, RawCache
from kglab.fetch.http import Response


def _response(body: bytes, url: str = "https://example.org/a") -> Response:
    return Response(
        url=url,
        status=200,
        body=body,
        content_type="application/json",
        sha256=hashlib.sha256(body).hexdigest(),
        retrieved_at="2026-12-14T00:00:00Z",
    )


def test_put_then_get_roundtrips_and_records_a_sorted_manifest(tmp_path: Path) -> None:
    cache = RawCache(tmp_path / "raw", tmp_path / "manifest.jsonl")
    cache.put(
        "b/2.json", _response(b"two"), source="wb", licence="https://creativecommons.org/licenses/by/4.0/"
    )
    cache.put(
        "a/1.json", _response(b"one"), source="wb", licence="https://creativecommons.org/licenses/by/4.0/"
    )
    assert cache.get("a/1.json") == b"one"
    lines = (tmp_path / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(x)["key"] for x in lines] == ["a/1.json", "b/2.json"]
    entry = json.loads(lines[0])
    assert entry["bytes"] == 3 and len(entry["sha256"]) == 64 and entry["licence"].startswith("https://")


def test_manifest_survives_a_new_instance(tmp_path: Path) -> None:
    RawCache(tmp_path / "raw", tmp_path / "m.jsonl").put("k", _response(b"x"), source="s", licence="L")
    assert RawCache(tmp_path / "raw", tmp_path / "m.jsonl").get("k") == b"x"


def test_tampered_file_is_detected(tmp_path: Path) -> None:
    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    cache.put("k", _response(b"original"), source="s", licence="L")
    (tmp_path / "raw" / "k").write_bytes(b"changed")
    with pytest.raises(CacheCorruptError):
        cache.get("k")


def test_missing_entry_raises(tmp_path: Path) -> None:
    with pytest.raises(MissingFromCacheError):
        RawCache(tmp_path / "raw", tmp_path / "m.jsonl").get("nope")


@pytest.mark.parametrize("key", ["../escape", "/abs", "a/../../b", "C:/x", "a\\b"])
def test_keys_cannot_escape_the_cache_root(tmp_path: Path, key: str) -> None:
    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    with pytest.raises(ValueError, match="key"):
        cache.put(key, _response(b"x"), source="s", licence="L")


def test_manifest_line_endings_are_lf_on_every_os(tmp_path: Path) -> None:
    cache = RawCache(tmp_path / "raw", tmp_path / "m.jsonl")
    cache.put("k", _response(b"x"), source="s", licence="L")
    assert b"\r\n" not in (tmp_path / "m.jsonl").read_bytes()
