"""The document corpus (decision D-015): the WDS fetcher, the selection rule, the local index, the open text
and what the builder writes. Network calls go to a mock transport."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs
from xml.etree import ElementTree as ET

import httpx
import pytest
from hypothesis import given
from hypothesis import strategies as st
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import DCTERMS

from kglab import build, chunks, cli, documents, shacl
from kglab import tables as tables_module
from kglab.fetch import documents as wds
from kglab.fetch.cache import MissingFromCacheError, RawCache
from kglab.fetch.http import PoliteClient
from kglab.namespaces import KGL, KGV
from kglab.normalise import iati
from kglab.tables import IatiRow, WbRow

from .test_build import AFDB, AFDB_XML, MANIFEST, PAGE_KE, REG, tables, union, wb_project

PAD_TEXT = ("1. INTRODUCTION\n\n" + "The project extends the grid to rural households. " * 30 + "\n\n") * 3


def _doc(i: int, docty: str = "Project Appraisal Document", **over: Any) -> dict[str, Any]:
    d = {
        "id": str(i),
        "docty": docty,
        "docdt": f"20{10 + i % 10:02d}-05-0{1 + i % 8}T00:00:00Z",
        "lang": "English",
        "txturl": f"http://documents.example.org/text/{i}.txt",
        "url": f"http://documents.example.org/curated/{i}",
        "repnb": f"PAD{i}",
        "display_title": f"Kenya - Grid project {i}",
        "projectid": "P000001",
        "pdfurl": "dropped",
        "guid": "dropped",
        "entityids": {"entityid": "dropped"},
        "authr": "A PERSON'S NAME (never kept)",
    }
    d.update(over)
    return d


def _page(*docs: dict[str, Any], total: int | None = None) -> bytes:
    listed: dict[str, Any] = {f"D{d['id']}": d for d in docs}
    listed["facets"] = {}
    return json.dumps({"total": len(docs) if total is None else total, "documents": listed}).encode()


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> PoliteClient:
    return PoliteClient(transport=httpx.MockTransport(handler), monotonic=lambda: 0.0, sleep=lambda _s: None)


def _cache(tmp_path: Path) -> RawCache:
    return RawCache(tmp_path / "raw", tmp_path / "documents.jsonl")


def _meta(i: int, **over: Any) -> wds.DocumentMeta:
    return wds.parse_metadata(_page(_doc(i, **over)), str(over.get("projectid", "P000001")).split(",")[0])[0]


# ------------------------------------------------------------------------------------------------ metadata


def test_metadata_keeps_the_allow_listed_fields_and_core_types_only() -> None:
    page = _page(_doc(1), _doc(2, "Procurement Plan"), _doc(3, "Staff Appraisal Report"))
    got = wds.parse_metadata(page, "P000001")
    assert [(d.id, d.doc_type, d.wds_type) for d in got] == [
        ("wds-1", "pad", "Project Appraisal Document"),
        ("wds-3", "pad", "Staff Appraisal Report"),
    ]
    d = got[0]
    assert (d.title, d.date, d.language, d.report_number) == (
        "Kenya - Grid project 1",
        "2011-05-02",
        "English",
        "PAD1",
    )
    assert "PERSON" not in repr(got)  # an author field is never read
    assert set(wds.FIELDS) == wds.KEPT and "authr" not in wds.KEPT


def test_a_document_shared_by_several_projects_belongs_to_each() -> None:
    page = _page(_doc(1, projectid="P000009,P000001"))
    assert [d.project for d in wds.parse_metadata(page, "P000001")] == ["P000001"]
    assert [d.project for d in wds.parse_metadata(page, "P000009")] == ["P000009"]


@pytest.mark.parametrize("other", ["P000002", "P0000011", "", "P000001X"])
def test_a_document_of_another_project_is_refused(other: str) -> None:
    with pytest.raises(ValueError, match="belongs to"):
        wds.parse_metadata(_page(_doc(1, projectid=other)), "P000001")


def test_a_page_that_does_not_hold_every_document_is_refused() -> None:
    with pytest.raises(ValueError, match="lists 3 documents but returned 1"):
        wds.parse_metadata(_page(_doc(1), total=3), "P000001")


@pytest.mark.parametrize(
    ("body", "match"),
    [
        (b"[]", "not a WDS document list"),
        (b'{"documents": ["x"]}', "not a WDS document list"),
        (_page(_doc(1, id="")), "no WDS id"),
        (_page(_doc(1, id="12a")), "no WDS id"),
        (b"<html>maintenance</html>", "Expecting value"),
    ],
)
def test_a_page_that_is_not_a_document_list_is_refused(body: bytes, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        wds.parse_metadata(body, "P000001")


def test_a_document_of_another_type_needs_no_id() -> None:
    assert wds.parse_metadata(_page(_doc(1), _doc(2, "Procurement Plan", id="")), "P000001")[0].id == "wds-1"


def test_the_request_names_its_fields_and_one_project() -> None:
    q = wds.params_for("P000001")
    assert q["proid"] == "P000001" and q["fl"].split(",") == list(wds.FIELDS)
    assert int(q["rows"]) == wds.ROWS and q["os"] == "0"


# ------------------------------------------------------------------------------------------------ selection


def test_selection_is_one_english_text_document_per_type_the_latest() -> None:
    docs = [
        _meta(1, docdt="2015-01-01"),
        _meta(2, docdt="2016-01-01"),  # later: chosen
        _meta(3, docdt="2017-01-01", lang="French"),  # not English
        _meta(4, docdt="2018-01-01", txturl=""),  # no text version
        _meta(5, docty="Project Information Document", docdt="2014-01-01"),
        _meta(6, docdt="2016-01-01", projectid="P000002"),
    ]
    assert [(d.project, d.id) for d in wds.select(docs)] == [
        ("P000001", "wds-2"),
        ("P000001", "wds-5"),
        ("P000002", "wds-6"),
    ]


def test_a_date_tie_goes_to_the_higher_wds_id_whatever_the_order() -> None:
    a, b = _meta(9, docdt="2016-01-01"), _meta(10, docdt="2016-01-01")
    assert [d.id for d in wds.select([a, b])] == [d.id for d in wds.select([b, a])] == ["wds-10"]


@given(st.permutations(list(range(1, 9))))
def test_selection_does_not_depend_on_order(order: list[int]) -> None:
    docs = [_meta(i, docty=["Project Appraisal Document", "Project Paper"][i % 2]) for i in range(1, 9)]
    assert wds.select([docs[i - 1] for i in order]) == wds.select(docs)


# ------------------------------------------------------------------------------------------------ fetching


def _server(
    texts: dict[str, bytes], pages: dict[str, bytes], seen: list[str] | None = None
) -> closing[PoliteClient]:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if seen is not None:
            seen.append(str(request.url))
        if request.url.host == "search.worldbank.org":
            project = parse_qs(request.url.query.decode())["proid"][0]
            return httpx.Response(200, content=pages[project]) if project in pages else httpx.Response(404)
        name = request.url.path.rsplit("/", 1)[-1]
        if name == "403.txt":
            return httpx.Response(403)
        return httpx.Response(200, content=texts[name]) if name in texts else httpx.Response(404)

    return closing(_client(handler))


def test_metadata_and_text_are_fetched_once_and_replayed_offline(tmp_path: Path) -> None:
    seen: list[str] = []
    cache = _cache(tmp_path)
    with _server({"1.txt": PAD_TEXT.encode()}, {"P000001": _page(_doc(1))}, seen) as client:
        [d] = wds.fetch_metadata(client, cache, "P000001")
        entry = wds.fetch_text(client, cache, d)
        assert wds.fetch_metadata(client, cache, "P000001") == [d]
        assert wds.fetch_text(client, cache, d) == entry
    assert len(seen) == 2  # one request each; the second calls read the cache
    assert entry.sha256 == hashlib.sha256(PAD_TEXT.encode()).hexdigest()
    assert (entry.source, entry.licence) == (wds.SOURCE, wds.TERMS)
    assert wds.fetch_metadata(None, cache, "P000001") == [d]
    assert wds.fetch_text(None, cache, d) == entry


def test_offline_and_uncached_is_missing_from_the_cache(tmp_path: Path) -> None:
    with pytest.raises(MissingFromCacheError, match="offline"):
        wds.fetch_metadata(None, _cache(tmp_path), "P000001")
    with pytest.raises(MissingFromCacheError, match="offline"):
        wds.fetch_text(None, _cache(tmp_path), _meta(1))


def test_a_malformed_document_list_is_never_cached(tmp_path: Path) -> None:
    cache = _cache(tmp_path)
    with (
        _server({}, {"P000001": _page(_doc(1), total=2)}) as client,
        pytest.raises(ValueError, match="lists 2"),
    ):
        wds.fetch_metadata(client, cache, "P000001")
    assert wds.meta_key("P000001") not in cache and cache.entries() == []


def test_a_document_list_that_changed_upstream_is_not_re_listed(tmp_path: Path) -> None:
    cache = _cache(tmp_path)
    with _server({}, {"P000001": _page(_doc(1))}) as client:
        wds.fetch_metadata(client, cache, "P000001")
    (tmp_path / "raw" / wds.meta_key("P000001")).unlink()  # another machine, or a cleared cache
    later = {"P000001": _page(_doc(1), _doc(2))}  # a document added since
    with _server({}, later) as client, pytest.raises(wds.StaleDocumentError, match="--accept-changed"):
        wds.fetch_metadata(client, cache, "P000001")
    assert wds.meta_key("P000001") not in cache
    with _server({}, {"P000001": _page(_doc(1))}) as client:
        assert [d.id for d in wds.fetch_metadata(client, cache, "P000001")] == ["wds-1"]


def test_a_document_that_changed_upstream_is_not_re_indexed(tmp_path: Path) -> None:
    cache, d = _cache(tmp_path), _meta(1)
    with _server({"1.txt": b"first version " * 30}, {}) as client:
        wds.fetch_text(client, cache, d)
    (tmp_path / "raw" / d.text_key).unlink()  # another machine, or a cleared cache
    with _server({"1.txt": b"second version " * 30}, {}) as client, pytest.raises(wds.StaleDocumentError):
        wds.fetch_text(client, cache, d)
    assert d.text_key not in cache
    with _server({"1.txt": b"first version " * 30}, {}) as client:
        wds.fetch_text(client, cache, d)  # the same bytes as recorded: accepted
    assert d.text_key in cache


# -------------------------------------------------------------------------------------------- the corpus run


def _corpus_server() -> closing[PoliteClient]:
    shared = _doc(2, "Project Paper", projectid="P000001,P000002")
    pages = {"P000001": _page(_doc(1), shared, _doc(7, "Program Document")), "P000002": _page(shared)}
    texts = {"1.txt": PAD_TEXT.encode(), "2.txt": (PAD_TEXT * 2).encode()}  # 7.txt: not found
    return _server(texts, pages)


def test_a_run_lists_selects_fetches_indexes_and_records_what_is_unavailable(tmp_path: Path) -> None:
    cache = _cache(tmp_path)
    with _corpus_server() as client:
        corpus = documents.gather(client, cache, ["P000002", "P000001", "P000003", "P000001"])
    assert corpus.projects == 3
    assert [(d.project, d.doc_type) for d in corpus.selected] == [
        ("P000001", "pad"),
        ("P000001", "program-document"),
        ("P000001", "project-paper"),
        ("P000002", "project-paper"),
    ]
    assert sorted(corpus.unavailable) == [wds.meta_key("P000003"), wds.text_key("wds-7")]
    assert all(why.startswith("not found") for why in corpus.unavailable.values())
    assert corpus.complete and corpus.missing == []
    assert [(r.id, r.project) for r in corpus.rows] == [
        ("wds-1", "P000001"),
        ("wds-2", "P000001"),
        ("wds-2", "P000002"),
    ]
    assert sorted(corpus.chunked) == ["wds-1", "wds-2"]  # the shared document is chunked once
    one, two_a, two_b = corpus.rows
    assert dataclasses.replace(two_a, project="P000002", source_file=wds.meta_key("P000002")) == two_b
    assert one.sha256 == hashlib.sha256(PAD_TEXT.encode()).hexdigest() and one.bytes == len(PAD_TEXT)
    assert one.chunks == len(corpus.chunked["wds-1"]) > 1
    assert one.chunks_sha256 == documents.chunk_digest(chunks.chunk(PAD_TEXT.encode()))


def test_an_offline_run_is_the_same_run_and_a_cold_one_is_incomplete(tmp_path: Path) -> None:
    cache = _cache(tmp_path)
    with _corpus_server() as client:
        online = documents.gather(client, cache, ["P000001", "P000002", "P000003"])
    offline = documents.gather(None, cache, ["P000001", "P000002", "P000003"], online.unavailable)
    assert (offline.rows, offline.unavailable, offline.complete) == (online.rows, online.unavailable, True)
    forgetful = documents.gather(None, cache, ["P000001", "P000002", "P000003"])
    assert not forgetful.complete and sorted(forgetful.missing) == sorted(online.unavailable)
    cold = documents.gather(None, _cache(tmp_path / "cold"), ["P000001"])
    assert not cold.complete and cold.rows == [] and cold.missing == [wds.meta_key("P000001")]


def test_a_refused_file_is_recorded_as_blocked_never_retried_around(tmp_path: Path) -> None:
    pages = {"P000001": _page(_doc(403))}
    with _server({}, pages) as client:
        corpus = documents.gather(client, _cache(tmp_path), ["P000001"])
    assert list(corpus.unavailable) == [wds.text_key("wds-403")]
    assert corpus.unavailable[wds.text_key("wds-403")].startswith("blocked")
    assert corpus.rows == [] and corpus.complete


def test_a_malformed_list_or_a_corrupt_file_fails_the_run_and_is_named(tmp_path: Path) -> None:
    cache = _cache(tmp_path)
    pages = {"P000001": _page(_doc(1)), "P000002": _page(_doc(5, projectid="P000002"), total=9)}
    with _server({"1.txt": PAD_TEXT.encode()}, pages) as client:
        corpus = documents.gather(client, cache, ["P000001", "P000002"])
    assert not corpus.complete and corpus.missing == []
    assert list(corpus.failed) == [wds.meta_key("P000002")]
    assert corpus.failed[wds.meta_key("P000002")].startswith("ValueError: P000002: the API lists 9")
    assert [r.id for r in corpus.rows] == ["wds-1"]
    (tmp_path / "raw" / wds.text_key("wds-1")).write_bytes(b"edited by hand")
    again = documents.gather(None, cache, ["P000001"])
    assert list(again.failed) == [wds.text_key("wds-1")]
    assert again.failed[wds.text_key("wds-1")].startswith("CacheCorruptError") and not again.complete


def test_a_programming_error_is_raised_not_counted_as_a_missing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_a: object) -> list[wds.DocumentMeta]:
        raise KeyError("docty")

    monkeypatch.setattr(wds, "fetch_metadata", broken)
    with pytest.raises(KeyError):
        documents.gather(None, _cache(tmp_path), ["P000001"])


def test_a_server_error_is_a_failure_not_an_unavailable_file(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404 if request.url.path == "/robots.txt" else 500)

    with closing(_client(handler)) as client:
        corpus = documents.gather(client, _cache(tmp_path), ["P000001"])
    assert corpus.unavailable == {} and list(corpus.failed) == [wds.meta_key("P000001")]
    assert corpus.failed[wds.meta_key("P000001")].startswith("FetchError")


def test_the_index_and_the_unavailable_list_round_trip(tmp_path: Path) -> None:
    cache = _cache(tmp_path)
    with _corpus_server() as client:
        corpus = documents.gather(client, cache, ["P000001", "P000002", "P000003"])
    documents.write_index(corpus.rows, tmp_path / "index.jsonl")
    documents.write_unavailable(corpus.unavailable, tmp_path / "unavailable.jsonl")
    documents.write_chunks(corpus.chunked, tmp_path / "chunks")
    assert documents.read_index(tmp_path / "index.jsonl") == corpus.rows
    assert documents.read_unavailable(tmp_path / "unavailable.jsonl") == corpus.unavailable
    assert documents.read_index(tmp_path / "none.jsonl") == []
    assert documents.read_unavailable(tmp_path / "none.jsonl") == {}
    lines = (tmp_path / "chunks" / "wds-1.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["id"] for line in lines] == [c.id for c in corpus.chunked["wds-1"]]
    assert "text" not in json.loads(lines[0])  # offsets and hashes, never the text
    assert not list(tmp_path.rglob("*.part"))  # each file was written whole, then moved into place


HEX64 = re.compile(r"[0-9a-f]{64}")


def test_the_committed_index_is_consistent_and_holds_no_text() -> None:
    rows = documents.read_index()
    assert len({(r.id, r.project) for r in rows}) == len(rows)
    assert rows == sorted(rows, key=lambda r: (r.id, r.project))
    by_id: dict[str, documents.DocumentRecord] = {}
    for r in rows:
        assert set(dataclasses.asdict(r)) == {f.name for f in dataclasses.fields(documents.DocumentRecord)}
        assert re.fullmatch(r"wds-\d+", r.id) and re.fullmatch(r"P\d{6}", r.project)
        assert r.doc_type in set(wds.TYPES.values()) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.date)
        assert r.source_file == wds.meta_key(r.project) and r.text_key == wds.text_key(r.id)
        assert HEX64.fullmatch(r.sha256) and HEX64.fullmatch(r.chunks_sha256)
        assert len(r.title) < 400 and r.bytes > 0 and r.chunks >= 0
        if r.chunks == 0:  # a text version with no text: a password-protected PDF, a scan with no text layer
            assert r.chunks_sha256 == documents.chunk_digest([]) and r.bytes < chunks.MIN_SPAN
        first = by_id.setdefault(r.id, r)  # a shared document is the same document for every project
        assert (first.sha256, first.bytes, first.chunks_sha256) == (r.sha256, r.bytes, r.chunks_sha256)


def test_the_committed_index_matches_the_manifest_and_the_local_cache() -> None:
    rows = documents.read_index()
    if not rows:
        pytest.skip("no committed document index yet")
    cache = RawCache(cli.RAW_DIR, wds.MANIFEST)
    for r in rows:
        entry = cache.entry(r.text_key)  # every indexed text is in the committed manifest
        assert (entry.sha256, entry.bytes, entry.source) == (r.sha256, r.bytes, wds.SOURCE)
        assert cache.entry(r.source_file).source == wds.SOURCE
    local = [r for r in rows if r.text_key in cache]
    if not local:
        pytest.skip("the local-use texts are not cached here (CI has none)")
    for r in local[:: max(1, len(local) // 25)]:  # a sample: chunking every document takes minutes
        raw = cache.get(r.text_key)
        got = chunks.chunk(raw)
        assert (chunks.doc_id(raw), len(got), documents.chunk_digest(got)) == (
            r.sha256,
            r.chunks,
            r.chunks_sha256,
        )


# ------------------------------------------------------------------------------------------------ the CLI


def _cli_args(tmp_path: Path) -> list[str]:
    return [
        "--manifest",
        str(tmp_path / "documents.jsonl"),
        "--index",
        str(tmp_path / "index.jsonl"),
        "--unavailable",
        str(tmp_path / "unavailable.jsonl"),
        "--chunks",
        str(tmp_path / "chunks"),
    ]


def test_a_cold_offline_cli_run_fails_and_leaves_the_committed_index_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    index = tmp_path / "index.jsonl"
    index.write_text("kept\n", encoding="utf-8")
    assert cli.main(["documents", "--offline", *_cli_args(tmp_path)]) == 1
    assert index.read_text(encoding="utf-8") == "kept\n"
    assert "not rewritten" in capsys.readouterr().err


def test_an_offline_cli_run_from_a_warm_cache_writes_the_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "RAW_DIR", tmp_path / "raw")
    cache = _cache(tmp_path)
    projects = [r.project.id for r in documents_tables().worldbank]
    with _corpus_server() as client:
        online = documents.gather(client, cache, projects)
    documents.write_unavailable(online.unavailable, tmp_path / "unavailable.jsonl")
    monkeypatch.setattr(tables_module, "read_tables", lambda _d: documents_tables())
    assert cli.main(["documents", "--offline", *_cli_args(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "1 projects; 3 core documents listed, 3 selected; 2 indexed (2 distinct" in out
    assert [r.id for r in documents.read_index(tmp_path / "index.jsonl")] == ["wds-1", "wds-2"]
    assert (tmp_path / "chunks" / "wds-1.jsonl").is_file()


def test_a_stale_document_fails_the_cli_run_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(tables_module, "read_tables", lambda _d: documents_tables())
    with _corpus_server() as client:
        documents.gather(client, _cache(tmp_path), ["P000001"])
    for doc in ("wds-1", "wds-2"):  # the cache cleared; the source changed both since
        (tmp_path / "raw" / wds.text_key(doc)).unlink()
    pages = {"P000001": _page(_doc(1), _doc(2, "Project Paper", projectid="P000001,P000002"))}
    changed = {"1.txt": b"a revised text " * 100, "2.txt": (PAD_TEXT * 3).encode()}
    with _server(changed, pages) as fresh:
        monkeypatch.setattr(cli, "PoliteClient", lambda: fresh)
        assert cli.main(["documents", *_cli_args(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "text/wds-1.txt changed upstream" in err and "text/wds-2.txt changed upstream" in err
    assert "FAIL: 2 file(s) changed upstream" in err  # every change in one run, not the first only
    assert not (tmp_path / "index.jsonl").exists() and not (tmp_path / "chunks").exists()


def test_accepted_changes_are_taken_and_logged_with_the_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(cli, "CHANGES", tmp_path / "changes.jsonl")
    monkeypatch.setattr(tables_module, "read_tables", lambda _d: documents_tables())
    with _corpus_server() as client:
        documents.gather(client, _cache(tmp_path), ["P000001"])
    (tmp_path / "raw" / wds.text_key("wds-1")).unlink()
    pages = {"P000001": _page(_doc(1), _doc(2, "Project Paper", projectid="P000001,P000002"))}
    with _server({"1.txt": b"a revised text " * 100, "2.txt": PAD_TEXT.encode()}, pages) as fresh:
        monkeypatch.setattr(cli, "PoliteClient", lambda: fresh)
        assert cli.main(["documents", *_cli_args(tmp_path), "--accept-changed", "issue 12: re-issued"]) == 0
    (row,) = [json.loads(x) for x in (tmp_path / "changes.jsonl").read_text(encoding="utf-8").splitlines()]
    assert row["key"] == wds.text_key("wds-1") and row["reason"] == "issue 12: re-issued"
    assert row["old_sha256"] != row["new_sha256"] and "accepted change" in capsys.readouterr().out


def test_an_empty_reason_to_accept_changes_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["documents", *_cli_args(tmp_path), "--offline", "--accept-changed", " "]) == 2
    assert "needs a reason" in capsys.readouterr().err


def test_a_text_url_that_serves_an_html_page_is_never_cached(tmp_path: Path) -> None:
    cache, d = _cache(tmp_path), _meta(1)
    with _server({"1.txt": PAD_TEXT.encode()}, {}) as client:
        client_get = client.get

        def html_page(url: str, params: dict[str, str] | None = None) -> Any:
            return dataclasses.replace(client_get(url, params), content_type="text/html; charset=utf-8")

        client.get = html_page  # type: ignore[method-assign]
        with pytest.raises(ValueError, match="HTML page"):
            wds.fetch_text(client, cache, d)
    assert d.text_key not in cache and cache.entries() == []


def documents_tables() -> Any:
    return tables()  # one World Bank project, P000001


# ------------------------------------------------------------------------------------------------ open text


def _with_text(**over: Any) -> Any:
    base = {
        "project_abstract": {"cdata!": "The project brings power to rural Kenya. " * 3},
        "pdo": "To expand access.",
    }
    base.update(over)
    return tables(WbRow(PAGE_KE, wb_project(**base)))


def test_open_text_is_one_document_per_non_empty_field() -> None:
    t = _with_text(pdo="   ")
    got = documents.open_texts(t.worldbank, t.iati)
    assert [(o.id, o.project_source, o.project, o.doc_type, o.section, o.source_file) for o in got] == [
        ("wb-P000001-abstract", "worldbank", "P000001", "abstract", "project_abstract", PAGE_KE),
    ]
    assert got[0].raw == got[0].text.encode("utf-8")


def test_iati_descriptions_are_open_documents_of_their_activity() -> None:
    xml = AFDB_XML.replace(
        "<activity-status",
        '<description type="1"><narrative>Water for Nairobi.</narrative></description>'
        '<description type="2"><narrative>Halve the losses.</narrative></description>'
        '<description type="9"><narrative>   </narrative></description>'
        "<activity-status",
    )
    t = tables(iati_rows=(IatiRow(AFDB, iati.normalise_activity(ET.fromstring(xml), "afdb")),))
    got = [o for o in documents.open_texts(t.worldbank, t.iati) if o.doc_type == "iati-description"]
    act = "46002-P-KE-0001"
    assert [(o.id, o.project_source, o.project, o.section, o.text) for o in got] == [
        (f"iati-{act}-description-1", "afdb", act, "description (general)", "Water for Nairobi."),
        (f"iati-{act}-description-2", "afdb", act, "description (objectives)", "Halve the losses."),
    ]
    ds, _ = _build(t)
    doc = build.document_iri("iati-46002-P-KE-0001-description-2")
    assert (build.iati_project("46002-P-KE-0001"), KGL.hasDocument, doc) in ds.graph(build.source_graph(AFDB))
    assert (doc, DCTERMS.license, URIRef(str(MANIFEST[AFDB]["licence"]))) in union(ds)
    assert shacl.validate_dataset(ds).results == ()


@given(st.text())
def test_the_open_text_slug_is_the_builders(text: str) -> None:
    assert documents._slug(text) == build.slug(text)


# ------------------------------------------------------------------------------------------------ the graph


def _record(**over: Any) -> documents.DocumentRecord:
    r = documents.DocumentRecord(
        id="wds-1", project="P000001", doc_type="pad", title="Kenya - Grid project", date="2015-05-01",
        url="http://documents.example.org/curated/1", text_url="http://documents.example.org/text/1.txt",
        source_file=wds.meta_key("P000001"), text_key=wds.text_key("wds-1"), sha256="a" * 64, bytes=1000,
        chunks=3, chunks_sha256="b" * 64,
    )  # fmt: skip
    return dataclasses.replace(r, **over)


DOC_MANIFEST = {
    **MANIFEST,
    wds.meta_key("P000001"): {**MANIFEST[PAGE_KE], "key": wds.meta_key("P000001"), "licence": wds.TERMS},
}


def _build(t: Any, records: tuple[documents.DocumentRecord, ...] = ()) -> Any:
    return build.build(
        t, REG, DOC_MANIFEST, documents=records, open_text=documents.open_texts(t.worldbank, t.iati)
    )


def test_documents_and_open_chunks_pass_shacl() -> None:
    ds, stats = _build(_with_text(), (_record(),))
    report = shacl.validate_dataset(ds)
    assert (report.integrity, report.results) == ((), ())
    assert stats.documents["pad"] == 1 and stats.documents["abstract"] == 1 and stats.chunks >= 2


def test_a_world_bank_document_carries_metadata_never_text() -> None:
    ds, _ = _build(_with_text(), (_record(),))
    g, doc = ds.graph(build.source_graph(wds.meta_key("P000001"))), build.document_iri("wds-1")
    assert (build.wb_project("P000001"), KGL.hasDocument, doc) in g
    assert (doc, KGL.accessTier, KGV["tier-local-use"]) in g
    assert (doc, KGL.documentType, KGV["doctype-pad"]) in g
    assert (doc, DCTERMS.license, URIRef(wds.TERMS)) in g
    assert (doc, KGL.sha256, Literal("a" * 64)) in g
    assert not list(union(ds).subjects(KGL.chunkOf, doc))  # no chunks of a local-use document in the graph


def test_a_document_shared_by_two_projects_is_linked_to_both_and_counted_once() -> None:
    other = dataclasses.replace(wb_project(), id="P000002", title="Second Grid", countries=("KE",))
    t = tables(WbRow(PAGE_KE, wb_project()), WbRow(PAGE_KE, other))
    manifest = {**DOC_MANIFEST, wds.meta_key("P000002"): {**DOC_MANIFEST[wds.meta_key("P000001")]}}
    shared = (_record(), _record(project="P000002", source_file=wds.meta_key("P000002")))
    ds, stats = build.build(t, REG, manifest, documents=shared)
    g, doc = union(ds), build.document_iri("wds-1")
    assert set(g.subjects(KGL.hasDocument, doc)) == {
        build.wb_project("P000001"),
        build.wb_project("P000002"),
    }
    assert stats.documents["pad"] == 1
    assert shacl.validate_dataset(ds).results == ()


def test_a_document_of_a_project_not_in_the_tables_is_skipped() -> None:
    ds, stats = _build(_with_text(), (_record(project="P999999", source_file=wds.meta_key("P000001")),))
    assert (build.document_iri("wds-1"), RDF.type, KGL.Document) not in union(ds)
    assert stats.documents["pad"] == 0
    assert stats.skipped["document of a project not in the tables"] == 1


def test_a_document_list_missing_from_the_manifest_fails_the_build() -> None:
    with pytest.raises(LookupError, match="not in the raw manifest"):
        build.build(_with_text(), REG, MANIFEST, documents=(_record(),))


@pytest.mark.parametrize("repeats", [3, 60])  # one chunk; a long abstract cut at sentences into several
def test_open_chunks_carry_their_text_and_rebuild_the_field(repeats: int) -> None:
    t = _with_text(project_abstract={"cdata!": "The project brings power to rural Kenya. " * repeats})
    ds, _ = _build(t)
    g = union(ds)
    doc = build.document_iri("wb-P000001-abstract")
    assert (doc, KGL.accessTier, KGV["tier-open"]) in g
    assert (doc, DCTERMS.source, URIRef(str(MANIFEST[PAGE_KE]["url"]))) in g
    spans = sorted(
        (
            int(str(g.value(c, KGL.charStart))),
            int(str(g.value(c, KGL.charEnd))),
            str(g.value(c, KGL.chunkText)),
        )
        for c in g.subjects(KGL.chunkOf, doc)
    )
    abstract = t.worldbank[0].project.abstract
    assert abstract is not None
    text = chunks.canonical(abstract.encode())
    assert (len(spans) > 1) == (repeats > 3)
    assert all(text[a:b] == s for a, b, s in spans)
    assert " ".join(s for _, _, s in spans) == text  # cut at sentence ends: only the spaces between are left


def test_the_same_text_in_two_documents_gives_two_chunk_nodes() -> None:
    same = "To expand access to electricity in rural areas, which is the same sentence everywhere."
    ds, _ = _build(_with_text(project_abstract={"cdata!": same}, pdo=same))
    g = union(ds)
    a = set(g.subjects(KGL.chunkOf, build.document_iri("wb-P000001-abstract")))
    b = set(g.subjects(KGL.chunkOf, build.document_iri("wb-P000001-pdo")))
    assert a and b and not a & b
    assert {g.value(c, KGL.textSha256) for c in a} == {g.value(c, KGL.textSha256) for c in b}
    assert (shacl.validate_dataset(ds).results) == ()


def test_documents_add_to_the_graph_and_change_no_record() -> None:
    t = _with_text()
    plain = set(build.to_nquads(build.build(t, REG, DOC_MANIFEST)[0]).splitlines())
    with_docs = set(build.to_nquads(_build(t, (_record(),))[0]).splitlines())
    records = {q for q in plain if not q.endswith("/graph/prov> .")}  # activity ids hash the files read
    assert records < with_docs
    assert all(
        "/document/" in q or "/chunk/" in q or q.endswith("/graph/prov> .") for q in with_docs - records
    )
