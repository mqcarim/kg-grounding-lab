"""Canonical text and chunks (D-001 amendment 5, D-015): properties on generated text, and the exact rules."""

from __future__ import annotations

import hashlib
import unicodedata

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from kglab import chunks
from kglab.chunks import MAX_SPAN, MIN_SPAN, TARGET

WORDS = st.text(alphabet="abcdefghij KLMNO.,", min_size=1, max_size=12)
PARAGRAPH = st.lists(WORDS, min_size=1, max_size=400).map(" ".join)
SEPARATOR = st.sampled_from(["\n\n", "\n \n", "\r\n\r\n", "\f", "\n\f\n", "\n\n\n"])
DOCUMENT = st.lists(st.tuples(PARAGRAPH, SEPARATOR), max_size=30).map(
    lambda ps: "".join(p + s for p, s in ps)
)


def _text(raw: str) -> tuple[bytes, str]:
    data = raw.encode("utf-8")
    return data, chunks.canonical(data)


@given(raw=st.text(max_size=300))
@example(raw="a\r\nb\rc\x00d\x1bé﻿")
def test_the_canonical_text_is_nfc_with_lf_and_no_stray_controls(raw: str) -> None:
    text = chunks.canonical(raw.encode("utf-8"))
    assert unicodedata.is_normalized("NFC", text)
    assert "\r" not in text
    assert not any((ord(c) < 32 and c not in "\t\n\f") or 127 <= ord(c) <= 159 for c in text)  # C0, DEL, C1
    assert chunks.canonical(text.encode("utf-8")) == text  # normalising twice changes nothing


def test_bytes_that_are_not_utf8_are_read_as_windows_1252() -> None:
    dashed = "café \u2013 résumé"  # an en dash: 0x96 in Windows-1252, undefined in Latin-1
    assert chunks.canonical(dashed.encode("cp1252")) == dashed
    assert chunks.canonical(b"\xef\xbb\xbfplain") == "plain"  # a byte-order mark is dropped
    assert chunks.decode(b"\x81\x8d") == "\x81\x8d"  # undefined in 1252: Latin-1, never an error
    assert chunks.canonical(b"a\x81b\x9fc") == "a b c"  # C1 control characters become spaces


def test_utf8_with_a_stray_byte_stays_utf8() -> None:
    text = "Borrower\u2019s caf\u00e9 and r\u00e9sum\u00e9 " * 20
    damaged = text.encode("utf-8") + b"\xa0end"  # one byte that is not UTF-8
    assert chunks.canonical(damaged) == text + "\ufffdend"  # not mojibake of every accent
    assert chunks.canonical("caf\u00e9 \xa0".encode("cp1252")) == "caf\u00e9 \xa0"  # no valid UTF-8: 1252


@settings(max_examples=300, deadline=None)
@given(raw=DOCUMENT, open_text=st.booleans())
def test_spans_are_ordered_trimmed_bounded_and_cover_every_paragraph(raw: str, open_text: bool) -> None:
    _, text = _text(raw)
    got = chunks.spans(text, open_text=open_text)
    paras = list(chunks.paragraphs(text))
    for i, (a, b) in enumerate(got):
        nxt = got[i + 1] if i + 1 < len(got) else None
        assert 0 <= a < b <= len(text)
        assert not text[a].isspace() and not text[b - 1].isspace()
        assert nxt is None or b <= nxt[0]
        longest_run = max(len(w) for w in text[a:b].split())
        assert b - a <= MAX_SPAN + MIN_SPAN or longest_run > MAX_SPAN - MIN_SPAN
    if len(got) > 1:
        assert all(b - a >= MIN_SPAN for a, b in got)
    if got or open_text:
        assert all(any(a <= p and q <= b for a, b in got) for p, q in paras)  # no paragraph left out
    elif paras:
        assert paras[-1][1] - paras[0][0] < MIN_SPAN  # dropped only when the whole text is short
    assert got == chunks.spans(text, open_text=open_text)  # the same text, the same spans


def test_paragraphs_join_up_to_the_target_and_long_ones_are_cut_at_a_sentence() -> None:
    para = "word " * 50  # 250 characters
    text = "\n\n".join([para.strip()] * 9)
    got = chunks.spans(text)
    assert all(b - a <= TARGET for a, b in got)
    assert [text[a:b].count("\n\n") for a, b in got] == [3, 3, 0]  # four, four and one paragraph
    sentence = "This is one sentence of the long paragraph. "
    long_text = (sentence * 60).strip()  # about 2,600 characters, no paragraph break
    cut = chunks.spans(long_text)
    assert len(cut) > 1 and all(long_text[a:b].endswith(".") for a, b in cut)
    run = "x" * (MAX_SPAN * 2)
    assert chunks.spans(run) == [(0, len(run))]  # nothing to cut at: left whole


def test_a_short_document_has_a_chunk_only_when_open() -> None:
    assert chunks.spans("A short open abstract.") == []
    assert chunks.spans("A short open abstract.", open_text=True) == [(0, 22)]
    tail = "a" * (MIN_SPAN - 1)
    text = ("word " * 260).strip() + "\n\n" + tail
    assert chunks.spans(text)[-1][1] == len(text)  # a short last paragraph joins the chunk before


def test_chunk_ids_pages_and_sections() -> None:
    body = ("Text of the section, long enough to stand as a chunk of its own. " * 5).strip()
    raw = f"I. INTRODUCTION\n\n{body}\f\nA. Project Development Objective\n\n{body}\n\n{body}".encode()
    got = chunks.chunk(raw)
    doc = hashlib.sha256(raw).hexdigest()
    assert [c.doc for c in got] == [doc] * len(got)
    first = got[0]
    key = f"{doc}|norm-1|chunk-1|{first.start}|{first.end}"
    assert first.id == hashlib.sha256(key.encode()).hexdigest()[:16]
    text = chunks.canonical(raw)
    assert first.text_sha256 == hashlib.sha256(text[first.start : first.end].encode()).hexdigest()
    assert (first.section, first.page) == ("I. INTRODUCTION", 1)
    assert (got[-1].section, got[-1].page) == ("A. Project Development Objective", 2)
    assert len({c.id for c in got}) == len(got)
    assert chunks.chunk(raw.replace(b"\f", b"\n"))[0].page is None  # no page breaks: no pages


def test_a_heading_is_a_short_numbered_or_capital_line_not_a_sentence() -> None:
    text = "1.2 Background\nTHE PROJECT\nThis line ends with a stop.\nB. Costs and Financing\n" + "X" * 100
    assert chunks.headings(text)[1] == ["1.2 Background", "THE PROJECT", "B. Costs and Financing"]


@pytest.mark.parametrize(
    "line",
    [
        "1. Introduction",
        "3.4. Delivery Monitoring and Sustainability Rating: Moderate",
        "6.3.1 Agricultural Research",
        "VII. Safeguard Policies (including public consultation)",
        "A. Project components",
        "STRATEGIC CONTEXT AND RATIONALE",
    ],
)
def test_real_headings_are_headings(line: str) -> None:
    assert chunks.headings(line)[1] == [line]


@pytest.mark.parametrize(
    "line",
    [
        "212. Reporting for each district will follow the rules of the ministry",  # paragraph 212
        "6. The review found that the planned procurement arrangements for the works",  # long: runs on
        "14. The terms of the grants to the districts are listed below:",  # a lead-in
        "2.1 Extra Feeder Roads Programme 12,500 8 0.40",  # a table row
        "4. Average loan per household 2,150",
        "LAKESIDE",  # a map label
        "R IV ERSIDE",
        "A B C D E F G H I J",  # column labels
        "IBRD 28097P",
        "P111155",
    ],
)
def test_paragraphs_rows_and_labels_are_not_headings(line: str) -> None:
    assert chunks.headings(line)[1] == []


def test_a_running_header_is_not_a_section() -> None:
    header = "NORTHERN RURAL ROADS IMPROVEMENT PROJECT"  # an invented title
    once = f"{header}\n\nI. Introduction\n\n"
    assert chunks.headings(once)[1] == [header, "I. Introduction"]
    assert chunks.headings((once * 4).replace("I. Introduction", "Body text."))[1] == []
    assert chunks.headings(f"{header}\n" * 3)[1] == [header] * 3  # up to MAX_REPEATS times, kept


def test_a_windows_line_end_is_one_line_end() -> None:
    assert chunks.canonical(b"one\r\ntwo\rthree\n") == "one\ntwo\nthree\n"


def test_a_short_last_chunk_joins_the_one_before() -> None:
    body = "\n\n".join(["word " * 50] * 4)  # about 1,000 characters
    text = body + "\n\nA. Annex\n\nTail words."  # the heading starts a chunk of 21 characters
    assert chunks.spans(text) == [(0, len(text))]


def test_a_numbered_line_that_runs_on_in_lower_case_is_a_paragraph() -> None:
    assert chunks.headings("12. The Borrower has asked\nthat the grant be extended.")[1] == []
    assert chunks.headings("12. The Borrower\nThe Borrower asked for more.")[1] == ["12. The Borrower"]


def test_a_heading_inside_a_paragraph_starts_a_chunk_and_names_its_section() -> None:
    intro = "1. Introduction\nA short introduction."
    body = "Background sentence number one goes here. " * 18  # about 760 characters
    text = f"{intro}\n\n2. Background\n{body.strip()}"  # no blank line after the second heading
    got = chunks.chunk(text.encode("utf-8"))
    assert len(got) == 1  # the short introduction must join the next piece (a chunk is at least 200 long)
    assert got[0].section == "2. Background"  # the heading over most of the chunk, not the first one
    long_intro = "1. Introduction\n" + "Introductory sentence goes here. " * 12
    two = chunks.chunk(f"{long_intro.strip()}\n2. Background\n{body.strip()}".encode())
    assert [c.section for c in two] == ["1. Introduction", "2. Background"]  # the heading starts a chunk


@settings(max_examples=200, deadline=None)
@given(
    st.lists(st.tuples(PARAGRAPH, st.sampled_from(["\n\n", "\f" * 40, "\n \n" + " " * 3000])), max_size=20)
)
def test_a_chunk_is_bounded_when_white_space_runs_count_once(parts: list[tuple[str, str]]) -> None:
    text = chunks.canonical("".join(p + sep for p, sep in parts).encode())
    for a, b in chunks.spans(text):
        piece = text[a:b]
        assert chunks.compact_length(piece) <= MAX_SPAN + 2 * MIN_SPAN or not any(c.isspace() for c in piece)


def test_a_column_of_figures_with_no_spaces_is_cut_at_its_line_breaks() -> None:
    column = "\n".join(f"{i:04d}-{i * 7 % 10_000:04d}" for i in range(400))  # 3,999 characters, no space
    got = chunks.spans(column)
    assert len(got) > 1 and all(b - a <= MAX_SPAN for a, b in got)
    assert all(column[b] == "\n" for _, b in got[:-1])


@pytest.mark.parametrize(
    "lead_in", ["2. The Main Components Are:", "KEY RESULTS INCLUDE:", "B. Risks;", "C. Scope,"]
)
def test_a_lead_in_ending_in_punctuation_is_not_a_heading(lead_in: str) -> None:
    assert chunks.headings(lead_in)[1] == []
    assert chunks.headings(lead_in.rstrip(":;,"))[1] == [lead_in.rstrip(":;,")]


def test_a_paragraph_numbered_over_twenty_is_not_a_heading() -> None:
    assert chunks.headings("21. The Lessons Learned")[1] == []
    assert chunks.headings("20. The Lessons Learned")[1] == ["20. The Lessons Learned"]
