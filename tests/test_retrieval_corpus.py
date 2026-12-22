"""The retrievable units: local-use chunks (checked three ways), open-text chunks, fact sheets, and the corpus
manifest SHA (kglab.retrieval.corpus). Every text here is synthetic."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path

import pytest

from kglab import chunks, documents, tables
from kglab.retrieval import RetrievalError
from kglab.retrieval import corpus as corpus_mod
from kglab.retrieval.corpus import Corpus, Unit, local_units, make_corpus
from tests._retrieval_fake import DOC_TYPES, SCOPE, local_document, open_text, synthetic_corpus


def test_a_local_chunk_is_read_from_its_document_and_carries_d015s_ids(tmp_path: Path) -> None:
    record, raw = local_document(1, tmp_path)
    got = list(local_units([record], lambda r: raw, tmp_path, DOC_TYPES))
    expected = chunks.chunk(raw)
    assert len(got) == len(expected) >= 2
    text = chunks.canonical(raw)
    for (unit, piece), c in zip(got, expected, strict=True):
        assert unit.id == f"chunk:{record.id}:{c.id}"
        assert unit.kind == "local" and unit.doc == record.id and unit.projects == ("wb-P900001",)
        assert piece == text[c.start : c.end]
        assert unit.text_sha256 == c.text_sha256 == hashlib.sha256(piece.encode()).hexdigest()
        assert unit.header == f"Project Appraisal Document {record.id} of project P900001\n"


def test_a_document_shared_by_two_projects_is_read_once_for_both(tmp_path: Path) -> None:
    record, raw = local_document(1, tmp_path)
    reads: list[str] = []

    def read(r: object) -> bytes:
        reads.append("read")
        return raw

    other = dataclasses.replace(record, project="P900009")
    units = [u for u, _ in local_units([record, other], read, tmp_path, DOC_TYPES)]
    assert reads == ["read"]
    assert {u.projects for u in units} == {("wb-P900001", "wb-P900009")}
    assert units[0].header.endswith("of project P900001, P900009\n")


@pytest.mark.parametrize("fault", ["bytes", "digest", "missing-list", "chunk-text"])
def test_any_mismatch_with_the_index_stops_the_run_and_names_only_the_document(
    tmp_path: Path, fault: str
) -> None:
    record, raw = local_document(1, tmp_path)
    path = tmp_path / f"{record.id}.jsonl"
    if fault == "bytes":
        raw = raw.replace(b"grid", b"GRID", 1) if b"grid" in raw else raw + b" extra"
    elif fault == "digest":
        record = dataclasses.replace(record, chunks_sha256="0" * 64)
    elif fault == "missing-list":
        path.unlink()
    else:  # the list's first chunk claims another text (and the index agrees with the list)
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        rows[0]["text_sha256"] = "f" * 64
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        listed = corpus_mod.read_chunk_list(path)
        record = dataclasses.replace(record, chunks_sha256=documents.chunk_digest(listed))
    with pytest.raises(RetrievalError, match=record.id) as info:
        list(local_units([record], lambda r: raw, tmp_path, DOC_TYPES))
    assert "grid" not in str(info.value).lower().replace(record.id, "")  # no document words in the error


def test_a_document_with_no_chunks_contributes_no_units(tmp_path: Path) -> None:
    record, raw = local_document(1, tmp_path)
    empty = dataclasses.replace(
        record, id="wds-999999", chunks=0, chunks_sha256=hashlib.sha256(b"").hexdigest()
    )
    assert list(local_units([empty], lambda r: raw, tmp_path, DOC_TYPES)) == []
    (tmp_path / "wds-999999.jsonl").write_text("", encoding="utf-8")  # an empty list on disk: the same
    assert list(local_units([empty], lambda r: raw, tmp_path, DOC_TYPES)) == []


def test_open_text_is_cut_as_the_graph_cuts_it() -> None:
    o = open_text(0)
    got = list(corpus_mod.open_units([o], {"abstract": "Project abstract"}))
    expected = chunks.chunk(o.raw, open_text=True)
    assert [u.id for u, _ in got] == [f"chunk:{o.id}:{c.id}" for c in expected]
    assert all(u.kind == "open" and u.projects == ("wb-P900001",) for u, _ in got)
    assert got[0][0].header == f"Project abstract {o.id} of project P900001\n"


def test_the_corpus_is_sorted_by_id_and_its_manifest_sha_follows_every_unit(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path)
    assert [u.id for u in c.units] == sorted(u.id for u in c.units)
    counts = c.counts()
    assert counts["local"] >= 4 and counts["open"] == 2 and counts["factsheet"] == 2
    assert counts["total"] == len(c) == sum(counts[k] for k in corpus_mod.KINDS)
    assert c.positions[c.units[3].id] == 3
    again = synthetic_corpus(tmp_path / "again")
    assert again.manifest_sha256 == c.manifest_sha256  # the same inputs, the same SHA
    pairs = list(zip(c.units, c.texts, strict=True))
    first, text = pairs[0]
    changed = dataclasses.replace(first, text_sha256=corpus_mod.sha256(text + "!"))
    other = make_corpus([(changed, text + "!"), *pairs[1:]], SCOPE)
    assert other.manifest_sha256 != c.manifest_sha256
    assert make_corpus(pairs, "1" * 64).manifest_sha256 != c.manifest_sha256  # the scope is in it (D-002)
    assert (
        make_corpus(reversed(pairs), SCOPE).manifest_sha256 == c.manifest_sha256
    )  # input order does not matter


def test_the_indexed_text_is_the_header_and_the_text_unless_headers_are_off(tmp_path: Path) -> None:
    c = synthetic_corpus(tmp_path)
    i = next(i for i, u in enumerate(c.units) if u.kind == "local")
    assert c.indexed_text(i, headers=True) == c.units[i].header + c.texts[i]
    assert c.indexed_text(i, headers=False) == c.texts[i]
    j = next(i for i, u in enumerate(c.units) if u.kind == "factsheet")
    assert c.indexed_text(j, headers=True) == c.texts[j]  # a fact sheet has no header


def test_a_corpus_refuses_a_text_that_does_not_match_its_hash_and_unsorted_or_repeated_ids() -> None:
    unit = Unit("factsheet:wb-P1", "factsheet", None, ("wb-P1",), corpus_mod.sha256("a"))
    with pytest.raises(RetrievalError, match="does not match"):
        make_corpus([(unit, "b")], SCOPE)
    with pytest.raises(ValueError, match="sorted"):
        Corpus((unit, unit), ("a", "a"), SCOPE)
    with pytest.raises(ValueError, match="one text per unit"):
        Corpus((unit,), (), SCOPE)


def test_raw_reader_reports_a_missing_text_without_its_contents(tmp_path: Path) -> None:
    record, _ = local_document(1, tmp_path)
    manifest = tmp_path / "documents.jsonl"
    manifest.write_text("", encoding="utf-8")
    read = corpus_mod.raw_reader(tmp_path / "raw", manifest)
    with pytest.raises(RetrievalError, match=f"{record.id}: MissingFromCacheError"):
        read(record)


def test_doc_type_labels_come_from_the_vocabulary() -> None:
    labels = corpus_mod.doc_type_labels()
    assert labels["pad"] == "Project Appraisal Document"
    assert {"pid", "icr", "icr-review", "abstract", "pdo", "iati-description"} <= set(labels)


def test_the_open_corpus_loads_from_the_repository_alone() -> None:
    c = corpus_mod.load_corpus(local=False)
    counts = c.counts()
    assert counts["local"] == 0
    assert counts["open"] == 2305  # D-015: the open slice's chunks
    t = tables.read_tables()
    assert counts["factsheet"] == len(t.worldbank) + len(t.iati)  # one per project in scope
    assert len({u.id for u in c.units}) == len(c)


def test_the_whole_corpus_adds_the_local_chunks_read_through_the_index(tmp_path: Path) -> None:
    rows, raws = [], {}
    for seed in (1, 2):
        record, raw = local_document(seed, tmp_path / "chunks")
        rows.append(record)
        raws[record.id] = raw
    index = tmp_path / "worldbank.jsonl"
    documents.write_index(rows, index)
    c = corpus_mod.load_corpus(
        index_path=index, chunks_dir=tmp_path / "chunks", read_raw=lambda r: raws[r.id]
    )
    assert c.counts()["local"] == sum(r.chunks for r in rows)
    assert c.counts()["open"] == 2305
