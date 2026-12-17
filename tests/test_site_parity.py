"""The explorer's JavaScript against its Python and Oxigraph twins, on the same generated inputs.

The page decides three things on its own, in the reader's browser: whether a query is refused (``sparql.js``),
how a term is written (``terms.js``) and how an answer is reduced to a digest (``canon.js``). Each has a twin
that the rest of the project trusts: ``kglab.serve.uses_service``, pyoxigraph's ``str(term)`` and
``kglab.site.canonical_lines``. These tests run the page's own modules under Node and require the same answer
as the twin on every generated case, so "the browser computed the same answer" means what the badge says.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from collections.abc import Iterator
from typing import Any

import pyoxigraph as ox
import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from kglab import materialise, namespaces, serve, site
from kglab import store as store_mod
from tests import test_serve
from tests._paths import CQ_DIR, FIXTURE, REPO

NODE = shutil.which("node")
ENGINE_DIR = site.SITE_DIR / "node_modules" / "oxigraph"
BS = chr(92)


class Bridge:
    """One Node process for the whole module; each call is a line of JSON each way."""

    def __init__(self) -> None:
        assert NODE is not None
        self.proc = subprocess.Popen(  # Node, on the repository's own files
            [NODE, str(REPO / "tests" / "node_bridge.mjs"), str(site.SRC_DIR), str(ENGINE_DIR)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        assert self.proc.stdout is not None
        assert self.proc.stdout.readline().strip() == "ready"

    def __call__(self, fn: str, *args: Any) -> Any:
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps({"fn": fn, "args": list(args)}) + "\n")
        self.proc.stdin.flush()
        reply = json.loads(self.proc.stdout.readline())
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply["ok"]

    def close(self) -> None:
        """End of input ends the bridge. A busy Windows runner has taken over 10 s to let Node go, and a
        bridge left running fails a later test with a ResourceWarning, so a slow exit is waited for, then
        killed: how fast Node exits is no claim of these tests."""
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        finally:
            self.proc.stdout.close()


@pytest.fixture(scope="module")
def js() -> Iterator[Bridge]:
    if NODE is None:
        if os.environ.get("CI"):
            pytest.fail("CI must run the explorer's own code: install Node")
        pytest.skip("Node is not installed")
    bridge = Bridge()
    yield bridge
    bridge.close()


# ------------------------------------------------------------------ where #describe= leads


def test_the_page_mints_under_the_same_base_as_the_build(js: Bridge) -> None:
    assert js("base") == namespaces.BASE == "https://w3id.org/kg-grounding-lab/"


@pytest.mark.parametrize(
    ("value", "iri"),
    [
        ("id/organisation/world-bank", f"{namespaces.BASE}id/organisation/world-bank"),  # as w3id redirects
        ("/id/project/wb-P000001", f"{namespaces.BASE}id/project/wb-P000001"),
        ("vocab/country-KEN", f"{namespaces.BASE}vocab/country-KEN"),
        ("id/organisation/er/r-00ebfe3de7cbd69f", f"{namespaces.BASE}id/organisation/er/r-00ebfe3de7cbd69f"),
        (f"{namespaces.BASE}id/project/wb-P1", f"{namespaces.BASE}id/project/wb-P1"),  # an IRI, as it is
        ("http://example.org/x", "http://example.org/x"),
        ("ont#Project", None),  # the ontology page, not the explorer, describes a term
        ("id/", None),
        ("nowhere/x", None),
        ("id/a b", None),  # not an IRI once resolved
        ("id/<x>", None),
        ("", None),
    ],
)
def test_a_describe_address_names_an_iri_or_a_path_under_the_base(
    js: Bridge, value: str, iri: str | None
) -> None:
    assert js("describeTarget", value) == iri


# ------------------------------------------------------------------ refusing SERVICE


@pytest.mark.parametrize("text", test_serve.FEDERATED + test_serve.LOCAL)
def test_the_page_refuses_exactly_what_the_server_refuses(js: Bridge, text: str) -> None:
    assert js("usesService", text) is serve.uses_service(text)


# Pieces of query text: SPARQL punctuation, the keyword, escapes that spell it, letters whose case folding
# differs between engines (dotless i, dotted capital I, long s), a non-ASCII letter and an Arabic digit.
_PIECES = [
    *"SERVICEservice ?$:.-_<>{}'\"#\n\r\tux0123456789ABCDEF",
    BS,
    "SERVICE",
    "service",
    "<http://e.org/>",
    BS + "u0053",
    BS + "U00000053",
    *map(chr, (0x131, 0x130, 0x17F, 0xE9, 0x663)),
]
_SPARQLISH = st.lists(st.sampled_from(_PIECES), max_size=24).map("".join)


@given(text=_SPARQLISH)
@example(text=f"SELECT * {{ {chr(0xE9)}service <x> {{}} }}")
@example(text=f"SELECT * {{ service{chr(0x663)} <x> {{}} }}")
@example(text="SELECT * { ?s ?p ?o } # SERVICE <x> {}")
@example(text=BS + "U0010FFFFservice <x> {}")  # the last code point is decoded, so the keyword stands alone
def test_the_service_check_agrees_on_generated_text(js: Bridge, text: str) -> None:
    assert js("usesService", text) is serve.uses_service(text)


@given(text=st.text(max_size=30))
def test_the_service_check_agrees_on_any_text(js: Bridge, text: str) -> None:
    assert js("usesService", text) is serve.uses_service(text)


@pytest.mark.parametrize(
    ("text", "has"),
    [
        ("SELECT * FROM <http://e.org/g> WHERE { ?s ?p ?o }", True),
        ("select * from<http://e.org/g> { ?s ?p ?o }", True),
        ("SELECT * FROM NAMED <http://e.org/g> WHERE { GRAPH ?g { ?s ?p ?o } }", False),
        ("SELECT * FROM named<http://e.org/g> { GRAPH ?g { ?s ?p ?o } }", False),
        ('SELECT ?from WHERE { ?s ex:from "FROM <x>" } # FROM <y>', False),
        ("PREFIX from: <http://e.org/> SELECT * { from:a ?p ?o }", False),
    ],
)
def test_the_from_check_finds_the_clause_and_only_the_clause(js: Bridge, text: str, has: bool) -> None:
    assert serve.uses_from(text) is has
    assert js("usesFrom", text) is has


@pytest.mark.parametrize(
    ("text", "undeclared"),
    [
        ("SELECT * WHERE { ?p a kgl:Project ; dct:title ?t }", ["kgl", "dct"]),
        ("PREFIX kgl: <http://e.org/> SELECT * { ?p a kgl:Project ; dct:title ?t }", ["dct"]),
        ('SELECT * { ?s <http://e.org/a> "12:30" ; ?p ?o } # see rdfs:label', []),
        ("SELECT * { ?s ?p ?o FILTER(?o = xsd:date) } ", ["xsd"]),
        ('SELECT * { ?s ?p "1"^^xsd:int }', ["xsd"]),
        ("SELECT * { ?s :local ?o }", [""]),
        ("SELECT * { ?s foo:bar ?o . ?s foo:baz ?o }", ["foo"]),
        ("SELECT * { ?s ?p ?o }", []),
        ("PREFIX a: <http://e.org/> SELECT * { ?s a:x/skos:broader ?o }", ["skos"]),
    ],
)
def test_the_page_finds_each_undeclared_prefix(js: Bridge, text: str, undeclared: list[str]) -> None:
    assert js("undeclaredPrefixes", text) == undeclared


def test_the_page_declares_only_the_prefixes_it_knows(js: Bridge) -> None:
    known = [["kgl:", "https://e.org/ont#"], ["dct:", "http://purl.org/dc/terms/"]]
    out = js("withKnownPrefixes", "SELECT * { ?p a kgl:Project ; foo:x ?y }", known)
    assert out == {
        "text": "PREFIX kgl: <https://e.org/ont#>\nSELECT * { ?p a kgl:Project ; foo:x ?y }",
        "added": ["kgl"],
    }
    declared = "PREFIX kgl: <https://other.org/> SELECT * { ?p a kgl:Project }"
    assert js("withKnownPrefixes", declared, known) == {"text": declared, "added": []}


@pytest.mark.parametrize(
    ("text", "vars", "order"),
    [
        ("SELECT * WHERE { ?s ?p ?o }", ["o", "p", "s"], ["s", "p", "o"]),
        ("select distinct * { ?b ?a $c } # ?z", ["a", "b", "c"], ["b", "a", "c"]),
        ('SELECT * { ?x ?y "?z" BIND(1 AS ?z) }', ["x", "y", "z"], ["x", "y", "z"]),
        ("SELECT ?o ?s WHERE { ?s ?p ?o }", ["o", "s"], None),
        ("SELECT * { ?item ?i ?it }", ["i", "it", "item"], ["item", "i", "it"]),
    ],
)
def test_select_star_columns_follow_the_pattern(
    js: Bridge, text: str, vars: list[str], order: list[str] | None
) -> None:
    assert js("starOrder", text, vars) == order


@given(text=_SPARQLISH)
def test_the_from_check_agrees_on_generated_text(js: Bridge, text: str) -> None:
    assert js("usesFrom", text) is serve.uses_from(text)


@pytest.mark.parametrize(
    ("text", "form"),
    [
        ("SELECT * {}", "select"),
        ("PREFIX ex: <http://e/> BASE <http://b/> ask {}", "ask"),
        ("# a comment\nPREFIX : <http://e/>\nCONSTRUCT WHERE {}", "construct"),
        ("PREFIX ex: <http://e/> INSERT DATA { ex:a ex:b ex:c }", "insert"),
        ("  delete where { ?s ?p ?o }", "delete"),
        ("", ""),
    ],
)
def test_the_query_form_is_read_after_the_prologue(js: Bridge, text: str, form: str) -> None:
    assert js("queryForm", text) == form


@pytest.mark.parametrize(
    ("text", "refused"),
    [
        ("SELECT * WHERE { ?s ?p ?o }", ""),
        ("ASK { ?s ?p ?o }", ""),
        ("CONSTRUCT WHERE { ?s ?p ?o }", ""),
        ("DESCRIBE <http://e/a>", ""),
        ("", ""),  # nothing to refuse: the engine reports the syntax error itself
        ("# only a comment", ""),
        ("SELECT * WHERE { SERVICE SILENT <http://e/> { ?s ?p ?o } }", "SERVICE"),
        ("LOAD <http://e/data>", "LOAD"),
        ("CLEAR ALL", "CLEAR"),
        ("WITH <http://e/g> DELETE { ?s ?p ?o } WHERE { ?s ?p ?o }", "WITH"),
        ("hello world", ""),  # not an update: the parser says what is wrong, not "would change the graph"
    ],
)
def test_the_page_names_what_it_refuses(js: Bridge, text: str, refused: str) -> None:
    reason = js("refusal", text)
    assert (refused in reason) if refused else reason == ""


# ------------------------------------------------------------------ writing terms


_TEXT = st.text(alphabet=st.characters(exclude_categories=["Cs"]), max_size=20)


# each character with an escape of its own, other control characters, DEL, and characters kept as they are
_SPECIAL = "".join(
    map(chr, (8, 9, 10, 12, 13, 34, 92, 0, 1, 31, 127, 128, 0xE9, 0x2028, 0xFFFD, 0xFFFE, 0xFFFF, 0x1F600))
)


@given(value=_TEXT)
@example(value=_SPECIAL)
def test_a_literal_is_quoted_as_oxigraph_quotes_it(js: Bridge, value: str) -> None:
    assert js("quoted", value) == str(ox.Literal(value))


def test_every_character_oxigraph_escapes_is_escaped_alike(js: Bridge) -> None:
    """Every code point but the surrogates, one string per plane. Oxigraph escapes 37 of them: the control
    characters, DEL, quote, backslash, and the noncharacters U+FFFE and U+FFFF that Hypothesis found."""
    for plane in range(17):
        text = "".join(chr(c) for c in range(plane << 16, (plane + 1) << 16) if not 0xD800 <= c <= 0xDFFF)
        assert js("quoted", text) == str(ox.Literal(text)), f"plane {plane}"


_LITERALS = st.one_of(
    st.builds(ox.Literal, _TEXT),
    st.builds(
        lambda v, lang: ox.Literal(v, language=lang), _TEXT, st.sampled_from(["en", "fr", "en-gb", "zh-hant"])
    ),
    st.builds(
        lambda v, dt: ox.Literal(v, datatype=ox.NamedNode(dt)),
        st.from_regex(r"-?[0-9]{1,6}(\.[0-9]{1,3})?", fullmatch=True),
        st.sampled_from(
            ["http://www.w3.org/2001/XMLSchema#decimal", "http://www.w3.org/2001/XMLSchema#integer"]
        ),
    ),
    st.builds(lambda v: ox.Literal(v, datatype=ox.NamedNode("http://e.org/dt")), _TEXT),
)


@given(objects=st.lists(_LITERALS, min_size=1, max_size=4))
def test_a_json_result_term_is_written_as_pyoxigraph_writes_it(js: Bridge, objects: list[ox.Literal]) -> None:
    store = ox.Store()
    subject = ox.BlankNode("b0")
    for o in objects:
        store.add(ox.Quad(subject, ox.NamedNode("http://e.org/p"), o, ox.NamedNode("http://e.org/g")))
    result = store.query("SELECT ?s ?o WHERE { ?s ?p ?o } ORDER BY ?o", use_default_graph_as_union=True)
    assert isinstance(result, ox.QuerySolutions)
    rows = list(result)
    bindings = _json_bindings_union(store)
    assert len(bindings) == len(rows)
    for binding, row in zip(bindings, rows, strict=True):
        term = row["o"]
        assert term is not None
        assert js("fromJson", binding["o"])["s"] == str(term)
        assert js("fromJson", binding["s"])["s"] == str(row["s"])


def _json_bindings_union(store: ox.Store) -> list[dict[str, Any]]:
    result = store.query("SELECT ?s ?o WHERE { ?s ?p ?o } ORDER BY ?o", use_default_graph_as_union=True)
    assert isinstance(result, ox.QuerySolutions)
    raw = result.serialize(format=ox.QueryResultsFormat.JSON)
    assert raw is not None
    bindings: list[dict[str, Any]] = json.loads(raw)["results"]["bindings"]
    return bindings


@pytest.mark.parametrize(
    ("binding", "cell"),
    [
        (
            {"type": "literal", "value": "Kenya", "xml:lang": "en"},
            {"k": "Literal", "v": "Kenya", "l": "en", "s": '"Kenya"@en'},
        ),
        (
            {"type": "literal", "value": "1.5", "datatype": "http://www.w3.org/2001/XMLSchema#decimal"},
            {
                "k": "Literal",
                "v": "1.5",
                "d": "http://www.w3.org/2001/XMLSchema#decimal",
                "s": '"1.5"^^<http://www.w3.org/2001/XMLSchema#decimal>',
            },
        ),
        (
            {"type": "literal", "value": "x"},
            {"k": "Literal", "v": "x", "d": "http://www.w3.org/2001/XMLSchema#string", "s": '"x"'},
        ),
        ({"type": "bnode", "value": "b1"}, {"k": "BlankNode", "v": "b1", "s": "_:b1"}),
        (
            {"type": "triple", "value": {}},
            {"k": "Other", "v": '{"type":"triple","value":{}}', "s": '{"type":"triple","value":{}}'},
        ),
    ],
)
def test_a_json_binding_becomes_the_whole_cell_the_page_draws(
    js: Bridge, binding: dict[str, Any], cell: dict[str, Any]
) -> None:
    assert js("fromJson", binding) == cell


@pytest.mark.parametrize(
    ("term", "cell"),
    [
        (
            {"termType": "Literal", "value": "a", "language": "fr", "s": '"a"@fr'},
            {"k": "Literal", "v": "a", "l": "fr", "s": '"a"@fr'},
        ),
        (
            {
                "termType": "Literal",
                "value": "2",
                "language": "",
                "datatype": "http://e.org/dt",
                "s": '"2"^^<http://e.org/dt>',
            },
            {"k": "Literal", "v": "2", "d": "http://e.org/dt", "s": '"2"^^<http://e.org/dt>'},
        ),
        ({"termType": "NamedNode", "value": "http://e.org/a", "s": "<http://e.org/a>"}, None),
        (None, None),
    ],
)
def test_an_engine_term_becomes_the_whole_cell_the_page_draws(
    js: Bridge, term: dict[str, Any] | None, cell: dict[str, Any] | None
) -> None:
    want = cell
    if term is not None and cell is None:  # an IRI keeps only kind, value and form
        want = {"k": term["termType"], "v": term["value"], "s": term["s"]}
    assert js("fromTerm", term) == want


def test_an_iri_and_an_unbound_cell(js: Bridge) -> None:
    assert js("fromJson", {"type": "uri", "value": "http://e.org/a"}) == {
        "k": "NamedNode",
        "v": "http://e.org/a",
        "s": "<http://e.org/a>",
    }
    assert js("fromJson", None) is None


# ------------------------------------------------------------------ canonical answers


def _cell(term: site.Cell) -> dict[str, Any] | None:
    """A term as the page holds it."""
    if term is None:
        return None
    assert not isinstance(term, ox.Triple)
    kind = {ox.NamedNode: "NamedNode", ox.BlankNode: "BlankNode", ox.Literal: "Literal"}[type(term)]
    return {"k": kind, "v": term.value, "s": str(term)}


_CELLS: st.SearchStrategy[site.Cell] = st.one_of(
    st.none(),
    st.builds(lambda s: ox.NamedNode(f"http://e.org/{s}"), st.from_regex(r"[a-z0-9]{0,4}", fullmatch=True)),
    _LITERALS,
    st.builds(
        lambda gs: ox.Literal(" ".join(gs)), st.lists(st.from_regex(r"http://g/[a-z]{1,3}", fullmatch=True))
    ),
)


def test_lines_are_sorted_by_code_point_as_python_sorts_them(js: Bridge) -> None:
    """U+FFFD sorts before U+1F600 by code point, after it by UTF-16 unit: the page sorts as Python."""
    rows: list[list[site.Cell]] = [[ox.Literal(chr(0x1F600))], [ox.Literal(chr(0xFFFD))], [ox.Literal("a")]]
    want = site.canonical_lines(["x"], rows)
    assert js("canonicalLines", ["x"], [[_cell(t) for t in row] for row in rows]) == want
    graphs = ox.Literal(f"http://g/{chr(0x1F600)} http://g/{chr(0xFFFD)}")
    assert js("canonicalLines", ["graphs"], [[_cell(graphs)]]) == site.canonical_lines(["graphs"], [[graphs]])


@given(
    variables=st.sampled_from([["a", "graphs"], ["g", "b"], ["graphs"], ["x", "y", "z"]]),
    data=st.data(),
)
def test_the_page_and_the_build_reduce_an_answer_to_the_same_lines(
    js: Bridge, variables: list[str], data: st.DataObject
) -> None:
    rows = data.draw(st.lists(st.lists(_CELLS, min_size=len(variables), max_size=len(variables)), max_size=6))
    page_rows = [[_cell(t) for t in row] for row in rows]
    want = site.canonical_lines(variables, rows)
    assert js("canonicalLines", variables, page_rows) == want
    assert js("digest", variables, page_rows) == hashlib.sha256("\n".join(want).encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ the engine itself


def _engine_questions() -> list[site.Question]:
    """The competency questions and the explorer's own, all run on the materialised fixture."""
    files = sorted(CQ_DIR.glob("cq*.rq"))
    cqs = [site.Question(p.stem, p.stem, "", p.read_text(encoding="utf-8")) for p in files]
    return cqs + site.read_questions(site.QUESTIONS_DIR)


@pytest.fixture(scope="module")
def fixture_graph() -> tuple[ox.Store, str]:
    store = store_mod.open_dataset(FIXTURE)
    materialise.materialise(store)
    return store, site.dump(store).decode("utf-8")


@pytest.fixture(scope="module")
def pinned_engine() -> None:
    """The engine files the page ships, checked against their pins; CI's explorer job requires them."""
    if not (ENGINE_DIR / "web.js").is_file():
        if os.environ.get("KGLAB_REQUIRE_ENGINE"):
            pytest.fail("the explorer job must test the page's engine: run `npm ci` in site/")
        pytest.skip("the engine is not installed (npm ci in site/)")
    site.check_vendor(ENGINE_DIR, json.loads(site.VENDOR_PINS.read_text(encoding="utf-8")))


@pytest.mark.parametrize("question", _engine_questions(), ids=lambda q: q.id)
def test_the_page_engine_answers_every_question_as_pyoxigraph_does(
    js: Bridge, pinned_engine: None, fixture_graph: tuple[ox.Store, str], question: site.Question
) -> None:
    """pyoxigraph and the page's WebAssembly Oxigraph, on the same quads: the same answer, row for row."""
    store, nquads = fixture_graph
    want = site.answer(store, question)
    got = js("engineAnswer", nquads, question.sparql)
    assert got["quads"] == len(store)
    assert (tuple(got["vars"]), got["rows"], got["sha256"]) == (want.vars, want.rows, want.sha256)


@pytest.mark.parametrize("question", _engine_questions(), ids=lambda q: q.id)
def test_the_page_csv_is_the_bytes_kglab_query_writes(
    js: Bridge, pinned_engine: None, fixture_graph: tuple[ox.Store, str], question: site.Question
) -> None:
    """Download CSV on the page and `kglab query` give the same file for every question, byte for byte."""
    store, nquads = fixture_graph
    got = js("engineAnswer", nquads, question.sparql)
    body, _ = serve.run_query(store, question.sparql, "text/csv")
    assert js("toCsv", got["vars"], got["cells"]).encode("utf-8") == serve.answer_csv(body)


def test_the_page_writes_a_graphs_cell_sorted_and_quotes_as_csv_does(js: Bridge) -> None:
    lit = {"k": "Literal", "v": "b a"}
    said = {"k": "Literal", "v": 'say "hi", then\ngo'}
    rows = [[{"k": "NamedNode", "v": "http://e.org/x"}, lit], [said, None]]
    want = 'g,graphs\r\nhttp://e.org/x,a b\r\n"say ""hi"", then\ngo",\r\n'
    assert js("toCsv", ["g", "graphs"], rows) == want


def test_a_graphs_cell_is_written_sorted_and_nothing_else_changes() -> None:
    body = b'g,graphs\r\nx,"b a"\r\n,c\r\n'
    assert serve.answer_csv(body) == b"g,graphs\r\nx,a b\r\n,c\r\n"
    plain = b'x,y\r\n"a,b",c d\r\n'
    assert serve.answer_csv(plain) == plain


def test_the_engine_comparison_is_not_empty(fixture_graph: tuple[ox.Store, str]) -> None:
    """Equal empty answers would prove nothing: most of the questions must find rows in the fixture."""
    store, _ = fixture_graph
    answered = [q.id for q in _engine_questions() if site.answer(store, q).rows > 0]
    assert len(answered) >= 12, answered


def test_the_stored_answers_are_the_cells_the_page_builds_from_the_engine(
    js: Bridge, pinned_engine: None, fixture_graph: tuple[ox.Store, str]
) -> None:
    """Without its engine the page shows answers.json: each cell must be the one terms.js makes live."""
    store, nquads = fixture_graph
    questions = _engine_questions()
    stored = site.precomputed(store, questions)["questions"]
    assert isinstance(stored, dict)
    for q in questions:
        got = js("engineAnswer", nquads, q.sparql)
        mine = stored[q.id]
        assert mine["vars"] == got["vars"], q.id

        def key(row: object) -> str:
            return json.dumps(row, sort_keys=True)

        assert sorted(map(key, mine["rows"])) == sorted(map(key, got["cells"])), q.id
        assert js("digest", mine["vars"], mine["rows"]) == site.answer(store, q).sha256, q.id
