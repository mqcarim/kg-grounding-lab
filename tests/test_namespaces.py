"""One prefix table for the whole lab: data, queries, prompts and documentation agree on it."""

from __future__ import annotations

import re

import rdflib

from kglab.namespaces import PREFIXES, sparql_prologue, turtle_prefixes
from tests._paths import FIXTURE


def test_turtle_and_sparql_prologues_declare_every_prefix_once() -> None:
    turtle = turtle_prefixes()
    sparql = sparql_prologue()
    assert len(turtle.splitlines()) == len(sparql.splitlines()) == len(PREFIXES)
    g = rdflib.Graph()
    g.parse(data=turtle + "project:wb-P1 kgl:hasStatus kgv:status-2 .", format="turtle")
    (s, p, o) = next(iter(g))
    assert (str(s), str(p), str(o)) == (
        PREFIXES["project"] + "wb-P1",
        PREFIXES["kgl"] + "hasStatus",
        PREFIXES["kgv"] + "status-2",
    )


def test_the_fixture_uses_the_canonical_prefixes() -> None:
    declared = dict(
        re.findall(r"^@prefix (\w+):\s+<([^>]+)>", FIXTURE.read_text(encoding="utf-8"), re.MULTILINE)
    )
    assert {k: v for k, v in declared.items() if PREFIXES.get(k) != v} == {}


def test_instance_namespaces_are_flat_and_distinct() -> None:
    instance = {k: v for k, v in PREFIXES.items() if "/id/" in v}
    assert len(set(instance.values())) == len(instance)
    assert all(v.endswith("/") for v in instance.values())
