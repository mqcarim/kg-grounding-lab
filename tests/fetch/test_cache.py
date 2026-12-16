from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from kglab.fetch.cache import CacheCorruptError, MissingFromCacheError, RawCache, UpstreamChangedError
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


def _cleared(tmp_path: Path, body: bytes, *, accept_changed: bool = False) -> RawCache:
    """A cache that recorded ``body`` under "k", then lost the file (another machine, a cleared cache)."""
    RawCache(tmp_path / "raw", tmp_path / "m.jsonl").put("k", _response(body), source="s", licence="L")
    (tmp_path / "raw" / "k").unlink()
    return RawCache(tmp_path / "raw", tmp_path / "m.jsonl", accept_changed=accept_changed)


def test_a_source_that_now_serves_other_bytes_is_refused_and_the_record_kept(tmp_path: Path) -> None:
    cache = _cleared(tmp_path, b"recorded")
    manifest = (tmp_path / "m.jsonl").read_bytes()
    with pytest.raises(UpstreamChangedError, match="changed upstream") as caught:
        cache.put("k", _response(b"served now"), source="s", licence="L")
    assert caught.value.change.old_sha256 == hashlib.sha256(b"recorded").hexdigest()
    assert caught.value.change.new_sha256 == hashlib.sha256(b"served now").hexdigest()
    assert "--accept-changed" in str(caught.value)
    assert (tmp_path / "m.jsonl").read_bytes() == manifest and not (tmp_path / "raw" / "k").exists()
    assert cache.changed == []


def test_the_same_bytes_again_are_not_a_change(tmp_path: Path) -> None:
    cache = _cleared(tmp_path, b"recorded")
    cache.put("k", _response(b"recorded"), source="s", licence="L")
    assert cache.get("k") == b"recorded" and cache.changed == []


def test_a_cache_that_accepts_changes_takes_the_new_bytes_and_lists_the_change(tmp_path: Path) -> None:
    cache = _cleared(tmp_path, b"recorded", accept_changed=True)
    cache.put("k", _response(b"served now"), source="s", licence="L")
    assert cache.get("k") == b"served now"
    (change,) = cache.changed
    assert change.key == "k" and change.old_sha256 == hashlib.sha256(b"recorded").hexdigest()
