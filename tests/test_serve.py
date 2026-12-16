"""The endpoint's offline guard and its error mapping (the HTTP behaviour is in test_pipeline.py)."""

from __future__ import annotations

from typing import cast

import pyoxigraph as ox
import pytest
from hypothesis import given
from hypothesis import strategies as st

from kglab import serve

BS = chr(92)  # a backslash, built at run time so no tool decodes the escapes below while writing this file
U = BS + "u"

FEDERATED = [
    "SELECT * WHERE { SERVICE <http://example.org/sparql> { ?s ?p ?o } }",
    "select * where { service silent <http://example.org/sparql> { ?s ?p ?o } }",
    "SELECT * WHERE { SERVICE<http://example.org/sparql>{?s ?p ?o} }",
    "SELECT * WHERE { SERVICE ?endpoint { ?s ?p ?o } }",
    "SELECT * WHERE { SERVICE#a comment\n<http://example.org/sparql> { ?s ?p ?o } }",
    "SELECT * WHERE { ?s ?p 'x' . SeRvIcE <http://example.org/sparql> { ?s ?p ?o } }",
    "PREFIX e: <http://example.org/> SELECT * WHERE { SERVICE e:sparql { ?s ?p ?o } }",
    "SELECT * WHERE { SERV" + U + "0049CE <http://example.org/sparql> { ?s ?p ?o } }",
    "SELECT * WHERE { " + BS + "U00000053ERVICE <http://example.org/sparql> { ?s ?p ?o } }",
    # escaped quotes open a string only after decoding; the raw scan still sees the keyword (fails closed)
    "SELECT * WHERE { BIND("
    + U
    + "0022 AS ?x) SERVICE <http://example.org/q> { } BIND("
    + U
    + "0022 AS ?y) }",
    "ASK { FILTER(?a<1) SERVICE <http://example.org/sparql> { } }",
    # an escaped quote in a prefixed name (PN_LOCAL_ESC) opens no string: found by review, round 2
    "PREFIX ex: <http://example.org/> SELECT * WHERE { OPTIONAL { ?s ?p ex:a" + BS + "' }"
    " SERVICE SILENT <http://example.org/sparql> { ?a ?b ?c } FILTER(BOUND(?s) || 'x' = 'x') } LIMIT 3",
    "PREFIX ex: <http://e/> SELECT * { ?s ex:p" + BS + "' ex:q" + BS + "' . SERVICE <http://e/q> {} }",
]

LOCAL = [
    "SELECT * WHERE { ?s ?p ?o }",
    "SELECT ?service WHERE { ?service ?p ?o }",
    "SELECT $service WHERE { $service ?p ?o }",
    "PREFIX service: <http://example.org/> SELECT * WHERE { ?s service:x ?o }",
    "PREFIX e: <http://example.org/> SELECT * WHERE { ?s e:service ?o . ?s e:service-area ?a }",
    "SELECT * WHERE { ?s ?p 'public service delivery' }",
    'SELECT * WHERE { ?s ?p "a \\"SERVICE\\" b" }',
    "SELECT * WHERE { ?s ?p '''SERVICE <x> { }''' }",
    'SELECT * WHERE { ?s ?p """multi\nline SERVICE <x> { }""" }',
    "SELECT * WHERE { ?s <http://example.org/service> ?o }",
    "SELECT * WHERE { ?s ?p ?o } # SERVICE <http://example.org/sparql> { }",
    "SELECT * WHERE { ?s ?p ?o . ?s ?q ?servicer . ?s ?r ?selfservice }",
]


@pytest.mark.parametrize("text", FEDERATED)
def test_federated_queries_are_detected(text: str) -> None:
    assert serve.uses_service(text)


@pytest.mark.parametrize("text", LOCAL)
def test_local_queries_are_not_flagged(text: str) -> None:
    assert not serve.uses_service(text)


@pytest.mark.parametrize("text", LOCAL)
def test_the_local_cases_are_valid_sparql(text: str) -> None:
    assert isinstance(ox.Store().query(text), ox.QuerySolutions)  # a false positive must be valid SPARQL


# Complete tokens of the kinds the guard masks, and some it does not.
_TOKEN = st.one_of(
    st.from_regex(r"'[a-zA-Z ]{0,8}'", fullmatch=True),
    st.from_regex(r'"[a-zA-Z ]{0,8}"', fullmatch=True),
    st.from_regex(r"'''[a-zA-Z '\n]{0,8}'''", fullmatch=True).filter(lambda t: not t[3:-3].endswith("'")),
    st.from_regex(r"<http://example\.org/[a-z]{0,6}>", fullmatch=True),
    st.from_regex(r"#[a-zA-Z <>{}'\"]{0,10}\n", fullmatch=True),
    st.from_regex(r"[?$][a-zA-Z]{1,6}", fullmatch=True),
    st.from_regex(r"ex:[a-z]{0,3}\\[_~.!$&'()*+,;=/?#@%-][a-z]{0,3}", fullmatch=True),  # local-name escapes
    st.sampled_from(["{", "}", ".", "(", ")", "<", ">", "=", " ", "\n", "FILTER", "a", "1"]),
)
_KEYWORD = st.tuples(*(st.sampled_from([c, c.upper()]) for c in "service")).map("".join)
_GAP = st.sampled_from([" ", "\n", "\t", "#c\n", ""])


_TARGET = st.sampled_from(["<http://example.org/q>", "?e", "e:q"])


@given(st.lists(_TOKEN, max_size=12), _KEYWORD, _GAP, _TARGET)
def test_service_after_complete_tokens_is_detected(
    tokens: list[str], keyword: str, gap: str, target: str
) -> None:
    text = " ".join(tokens) + " " + keyword + gap + (" " if not gap else "") + target + " { ?s ?p ?o }"
    assert serve.uses_service(text)


@given(st.text(alphabet=st.characters(blacklist_characters="'\\\n\r"), max_size=40))
def test_any_short_string_literal_is_masked(content: str) -> None:
    assert not serve.uses_service(f"SELECT * WHERE {{ ?s ?p '{content}' }}")


def test_run_query_refuses_federated_queries_before_running_them() -> None:
    class Untouchable:
        def query(self, *_a: object, **_k: object) -> object:
            raise AssertionError("the store must not be queried")

    with pytest.raises(serve.QueryError, match="offline"):
        serve.run_query(cast(ox.Store, Untouchable()), FEDERATED[0])


@pytest.mark.parametrize("error", [OSError("io"), RuntimeError("unbound")])
def test_evaluation_errors_become_query_errors(error: Exception) -> None:
    class Failing:
        def query(self, *_a: object, **_k: object) -> object:
            raise error

    with pytest.raises(serve.QueryError, match=str(error)):
        serve.run_query(cast(ox.Store, Failing()), "SELECT * WHERE { ?s ?p ?o }")


def test_errors_raised_while_serialising_become_query_errors() -> None:
    class LazyFailure:
        def serialize(self, **_k: object) -> bytes:
            raise RuntimeError("late")

    class Store:
        def query(self, *_a: object, **_k: object) -> object:
            return LazyFailure()

    with pytest.raises(serve.QueryError, match="late"):
        serve.run_query(cast(ox.Store, Store()), "SELECT * WHERE { ?s ?p ?o }")


def test_out_of_range_escapes_are_left_as_written() -> None:
    assert not serve.uses_service(r"SELECT * WHERE { ?s ?p '\UFFFFFFFF' }")


def test_accept_picks_the_first_known_format() -> None:
    store = ox.Store()
    _, media = serve.run_query(store, "SELECT * {}", "text/html, text/csv;q=0.9, application/json")
    assert media == "text/csv"
    _, media = serve.run_query(store, "CONSTRUCT WHERE { ?s ?p ?o }", "text/turtle")
    assert media == "text/turtle"


@pytest.mark.parametrize(
    ("header", "allowed"),
    [
        ("localhost", True),
        ("LOCALHOST:7878", True),
        ("127.0.0.1:7878", True),
        ("127.0.0.1", True),
        ("192.168.1.20:7878", True),  # bound to another interface by choice: still an address, not a name
        ("[::1]:7878", True),
        ("[::1]", True),
        ("evil.example", False),  # DNS rebinding: a name that now points here
        ("evil.example:7878", False),
        ("localhost.evil.example", False),
        ("127.0.0.1.nip.io", False),
        ("::1", False),  # an IPv6 address must be bracketed
        ("[::1", False),
        ("[::1]x", False),
        ("127.0.0.1:port", False),
        ("127.0.0.1:\u00b2", False),
        ("", False),
        (None, False),
    ],
)
def test_only_a_host_that_names_this_machine_by_address_is_served(header: str | None, allowed: bool) -> None:
    assert serve.host_allowed(header) is allowed
