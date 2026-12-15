"""The static explorer's build (``kglab site``): its refusals, its canonical answers and its output folder."""

from __future__ import annotations

import base64
import gzip
import hashlib
import http.server
import json
import mimetypes
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

import pyoxigraph as ox
import pytest
from hypothesis import given
from hypothesis import strategies as st

from kglab import cli, ontology_page, paths, pipeline, serve, site

BASE = "https://mqcarim.github.io/kg-grounding-lab/"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
TITLE = ox.NamedNode("http://purl.org/dc/terms/title")
PROV = ox.NamedNode(site.PROV_GRAPH)
SRC_GRAPH = ox.NamedNode(f"{BASE}id/graph/src-test--file.json")
FILE = ox.NamedNode(f"{BASE}id/file/test--file.json")
PROJECT = ox.NamedNode(f"{BASE}id/project/wb-P1")
KGL = f"{BASE}ont#"
DCT = "http://purl.org/dc/terms/"
DCAT = "http://www.w3.org/ns/dcat#"
PROVNS = "http://www.w3.org/ns/prov#"
XSD = "http://www.w3.org/2001/XMLSchema#"


def _n(iri: str) -> ox.NamedNode:
    return ox.NamedNode(iri)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_store() -> ox.Store:
    """One source graph with one project, and the provenance record of the file it came from."""
    store = ox.Store()
    quads = [
        ox.Quad(
            PROJECT, _n("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), _n(f"{KGL}Project"), SRC_GRAPH
        ),
        ox.Quad(
            PROJECT, _n("http://purl.org/dc/terms/title"), ox.Literal("Grid\tline", language="en"), SRC_GRAPH
        ),
        ox.Quad(SRC_GRAPH, RDF_TYPE, _n(f"{KGL}AssertionGraph"), PROV),
        ox.Quad(SRC_GRAPH, _n(f"{PROVNS}wasDerivedFrom"), FILE, PROV),
        ox.Quad(FILE, RDF_TYPE, _n(site.SOURCE_FILE), PROV),
        ox.Quad(FILE, _n(f"{DCAT}downloadURL"), _n("https://example.org/file.json"), PROV),
        ox.Quad(FILE, _n(f"{KGL}sha256"), ox.Literal("ab" * 32), PROV),
        ox.Quad(FILE, _n(f"{DCAT}byteSize"), ox.Literal("10", datatype=_n(f"{XSD}integer")), PROV),
    ]
    for q in quads:
        store.add(q)
    return store


QUESTION = """# title: Which projects are there?
# note: Every project, with the graph that states it.
PREFIX kgl: <https://mqcarim.github.io/kg-grounding-lab/ont#>
PREFIX dct: <http://purl.org/dc/terms/>
SELECT ?project ?title ?g WHERE { GRAPH ?g { ?project a kgl:Project ; dct:title ?title } }
"""


@pytest.fixture
def inputs(tmp_path: Path) -> tuple[ox.Store, site.Inputs]:
    """A store, its N-Quads file and build report, one question, an engine with its pins, licence texts."""
    store = make_store()
    kg = tmp_path / "kg.nq"
    # As in the real build, kg.nq is not the store's dump: the store also holds what reasoning added (here the
    # project's type), so the two digests differ and a check that compares the wrong one is caught.
    asserted = ox.Store()
    for q in store:
        if q.predicate != RDF_TYPE or q.subject != PROJECT:
            asserted.add(q)
    kg.write_bytes(site.dump(asserted))
    report = tmp_path / "build-report.json"
    report.write_text(
        json.dumps(
            {
                "kg_nquads_sha256": hashlib.sha256(kg.read_bytes()).hexdigest(),
                "store_quads": len(store),
                "store_nquads_sha256": hashlib.sha256(site.dump(store)).hexdigest(),
            }
        ),
        encoding="utf-8",
    )
    src = tmp_path / "src"
    src.mkdir()
    (src / "index.html").write_text("<!doctype html><title>t</title>", encoding="utf-8")
    questions = tmp_path / "questions"
    questions.mkdir()
    (questions / "01-projects.rq").write_text(QUESTION, encoding="utf-8")
    module = tmp_path / "oxigraph"
    module.mkdir()
    (module / "web.js").write_text("export default 1;", encoding="utf-8")
    pins = tmp_path / "vendor.json"
    pins.write_text(
        json.dumps(
            {"version": "0.0.1", "files": {"web.js": hashlib.sha256(b"export default 1;").hexdigest()}}
        ),
        encoding="utf-8",
    )
    licences = tmp_path / "licences"
    licences.mkdir()
    (licences / "LICENSE-MIT").write_text("MIT", encoding="utf-8")
    ontology = tmp_path / "kgl.ttl"
    ontology.write_text("# the ontology", encoding="utf-8")
    return store, site.Inputs(kg, report, src, questions, module, pins, licences, ontology)


# ------------------------------------------------------------------ questions


def test_a_question_reads_its_header_and_keeps_the_whole_text(tmp_path: Path) -> None:
    path = tmp_path / "07-which-projects.rq"
    path.write_text(QUESTION, encoding="utf-8")
    q = site.read_question(path)
    assert q == site.Question("which-projects", "Which projects are there?", q.note, QUESTION)
    assert q.note == "Every project, with the graph that states it."


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("Bad_Name.rq", QUESTION, "named"),
        ("01-.rq", QUESTION, "named"),
        ("01-x.rq", QUESTION.replace("# title:", "# heading:"), "no '# title:'"),
        ("01-x.rq", QUESTION.replace("# note:", "# nb:"), "no '# note:'"),
        ("01-x.rq", "# title: a\n# title: b\n# note: c\nSELECT * {}", "two title"),
        ("01-x.rq", QUESTION.replace("GRAPH ?g", "SERVICE <http://e.org/> {} GRAPH ?g"), "SERVICE"),
    ],
)
def test_a_bad_question_is_refused(tmp_path: Path, name: str, text: str, message: str) -> None:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    with pytest.raises(site.SiteError, match=message):
        site.read_question(path)


def test_the_header_ends_at_the_first_other_line(tmp_path: Path) -> None:
    path = tmp_path / "01-x.rq"
    path.write_text("# title: a\nSELECT * {}\n# note: too late\n", encoding="utf-8")
    with pytest.raises(site.SiteError, match="no '# note:'"):
        site.read_question(path)


def test_a_file_of_header_lines_only_is_read_to_its_end(tmp_path: Path) -> None:
    path = tmp_path / "01-x.rq"
    path.write_text("# title: a\n# note: b\n", encoding="utf-8")
    assert site.read_question(path).title == "a"


def test_questions_need_at_least_one_and_unique_ids(tmp_path: Path) -> None:
    with pytest.raises(site.SiteError, match="no questions"):
        site.read_questions(tmp_path)
    (tmp_path / "01-a.rq").write_text(QUESTION, encoding="utf-8")
    (tmp_path / "02-a.rq").write_text(QUESTION, encoding="utf-8")
    with pytest.raises(site.SiteError, match="share an id"):
        site.read_questions(tmp_path)


def test_the_published_questions_are_traceable_select_queries() -> None:
    """Every question on the page names the graph of each row (?g) or of each aggregate (?graphs)."""
    store = make_store()
    questions = site.read_questions(site.QUESTIONS_DIR)
    assert len(questions) >= 6
    for q in questions:
        ans = site.answer(store, q)  # parses and runs; the fixture has no rows for most of them
        assert {"g", "graphs"} & set(ans.vars), f"{q.id} cannot be traced"
        assert not serve.uses_service(q.sparql)


# ------------------------------------------------------------------ graphs a question reads

VOCAB = ox.NamedNode(f"{BASE}id/graph/vocab-test")
LABELLED = """# title: t
# note: n
SELECT ?title ?label ?g WHERE {
  GRAPH ?g { ?p <http://purl.org/dc/terms/title> ?title }
  ?p <http://www.w3.org/2004/02/skos/core#prefLabel> ?label .
}
"""


def labelled_store() -> ox.Store:
    """The fixture, plus the project's name in a vocabulary graph that no row cites."""
    store = make_store()
    pref = _n("http://www.w3.org/2004/02/skos/core#prefLabel")
    store.add(ox.Quad(PROJECT, pref, ox.Literal("Grid"), VOCAB))
    store.add(ox.Quad(_n(f"{BASE}vocab/x"), pref, ox.Literal("x"), VOCAB))
    return store


def _question(tmp_path: Path, header: str = "") -> site.Question:
    path = tmp_path / "01-labelled.rq"
    path.write_text(LABELLED.replace("# note: n\n", "# note: n\n" + header), encoding="utf-8")
    return site.read_question(path)


def test_a_question_names_the_graphs_it_reads(tmp_path: Path) -> None:
    q = _question(tmp_path, "# reads: graph:vocab-test graph:er\n")
    assert q.reads == (VOCAB.value, f"{BASE}id/graph/er")
    with pytest.raises(site.SiteError, match="graph:<name>"):
        _question(tmp_path, "# reads: <http://e.org/g>\n")
    with pytest.raises(site.SiteError, match="graph:<name>"):
        _question(tmp_path, "# reads: graph:\n")


def test_a_graph_the_answer_reads_but_no_row_cites_must_be_declared(tmp_path: Path) -> None:
    """The trace shows the row's graphs and the declared ones; an undeclared graph would be left out of it."""
    store = labelled_store()
    q = _question(tmp_path)
    full = site.answer(store, q)
    assert full.rows == 1 and full.cited == {SRC_GRAPH.value}
    with pytest.raises(site.SiteError, match="name the other graphs"):
        site.check_reads(store, q, full)
    declared = _question(tmp_path, "# reads: graph:vocab-test\n")
    site.check_reads(store, declared, site.answer(store, declared))


def test_a_declared_graph_must_exist_and_be_needed(tmp_path: Path) -> None:
    store = labelled_store()
    store.add(ox.Quad(PROJECT, _n(f"{KGL}note"), ox.Literal("unused"), ox.NamedNode(f"{BASE}id/graph/er")))
    padded = _question(tmp_path, "# reads: graph:vocab-test graph:er\n")
    with pytest.raises(site.SiteError, match="the same without it"):
        site.check_reads(store, padded, site.answer(store, padded))
    unknown = _question(tmp_path, "# reads: graph:vocab-test graph:nowhere\n")
    with pytest.raises(site.SiteError, match="does not hold"):
        site.check_reads(store, unknown, site.answer(store, unknown))


def test_the_published_questions_declare_every_graph_they_read() -> None:
    """On the fixture most questions have no rows, but each still parses its reads and passes the check."""
    store = make_store()
    for q in site.read_questions(site.QUESTIONS_DIR):
        assert all(g.startswith(site.GRAPH_NS) for g in q.reads), q.id
        try:
            site.check_reads(store, q, site.answer(store, q))
        except site.SiteError as e:
            assert "does not hold" in str(e), e  # the fixture lacks the vocabulary graphs, not the check


def test_no_question_lists_distinct_values_in_hash_order() -> None:
    """GROUP_CONCAT(DISTINCT ...) joins values in hash-set order, which changes from one process to the next.

    The browser's engine and the Python build are two processes, so such a column would give two digests for
    one answer (question III did, on 2026-12-15). Only ?graphs may use it: the canonical form sorts its items.
    """
    for q in site.read_questions(site.QUESTIONS_DIR):
        body = "\n".join(line for line in q.sparql.splitlines() if not line.lstrip().startswith("#"))
        for found in re.finditer(r"GROUP_CONCAT\s*\(\s*DISTINCT\b.*?\)\s*AS\s+\?(\w+)", body, re.I | re.S):
            assert found.group(1) == "graphs", f"{q.id}: ?{found.group(1)} is listed in hash order"


# ------------------------------------------------------------------ canonical answers


def test_canonical_lines_write_terms_as_n_triples_and_sort_the_rows() -> None:
    a, lit = ox.NamedNode("http://a"), ox.Literal("x\ty", language="en")
    lines = site.canonical_lines(["s", "o"], [[a, lit], [a, None]])
    escaped_tab = chr(92) + "t"  # N-Triples writes a tab inside a literal as backslash-t
    assert lines == ["<http://a>\t", f'<http://a>\t"x{escaped_tab}y"@en']


def test_the_graphs_column_is_written_as_its_items_sorted() -> None:
    lit = ox.Literal("http://g/b http://g/a")
    assert site.canonical_lines(["graphs"], [[lit]]) == ["http://g/a http://g/b"]
    assert site.canonical_lines(["other"], [[lit]]) == ['"http://g/b http://g/a"']


_terms = st.one_of(
    st.none(),
    st.builds(lambda s: ox.NamedNode(f"http://e.org/{s}"), st.from_regex(r"[a-z0-9]{0,6}", fullmatch=True)),
    st.builds(ox.Literal, st.text(alphabet=st.characters(exclude_categories=["Cs"]), max_size=12)),
)


@given(st.lists(st.lists(_terms, min_size=3, max_size=3), max_size=8), st.randoms())
def test_canonical_lines_ignore_row_order_and_keep_one_field_per_variable(
    rows: list[list[site.Cell]], rnd: object
) -> None:
    variables = ["a", "b", "c"]
    shuffled = list(rows)
    rnd.shuffle(shuffled)  # type: ignore[attr-defined]
    lines = site.canonical_lines(variables, rows)
    assert lines == site.canonical_lines(variables, shuffled)
    assert all(len(line.split("\t")) == len(variables) for line in lines)  # a tab in a value is escaped


@given(st.lists(st.from_regex(r"http://g/[a-z]{1,4}", fullmatch=True), min_size=1, max_size=6), st.randoms())
def test_the_graphs_column_ignores_the_order_the_engine_chose(graphs: list[str], rnd: object) -> None:
    other = list(graphs)
    rnd.shuffle(other)  # type: ignore[attr-defined]
    one = site.canonical_lines(["graphs"], [[ox.Literal(" ".join(graphs))]])
    two = site.canonical_lines(["graphs"], [[ox.Literal(" ".join(other))]])
    assert one == two


def test_an_answer_is_the_digest_of_its_canonical_lines() -> None:
    store = make_store()
    q = site.Question("p", "t", "n", QUESTION)
    ans = site.answer(store, q)
    assert ans.vars == ("project", "title", "g")
    assert ans.rows == 1
    want = "\t".join([str(PROJECT), str(ox.Literal("Grid\tline", language="en")), str(SRC_GRAPH)])
    assert ans.sha256 == hashlib.sha256(want.encode("utf-8")).hexdigest()


@pytest.mark.parametrize(
    ("sparql", "message"),
    [
        ("ASK { ?s ?p ?o }", "only SELECT"),
        ("CONSTRUCT WHERE { ?s ?p ?o }", "only SELECT"),
        ("SELECT * WHERE { ?s ?p }", "p:"),
    ],
)
def test_only_answerable_select_questions_are_published(sparql: str, message: str) -> None:
    with pytest.raises(site.SiteError, match=message):
        site.answer(make_store(), site.Question("p", "t", "n", sparql))


# ------------------------------------------------------------------ the graph


def test_the_graph_must_be_the_one_the_build_report_names(inputs: tuple[ox.Store, site.Inputs]) -> None:
    store, i = inputs
    report = json.loads(i.report.read_text(encoding="utf-8"))
    checked = site.check_graph(i.kg, report, store)
    assert checked.kg_sha256 == report["kg_nquads_sha256"]
    assert hashlib.sha256(checked.nquads).hexdigest() == report["store_nquads_sha256"]
    with pytest.raises(site.SiteError, match="not to the build report"):
        site.check_graph(i.kg, {**report, "kg_nquads_sha256": "0" * 64}, store)
    with pytest.raises(site.SiteError, match="quads"):
        site.check_graph(i.kg, {**report, "store_quads": len(store) + 1}, store)
    with pytest.raises(site.SiteError, match="kglab all"):
        site.check_graph(i.kg.with_name("none.nq"), report, store)


def test_a_store_with_one_quad_changed_and_the_same_count_is_refused(
    inputs: tuple[ox.Store, site.Inputs],
) -> None:
    """The bytes that ship are the store's dump: one quad's object changed, count unchanged, is refused."""
    store, i = inputs
    report = json.loads(i.report.read_text(encoding="utf-8"))
    quad = next(iter(store))
    store.remove(quad)
    store.add(ox.Quad(quad.subject, quad.predicate, ox.Literal("forged"), quad.graph_name))
    assert len(store) == report["store_quads"]
    with pytest.raises(site.SiteError, match="dumps to"):
        site.check_graph(i.kg, report, store)


def test_one_changed_byte_in_the_graph_refuses_the_build(
    inputs: tuple[ox.Store, site.Inputs], tmp_path: Path
) -> None:
    """The planted case: a graph file edited after the pipeline validated it is never published."""
    store, i = inputs
    data = bytearray(i.kg.read_bytes())
    data[-3] ^= 1
    i.kg.write_bytes(bytes(data))
    out = tmp_path / "out"
    with pytest.raises(site.SiteError, match="hashes to"):
        site.build_site(store, i, out)
    assert not out.exists()


def test_the_dump_is_sorted_complete_and_stable() -> None:
    store = make_store()
    data = site.dump(store)
    lines = data.decode("utf-8").splitlines()
    assert lines == sorted(lines)
    assert data.endswith(b"\n")
    again = ox.Store()
    again.load(data, format=ox.RdfFormat.N_QUADS)
    assert len(again) == len(store)
    assert site.dump(again) == data


def test_compression_is_deterministic_and_lossless() -> None:
    data = site.dump(make_store())
    packed = site.compress(data)
    assert packed == site.compress(data)
    assert packed[4:8] == b"\0\0\0\0"  # no timestamp
    assert gzip.decompress(packed) == data


def test_the_files_count_is_the_number_of_source_files() -> None:
    assert site.count_files(make_store()) == 1
    assert site.count_files(ox.Store()) == 0


# ------------------------------------------------------------------ the engine


def test_the_engine_files_must_match_their_pins(inputs: tuple[ox.Store, site.Inputs]) -> None:
    _, i = inputs
    pins = json.loads(i.vendor_pins.read_text(encoding="utf-8"))
    assert [p.name for p in site.check_vendor(i.vendor_module, pins)] == ["web.js"]
    with pytest.raises(site.SiteError, match="pins no files"):
        site.check_vendor(i.vendor_module, {"files": {}})
    with pytest.raises(site.SiteError, match="npm ci"):
        site.check_vendor(i.vendor_module, {"files": {"web_bg.wasm": "0" * 64}})
    (i.vendor_module / "web.js").write_text("export default 2;", encoding="utf-8")
    with pytest.raises(site.SiteError, match="not to its pin"):
        site.check_vendor(i.vendor_module, pins)


def test_a_tampered_engine_refuses_the_build(inputs: tuple[ox.Store, site.Inputs], tmp_path: Path) -> None:
    store, i = inputs
    (i.vendor_module / "web.js").write_text("export default 'something else';", encoding="utf-8")
    out = tmp_path / "out"
    with pytest.raises(site.SiteError, match="not to its pin"):
        site.build_site(store, i, out)
    assert not out.exists()


def test_a_question_that_reads_an_undeclared_graph_refuses_the_build(
    inputs: tuple[ox.Store, site.Inputs], tmp_path: Path
) -> None:
    """Each row cites its source graph, but the answer also reads the provenance graph, unnamed."""
    store, i = inputs
    path = i.questions / "02-asserted.rq"
    body = f"SELECT ?title ?g WHERE {{ GRAPH ?g {{ ?p <{DCT}title> ?title }} ?g a <{KGL}AssertionGraph> }}\n"
    path.write_text("# title: t\n# note: n\n" + body, encoding="utf-8")
    out = tmp_path / "out"
    with pytest.raises(site.SiteError, match="asserted: the answer changes"):
        site.build_site(store, i, out)
    assert not out.exists()
    path.write_text("# title: t\n# note: n\n# reads: graph:prov\n" + body, encoding="utf-8")
    built = site.build_site(store, i, out)
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert [q["reads"] for q in manifest["questions"]] == [[], [site.PROV_GRAPH]]
    assert built.answers["asserted"].rows == 1


@pytest.mark.parametrize("text", ["=1+1", "+cmd", "-cmd", "@SUM(A1)", "\tx", "\rx"])
def test_a_value_a_spreadsheet_would_run_is_refused(text: str) -> None:
    """Download CSV writes values as they are, so the build refuses a text value that starts a formula."""
    store = ox.Store()
    g, s, p = ox.NamedNode("http://e.org/g"), ox.NamedNode("http://e.org/s"), ox.NamedNode("http://e.org/p")
    store.add(ox.Quad(s, p, ox.Literal("plain text"), g))
    store.add(ox.Quad(s, p, ox.Literal("-5", datatype=ox.NamedNode(f"{XSD}integer")), g))
    site.check_no_formulas(store)  # text and a negative number pass
    store.add(ox.Quad(s, p, ox.Literal(text), g))
    with pytest.raises(site.SiteError, match="spreadsheet formula"):
        site.check_no_formulas(store)


def test_the_pinned_engine_is_the_one_the_lockfile_installs() -> None:
    pins = json.loads(site.VENDOR_PINS.read_text(encoding="utf-8"))
    lock = json.loads((site.SITE_DIR / "package-lock.json").read_text(encoding="utf-8"))
    assert lock["packages"]["node_modules/oxigraph"]["version"] == pins["version"]
    assert set(pins["files"]) == {"web.js", "web_bg.wasm"}
    assert sorted(p.name for p in site.VENDOR_LICENCES.iterdir()) == [
        "oxigraph-LICENSE-APACHE",
        "oxigraph-LICENSE-MIT",
    ]


# ------------------------------------------------------------------ the folder


def test_the_site_is_written_whole_and_twice_the_same(
    inputs: tuple[ox.Store, site.Inputs], tmp_path: Path
) -> None:
    store, i = inputs
    out = tmp_path / "out"
    built = site.build_site(store, i, out)
    assert (built.quads, built.files) == (len(store), 1)
    names = sorted(str(p.relative_to(out)).replace("\\", "/") for p in out.rglob("*") if p.is_file())
    assert names == [
        ".nojekyll",
        "404.html",
        "answers.json",
        "er/index.html",
        "graph.nq.gz",
        "index.html",
        "manifest.json",
        "ont/index.html",
        "ont/kgl.ttl",
        "vendor/oxigraph/LICENSE-MIT",
        "vendor/oxigraph/web.js",
    ]
    assert (out / "ont" / "kgl.ttl").read_text(encoding="utf-8") == "# the ontology"
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["generator"] == site.GENERATOR
    nquads = gzip.decompress((out / "graph.nq.gz").read_bytes())
    assert manifest["graph"]["sha256"] == hashlib.sha256(nquads).hexdigest()
    assert manifest["graph"]["quads"] == len(store)
    (q,) = manifest["questions"]
    assert q["id"] == "projects"
    assert q["expected"] == {
        "vars": ["project", "title", "g"],
        "rows": 1,
        "sha256": built.answers["projects"].sha256,
    }
    stored_bytes = (out / "answers.json").read_bytes()
    assert manifest["precomputed"] == {
        "path": "answers.json",
        "sha256": hashlib.sha256(stored_bytes).hexdigest(),
        "bytes": len(stored_bytes),
    }
    stored = json.loads(stored_bytes)
    assert stored["questions"]["projects"]["vars"] == ["project", "title", "g"]
    (row,) = stored["questions"]["projects"]["rows"]
    graph = row[2]["v"]
    assert row[2] == {"k": "NamedNode", "v": graph, "s": f"<{graph}>"}
    assert set(stored["prov"]) == {graph}  # the provenance of exactly the graphs the answers cite
    first = {n: (out / n).read_bytes() for n in names}
    site.build_site(store, i, out)
    assert {n: (out / n).read_bytes() for n in names} == first


def test_a_folder_not_made_by_the_build_is_never_deleted(
    inputs: tuple[ox.Store, site.Inputs], tmp_path: Path
) -> None:
    store, i = inputs
    out = tmp_path / "mine"
    out.mkdir()
    (out / "notes.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(site.SiteError, match="not deleting"):
        site.build_site(store, i, out)
    (out / "manifest.json").write_text("not json", encoding="utf-8")
    with pytest.raises(site.SiteError, match="not deleting"):
        site.build_site(store, i, out)
    (out / "manifest.json").write_text('["a list"]', encoding="utf-8")
    with pytest.raises(site.SiteError, match="not deleting"):
        site.build_site(store, i, out)
    (out / "manifest.json").write_text('{"generator": "another tool"}', encoding="utf-8")
    with pytest.raises(site.SiteError, match="not deleting"):
        site.build_site(store, i, out)
    assert (out / "notes.txt").read_text(encoding="utf-8") == "keep"
    shutil.rmtree(out)
    out.mkdir()  # an empty folder is fine
    site.build_site(store, i, out)
    (out / "stale.txt").write_text("from an old build", encoding="utf-8")
    site.build_site(store, i, out)  # its own folder is cleared first
    assert not (out / "stale.txt").exists()


# ------------------------------------------------------------------ the command


def test_cli_site(
    inputs: tuple[ox.Store, site.Inputs],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store, i = inputs
    monkeypatch.setattr(pipeline, "STORE_DIR", tmp_path / "none")
    assert cli.main(["site"]) == 2
    assert "kglab all --offline" in capsys.readouterr().err

    (tmp_path / "store").mkdir()
    monkeypatch.setattr(pipeline, "STORE_DIR", tmp_path / "store")
    monkeypatch.setattr(serve, "open_read_only", lambda _d: store)
    monkeypatch.setattr(site, "Inputs", lambda **_k: i)
    out = tmp_path / "site"
    assert cli.main(["site", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert f"graph: {len(store)} quads from 1 files" in printed
    assert "question projects: 1 rows" in printed
    i.kg.write_bytes(b"")
    assert cli.main(["site", "--out", str(out)]) == 1
    assert "hashes to" in capsys.readouterr().err


# ------------------------------------------------------------------ resolving IRIs


def _ontology_store() -> ox.Store:
    store = make_store()
    g = ox.NamedNode(ontology_page.ONTOLOGY_GRAPH)
    owl, rdfs = ontology_page.OWL, ontology_page.RDFS
    project = _n(f"{KGL}Project")
    lender = _n(f"{KGL}lender")
    statements: list[tuple[ox.NamedNode, ox.NamedNode, ox.NamedNode | ox.Literal]] = [
        (
            _n(ontology_page.ONTOLOGY_IRI),
            _n("http://purl.org/dc/terms/title"),
            ox.Literal("The <test> ontology"),
        ),
        (project, RDF_TYPE, _n(f"{owl}Class")),
        (project, _n(f"{rdfs}label"), ox.Literal("development project", language="en")),
        (project, _n(f"{rdfs}comment"), ox.Literal("An operation & its <parts>.", language="en")),
        (project, _n(f"{rdfs}subClassOf"), _n("http://www.w3.org/ns/prov#Entity")),
        (lender, RDF_TYPE, _n(f"{owl}ObjectProperty")),
        (lender, _n(f"{rdfs}domain"), project),
        (lender, _n(f"{rdfs}range"), _n("http://example.org/Thing")),
        (_n("http://example.org/Other"), RDF_TYPE, _n(f"{owl}Class")),  # not in the kgl: namespace
    ]
    for s_, p, o in statements:
        store.add(ox.Quad(s_, p, o, g))
    return store


def test_the_ontology_page_has_an_anchor_per_term_and_counts_the_graph() -> None:
    page = ontology_page.render(_ontology_store(), quads=7)
    assert re.findall(r'<section class="term" id="([^"]+)"', page) == ["Project", "lender"]
    assert 'href="#Project"><code>kgl:Project</code></a>' in page  # the domain links to its anchor
    assert "<code>prov:Entity</code>" in page and "<code>http://example.org/Thing</code>" in page
    assert '<dt>In the graph</dt><dd class="num">1</dd>' in page  # one kgl:Project in the fixture
    assert "An operation &amp; its &lt;parts&gt;." in page and "The &lt;test&gt; ontology" in page
    assert re.findall(r"<script[^>]*>", page) == [
        '<script src="../theme.js">',
        '<script src="../filter.js" defer>',
    ]
    assert "script-src 'self';" in page and "unsafe-inline" not in page  # the site's own scripts, none inline
    assert '<span class="term-label">development project</span>' in page
    assert "Other" not in page


def test_every_term_of_the_real_ontology_has_an_anchor() -> None:
    """Every class and property ontology/kgl.ttl declares in kgl: gets its own anchor on the page."""
    store = make_store()
    store.load(
        path=str(paths.ONTOLOGY_FILE),
        format=ox.RdfFormat.TURTLE,
        to_graph=ox.NamedNode(ontology_page.ONTOLOGY_GRAPH),
    )
    owl = ontology_page.OWL
    kinds = ", ".join(f"<{owl}{k}>" for k, _ in ontology_page.KINDS)
    result = store.query(
        f"SELECT DISTINCT ?t WHERE {{ GRAPH ?g {{ ?t a ?k }} FILTER(?k IN ({kinds}))"
        f' FILTER(STRSTARTS(STR(?t), "{ontology_page.ONT}")) }}'
    )
    assert isinstance(result, ox.QuerySolutions)
    declared = {str(row["t"].value).removeprefix(ontology_page.ONT) for row in result}
    page = ontology_page.render(store, quads=len(store))
    anchors = set(re.findall(r'<section class="term" id="([^"]+)"', page))
    assert len(declared) > 90
    assert anchors == declared


def test_the_router_and_its_style_are_the_only_inline_code_and_their_hashes_allow_them() -> None:
    page = site.not_found_page()
    scripts = re.findall(r"<script>(.*?)</script>", page, re.DOTALL)
    styles = re.findall(r"<style>(.*?)</style>", page, re.DOTALL)
    assert scripts == [site.THEME, site.ROUTER] and styles == [site.NOT_FOUND_STYLE]
    for text in (site.THEME, site.ROUTER, site.NOT_FOUND_STYLE):
        digest = base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")
        assert f"'sha256-{digest}'" in page
    assert "unsafe-inline" not in page


def _describe(prefix: str, iri: str) -> str:
    """Where the router sends an IRI: JavaScript's encodeURIComponent keeps these characters as they are."""
    kept = "-_.!~*'()"
    return f"{prefix}#describe={quote(iri, safe=kept)}"


IRI = "https://mqcarim.github.io/kg-grounding-lab/"


@pytest.mark.parametrize(
    ("path", "target"),
    [
        ("/kg-grounding-lab/id/project/wb-P1", _describe("/kg-grounding-lab/", f"{IRI}id/project/wb-P1")),
        ("/id/organisation/world-bank", _describe("/", f"{IRI}id/organisation/world-bank")),
        ("/kg-grounding-lab/vocab/country-KEN", _describe("/kg-grounding-lab/", f"{IRI}vocab/country-KEN")),
        ("/kg-grounding-lab/nowhere/x", None),
        ("/kg-grounding-lab/id/", None),
    ],
)
def test_the_router_sends_an_iri_to_its_description(path: str, target: str | None) -> None:
    from tests.test_site_parity import NODE  # noqa: PLC0415 - Node is optional outside CI

    if NODE is None:
        pytest.skip("Node is not installed")
    harness = (
        "let went = null; const location = { pathname: process.argv[1], replace: (u) => { went = u; } };"
        f"{site.ROUTER} process.stdout.write(JSON.stringify(went));"
    )
    done = subprocess.run([NODE, "-e", harness, path], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(done.stdout) == target


# ------------------------------------------------------------------ stored answers and preview


def test_a_cell_is_written_as_the_page_writes_it() -> None:
    assert site.cell(None) is None
    assert site.cell(ox.NamedNode("http://e/a")) == {"k": "NamedNode", "v": "http://e/a", "s": "<http://e/a>"}
    assert site.cell(ox.Literal("x", language="en")) == {"k": "Literal", "v": "x", "l": "en", "s": '"x"@en'}
    n = ox.Literal("5", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#integer"))
    assert site.cell(n) == {"k": "Literal", "v": "5", "d": n.datatype.value, "s": str(n)}
    b = site.cell(ox.BlankNode("b1"))
    assert b is not None and b["k"] == "BlankNode" and b["s"] == "_:b1"


def test_the_stored_answers_carry_the_provenance_of_aggregate_rows(tmp_path: Path) -> None:
    store = make_store()
    g1, g2 = (ox.NamedNode(f"{BASE}id/graph/src-{n}") for n in ("a", "b"))
    prov = ox.NamedNode(site.PROV_GRAPH)
    for g in (g1, g2):
        store.add(ox.Quad(g, RDF_TYPE, ox.NamedNode(f"{KGL}AssertionGraph"), prov))
    both = f"{g2.value} {g1.value}"
    q = site.Question("agg", "t", "n", 'SELECT ?graphs WHERE {} VALUES ?graphs { "' + both + '" }')
    stored = site.precomputed(store, [q])
    prov_records = stored["prov"]
    assert isinstance(prov_records, dict)
    assert sorted(prov_records) == sorted([g1.value, g2.value])


def test_preview_serves_404_html_for_a_missing_path_as_pages_does(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The served types come from the site's own table, never from the host: a Windows registry can call .js
    # text/plain, and a module script then does not load. Ubuntu's tables happen to agree with the site's, so
    # the host here is made to answer text/plain for everything, on every platform.
    monkeypatch.setattr(http.server.SimpleHTTPRequestHandler, "extensions_map", {})
    monkeypatch.setattr(mimetypes, "guess_type", lambda *_a, **_k: ("text/plain", None))
    (tmp_path / "index.html").write_text("home", encoding="utf-8")
    (tmp_path / "404.html").write_text("router", encoding="utf-8")
    (tmp_path / "e.wasm").write_bytes(b"\0asm")
    (tmp_path / "app.js").write_text("export {};", encoding="utf-8")
    (tmp_path / "graph.nq.gz").write_bytes(b"\x1f\x8b")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), site.pages_handler(tmp_path))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urllib.request.urlopen(f"{base}/") as r:
            assert r.read() == b"home"
        with urllib.request.urlopen(f"{base}/e.wasm") as r:
            assert r.headers["Content-Type"] == "application/wasm"
        with urllib.request.urlopen(f"{base}/app.js") as r:  # a module script needs a JavaScript type
            assert r.headers["Content-Type"] == "text/javascript"
        # Pages serves the graph as gzip bytes and the page inflates it
        with urllib.request.urlopen(f"{base}/graph.nq.gz") as r:
            assert r.headers["Content-Type"] == "application/gzip"
        with pytest.raises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(f"{base}/id/organisation/x")
        assert caught.value.code == 404 and caught.value.read() == b"router"
    finally:
        server.shutdown()
        server.server_close()


def test_only_select_questions_are_stored() -> None:
    ask = site.Question("ask", "t", "n", "ASK { ?s ?p ?o }")
    with pytest.raises(site.SiteError, match="only SELECT"):
        site.precomputed(make_store(), [ask])


def test_preview_refuses_a_folder_with_no_site(tmp_path: Path) -> None:
    assert cli.main(["preview", "--dir", str(tmp_path)]) == 2
