"""The gold dataset of D-022: no route from gold to graph:er, graph:enrich or graph:inferred.

The fixture is the synthetic build of test_build run through the pipeline, with two plants in its graph: a
resolver link of a method no exact rule has (in graph:er), and a skos:broader triple in graph:enrich with its
provenance. Neither may reach the gold dataset, by any graph, by inference or by a query.
"""

from __future__ import annotations

import dataclasses
import json
import shutil
from pathlib import Path

import pyoxigraph as ox
import pytest
import rdflib

from kglab import build, cli, gold_dataset, organisations, pipeline, tables
from kglab.config import load_scope
from kglab.gold_dataset import EXCLUDED, GOLD_INFERRED, LINKS_EXACT, GoldDatasetError
from kglab.namespaces import (
    ENRICH_GRAPH,
    ER_GRAPH,
    GRAPH,
    INFERRED_GRAPH,
    KGL,
    KGV,
    ORGANISATION,
    PREFIXES,
    PROV_GRAPH,
)
from tests._paths import REPO
from tests.test_build import MANIFEST
from tests.test_build import tables as synthetic_tables
from tests.test_pipeline import _locations

PLANTED_ORG = "https://w3id.org/kg-grounding-lab/id/organisation/planted-by-the-resolver"
PLANTED_ACTIVITY = "https://w3id.org/kg-grounding-lab/id/activity/enrich-planted"
BROADER = PREFIXES["skos"] + "broader"
RESOLVED_TO = str(KGL.resolvedTo)


@dataclasses.dataclass(frozen=True)
class Built:
    kg: Path  # the build's N-Quads with the two plants
    clean: Path  # the build's N-Quads as the pipeline wrote them
    report: dict[str, object]
    tables: tables.Tables
    mention: str  # the mention the planted link resolves


def _unresolved_mention(kg: Path) -> str:
    store = ox.Store()
    store.bulk_load(path=str(kg), format=ox.RdfFormat.N_QUADS)
    rows = store.query(
        f"""SELECT ?m WHERE {{ ?part <{KGL.orgMention}> ?m .
            FILTER NOT EXISTS {{ ?m <{KGL.resolvedTo}> ?o }} }} ORDER BY ?m LIMIT 1""",
        use_default_graph_as_union=True,
    )
    assert isinstance(rows, ox.QuerySolutions)
    node = next(iter(rows))["m"]
    assert isinstance(node, ox.NamedNode)
    return node.value


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Built:
    root = tmp_path_factory.mktemp("gold")
    t = dataclasses.replace(synthetic_tables(), scope_sha256=load_scope().sha256)
    where = _locations(root, t)
    result = pipeline.run_all(where)
    assert result.ok, result.log
    clean = where.out_dir / "kg.nq"
    mention = _unresolved_mention(clean)
    er, enrich, prov = f"<{ER_GRAPH}>", f"<{ENRICH_GRAPH}>", f"<{PROV_GRAPH}>"
    plants = [
        f"<{mention}> <{RESOLVED_TO}> <{PLANTED_ORG}> {er} .",
        f'<{mention}> <{KGL.matchMethod}> "splink-2" {er} .',
        f"<{PLANTED_ORG}> <{PREFIXES['rdf']}type> <{KGL.Organisation}> {er} .",
        f"<{KGV['sector-planted']}> <{BROADER}> <{KGV['sector-broader-planted']}> {enrich} .",
        f"{enrich} <{PREFIXES['prov']}wasGeneratedBy> <{PLANTED_ACTIVITY}> {prov} .",
        f"<{PLANTED_ACTIVITY}> <{PREFIXES['rdf']}type> <{PREFIXES['prov']}Activity> {prov} .",
    ]
    kg = root / "planted.nq"
    kg.write_text(
        clean.read_text(encoding="utf-8") + "\n".join(plants) + "\n", encoding="utf-8", newline="\n"
    )
    report = json.loads((where.out_dir / "build-report.json").read_text(encoding="utf-8"))
    return Built(kg, clean, report, t, mention)


@pytest.fixture(scope="module")
def gold(built: Built) -> gold_dataset.GoldDataset:
    return gold_dataset.assemble(
        built.kg, gold_dataset.exact_layer(built.tables, organisations.load_registry(), MANIFEST)
    )


def _holds(store: ox.Store, s: str | None, p: str | None, o: str | None) -> bool:
    def node(v: str | None) -> ox.NamedNode | None:
        return None if v is None else ox.NamedNode(v)

    return next(iter(store.quads_for_pattern(node(s), node(p), node(o), None)), None) is not None


# ------------------------------------------------------------------------------------------ isolation


def test_the_gold_dataset_holds_no_excluded_graph(gold: gold_dataset.GoldDataset) -> None:
    graphs = {g.value for g in gold.store.named_graphs() if isinstance(g, ox.NamedNode)}
    assert graphs & EXCLUDED == set()
    assert {LINKS_EXACT, GOLD_INFERRED} <= graphs
    gold_dataset.unreachable(gold.store)


def test_the_planted_resolver_link_and_broader_triple_reach_no_graph(
    built: Built, gold: gold_dataset.GoldDataset
) -> None:
    assert not _holds(gold.store, built.mention, RESOLVED_TO, None)
    assert not _holds(gold.store, None, None, PLANTED_ORG)
    assert not _holds(gold.store, PLANTED_ORG, None, None)
    assert not _holds(gold.store, None, BROADER, str(KGV["sector-broader-planted"]))
    assert not _holds(gold.store, PLANTED_ACTIVITY, None, None)


def test_the_full_store_would_have_read_the_planted_link(built: Built, tmp_path: Path) -> None:
    """The control: through graph:inferred, the full store turns the planted link into a role shortcut."""
    store = pipeline.load_store(built.kg, tmp_path / "store")
    assert _holds(store, None, None, PLANTED_ORG)
    shortcut = list(
        store.quads_for_pattern(None, None, ox.NamedNode(PLANTED_ORG), ox.NamedNode(str(INFERRED_GRAPH)))
    )
    assert shortcut


def test_every_gold_link_is_exact_and_regenerated(built: Built, gold: gold_dataset.GoldDataset) -> None:
    links = list(gold.store.quads_for_pattern(None, ox.NamedNode(RESOLVED_TO), None, None))
    assert links
    assert {q.graph_name for q in links} == {ox.NamedNode(LINKS_EXACT)}
    methods = {
        q.object.value
        for q in gold.store.quads_for_pattern(None, ox.NamedNode(str(KGL.matchMethod)), None, None)
        if isinstance(q.object, ox.Literal)
    }
    assert methods == set(gold_dataset.EXACT_METHODS)
    assert gold.summary["exact_links"] == {"iati-ref-crosswalk-1": 1, "source-crosswalk-1": 1}
    assert gold.summary["sub_organisation_triples"] == 4
    assert gold.summary["excluded_quads"]["er"] > 0
    assert gold.summary["excluded_quads"]["enrich"] == 1


def test_gold_inferences_come_from_the_gold_graphs_only(gold: gold_dataset.GoldDataset) -> None:
    inferred = ox.NamedNode(GOLD_INFERRED)
    shortcuts = {
        q.object.value
        for q in gold.store.quads_for_pattern(None, None, None, inferred)
        if isinstance(q.object, ox.NamedNode) and q.object.value.startswith(str(ORGANISATION))
    }
    resolved = {
        q.object.value
        for q in gold.store.quads_for_pattern(
            None, ox.NamedNode(RESOLVED_TO), None, ox.NamedNode(LINKS_EXACT)
        )
        if isinstance(q.object, ox.NamedNode)
    }
    assert shortcuts
    assert shortcuts <= resolved
    assert gold.summary["gold_inferred_quads"] == sum(
        1 for _ in gold.store.quads_for_pattern(None, None, None, inferred)
    )
    prov = ox.NamedNode(str(PROV_GRAPH))
    assert _holds(gold.store, GOLD_INFERRED, PREFIXES["prov"] + "wasGeneratedBy", None)
    assert next(iter(gold.store.quads_for_pattern(ox.NamedNode(LINKS_EXACT), None, None, prov)), None)


def test_the_gold_dataset_is_deterministic(built: Built, gold: gold_dataset.GoldDataset) -> None:
    again = gold_dataset.assemble(
        built.kg, gold_dataset.exact_layer(built.tables, organisations.load_registry(), MANIFEST)
    )
    assert again.summary == gold.summary


# --------------------------------------------------------------------------------------- refusals


def test_a_build_whose_exact_links_differ_from_the_layer_is_refused(built: Built, tmp_path: Path) -> None:
    layer = gold_dataset.exact_layer(built.tables, organisations.load_registry(), MANIFEST)
    lines = built.clean.read_text(encoding="utf-8").splitlines()
    exact = next(
        line for line in lines if RESOLVED_TO in line and f"<{ER_GRAPH}>" in line and PLANTED_ORG not in line
    )
    dropped = tmp_path / "dropped.nq"
    dropped.write_text("\n".join(x for x in lines if x != exact) + "\n", encoding="utf-8")
    with pytest.raises(GoldDatasetError, match="not in the build's graph:er"):
        gold_dataset.assemble(dropped, layer)
    extra = tmp_path / "extra.nq"
    other = exact.replace(exact.split()[2], f"<{PLANTED_ORG}>")
    extra.write_text("\n".join([*lines, other]) + "\n", encoding="utf-8")
    with pytest.raises(GoldDatasetError, match="were not regenerated"):
        gold_dataset.assemble(extra, layer)


def test_a_layer_with_links_of_another_method_is_refused(built: Built) -> None:
    layer = gold_dataset.exact_layer(built.tables, organisations.load_registry(), MANIFEST)
    mention = next(layer.subjects(rdflib.URIRef(RESOLVED_TO), None))
    layer.set((mention, rdflib.URIRef(str(KGL.matchMethod)), rdflib.Literal("splink-2")))
    with pytest.raises(GoldDatasetError, match="other methods"):
        gold_dataset.assemble(built.clean, layer)


def test_a_graph_the_report_does_not_describe_is_refused(built: Built) -> None:
    with pytest.raises(GoldDatasetError, match="not the graph the build report describes"):
        gold_dataset.build_gold(built.kg, built.report, built.tables, organisations.load_registry(), MANIFEST)
    ok = gold_dataset.build_gold(
        built.clean, built.report, built.tables, organisations.load_registry(), MANIFEST
    )
    assert ok.summary["kg_nquads_sha256"] == built.report["kg_nquads_sha256"]


@pytest.mark.parametrize("graph", sorted(EXCLUDED))
def test_unreachable_names_a_held_or_described_excluded_graph(graph: str) -> None:
    held = ox.Store()
    held.add(
        ox.Quad(ox.NamedNode("urn:s"), ox.NamedNode("urn:p"), ox.NamedNode("urn:o"), ox.NamedNode(graph))
    )
    with pytest.raises(GoldDatasetError, match="holds"):
        gold_dataset.unreachable(held)
    described = ox.Store()
    described.add(
        ox.Quad(
            ox.NamedNode(graph), ox.NamedNode("urn:p"), ox.NamedNode("urn:o"), ox.NamedNode(str(PROV_GRAPH))
        )
    )
    with pytest.raises(GoldDatasetError, match="describes"):
        gold_dataset.unreachable(described)


# -------------------------------------------------------------------------------------- the query guard

G = str(GRAPH)


@pytest.mark.parametrize(
    "sparql",
    [
        f"SELECT * WHERE {{ GRAPH <{G}er> {{ ?s ?p ?o }} }}",
        f"PREFIX graph: <{G}> SELECT * WHERE {{ GRAPH graph:enrich {{ ?s ?p ?o }} }}",
        f"prefix g: <{G}> SELECT * FROM NAMED g:inferred WHERE {{ GRAPH ?g {{ ?s ?p ?o }} }}",
        f"PREFIX e: <{G}er> SELECT * WHERE {{ GRAPH e: {{ ?s ?p ?o }} }}",
        f"PREFIX : <{G}> SELECT * WHERE {{ GRAPH :er {{ ?s ?p ?o }} }}",
        "SELECT * WHERE { SERVICE <https://example.org/sparql> { ?s ?p ?o } }",
        "BASE <https://w3id.org/kg-grounding-lab/id/graph/> SELECT * WHERE { GRAPH <er> { ?s ?p ?o } }",
        "INSERT DATA { <urn:a> <urn:b> <urn:c> }",
    ],
)
def test_a_gold_query_that_could_reach_an_excluded_graph_is_refused(
    gold: gold_dataset.GoldDataset, sparql: str
) -> None:
    with pytest.raises(GoldDatasetError, match="may not"):
        gold_dataset.query(gold.store, sparql)


@pytest.mark.parametrize(
    "sparql",
    [
        f"SELECT (COUNT(*) AS ?n) WHERE {{ ?m <{RESOLVED_TO}> ?org }}",
        f'PREFIX graph: <{G}> SELECT ?add WHERE {{ BIND("graph:er <{G}er>" AS ?add) }}',
        f"PREFIX graph: <{G}> SELECT ?s WHERE {{ GRAPH graph:gold-links-exact {{ ?s ?p ?o }} }} LIMIT 1",
        f"PREFIX kgv: <{KGV}> SELECT ?x WHERE {{ ?x ?p kgv:role-lender }} LIMIT 1",
    ],
)
def test_an_ordinary_gold_query_runs(gold: gold_dataset.GoldDataset, sparql: str) -> None:
    rows = list(gold_dataset.query(gold.store, sparql))
    assert rows


# ------------------------------------------------------------------------------------------------ CLI


@pytest.fixture
def cli_build(built: Built, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    out = tmp_path / "build"
    out.mkdir()
    shutil.copy(built.clean, out / "kg.nq")
    (out / "build-report.json").write_text(json.dumps(built.report), encoding="utf-8")
    monkeypatch.setattr(build, "BUILD_DIR", out)
    monkeypatch.setattr(build, "read_manifest", lambda: MANIFEST)
    monkeypatch.setattr(tables, "read_tables", lambda: built.tables)
    summary = tmp_path / "v1" / "gold-dataset.json"
    monkeypatch.setattr(gold_dataset, "SUMMARY_FILE", summary)
    return out


def test_cli_writes_then_checks_the_summary(cli_build: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["gold-dataset", "--check"]) == 1
    assert "FAIL" in capsys.readouterr().out
    assert cli.main(["gold-dataset", "--write"]) == 0
    assert "exact links 2" in capsys.readouterr().out
    assert cli.main(["gold-dataset", "--check"]) == 0
    gold_dataset.SUMMARY_FILE.write_text("{}\n", encoding="utf-8")
    assert cli.main(["gold-dataset", "--check"]) == 1


def test_cli_refuses_a_missing_or_stale_graph(cli_build: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (cli_build / "kg.nq").write_text("", encoding="utf-8")
    assert cli.main(["gold-dataset", "--write"]) == 1
    assert "not the graph the build report describes" in capsys.readouterr().err
    (cli_build / "kg.nq").unlink()
    assert cli.main(["gold-dataset", "--write"]) == 2
    assert "kglab all --offline" in capsys.readouterr().err


def test_cli_needs_the_tables(
    cli_build: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def missing() -> tables.Tables:
        raise FileNotFoundError("data/normalised/tables.json")

    monkeypatch.setattr(tables, "read_tables", missing)
    assert cli.main(["gold-dataset", "--write"]) == 2
    assert "kglab normalise" in capsys.readouterr().err


# ---------------------------------------------------------------------------------------- the real data


def test_the_committed_gold_dataset_regenerates_the_1956_exact_links_and_the_4_sub_organisations() -> None:
    """D-022, step 2: the exact layer equals the build's exact links in count, and describes this build."""
    summary = json.loads(gold_dataset.SUMMARY_FILE.read_text(encoding="utf-8"))
    report = json.loads((REPO / "data" / "build" / "build-report.json").read_text(encoding="utf-8"))
    assert summary["exact_links"] == {"iati-ref-crosswalk-1": 1426, "source-crosswalk-1": 530}
    assert sum(summary["exact_links"].values()) == 1956
    assert summary["sub_organisation_triples"] == 4
    assert summary["exact_links"] == {m: report["resolved_mentions"][m] for m in gold_dataset.EXACT_METHODS}
    assert summary["kg_nquads_sha256"] == report["kg_nquads_sha256"]
    assert summary["excluded_quads"]["inferred"] == 0  # the build's file has none; the store adds it
    assert summary["gold_inferred_quads"] < report["inferred_quads"]


# ------------------------------------------------------------------------- DAC concepts no record uses


def _dac_quads() -> list[ox.Quad]:
    source, codelist = ox.NamedNode(str(GRAPH["source-test"])), ox.NamedNode(str(GRAPH["codelist-test"]))
    broader, label = ox.NamedNode(BROADER), ox.NamedNode(PREFIXES["skos"] + "prefLabel")
    return [
        ox.Quad(ox.NamedNode("https://example.org/c/1"), ox.NamedNode(str(KGL.classifiedAs)),
                ox.NamedNode(str(KGV["dac5-31110"])), source),
        ox.Quad(ox.NamedNode(str(KGV["dac5-31110"])), broader, ox.NamedNode(str(KGV["dac3-311"])), codelist),
        ox.Quad(ox.NamedNode(str(KGV["dac3-311"])), label, ox.Literal("Agriculture"), codelist),
        ox.Quad(ox.NamedNode(str(KGV["dac5-11220"])), broader, ox.NamedNode(str(KGV["dac3-112"])), codelist),
        ox.Quad(ox.NamedNode(str(KGV["dac3-112"])), label, ox.Literal("Basic education"), codelist),
    ]  # fmt: skip


def test_a_dac_concept_is_kept_if_a_record_uses_it_or_it_is_the_category_of_one_that_does() -> None:
    """D-027, B4: a used code and its category are kept; a code only a link reaches, and its category, not."""
    quads = _dac_quads()
    assert gold_dataset.used_dac(quads) == {str(KGV["dac5-31110"]), str(KGV["dac3-311"])}
    assert gold_dataset.unused_dac(quads) == {str(KGV["dac5-11220"]), str(KGV["dac3-112"])}


def test_a_store_naming_a_dac_concept_no_record_uses_is_refused() -> None:
    store = ox.Store()
    store.extend(_dac_quads()[:3])
    gold_dataset.only_used_dac(store)
    store.extend(_dac_quads()[3:])
    with pytest.raises(GoldDatasetError, match="2 DAC concept"):
        gold_dataset.only_used_dac(store)


def test_the_gold_dataset_names_no_dac_concept_no_record_uses(gold: gold_dataset.GoldDataset) -> None:
    gold_dataset.only_used_dac(gold.store)
    assert gold.summary["unused_dac_concepts_dropped"] == {"dac3": 0, "dac5": 0}


def test_a_code_and_category_only_a_link_reaches_are_dropped_with_their_inferences(
    built: Built, tmp_path: Path
) -> None:
    """D-027, B4: the builder writes a linked code no record uses into its code list's graph; gold drops it,
    its category and its inferred label, and counts them."""
    codelist, label = f"<{GRAPH['codelist-iati--codelists--Sector.json']}>", f"<{PREFIXES['skos']}prefLabel>"
    code, category = KGV["dac5-99990"], KGV["dac3-999"]
    plants = [
        f'<{code}> {label} "Planted code"@en {codelist} .',
        f"<{code}> <{BROADER}> <{category}> {codelist} .",
        f'<{category}> {label} "Planted category"@en {codelist} .',
        f"<{KGV['wb-sector-planted']}> <{PREFIXES['skos']}closeMatch> <{code}> <{ENRICH_GRAPH}> .",
    ]
    kg = tmp_path / "linked.nq"
    kg.write_text(built.kg.read_text(encoding="utf-8") + "\n".join(plants) + "\n", encoding="utf-8")
    layer = gold_dataset.exact_layer(built.tables, organisations.load_registry(), MANIFEST)
    planted = gold_dataset.assemble(kg, layer)
    assert planted.summary["unused_dac_concepts_dropped"] == {"dac3": 1, "dac5": 1}
    assert planted.summary["unused_dac_quads_dropped"] == 3
    assert not _holds(planted.store, str(code), None, None)
    assert not _holds(planted.store, str(category), None, None)
    assert planted.summary["gold_quads"] == gold_dataset.assemble(built.kg, layer).summary["gold_quads"]


def test_the_committed_gold_dataset_drops_the_55_dac_concepts_only_a_d014_link_reaches() -> None:
    """D-027, B4: 42 purpose codes and 13 categories are in the build only because a D-014 link reaches."""
    summary = json.loads(gold_dataset.SUMMARY_FILE.read_text(encoding="utf-8"))
    assert summary["unused_dac_concepts_dropped"] == {"dac3": 13, "dac5": 42}
    assert summary["unused_dac_quads_dropped"] == 330
