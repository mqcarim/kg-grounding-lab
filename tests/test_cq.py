"""Competency questions: the ontology must answer each one over the materialised fixture, exactly."""

from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pyoxigraph as ox
import pytest

from kglab import materialise
from kglab import store as store_mod
from kglab.namespaces import PREFIXES
from tests._paths import CQ_DIR, FIXTURE

CQ_FILES = sorted(CQ_DIR.glob("cq*.rq"))
EXPECTED_CATALOGUE = [f"cq{n:02d}" for n in range(1, 18)]  # CQ13 to CQ17: one per D-017 convention
# W3C ORG, which the ontology reuses for org:subOrganizationOf (D-017 lending windows); not a prompt prefix.
ALSO_ALLOWED = {"xsd": "http://www.w3.org/2001/XMLSchema#", "org": "http://www.w3.org/ns/org#"}


def _norm(value: str) -> str | Decimal:
    try:
        return Decimal(value).normalize()
    except InvalidOperation:
        return value


def _expected(text: str) -> list[list[str | Decimal]]:
    line = next(ln for ln in text.splitlines() if ln.startswith("#@expect "))
    rows: list[list[str]] = json.loads(line.removeprefix("#@expect "))
    return [[_norm(v) for v in row] for row in rows]


@pytest.fixture(scope="module")
def store() -> ox.Store:
    s = store_mod.open_dataset(FIXTURE)
    materialise.materialise(s)
    return s


def test_the_catalogue_is_complete() -> None:
    assert [p.name[:4] for p in CQ_FILES] == EXPECTED_CATALOGUE


@pytest.mark.parametrize("path", CQ_FILES, ids=lambda p: p.stem)
def test_prefixes_are_canonical(path: Path) -> None:
    """A question never redefines a canonical prefix, so prompts and queries share one vocabulary."""
    declared = dict(re.findall(r"^PREFIX (\w+): <([^>]+)>", path.read_text(encoding="utf-8"), re.MULTILINE))
    canonical = {**PREFIXES, **ALSO_ALLOWED}
    assert {name: iri for name, iri in declared.items() if canonical.get(name) != iri} == {}


@pytest.mark.parametrize("path", CQ_FILES, ids=lambda p: p.stem)
def test_competency_question(store: ox.Store, path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    solutions = store.query(text, use_default_graph_as_union=True)
    assert isinstance(solutions, ox.QuerySolutions)
    variables = [v.value for v in solutions.variables]
    rows = [[_norm(sol[v].value) for v in variables] for sol in solutions]
    expected = _expected(text)
    if "ORDER BY" not in text:
        rows, expected = sorted(rows, key=str), sorted(expected, key=str)
    assert rows == expected
