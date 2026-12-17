"""(f)'s document checks (D-027, A2): who a text names, the two checks, the local scan, its results."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kglab import chunks, documents
from kglab.documents import DocumentRecord, OpenText
from kglab.feasibility import doccheck as dc
from kglab.feasibility import facts
from kglab.feasibility import templates as tp


def template(
    tid: str = "f-x", patterns: tuple[str, ...] = ("board approv",), category: str = "f"
) -> tp.Template:
    return tp.Template(
        tid, tid, category, "", "", "", "", False, "{project}", "absent", "", "", "", 1, True, "none",
        (tp.Slot("project", "project", "id"), tp.Slot("currency", "currency", "id")), "", "",
        Path(f"{tid}.toml"), document_patterns=patterns,
    )  # fmt: skip


def found(records: Mapping[str, tuple[str, tuple[tuple[str, bool], ...]]]) -> facts.Facts:
    """Facts with only what the check reads: per record, its printed id and its documents (id, local)."""
    return cast(
        facts.Facts,
        SimpleNamespace(
            records={
                r: SimpleNamespace(
                    id=r, identifier=i, documents=tuple(SimpleNamespace(id=d, local=lo) for d, lo in docs)
                )
                for r, (i, docs) in records.items()
            }
        ),
    )


def text(doc: str, body: str) -> OpenText:
    return OpenText(doc, "worldbank", doc.split("-")[1], doc.split("-")[2], doc.split("-")[2], "k", body)


def row(doc: str, raw: bytes, project: str = "P1") -> DocumentRecord:
    sha = hashlib.sha256(raw).hexdigest()
    return DocumentRecord(doc, project, "pad", "", "", "", "", "", f"t/{doc}", sha, len(raw), 0, "")


# ---------------------------------------------------------------------------------------------- who is named


def test_a_printed_id_is_named_only_as_a_whole_token_with_its_case() -> None:
    namer = dc.Namer({"wb-P1": "P123456", "iati-x": "GB-1-2034", "wb-P2": "P12345"})
    assert namer.named("see (P123456), and GB-1-2034.") == {"wb-P1", "iati-x"}
    assert namer.named("P1234567 xP123456 p123456 GB-1-20345 GB-1-2034a GB-9-9999.") == set()
    assert namer.named("P12345-A and P123456") == {"wb-P2", "wb-P1"}  # a hyphen ends a token
    assert namer.named("GB-1-2034") == {"iati-x"}  # at the very end of the text
    assert namer.named("éP123456é") == {"wb-P1"}  # a letter outside ASCII is no part of a token
    with pytest.raises(dc.DocumentCheckError, match="does not start with a letter or digit"):
        dc.Namer({"r": "-P1"})


# -------------------------------------------------------------------------------------------- the two checks


def test_a_local_document_fails_first_and_unread() -> None:
    check = dc.DocumentCheck(frozenset({"wb-P1"}), {"wb-P1": ("board approval",)}, {}, {})
    assert check.failed(template(), ["wb-P1"]) == "local-document"
    assert check.failed(template(), ["wb-P2", "wb-P1"]) == "local-document"  # any anchor


def test_the_patterns_read_the_anchors_own_fields_each_alone_and_the_chunks_that_name_it() -> None:
    piece = dc.Piece("wb-P9-pdo", "c1", "P2's Board Approval came late", "wb-P9")
    check = dc.DocumentCheck(frozenset(), {"wb-P1": ("the board", "approval")}, {"wb-P2": (piece,)}, {})
    assert check.failed(template(), ["wb-P1"]) is None  # the pattern never spans two fields
    assert check.failed(template(patterns=("board",)), ["wb-P1"]) == "document"
    assert check.failed(template(), ["wb-P2"]) == "document"  # another record's chunk naming it
    assert check.failed(template(patterns=("approval date",)), ["wb-P2"]) is None
    assert check.failed(template(patterns=("came late", "nothing")), ["wb-P2"]) == "document"  # any pattern


def test_a_local_hit_fails_only_its_own_template_and_anchor() -> None:
    check = dc.DocumentCheck(frozenset(), {}, {}, {"f-x": frozenset({("wb-P1", "wds-1", "c")})})
    assert check.failed(template(), ["wb-P1"]) == "document"
    assert check.failed(template(), ["wb-P2"]) is None
    assert check.failed(template("f-y"), ["wb-P1"]) is None


def test_a_binding_with_no_project_slot_is_refused() -> None:
    with pytest.raises(dc.DocumentCheckError, match="no project slot"):
        dc.DocumentCheck(frozenset(), {}, {}, {}).failed(template(), [])
    assert dc.anchors(template(), {"project": "wb-P1", "currency": "currency-USD"}) == ["wb-P1"]


def test_the_check_is_built_from_the_records_documents_and_the_open_text() -> None:
    world = found(
        {
            "wb-P1": ("P1", (("wb-P1-pdo", False), ("wds-1", True))),
            "wb-P2": ("P2", (("wb-P2-abstract", False),)),
            "wb-P3": ("P3", ()),
        }
    )
    texts = [text("wb-P1-pdo", "Unlike P2 and P3, approved."), text("wb-P2-abstract", "Unlike P2 itself.")]
    check = dc.of(world, texts, {})
    assert check.local == {"wb-P1"}
    assert check.own == {"wb-P1": ("Unlike P2 and P3, approved.",), "wb-P2": ("Unlike P2 itself.",)}
    assert {r: [p.doc for p in ps] for r, ps in check.naming.items()} == {
        "wb-P2": ["wb-P1-pdo"],  # not its own field
        "wb-P3": ["wb-P1-pdo"],
    }
    piece = check.naming["wb-P3"][0]
    raw = texts[0].raw
    assert (piece.chunk, piece.owner) == (chunks.chunk(raw, open_text=True)[0].id, "wb-P1")
    assert dc.unlisted(world) == {"wb-P2": "P2", "wb-P3": "P3"}
    with pytest.raises(dc.DocumentCheckError, match="no record lists"):
        dc.of(world, [*texts, text("wb-P4-pdo", "x")], {})


# ------------------------------------------------------------------------------------------ the results file

PAD = " ".join(["The project continued its work in the field as planned."] * 30)  # chunks have a least size
RAW = (
    f"Introduction\n\n{PAD} The loan for P2 was signed.\n\n"
    f"{PAD} Board approval of P3 came in May.\n\n{PAD} P4."
).encode()


def test_the_scan_finds_the_chunks_that_name_a_record_and_hold_a_pattern() -> None:
    index = [row("wds-1", RAW), row("wds-1", RAW, "P7"), row("wds-2", b"Nothing here.")]
    pool = [template(), template("f-y", ("signed",)), template("b-z", ("loan",), "b")]
    results = dc.scan(
        index, lambda d: RAW if d.id == "wds-1" else b"Nothing here.", {"r2": "P2", "r3": "P3"}, pool
    )
    text_ = chunks.canonical(RAW)
    by_chunk = {text_[c.start : c.end]: c.id for c in chunks.chunk(RAW)}
    signed = next(c for t, c in by_chunk.items() if "signed" in t)
    approval = next(c for t, c in by_chunk.items() if "Board approval" in t)
    assert results == {
        "decision": "D-027, A2.3",
        "documents": {
            "wds-1": hashlib.sha256(RAW).hexdigest(),
            "wds-2": hashlib.sha256(b"Nothing here.").hexdigest(),
        },
        "templates": {
            "f-x": {"patterns_sha256": dc.patterns_sha256(pool[0]), "hits": [["r3", "wds-1", approval]]},
            "f-y": {"patterns_sha256": dc.patterns_sha256(pool[1]), "hits": [["r2", "wds-1", signed]]},
        },
    }
    assert "signed" not in json.dumps(results["templates"]["f-y"]["hits"])  # ids only, never text


def test_the_scan_refuses_a_missing_text_or_one_that_differs_from_the_index() -> None:
    with pytest.raises(dc.DocumentCheckError, match="not on this machine"):
        dc.scan([row("wds-1", RAW)], lambda _d: None, {}, [])
    with pytest.raises(dc.DocumentCheckError, match="SHA-256 is not the index"):
        dc.scan([row("wds-1", RAW)], lambda _d: RAW + b" ", {}, [])


def test_the_results_load_only_if_they_cover_the_index_and_the_pools_f(tmp_path: Path) -> None:
    index = [row("wds-1", RAW)]
    pool = [template(), template("b-z", category="b")]
    path = tmp_path / "document-check.json"
    with pytest.raises(dc.DocumentCheckError, match="is missing"):
        dc.load(index, pool, path)
    path.write_text(dc.text(dc.scan(index, lambda _d: RAW, {"r3": "P3"}, pool)), encoding="utf-8")
    canonical = chunks.canonical(RAW)
    approval = next(c.id for c in chunks.chunk(RAW) if "Board approval" in canonical[c.start : c.end])
    assert dc.load(index, pool, path) == {"f-x": frozenset({("r3", "wds-1", approval)})}
    for other in ([], [*index, row("wds-2", b"x")], [replace(index[0], sha256="0" * 64)]):
        with pytest.raises(dc.DocumentCheckError, match="cover exactly"):
            dc.load(other, pool, path)
    for changed in ([template(patterns=("board",))], [], [template(), template("f-y")]):
        with pytest.raises(dc.DocumentCheckError, match="stale"):
            dc.load(index, changed, path)


def test_the_committed_results_cover_the_committed_index_and_pool() -> None:
    """CI's half of A2.3: the local scan read every indexed document, as the index hashes it, with the
    pool's (f) patterns. A change to either needs a new local scan."""
    pool = tp.load_pool()
    index = documents.read_index()
    hits = dc.load(index, pool)
    assert set(hits) == {t.id for t in pool if t.category == "f"}
    ids = {d.id for d in index}
    assert all(doc in ids for found_ in hits.values() for _a, doc, _c in found_)
