"""(e)'s strata, heading check and results file (D-027, A1.2 to A1.4)."""

from __future__ import annotations

import hashlib
import inspect
import json
from dataclasses import replace
from pathlib import Path

import pytest

from kglab import documents, paths
from kglab.documents import DocumentRecord
from kglab.feasibility import frame_kinds, world
from kglab.feasibility import headings as hd

PID = b"Project Information Document\n\nA. Country Context\nIt grew.\n\nB. Implementation\nIt is run.\n"
PAD = b"I. STRATEGIC CONTEXT\nText.\n\nLessons Learned\nMore text.\n"
CODES = {"P1": "IPF", "P2": "DPL", "P3": None}


def row(doc: str, project: str, doc_type: str, date: str, raw: bytes) -> DocumentRecord:
    sha = hashlib.sha256(raw).hexdigest()
    return DocumentRecord(doc, project, doc_type, "", date, "", "", "", f"t/{doc}", sha, len(raw), 0, "")


INDEX = [
    row("wds-1", "P1", "pad", "2010-01-01", PAD),
    row("wds-1", "P2", "pad", "2010-01-01", PAD),  # a document of two projects, one of them not investment
    row("wds-2", "P1", "pid", "2019-01-01", PID),
    row("wds-3", "P3", "icr", "2015-01-01", b"x"),  # no instrument code: no stratum
]
TEXTS = {"t/wds-1": PAD, "t/wds-2": PID, "t/wds-3": b"x"}


def test_a_stratum_comes_from_the_committed_fields_and_a_shared_document_needs_every_project() -> None:
    found = hd.strata(INDEX, CODES)
    assert set(found) == {"wds-1", "wds-2"}
    assert found["wds-1"].listed == set(frame_kinds.kinds_for("pad", "2010-01-01", "IPF"))
    assert found["wds-1"].every == frozenset()  # the DPL project's stratum gives no PAD kind
    assert found["wds-2"].every == {"context-problem", "implementation-arrangements", "safeguards-design"}
    with pytest.raises(hd.HeadingsError, match="disagree"):
        hd.strata([*INDEX, replace(INDEX[0], project="P9", date="2011-01-01")], CODES)


def test_the_heading_rule_finds_the_kinds_of_a_documents_stratum() -> None:
    kinds = ("context-problem", "implementation-arrangements", "safeguards-design")
    assert hd.found("pid", kinds, PID) == ["context-problem", "implementation-arrangements"]
    assert hd.found("pad", ("context-problem", "design-lessons", "appraisal-risks"), PAD) == [
        "context-problem",
        "design-lessons",
    ]
    assert hd.found("pad", ("implementation-arrangements",), b"Implementation\n") == []  # PID's pattern only


def test_the_scan_reads_each_document_with_a_stratum_and_writes_no_text() -> None:
    results = hd.scan(INDEX, CODES, TEXTS.get)
    assert results == {
        "decision": "D-027, A1.4",
        "documents": {
            "wds-1": {"sha256": INDEX[0].sha256, "kinds": ["context-problem", "design-lessons"]},
            "wds-2": {"sha256": INDEX[2].sha256, "kinds": ["context-problem", "implementation-arrangements"]},
        },
    }
    assert "Lessons" not in hd.text(results)
    with pytest.raises(hd.HeadingsError, match="not on this machine"):
        hd.scan(INDEX, CODES, {"t/wds-1": PAD}.get)
    with pytest.raises(hd.HeadingsError, match="SHA-256 is not the index"):
        hd.scan(INDEX, CODES, (TEXTS | {"t/wds-2": PID + b" "}).get)


def test_the_file_loads_only_if_it_covers_the_strata_with_their_hashes_and_kinds(tmp_path: Path) -> None:
    path = tmp_path / "headings.json"
    with pytest.raises(hd.HeadingsError, match="is missing"):
        hd.load(INDEX, CODES, path)
    good = hd.scan(INDEX, CODES, TEXTS.get)
    path.write_text(hd.text(good), encoding="utf-8")
    kinds = hd.load(INDEX, CODES, path)
    assert kinds.heading("wds-2", "implementation-arrangements")
    assert not kinds.heading("wds-2", "safeguards-design")
    assert not kinds.heading("wds-9", "context-problem")
    docs = good["documents"]
    for bad, reason in (
        ({"wds-1": docs["wds-1"]}, "cover exactly"),
        (docs | {"wds-3": {"sha256": INDEX[3].sha256, "kinds": []}}, "cover exactly"),
        (docs | {"wds-1": {"sha256": "0" * 64, "kinds": []}}, "hash is not the index"),
        (docs | {"wds-2": {"sha256": INDEX[2].sha256, "kinds": ["achievement"]}}, "does not give"),
    ):
        path.write_text(json.dumps({"documents": bad}), encoding="utf-8")
        with pytest.raises(hd.HeadingsError, match=reason):
            hd.load(INDEX, CODES, path)


def test_a_pairs_candidates_must_be_exactly_its_strata_documents() -> None:
    kinds = hd.Kinds(hd.strata(INDEX, CODES), {})
    assert kinds.candidates("pid", "context-problem") == {"wds-2"}
    assert kinds.candidates("pad", "context-problem") == frozenset()  # wds-1 is not for every project
    kinds.check_candidates("e-x", "pid", "context-problem", ["wds-2"])
    for given in ([], ["wds-2", "wds-1"]):
        with pytest.raises(hd.HeadingsError, match="not the documents of its stratum"):
            kinds.check_candidates("e-x", "pid", "context-problem", given)


def test_the_census_reads_the_committed_file_never_the_local_text() -> None:
    """A1.4: the committed file covers the committed index; the census path holds no reader of local text."""
    codes = frame_kinds.instrument_codes(paths.REPO / "data" / "normalised" / "worldbank.jsonl")
    kinds = hd.load(documents.read_index(), codes)
    assert kinds.found and set(kinds.found) == set(kinds.strata)
    for source in (inspect.getsource(world), inspect.getsource(hd.load), inspect.getsource(hd.Kinds)):
        assert not any(word in source for word in ("RawCache", "RAW_DIR", "text_key", "data/raw"))
