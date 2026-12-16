"""A content-checksummed cache of raw responses, with a manifest that is committed to git.

The bytes live under a gitignored root (``data/raw``). The manifest (``data/manifests/raw.jsonl``) is
committed:
for every cached file it records the key, source, URL, SHA-256, byte length, retrieval time and licence. Reads
verify the checksum, so a corrupted or edited cache never feeds the pipeline silently. Offline runs read only
from the cache.

A file restored from the open deposit (``kglab fetch --from-archive``, :mod:`kglab.archive`) may hold the
redacted copy instead: the cache accepts it when its SHA-256 is the one the committed archive manifest
(``archive.jsonl`` beside the raw manifest) records for that key, and nothing else.

A key the manifest already records is only ever re-fetched when its file is not on disk (another machine, a
cleared cache). If the source now serves other bytes, the cache refuses them (``UpstreamChangedError``): the
committed tables, graph and chunks were built from the recorded bytes, and a silent swap would make every
reported number unverifiable. A run made with ``accept_changed`` takes the new bytes and lists each change in
``changed``, which the CLI appends, with the owner's reason, to the committed change log
(``data/manifests/changes.jsonl``).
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
class Change:
    """A key whose source served other bytes than the manifest records."""

    key: str
    old_sha256: str
    new_sha256: str
    old_retrieved_at: str
    new_retrieved_at: str


class UpstreamChangedError(RuntimeError):
    """The source served other bytes for a key the manifest records, and the run did not accept changes."""

    def __init__(self, change: Change) -> None:
        self.change = change
        super().__init__(
            f"{change.key} changed upstream since {change.old_retrieved_at} "
            f"(sha256 {change.old_sha256[:12]} -> {change.new_sha256[:12]}); the recorded bytes are kept. "
            'To take the new version, re-run with --accept-changed "<reason>" (logged in '
            "data/manifests/changes.jsonl)"
        )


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
    def __init__(self, root: Path, manifest: Path, *, accept_changed: bool = False) -> None:
        self.root = root
        self.manifest_path = manifest
        self.accept_changed = accept_changed
        self.changed: list[Change] = []
        self._entries: dict[str, ManifestEntry] = {}
        self._deposited: dict[str, str] = {}
        archive = manifest.with_name("archive.jsonl")
        if archive.exists():
            for line in archive.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    self._deposited[row["key"]] = row["archive_sha256"]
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

    def check_unchanged(self, key: str, response: Response) -> Change | None:
        """The change, if the manifest records ``key`` with other bytes than the response's; raises
        UpstreamChangedError for it unless this cache accepts changes."""
        known = self._entries.get(key)
        new = hashlib.sha256(response.body).hexdigest()
        if known is None or known.sha256 == new:
            return None
        change = Change(key, known.sha256, new, known.retrieved_at, response.retrieved_at)
        if not self.accept_changed:
            raise UpstreamChangedError(change)
        return change

    def put(self, key: str, response: Response, *, source: str, licence: str) -> ManifestEntry:
        """Cache a response the caller has already checked. Refuses changed bytes (see the module doc)."""
        path = self._path(key)
        change = self.check_unchanged(key, response)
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
        if change is not None:
            self.changed.append(change)
        self._write_manifest()
        return entry

    def get(self, key: str) -> bytes:
        entry = self.entry(key)
        path = self._path(key)
        if not path.exists():
            raise MissingFromCacheError(f"{key} is in the manifest but not on disk; re-fetch it")
        body = path.read_bytes()
        digest = hashlib.sha256(body).hexdigest()
        if digest != entry.sha256 and digest != self._deposited.get(key):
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
