"""A content-checksummed cache of raw responses, with a manifest that is committed to git.

The bytes live under a gitignored root (``data/raw``). The manifest (``data/manifests/raw.jsonl``) is
committed:
for every cached file it records the key, source, URL, SHA-256, byte length, retrieval time and licence. Reads
verify the checksum, so a corrupted or edited cache never feeds the pipeline silently. Offline runs read only
from the cache.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from kglab.fetch.http import Response

_KEY = re.compile(r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")


class MissingFromCacheError(LookupError):
    """The key is not cached (an offline run needs it)."""


class CacheCorruptError(RuntimeError):
    """A cached file no longer matches the checksum recorded in the manifest."""


@dataclass(frozen=True)
class ManifestEntry:
    key: str
    source: str
    url: str
    sha256: str
    bytes: int
    content_type: str
    retrieved_at: str
    licence: str


class RawCache:
    def __init__(self, root: Path, manifest: Path) -> None:
        self.root = root
        self.manifest_path = manifest
        self._entries: dict[str, ManifestEntry] = {}
        if manifest.exists():
            for line in manifest.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    entry = ManifestEntry(**json.loads(line))
                    self._entries[entry.key] = entry

    def _path(self, key: str) -> Path:
        if not _KEY.fullmatch(key) or ".." in key.split("/"):
            msg = f"invalid cache key {key!r}: use relative segments of [A-Za-z0-9._-]"
            raise ValueError(msg)
        return self.root.joinpath(*key.split("/"))

    def __contains__(self, key: str) -> bool:
        return key in self._entries and self._path(key).exists()

    def entry(self, key: str) -> ManifestEntry:
        if key not in self._entries:
            raise MissingFromCacheError(key)
        return self._entries[key]

    def entries(self) -> list[ManifestEntry]:
        return [self._entries[k] for k in sorted(self._entries)]

    def put(self, key: str, response: Response, *, source: str, licence: str) -> ManifestEntry:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".part")
        tmp.write_bytes(response.body)
        tmp.replace(path)
        entry = ManifestEntry(
            key=key,
            source=source,
            url=response.url,
            sha256=hashlib.sha256(response.body).hexdigest(),
            bytes=len(response.body),
            content_type=response.content_type,
            retrieved_at=response.retrieved_at,
            licence=licence,
        )
        self._entries[key] = entry
        self._write_manifest()
        return entry

    def get(self, key: str) -> bytes:
        entry = self.entry(key)
        path = self._path(key)
        if not path.exists():
            raise MissingFromCacheError(f"{key} is in the manifest but not on disk; re-fetch it")
        body = path.read_bytes()
        if hashlib.sha256(body).hexdigest() != entry.sha256:
            msg = f"checksum mismatch for {key}: the cached file changed after it was fetched"
            raise CacheCorruptError(msg)
        return body

    def _write_manifest(self) -> None:
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            json.dumps(asdict(self._entries[k]), sort_keys=True, ensure_ascii=False)
            for k in sorted(self._entries)
        ]
        tmp = self.manifest_path.with_name(self.manifest_path.name + ".part")
        with tmp.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")
        tmp.replace(self.manifest_path)
