"""Canonical text and chunks of documents (decision D-001, amendment 5; decision D-015).

A document is identified by the SHA-256 of its raw bytes. Its canonical text is the bytes decoded (see
:func:`decode`), with CR LF and CR made LF, other control characters (C0 and C1) but tab, newline and form
feed made spaces, and the result in Unicode NFC: the normaliser, versioned as :data:`NORMALISER`. Offsets are
code points into that text. A form feed is a page break, so a chunk's page is one more than the form feeds
before it (a blank first page counts, as it does in the PDF).

The chunker (:data:`CHUNKER`) cuts the canonical text at paragraph breaks and headings into spans of about
:data:`TARGET` code points and never fewer than :data:`MIN_SPAN` for a document that is not open (a short
published span's hash could be matched against guessed text, DATA_SOURCES.md section 2a); see :func:`spans`
for the bound. A chunk's id is
``sha256(doc_id|normaliser|chunker|start|end)[:16]``, so anyone who rebuilds the corpus from the same bytes
gets the same ids; its text is checked by a separate SHA-256.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass

NORMALISER = "norm-1"
CHUNKER = "chunk-1"
MIN_SPAN = 200
TARGET = 1200
MAX_SPAN = 1600

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f]")
_SPACE_RUN = re.compile(r"\s+")
_BREAK = re.compile(r"\n[ \t]*\n\s*|\f\s*")  # a blank line or a page break ends a paragraph
# Headings, as they come out of a PDF's text layer: a short numbered title ("3.4 Financial Management",
# "IV. Risks", "A. Project Components": a letter or numeral has its stop), or a short line in capitals. Not a
# heading: a numbered paragraph (its number is over 20, its first line is long, or the next line runs on in
# lower case), a table row (it
# ends in a number), a lead-in that ends in punctuation, a running header or footer (a line repeated over
# MAX_REPEATS times), a lone word in capitals (a map label), a row of letters (a table's column labels).
_NUMBERED = re.compile(
    r"^(?P<number>(?:[IVX]{1,5}|[A-H])\.|\d{1,2}(?:\.\d{1,2}){0,2}\.?)\s+(?P<title>[A-Z].*)$"
)
_CAPS = re.compile(r"^[A-Z][A-Z ,&/()'-]*$")
MAX_HEADING = 70  # characters
MAX_HEADING_WORDS = 10
MAX_PARAGRAPH_NUMBER = 20
MAX_REPEATS = 3


def _is_heading(line: str) -> bool:
    if not line or len(line) > MAX_HEADING or line.endswith((".", ",", ";", ":")):
        return False
    m = _NUMBERED.match(line)
    if m is not None:
        title = m["title"].split()
        number = m["number"].rstrip(".")
        return (
            not (number.isdigit() and int(number) > MAX_PARAGRAPH_NUMBER)
            and len(title) <= MAX_HEADING_WORDS
            and not title[-1][-1].isdigit()
        )
    letters, words = sum(c.isalpha() for c in line), len(line.split())
    return _CAPS.match(line) is not None and words >= 2 and letters >= 10 and letters >= 3 * words


def doc_id(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def decode(raw: bytes) -> str:
    """The bytes as text. UTF-8 (a byte-order mark dropped); UTF-8 with a few bad bytes, each made U+FFFD,
    when it holds more valid non-ASCII characters than bad bytes (one stray byte must not turn every accent
    of the document into mojibake); else Windows-1252; else Latin-1."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    text = raw.decode("utf-8-sig", errors="replace")
    bad = text.count("\ufffd")
    if sum(1 for c in text if c > "\x7f") - bad > bad:
        return text
    try:
        return raw.decode("cp1252")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def canonical(raw: bytes) -> str:
    """The document's canonical text (normaliser ``norm-1``)."""
    text = decode(raw).replace("\r\n", "\n").replace("\r", "\n")
    return unicodedata.normalize("NFC", _CONTROL.sub(" ", text))


@dataclass(frozen=True)
class Chunk:
    id: str
    doc: str  # the document's SHA-256
    start: int  # code points, inclusive
    end: int  # exclusive
    text_sha256: str
    section: str | None  # the heading over most of the chunk's text, if any
    page: int | None  # 1-based, where the text has page breaks


def chunk_id(doc: str, start: int, end: int) -> str:
    return hashlib.sha256(f"{doc}|{NORMALISER}|{CHUNKER}|{start}|{end}".encode()).hexdigest()[:16]


def paragraphs(text: str) -> Iterator[tuple[int, int]]:
    """The spans of text between paragraph breaks, without their surrounding white space."""
    pos = 0
    for m in [*_BREAK.finditer(text), None]:
        stop = len(text) if m is None else m.start()
        piece = text[pos:stop]
        if piece.strip():
            lead = len(piece) - len(piece.lstrip())
            yield pos + lead, pos + len(piece.rstrip())
        if m is not None:
            pos = m.end()


def _last_space(text: str, end: int) -> int:
    """The index of the last white-space character of ``text[:end]`` (a space, or a line break in a column of
    figures), or -1."""
    return max((i for i in range(min(end, len(text)) - 1, -1, -1) if text[i].isspace()), default=-1)


def _split_long(text: str, start: int, end: int) -> Iterator[tuple[int, int]]:
    """A paragraph longer than MAX_SPAN, cut at the last sentence end (else white space) before TARGET, and
    never before MIN_SPAN; one unbroken run of text, with no white space at all, is left whole."""
    while end - start > MAX_SPAN:
        low = start + MIN_SPAN
        window = text[low : start + MAX_SPAN]
        reach = TARGET - MIN_SPAN + 1
        cut = window.rfind(". ", 0, reach)
        if cut >= 0:
            cut += 1  # after the full stop
        else:
            cut = _last_space(window, reach)
            if cut < 0:
                cut = _last_space(window, len(window))
            if cut < 0:
                break
        stop = low + cut
        yield start, stop
        rest = text[stop:end]
        start = stop + len(rest) - len(rest.lstrip())
    yield start, end


def _at_headings(text: str, start: int, end: int, starts: list[int]) -> Iterator[tuple[int, int]]:
    """A paragraph cut before each heading line inside it (a PDF's text layer often has no blank line after a
    heading's paragraph), each part without its trailing white space."""
    for h in starts[bisect_right(starts, start) : bisect_right(starts, end - 1)]:
        stop = start + len(text[start:h].rstrip())
        if stop > start:
            yield start, stop
        start = h
    yield start, end


def compact_length(text: str) -> int:
    """Length with every run of white space counted as one character: the measure of the chunk-size bound."""
    return len(_SPACE_RUN.sub(" ", text))


def spans(text: str, *, open_text: bool = False) -> list[tuple[int, int]]:
    """The chunk spans of a canonical text, in order and not overlapping, together covering every paragraph.

    A heading line starts a new piece even inside a paragraph. Pieces are joined while the chunk stays
    within TARGET and no heading starts the next one; a chunk shorter than MIN_SPAN always takes the next
    piece, and a short last chunk joins the one before, so only a document shorter than MIN_SPAN has a short
    chunk. That one is dropped unless the text is open. Counting each run of white space as one character, a
    chunk is at most MAX_SPAN + 2 * MIN_SPAN code points, unless it holds one unbroken run of text longer."""
    out: list[tuple[int, int]] = []
    starts = headings(text)[0]
    sections = set(starts)
    pieces = [
        piece
        for para in paragraphs(text)
        for part in _at_headings(text, *para, starts)
        for piece in _split_long(text, *part)
    ]
    for a, b in pieces:
        short = bool(out) and out[-1][1] - out[-1][0] < MIN_SPAN
        if out and (short or (b - out[-1][0] <= TARGET and a not in sections)):
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    if len(out) > 1 and out[-1][1] - out[-1][0] < MIN_SPAN:
        last = out.pop()
        out[-1] = (out[-1][0], last[1])
    if not open_text and out and out[0][1] - out[0][0] < MIN_SPAN:
        return []
    return out


def headings(text: str) -> tuple[list[int], list[str]]:
    """The start offsets and texts of the lines that look like headings, in order."""
    found: list[tuple[int, str]] = []
    pos = 0
    lines = text.split("\n")
    for i, line in enumerate(lines):
        name = " ".join(line.split())
        after = lines[i + 1].lstrip() if i + 1 < len(lines) else ""
        if _is_heading(name) and not after[:1].islower():  # a sentence running on is a paragraph
            found.append((pos + len(line) - len(line.lstrip()), name))
        pos += len(line) + 1
    repeats = Counter(name for _, name in found)
    kept = [(start, name) for start, name in found if repeats[name] <= MAX_REPEATS]
    return [start for start, _ in kept], [name for _, name in kept]


def _main_heading(starts: list[int], a: int, b: int) -> int:
    """The index of the heading over most of [a, b) (the earlier on a tie), or -1 if none is above it."""
    first = bisect_right(starts, a) - 1
    inside = starts[first + 1 : bisect_right(starts, b - 1)]
    bounds = [a, *inside, b]
    lengths = [bounds[i + 1] - bounds[i] for i in range(len(bounds) - 1)]
    best = lengths.index(max(lengths))
    return first + best


def chunk(raw: bytes, *, open_text: bool = False) -> list[Chunk]:
    """The chunks of one document's raw bytes."""
    doc = doc_id(raw)
    text = canonical(raw)
    breaks = [i for i, c in enumerate(text) if c == "\f"]
    starts, names = headings(text)
    out = []
    for a, b in spans(text, open_text=open_text):
        h = _main_heading(starts, a, b)
        out.append(
            Chunk(
                id=chunk_id(doc, a, b),
                doc=doc,
                start=a,
                end=b,
                text_sha256=hashlib.sha256(text[a:b].encode("utf-8")).hexdigest(),
                section=names[h] if h >= 0 else None,
                page=bisect_right(breaks, a) + 1 if breaks else None,
            )
        )
    return out
