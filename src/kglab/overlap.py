"""The local leak check: no file git would track shares a 12-word sequence with the local-use corpus.

DATA_SOURCES.md section 2a: World Bank project documents are never committed or redistributed. CI has no
corpus, so this check runs only where the documents are cached; ``kglab overlap`` runs it, and the git hooks
run it (``.pre-commit-config.yaml``). The pre-commit hook runs ``kglab overlap --staged``, which reads the
staged blobs (:func:`staged_files`), so it checks exactly what the commit will hold; the pre-push hook and a
plain ``kglab overlap`` read the working tree, every file git tracks or would track (:func:`tracked_files`).

Words are runs of letters and digits after NFKC normalisation and case folding, on both sides, so a copy in
another normal form or case is still a copy. A tracked file is read as text whatever its encoding (UTF-8, or
UTF-16 with a byte-order mark, else the decoding the chunker uses), and the escapes of JSON and Python strings
are undone first (``\\uXXXX`` to its character, ``\\n``, ``\\r``, ``\\t`` and ``\\f`` to a space), so an
escaped copy is still a copy. A file with a NUL byte and no UTF-16 mark is binary: it is skipped and counted.
JSON and JSON Lines files are read value by value (keys are not words, and no sequence runs from one value
into the next), and a value that is a URL is a citation, not text.

A sequence is *exempt* when it also occurs in a string of the open tables (``data/normalised``: World Bank
Projects API fields under CC BY 4.0, IATI fields under their publishers' open licences; DATA_SOURCES.md
section 1): those words may be committed under their open licence wherever else they appear, as a project's
title or development objective often appears in its appraisal document. The ``quotes`` field of a JSON
record is skipped (cached model answers cap their quotations separately), and so is the ``title`` field of
the committed document index: a title is the document's citation, bibliographic metadata, not its text.

A hit names the tracked file, the line its first shared sequence starts on (the row of a JSON Lines file, the
first line of a JSON file) and the document's id; it never
prints the document's words, so the check's own output is not a leak.
"""

from __future__ import annotations

import json
import re
import subprocess
import unicodedata
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from kglab import chunks, paths

N = 12
WORD = re.compile(r"[^\W_]+")  # letters and digits: a rule of underscores or a table border is not words
ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})|\\[nrtf]")
URL = ("http://", "https://")
SKIPPED_FIELDS = frozenset({"quotes"})  # in any JSON file
INDEX = "data/documents/worldbank.jsonl"
INDEX_FIELDS = frozenset({"title"})  # in the document index only
MAX_BYTES = 64_000_000  # a larger tracked file is a mistake of its own; it is reported, not read


def unescape(text: str) -> str:
    """The escapes of JSON and Python strings undone: ``\\uXXXX`` to its character, the others to a space."""
    return ESCAPE.sub(lambda m: chr(int(m[1], 16)) if m[1] else " ", text)


def words(text: str) -> list[str]:
    return WORD.findall(unicodedata.normalize("NFKC", unescape(text)).casefold())


def shingles(ws: Sequence[str], n: int = N) -> Iterator[str]:
    """Every run of ``n`` consecutive words, joined by spaces."""
    for i in range(len(ws) - n + 1):
        yield " ".join(ws[i : i + n])


@dataclass(frozen=True)
class Overlap:
    path: str  # the tracked file (the first, if several hold the sequence)
    line: int  # the line of that file the first shared sequence starts on
    document: str  # the id of the local document it shares words with
    count: int  # how many shared sequences


def json_strings(value: object, skipped: frozenset[str] = frozenset()) -> Iterator[str]:
    """Every string in a JSON value but a URL, keys excluded, skipping the values of the ``skipped`` keys."""
    if isinstance(value, str):
        if not value.startswith(URL):
            yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            if k not in skipped:
                yield from json_strings(v, skipped)
    elif isinstance(value, list):
        for v in value:
            yield from json_strings(v, skipped)


def segments(path: str, text: str) -> Iterator[tuple[int, str]]:
    """The runs of text the check reads in one tracked file, each with the line it starts on: the whole file,
    or the string values of a JSON file or of each line of a JSON Lines file (text that is not JSON is read
    as text)."""
    skipped = SKIPPED_FIELDS | (INDEX_FIELDS if path == INDEX else frozenset())
    if path.endswith(".json"):
        try:
            value = json.loads(text)
        except ValueError:
            pass
        else:
            for s in json_strings(value, skipped):
                yield 1, s.replace("\n", " ")  # a JSON file's hits are placed at its first line
            return
    if not path.endswith(".jsonl"):
        yield 1, text
        return
    for n, line in enumerate(text.split("\n"), 1):
        try:
            row = json.loads(line)
        except ValueError:
            yield n, line
            continue
        for s in json_strings(row, skipped):
            yield n, s.replace("\n", " ")  # the row's line, whatever newlines its values hold


def located(first: int, text: str) -> Iterator[tuple[str, int]]:
    """Each 12-word sequence of a segment, with the line it starts on."""
    ws: list[str] = []
    at: list[int] = []
    for n, line in enumerate(text.split("\n"), first):
        found = words(line)
        ws += found
        at += [n] * len(found)
    for i, s in enumerate(shingles(ws)):
        yield s, at[i]


def check(
    tracked: Mapping[str, str],
    corpus: Iterable[tuple[str, str]],
    exempt: Iterable[str] = (),
) -> list[Overlap]:
    """Every (tracked file, local document) pair that shares a non-exempt 12-word sequence."""
    seen: dict[str, tuple[str, int]] = {}
    for path, text in sorted(tracked.items()):
        for first, segment in segments(path, text):
            for s, line in located(first, segment):
                seen.setdefault(s, (path, line))
    for text in exempt:
        for s in shingles(words(text)):
            seen.pop(s, None)
    found: dict[tuple[str, str], list[int]] = {}
    for doc, text in corpus:
        for s in shingles(words(text)):
            hit = seen.get(s)
            if hit is not None:
                found.setdefault((hit[0], doc), []).append(hit[1])
    return [Overlap(p, min(lines), d, len(lines)) for (p, d), lines in sorted(found.items())]


def open_strings(tables_dir: Path) -> Iterator[str]:
    """Every string of the open tables: the exempt text."""
    for path in sorted(tables_dir.glob("*.jsonl")):
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    yield from json_strings(json.loads(line))


# -------------------------------------------------------------------------------------------- the repository


def as_text(data: bytes) -> str | None:
    """A file's bytes as text, or None when the file is binary (a NUL byte and no UTF-16 byte-order mark)."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    if b"\x00" in data:
        return None
    return chunks.decode(data)


@dataclass
class Tracked:
    texts: dict[str, str] = field(default_factory=dict)
    binary: list[str] = field(default_factory=list)  # not read: images, fonts, archives

    def add(self, name: str, data: bytes) -> None:
        """One file's bytes: kept as text, or listed as binary."""
        text = as_text(data)
        if text is None:
            self.binary.append(name)
        else:
            self.texts[name] = text


def tracked_files(root: Path = paths.REPO) -> Tracked:
    """The text of every file git tracks or would track (cached, and untracked but not ignored), from the
    working tree. Binary files are listed, not read; a file over MAX_BYTES raises."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    out = Tracked()
    for name in sorted(set(filter(None, listed.split("\0")))):
        path = root / name
        if not path.is_file():
            continue  # deleted in the working tree
        if path.stat().st_size > MAX_BYTES:
            msg = f"{name} is over {MAX_BYTES / 1e6:.0f} MB: not a file to commit"
            raise ValueError(msg)
        out.add(name, path.read_bytes())
    return out


def _git(root: Path, *args: str, stdin: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=root, input=stdin, capture_output=True, check=True).stdout


def staged_files(root: Path = paths.REPO) -> Tracked:
    """The text of every file in git's index, read from the staged blobs: what the next commit holds, even
    where the working tree differs (after ``git add -p``, or an edit since ``git add``). Untracked files are
    not in a commit and are not read. Binary blobs are listed, not read; a blob over MAX_BYTES raises."""
    blobs: dict[str, str] = {}  # path -> blob id
    for entry in filter(None, _git(root, "ls-files", "-z", "--stage").split(b"\0")):
        meta, _, path = entry.partition(b"\t")
        mode, blob, stage = meta.decode("ascii").split()
        # stage 0 only: an unmerged path cannot be committed; a gitlink (160000) is a submodule's commit
        if stage == "0" and mode != "160000":
            blobs[path.decode("utf-8")] = blob
    names = sorted(blobs)
    ids = b"".join(f"{blobs[n]}\n".encode("ascii") for n in names)
    sizes = _git(root, "cat-file", "--batch-check=%(objectsize)", stdin=ids).split()
    for name, listed in zip(names, sizes, strict=True):
        if int(listed) > MAX_BYTES:
            msg = f"{name} is over {MAX_BYTES / 1e6:.0f} MB: not a file to commit"
            raise ValueError(msg)
    raw = _git(root, "cat-file", "--batch", stdin=ids)
    out = Tracked()
    at = 0
    for name in names:  # each blob is "<id> blob <size>\n<bytes>\n", in the order asked
        header_end = raw.index(b"\n", at)
        size = int(raw[at:header_end].split()[2])
        data = raw[header_end + 1 : header_end + 1 + size]
        at = header_end + 1 + size + 1
        out.add(name, data)
    return out


def local_corpus(folder: Path) -> Iterator[tuple[str, str]]:
    """The canonical text of every cached document, by file name."""
    for path in sorted(folder.glob("*.txt")):
        yield path.stem, chunks.canonical(path.read_bytes())
