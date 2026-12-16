"""The open deposit of the raw inputs (D-016 item 7): redacted copies of the open source files and the public
chunk list, tied by a committed manifest to the bytes the lab was built from.

What the deposit holds, and what changes on the way in:

* **IATI activity files** (ADB, AfDB, EBRD, GCF). Every ``contact-info`` element is cut out of the bytes, with
  the line break and indentation before it; nothing else changes. Those elements hold the names, e-mail
  addresses and telephone numbers of staff, which the normaliser never reads (DATA_SOURCES.md). The cut is
  checked: the redacted file must parse, hold no ``contact-info`` element, and have lost exactly as many as
  the original held.
* **World Bank project pages.** Every string is passed through the normaliser's own privacy filter
  (:func:`kglab.normalise.privacy.drop_named_people`), so sentences that name staff are dropped as they are
  from the tables. A page the filter leaves alone is deposited byte for byte; one it changes is re-serialised.
* **Everything else** (code lists, the IATI dataset index, the World Bank country list): byte for byte.
* **The chunk list** of the local-use World Bank documents: per chunk its document, id, offsets, page and the
  SHA-256 of its text, never the text and never the section heading; the
  document's own SHA-256 is left out too, its index id names it (D-016 item 7, DATA_SOURCES.md §2a). Each
  document's list must reproduce the chunk digest committed in the document index.

The committed manifest (``data/manifests/archive.jsonl``) records, per raw file, the SHA-256 the lab used
and the SHA-256 of the deposited copy. :class:`kglab.fetch.cache.RawCache` accepts either, so a cache restored
from the deposit (``kglab fetch --from-archive``) feeds ``kglab normalise``, and CI proves the tables come out
byte for byte the same.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
import shutil
import tarfile
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from kglab import paths
from kglab.normalise.privacy import drop_named_people

ARCHIVE_MANIFEST = paths.REPO / "data" / "manifests" / "archive.jsonl"
CHUNK_LIST = "chunks/worldbank-chunks.jsonl"

IATI_SOURCES = frozenset({"adb", "afdb", "ebrd", "gcf"})
WORLDBANK_PAGES = re.compile(r"^worldbank/projects/[A-Z]{2}/page-\d{4}\.json$")

# An element with its leading line break and indentation; self-closing or with content (never nested in IATI).
_CONTACT = re.compile(
    rb"(?:\r?\n[ \t]*)?<contact-info\b(?:[^>]*/>|[^>]*>.*?</contact-info\s*>)",
    re.DOTALL,
)

REDACTION_NONE = "none"
REDACTION_IATI = "iati-contact-info-removed"
REDACTION_WB = "worldbank-named-people-dropped"


class ArchiveError(RuntimeError):
    """A deposit file or the chunk list is not what the committed manifest and index say it is."""


@dataclass(frozen=True)
class ArchiveEntry:
    key: str
    source: str
    licence: str
    url: str
    sha256: str  # the bytes the lab was built from (data/manifests/raw.jsonl)
    archive_sha256: str  # the deposited bytes
    archive_bytes: int
    redaction: str
    removed: int  # contact-info elements cut, or sentences dropped


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _count_contact(data: bytes) -> int:
    n = 0
    for _event, el in ET.iterparse(io.BytesIO(data), events=("end",)):
        if _local(el.tag) == "contact-info":
            n += 1
    return n


def redact_iati(data: bytes) -> tuple[bytes, int]:
    """The file without its ``contact-info`` elements, and how many were cut. Raises ArchiveError if the
    result does not parse, still holds one, or lost a different number than the original held."""
    try:
        before = _count_contact(data)
    except ET.ParseError as exc:
        msg = f"the file does not parse: {exc}"
        raise ArchiveError(msg) from exc
    redacted, cut = _CONTACT.subn(b"", data)
    try:
        after = _count_contact(redacted)
    except ET.ParseError as exc:
        msg = f"the redacted file does not parse: {exc}"
        raise ArchiveError(msg) from exc
    if after or cut != before:
        msg = f"contact-info: {before} in the original, {cut} cut, {after} left"
        raise ArchiveError(msg)
    return redacted, cut


def _scrub(value: Any) -> tuple[Any, int]:
    if isinstance(value, str):
        kept, dropped = drop_named_people(value)
        return kept, dropped
    if isinstance(value, list):
        out, total = [], 0
        for item in value:
            kept, n = _scrub(item)
            out.append(kept)
            total += n
        return out, total
    if isinstance(value, dict):
        res, total = {}, 0
        for k, item in value.items():
            res[k], n = _scrub(item)
            total += n
        return res, total
    return value, 0


def redact_worldbank_page(data: bytes) -> tuple[bytes, int]:
    """The page with the privacy filter applied to every string, and how many sentences it dropped. A page the
    filter does not change is returned byte for byte."""
    page, dropped = _scrub(json.loads(data))
    if dropped == 0:
        return data, 0
    return json.dumps(page, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), dropped


def redact(key: str, source: str, data: bytes) -> tuple[bytes, str, int]:
    """The deposited bytes for one raw file, the redaction applied and how much it removed."""
    if source in IATI_SOURCES and key.endswith(".xml"):
        out, n = redact_iati(data)
        return out, REDACTION_IATI, n
    if WORLDBANK_PAGES.fullmatch(key):
        out, n = redact_worldbank_page(data)
        return out, (REDACTION_WB if n else REDACTION_NONE), n
    return data, REDACTION_NONE, 0


def read_manifest(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def write_jsonl(rows: Iterable[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def public_chunks(chunks_dir: Path, index_rows: Iterable[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    """Every chunk of every indexed document (once, though a document may serve several projects), without
    its section heading, in index order. Raises ArchiveError if a document's chunks do not reproduce the
    digest committed in the index."""
    seen: set[str] = set()
    for row in index_rows:
        if not row.get("chunks") or row["id"] in seen:
            continue
        seen.add(row["id"])
        path = chunks_dir / f"{row['id']}.jsonl"
        if not path.is_file():
            msg = f"no chunk list for {row['id']}; run `kglab documents --offline` first"
            raise ArchiveError(msg)
        items = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        lines = [f"{c['id']} {c['start']} {c['end']} {c['text_sha256']}" for c in items]
        if _sha("\n".join(lines).encode()) != row["chunks_sha256"] or len(items) != row["chunks"]:
            msg = f"{row['id']}: the chunk list does not match the committed digest"
            raise ArchiveError(msg)
        for c in items:
            yield {"document": row["id"]} | {k: c[k] for k in ("id", "start", "end", "page", "text_sha256")}


def chunk_list_digests(rows: Iterable[dict[str, Any]]) -> dict[str, str]:
    """Per document, the index digest recomputed from public chunk rows (``id start end text_sha256``)."""
    lines: dict[str, list[str]] = {}
    for c in rows:
        lines.setdefault(str(c["document"]), []).append(
            f"{c['id']} {c['start']} {c['end']} {c['text_sha256']}"
        )
    return {doc: _sha("\n".join(v).encode()) for doc, v in lines.items()}


LICENCE_NAMES = {
    "https://creativecommons.org/licenses/by/4.0/": "CC BY 4.0",
    "https://opendatacommons.org/licenses/by/1-0/": "ODC-BY 1.0",
    "https://creativecommons.org/publicdomain/zero/1.0/": "CC0 1.0",
}
PUBLISHERS = {
    "worldbank": "The World Bank, Projects API",
    "worldbank-countries": "The World Bank, country list",
    "adb": "Asian Development Bank (IATI)",
    "afdb": "African Development Bank (IATI)",
    "ebrd": "European Bank for Reconstruction and Development (IATI)",
    "gcf": "Green Climate Fund (IATI)",
    "iati-codelists": "IATI Standard code lists",
    "iati-index": "IATI bulk data index",
}


def deposit_readme(entries: Iterable[ArchiveEntry], version: str, chunk_rows: int | None) -> str:
    """The deposit's README: what each file is, its publisher and licence, and what was redacted."""
    entries = list(entries)
    by_source: dict[str, list[ArchiveEntry]] = {}
    for e in entries:
        by_source.setdefault(e.source, []).append(e)
    rows = []
    for src in sorted(by_source):
        es = by_source[src]
        lic = sorted({LICENCE_NAMES.get(e.licence, e.licence) for e in es})
        rem = sum(e.removed for e in es)
        how = sorted({e.redaction for e in es} - {REDACTION_NONE})
        note = ", ".join(f"{h} ({rem})" for h in how) or "none"
        rows.append(f"| {PUBLISHERS.get(src, src)} | {len(es)} | {', '.join(lic)} | {note} |")
    chunk_line = (
        f"- `{CHUNK_LIST}`: {chunk_rows:,} rows, one per chunk of the World Bank project documents the lab "
        "uses locally: document id, chunk id, character offsets, page and the SHA-256 of the chunk's text. "
        "No text and no section headings; the documents themselves are not redistributed. Licence: CC BY 4.0 "
        "(kg-grounding-lab).\n"
        if chunk_rows is not None
        else ""
    )
    return f"""# kg-grounding-lab {version}: source data deposit

The open source files kg-grounding-lab {version} was built from, as fetched (see `MANIFEST.jsonl` for each
file's URL and retrieval licence), with personal data removed. Code and documentation:
https://github.com/mqcarim/kg-grounding-lab

## Contents

- `raw/`: the source files, under the paths the lab's raw cache uses.
{chunk_line}- `MANIFEST.jsonl`: per file, its publisher, URL, licence, the SHA-256 of the bytes the lab
  used (`sha256`), the SHA-256 of the deposited copy (`archive_sha256`), the redaction applied and how much it
  removed.
- `SHA256SUMS`: checksums of every file here.

| Publisher | Files | Licence | Redaction (items removed) |
| --- | --- | --- | --- |
{chr(10).join(rows)}

## Redactions

- `iati-contact-info-removed`: every `contact-info` element (staff names, e-mail addresses, telephone numbers,
  postal addresses) is cut from the bytes, with the line break before it; nothing else changes.
- `worldbank-named-people-dropped`: sentences that name staff (an honorific and a name, or a task-leader
  phrase) are dropped from every string, with the same filter the lab applies before anything is stored.

The lab never reads either, so the tables built from these files are byte for byte the tables built from the
originals. To check: clone the repository at the tag, unpack this deposit and run

```
uv run kglab fetch --from-archive <this folder>
uv run kglab normalise
git diff --exit-code data/normalised
```

`--from-archive` checks every file against the archive manifest committed in the repository, not against the
copy in this folder.

## Attribution

Each file remains under its publisher's licence, listed above and in `MANIFEST.jsonl`. When you reuse a file,
credit its publisher. The lab's own additions (the manifest, this README and the chunk list) are CC BY 4.0:
"kg-grounding-lab (Qasim Carim), https://github.com/mqcarim/kg-grounding-lab, CC BY 4.0".
"""


def build(
    raw_dir: Path,
    raw_manifest: Path,
    out: Path,
    *,
    documents: tuple[Path, Path] | None = None,
    version: str = "",
) -> list[ArchiveEntry]:
    """Write the deposit folder ``out`` (``raw/<key>``, the chunk list, ``MANIFEST.jsonl``, ``README.md``,
    ``SHA256SUMS``) and return its entries. Every raw file is read through its recorded checksum first.
    ``documents`` is the chunks folder and the document index; without it the deposit has no chunk list."""
    if out.exists() and any(out.iterdir()):
        msg = f"{out} is not empty"
        raise ArchiveError(msg)
    entries: list[ArchiveEntry] = []
    for rec in read_manifest(raw_manifest):
        src = raw_dir.joinpath(*rec["key"].split("/"))
        data = src.read_bytes()
        if _sha(data) != rec["sha256"]:
            msg = f"{rec['key']}: the cached file does not match the raw manifest"
            raise ArchiveError(msg)
        body, how, n = redact(rec["key"], rec["source"], data)
        dest = out.joinpath("raw", *rec["key"].split("/"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        entries.append(
            ArchiveEntry(
                key=rec["key"],
                source=rec["source"],
                licence=rec["licence"],
                url=rec["url"],
                sha256=rec["sha256"],
                archive_sha256=_sha(body),
                archive_bytes=len(body),
                redaction=how,
                removed=n,
            )
        )
    files = [f"raw/{e.key}" for e in entries]
    chunk_rows = None
    if documents is not None:
        chunks_dir, index = documents
        rows = list(public_chunks(chunks_dir, read_manifest(index)))
        write_jsonl(rows, out / CHUNK_LIST)
        files.append(CHUNK_LIST)
        chunk_rows = len(rows)
    write_jsonl((asdict(e) for e in entries), out / "MANIFEST.jsonl")
    (out / "README.md").write_text(
        deposit_readme(entries, version, chunk_rows), encoding="utf-8", newline="\n"
    )
    sums = [f"{_sha((out / f).read_bytes())}  {f}" for f in sorted([*files, "MANIFEST.jsonl", "README.md"])]
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    return entries


def pack(folder: Path, tarball: Path) -> str:
    """A reproducible ``.tar.gz`` of the deposit folder: names sorted as POSIX strings (one order on every
    system), zero times, no owners. Returns its SHA-256."""
    members = sorted((p.relative_to(folder).as_posix(), p) for p in folder.rglob("*") if p.is_file())
    tarball.parent.mkdir(parents=True, exist_ok=True)
    with (
        tarball.open("wb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar,
    ):
        for name, p in members:
            info = tarfile.TarInfo(f"{folder.name}/{name}")
            info.size = p.stat().st_size
            info.mtime = 0
            info.mode = 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with p.open("rb") as fh:
                tar.addfile(info, fh)
    digest = hashlib.sha256()
    with tarball.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def restore(
    folder: Path,
    archive_manifest: Path,
    raw_dir: Path,
    *,
    index: Path | None = None,
) -> list[str]:
    """Copy every deposited raw file into the raw cache after checking it against the committed manifest (not
    the deposit's own), and check the chunk list against the committed index. Returns the keys restored."""
    restored = []
    for rec in read_manifest(archive_manifest):
        src = folder.joinpath("raw", *rec["key"].split("/"))
        if not src.is_file():
            msg = f"{rec['key']}: missing from the deposit"
            raise ArchiveError(msg)
        data = src.read_bytes()
        if _sha(data) != rec["archive_sha256"]:
            msg = f"{rec['key']}: the deposited file does not match the committed archive manifest"
            raise ArchiveError(msg)
        dest = raw_dir.joinpath(*rec["key"].split("/"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".part")
        shutil.copyfile(src, tmp)
        tmp.replace(dest)
        restored.append(rec["key"])
    chunk_file = folder / CHUNK_LIST
    if index is not None and chunk_file.is_file():
        rows = read_manifest(chunk_file)
        want = {str(r["id"]): r["chunks_sha256"] for r in read_manifest(index) if r.get("chunks")}
        got = chunk_list_digests(rows)
        if got != want:
            bad = sorted(set(want) ^ set(got) | {k for k in want if got.get(k) != want[k]})
            msg = f"the chunk list does not match the committed index for {len(bad)} document(s): {bad[:3]}"
            raise ArchiveError(msg)
    return restored
