"""SHACL regression suite: the valid fixture conforms, every case in the table fires exactly the constraints
it names (no more, no fewer), and the report is a deterministic, serialisable artefact."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest
import rdflib
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from kglab import shacl
from kglab.namespaces import GRAPH, KGL, KGV, PROJECT, PROV_GRAPH
from tests.shacl_cases import CASES, CLASS1, FIN1, P1, PREFIXES, Case, add, seq, swap


def _copy(ds: rdflib.Dataset) -> rdflib.Dataset:
    out = rdflib.Dataset()
    out.parse(data=ds.serialize(format="nquads"), format="nquads")
    return out


def _keys(results: tuple[shacl.ShaclResult, ...]) -> frozenset[str]:
    return frozenset(r.key for r in results)


def _result(
    severity: shacl.Severity = "Violation", key: str = "k", focus: str = "n", **kw: str
) -> shacl.ShaclResult:
    fields = {"path": "", "component": "c", "message": "m", **kw}
    return shacl.ShaclResult(severity=severity, key=key, focus=focus, **fields)


def test_fixture_conforms_with_no_warnings(fixture_dataset: rdflib.Dataset) -> None:
    report = shacl.validate_dataset(fixture_dataset)
    assert report.results == (), report.summary()
    assert report.integrity == ()
    assert report.passes(0)


def test_case_ids_are_unique() -> None:
    ids = [c.id for c in CASES]
    assert len(ids) == len(set(ids))


def test_the_table_has_positive_cases() -> None:
    """Valid edge cases guard against shapes that over-fire."""
    assert sum(1 for c in CASES if not c.violations and not c.warnings) >= 10


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_case_fires_exactly_the_named_constraints(fixture_dataset: rdflib.Dataset, case: Case) -> None:
    fixture_dataset.update(PREFIXES + case.update)
    report = shacl.validate_dataset(fixture_dataset)
    assert _keys(report.violations) == case.violations, report.summary()
    assert _keys(report.warnings) == case.warnings, report.summary()
    assert report.integrity == ()


# ------------------------------------------------------------------------------------- dataset integrity


def test_default_graph_must_be_empty(fixture_dataset: rdflib.Dataset) -> None:
    assert shacl.default_graph_triples(fixture_dataset) == 0
    fixture_dataset.default_graph.add((PROJECT["wb-P000001"], KGL.hasStatus, KGV["status-4"]))
    assert shacl.default_graph_triples(fixture_dataset) == 1
    report = shacl.validate_dataset(fixture_dataset)
    assert report.integrity == ("1 triple(s) in the default graph (every triple must be in a named graph)",)
    assert not report.passes(1000), "integrity problems fail whatever the violation threshold"


def test_every_named_graph_must_be_described(fixture_dataset: rdflib.Dataset) -> None:
    assert shacl.undescribed_graphs(fixture_dataset) == []
    fixture_dataset.graph(GRAPH["mystery"]).add((PROJECT["wb-P000001"], KGL.hasStatus, KGV["status-2"]))
    assert shacl.undescribed_graphs(fixture_dataset) == [str(GRAPH["mystery"])]
    report = shacl.validate_dataset(fixture_dataset)
    assert report.integrity == (f"graph {GRAPH['mystery']} is not described in the provenance graph",)
    assert not report.passes(0)


def test_removing_a_graph_description_is_caught(fixture_dataset: rdflib.Dataset) -> None:
    fixture_dataset.update(PREFIXES + "DELETE DATA { GRAPH graph:prov { graph:er a kgl:DerivedGraph } }")
    assert shacl.undescribed_graphs(fixture_dataset) == [str(GRAPH["er"])]


def test_empty_graphs_and_the_provenance_graph_need_no_description(fixture_dataset: rdflib.Dataset) -> None:
    fixture_dataset.graph(GRAPH["empty"])
    assert len(fixture_dataset.graph(PROV_GRAPH)) > 0
    assert shacl.undescribed_graphs(fixture_dataset) == []


# ------------------------------------------------------------------------------------- report semantics


@pytest.mark.parametrize(
    ("violations", "max_violations", "passes"),
    [(0, 0, True), (1, 0, False), (3, 3, True), (4, 3, False)],
)
def test_threshold(violations: int, max_violations: int, passes: bool) -> None:
    report = shacl.ValidationReport(results=tuple(_result(focus=f"n{i}") for i in range(violations)))
    assert report.passes(max_violations) is passes


def test_warnings_do_not_count_against_the_threshold() -> None:
    report = shacl.ValidationReport(results=(_result("Warning"), _result("Warning", focus="m")))
    assert report.passes(0)
    assert len(report.warnings) == 2
    assert report.violations == ()


def test_negative_threshold_is_rejected() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        shacl.ValidationReport().passes(-1)


def test_result_order_is_total() -> None:
    """Every field takes part in the order, so two runs print identical reports."""
    a = _result(message="a")
    b = _result(message="b")
    c = _result(component="a", message="z")
    assert sorted([b, c, a]) == [c, a, b]


def test_summary_is_exact() -> None:
    report = shacl.ValidationReport(
        results=(
            _result("Violation", "Chunk-end", "chunk:1", path="https://x/p", message="bad end"),
            _result("Violation", "Chunk-end", "chunk:2", path="https://x/p", message="bad end"),
            _result("Warning", "Project-sectorShareSum", "project:1", message="over 100"),
        ),
        integrity=("graph g is not described in the provenance graph",),
    )
    assert report.summary() == "\n".join(
        [
            "2 violation(s), 1 warning(s)",
            "  Violation Chunk-end                                x2",
            "  Warning   Project-sectorShareSum                   x1",
            "  e.g. Chunk-end: chunk:1 https://x/p bad end",
            "  e.g. Project-sectorShareSum: project:1 over 100",
            "  integrity: graph g is not described in the provenance graph",
        ]
    )


def test_report_json_is_canonical(fixture_dataset: rdflib.Dataset) -> None:
    fixture_dataset.update(
        PREFIXES
        + seq(swap(FIN1, "kgl:amount", '"-1.00"^^xsd:decimal'), swap(CLASS1, "kgl:sharePercent", "120.0"))
    )
    first = shacl.validate_dataset(fixture_dataset).to_json()
    second = shacl.validate_dataset(_copy(fixture_dataset)).to_json()
    assert first == second
    assert first.endswith("\n")
    assert "\r" not in first
    payload = json.loads(first)
    assert list(payload) == sorted(payload)
    assert (payload["violations"], payload["warnings"], payload["integrity"]) == (2, 1, [])
    keys = [r["key"] for r in payload["results"]]
    assert keys == ["Classification-share", "Financing-amount", "Project-sectorShareSum"]


def test_result_fields_are_read_from_the_report(fixture_dataset: rdflib.Dataset) -> None:
    """Focus, path (including an inverse path), component and message all come through."""
    fixture_dataset.update(
        PREFIXES + f"DELETE DATA {{ GRAPH graph:src-wb-fixture {{ {P1} kgl:hasFinancing {FIN1} }} }}"
    )
    (result,) = shacl.validate_dataset(fixture_dataset).results
    assert result.severity == "Violation"
    assert result.key == "Financing-project"
    assert result.focus == str(
        rdflib.URIRef("https://mqcarim.github.io/kg-grounding-lab/id/node/wb-P000001-financing-1")
    )
    assert result.path == f"^{KGL.hasFinancing}"
    assert result.component == "MinCountConstraintComponent"
    assert result.message == "A financing belongs to exactly one project."


def test_validation_does_not_modify_its_input(fixture_dataset: rdflib.Dataset) -> None:
    union = shacl.union_graph(fixture_dataset)
    before = set(union)
    shacl.validate_graph(union)
    assert set(union) == before
    assert set(shacl.shapes_graph()) == set(shacl.shapes_graph())


# ------------------------------------------------------------------------------------- properties

_SLOW = settings(max_examples=25, suppress_health_check=[HealthCheck.function_scoped_fixture])


@_SLOW
@given(
    amount=st.decimals(
        min_value=Decimal("-1e12"), max_value=Decimal("1e12"), places=2, allow_nan=False, allow_infinity=False
    )
)
@example(amount=Decimal("0.00"))
@example(amount=Decimal("-0.01"))
def test_amount_violation_iff_negative(fixture_dataset: rdflib.Dataset, amount: Decimal) -> None:
    ds = _copy(fixture_dataset)
    literal = rdflib.Literal(amount, datatype=rdflib.XSD.decimal).n3()
    ds.update(PREFIXES + swap(FIN1, "kgl:amount", literal))
    keys = _keys(shacl.validate_dataset(ds).violations)
    assert keys == (frozenset({"Financing-amount"}) if amount < 0 else frozenset())


@_SLOW
@given(shares=st.lists(st.decimals(min_value=0, max_value=100, places=1), min_size=1, max_size=4))
@example(shares=[Decimal("100.0"), Decimal("0.5")])
@example(shares=[Decimal("100.0"), Decimal("0.6")])
def test_sector_share_warning_iff_sum_over_tolerance(
    fixture_dataset: rdflib.Dataset, shares: list[Decimal]
) -> None:
    ds = _copy(fixture_dataset)
    # Replace P1's sector classification with n classifications on distinct sectors of one scheme.
    ds.update(
        PREFIXES + f"DELETE {{ GRAPH ?g {{ {CLASS1} ?p ?o }} }} WHERE {{ GRAPH ?g {{ {CLASS1} ?p ?o }} }}"
    )
    ds.update(
        PREFIXES + f"DELETE DATA {{ GRAPH graph:src-wb-fixture {{ {P1} kgl:hasClassification {CLASS1} }} }}"
    )
    updates = []
    for i, share in enumerate(shares):
        sector, node = f"kgv:wb-sector-G{i}", f"node:generated-{i}"
        updates += [
            add(sector, "a", "skos:Concept", "graph:codelists-fixture"),
            add(sector, "a", "kgl:Sector", "graph:codelists-fixture"),
            add(sector, "skos:inScheme", "kgv:wb-sector", "graph:codelists-fixture"),
            add(sector, "skos:prefLabel", f'"Generated sector {i}"@en', "graph:codelists-fixture"),
            add(P1, "kgl:hasClassification", node),
            add(node, "a", "kgl:Classification"),
            add(node, "kgl:classifiedAs", sector),
            add(node, "kgl:sharePercent", rdflib.Literal(share, datatype=rdflib.XSD.decimal).n3()),
        ]
    ds.update(PREFIXES + seq(*updates))
    report = shacl.validate_dataset(ds)
    assert report.violations == (), report.summary()
    expected = frozenset({"Project-sectorShareSum"}) if sum(shares) > Decimal("100.5") else frozenset()
    assert _keys(report.warnings) == expected


def test_results_are_deduplicated_and_sorted_whatever_order_the_validator_gives(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two result nodes with the same fields are one result, and the report is in sorted order.

    pySHACL's order depends on hashing, so a run of the real validator shows an unsorted or repeated list
    only sometimes; this results graph holds a repeat and a reverse order on every run."""
    sh = rdflib.Namespace("http://www.w3.org/ns/shacl#")
    results = rdflib.Graph()
    for focus in ("z", "a", "a"):  # reverse order, and "a" twice on two result nodes
        node = rdflib.BNode()
        results.add((node, rdflib.RDF.type, sh.ValidationResult))
        results.add((node, sh.resultSeverity, sh.Violation))
        results.add((node, sh.focusNode, rdflib.URIRef(f"http://example.org/{focus}")))
        results.add((node, sh.sourceConstraintComponent, sh.MinCountConstraintComponent))
        results.add((node, sh.resultMessage, rdflib.Literal("missing")))
    monkeypatch.setattr(shacl, "_pyshacl_validate", lambda *_a, **_k: (False, results, ""))
    report = shacl.validate_graph(rdflib.Graph(), shapes=rdflib.Graph())
    assert len(report.results) == 2
    assert list(report.results) == sorted(report.results)
