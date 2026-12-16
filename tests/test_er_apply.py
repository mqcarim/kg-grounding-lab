"""Resolver version 2 applied in ``graph:er`` (D-017): organisation, representative, method, probability."""

from __future__ import annotations

import dataclasses
from decimal import Decimal
from pathlib import Path

import pyoxigraph as ox
import pytest
from rdflib import RDF, SKOS, Literal, URIRef

from kglab import build, er, shacl
from kglab.er import apply
from kglab.namespaces import ER_GRAPH, KGL, ORGANISATION
from kglab.store import load_schema
from tests.test_build import MANIFEST, REG, tables, union
from tests.test_er import record, registry


def mentioned(name: str, mentions: int = 1, **kw: str) -> er.NameRecord:
    return dataclasses.replace(record(name, **kw), mentions=mentions)  # type: ignore[arg-type]


def scored(
    a: er.NameRecord, b: er.NameRecord, p: float, method: str = er.SPLINK_METHOD, w: float = 5.0
) -> er.ScoredPair:
    left, right = sorted((a.record_id, b.record_id))
    return er.ScoredPair(left, right, method, None if method != er.SPLINK_METHOD else w, p)


def one_cluster(*recs: er.NameRecord) -> dict[str, str]:
    head = min(r.record_id for r in recs)
    return {r.record_id: head for r in recs}


# --------------------------------------------------------------------------------------------- representative


def test_the_representative_has_the_most_mentions_then_the_lowest_id() -> None:
    a, b, c = mentioned("Kenya Power", 3), mentioned("KPLC", 5), mentioned("Kenya Power Ltd", 5)
    assert apply.representative([a, b, c]).record_id == min(b.record_id, c.record_id)
    assert apply.representative([a, b]) == b
    assert apply.representative([a]) == a


def test_a_new_organisation_is_named_after_its_representative() -> None:
    a, b, c = mentioned("Kenya Power", 2), mentioned("KPLC", 1), mentioned("Kenya Power Ltd", 1)
    d = mentioned("Kenya Power", 1, country="UGA")  # the representative's name again: no alternative label
    pairs = [scored(a, b, 0.99), scored(a, c, 0.98), scored(c, d, 0.97)]
    applied = apply.apply_clusters([a, b, c, d], pairs, one_cluster(a, b, c, d))
    (org,) = applied.organisations
    assert org.id == f"er/{a.record_id}"
    assert org.label == "Kenya Power"
    assert org.alt_labels == ("KPLC", "Kenya Power Ltd")
    assert {r.organisation for r in applied.resolutions.values()} == {org.id}


def test_the_iri_holds_while_the_representative_stays_in_the_cluster() -> None:
    a, b = mentioned("Kenya Power", 4), mentioned("KPLC", 1)
    first = apply.apply_clusters([a, b], [scored(a, b, 0.99)], one_cluster(a, b))
    c = mentioned("Kenya Power Company", 2)  # a new member, fewer mentions, possibly a lower record id
    grown = apply.apply_clusters([a, b, c], [scored(a, b, 0.99), scored(a, c, 0.96)], one_cluster(a, b, c))
    assert first.organisations[0].id == grown.organisations[0].id == f"er/{a.record_id}"
    alone = apply.apply_clusters(
        [a, b], [scored(a, b, 0.5)], {a.record_id: a.record_id, b.record_id: b.record_id}
    )
    assert {o.id for o in alone.organisations} == {f"er/{a.record_id}", f"er/{b.record_id}"}


# ------------------------------------------------------------------------------------- method and probability


def test_a_record_alone_in_its_cluster_is_unmerged_with_probability_one() -> None:
    a, b = mentioned("Kenya Power"), mentioned("Rural Roads Authority")
    applied = apply.apply_clusters(
        [a, b], [scored(a, b, 0.4)], {a.record_id: a.record_id, b.record_id: b.record_id}
    )
    assert applied.resolutions[a.record_id] == apply.Resolution(
        f"er/{a.record_id}", apply.UNMERGED_METHOD, Decimal(1)
    )
    assert str(applied.resolutions[a.record_id].probability) == "1.0"


def test_the_strongest_pair_inside_the_cluster_gives_method_and_probability() -> None:
    a, b, c, outside = (
        mentioned(n) for n in ("Water Board", "Water Board Kenya", "WB Kenya", "Water Agency")
    )
    pairs = [
        scored(a, b, 0.96),
        scored(a, c, 0.991),
        scored(a, outside, 0.999),  # the strongest pair, but to a record of another cluster
        scored(b, c, 0.97),
    ]
    clusters = {**one_cluster(a, b, c), outside.record_id: outside.record_id}
    got = apply.apply_clusters([a, b, c, outside], pairs, clusters).resolutions
    assert (got[a.record_id].method, got[a.record_id].probability) == (er.SPLINK_METHOD, Decimal("0.991"))
    assert got[b.record_id].probability == Decimal("0.97")
    assert got[c.record_id].probability == Decimal("0.991")
    assert got[outside.record_id].method == apply.UNMERGED_METHOD


def test_ties_go_to_the_strictest_rule_then_the_higher_weight() -> None:
    a, b, c = mentioned("Water Board"), mentioned("WATER BOARD"), mentioned("The Water Board")
    everyone = {a.record_id, b.record_id, c.record_id}
    for x, y in ((b, c), (c, b)):  # whichever partner has the lower record id
        exact, canonical = scored(a, x, 1.0, er.EXACT_METHOD), scored(a, y, 1.0, er.CANONICAL_METHOD)
        assert apply.strongest(a.record_id, everyone, [canonical, exact]) == exact
        low, high = scored(a, x, 0.99, w=7.0), scored(a, y, 0.99, w=9.0)
        assert apply.strongest(a.record_id, everyone, [low, high]) == high
    model, canonical = scored(a, c, 1.0, er.SPLINK_METHOD, 30.0), scored(a, b, 1.0, er.CANONICAL_METHOD)
    assert apply.strongest(a.record_id, everyone, [model, canonical]) == canonical
    assert apply.strongest(a.record_id, {a.record_id}, [model, canonical]) is None


# ------------------------------------------------------------------------------------------------ registry


def test_a_cluster_that_reaches_the_registry_resolves_to_that_organisation() -> None:
    label, other = registry("African Development Bank", "afdb"), registry("AfDB", "afdb")
    a, b = mentioned("African Development Bank", 4), mentioned("African Development Bank", 2, source="gcf")
    pairs = [scored(a, label, 1.0, er.EXACT_METHOD), scored(b, label, 1.0, er.EXACT_METHOD)]
    applied = apply.apply_clusters([label, other, a, b], pairs, one_cluster(label, other, a, b))
    assert applied.organisations == ()
    assert set(applied.resolutions) == {a.record_id, b.record_id}  # registry labels are not mentions
    assert {(r.organisation, r.method) for r in applied.resolutions.values()} == {("afdb", er.EXACT_METHOD)}


def test_a_cluster_of_two_registry_organisations_is_refused() -> None:
    a = mentioned("Development Bank")
    recs = [registry("AfDB", "afdb"), registry("ADB", "adb"), a]
    with pytest.raises(ValueError, match="two registry organisations"):
        apply.apply_clusters(recs, [], one_cluster(*recs))


def test_a_member_no_pair_joins_is_refused() -> None:
    a, b = mentioned("Kenya Power"), mentioned("KPLC")
    with pytest.raises(ValueError, match="no pair joins it"):
        apply.apply_clusters([a, b], [], one_cluster(a, b))
    with pytest.raises(ValueError, match="do not cover"):
        apply.apply_clusters([a, b], [], {a.record_id: a.record_id})


# ------------------------------------------------------------------------------------------------ files


def test_no_committed_output_applies_nothing(tmp_path: Path) -> None:
    assert apply.load(tmp_path) is None


def test_the_committed_clusters_apply_to_every_mention_record() -> None:
    applied = apply.load()
    assert applied is not None
    records = er.read_records(apply.ER_DIR / "records.jsonl")
    assert set(applied.resolutions) == {r.record_id for r in records if r.organisation is None}
    assert len(applied.sha256) == 64
    minted = {o.id for o in applied.organisations}
    assert {r.organisation for r in applied.resolutions.values()} - minted <= {
        o.id for o in REG.organisations
    }


# ------------------------------------------------------------------------------------------------ the graph


def test_the_builder_applies_the_clusters_to_the_records_the_resolver_reads() -> None:
    """The builder finds each mention's name record exactly as the resolver reads it from the store."""
    ds, _ = build.build(tables(), REG, MANIFEST)
    store = ox.Store()
    load_schema(store)
    store.load(build.to_nquads(ds).encode("utf-8"), format=ox.RdfFormat.N_QUADS)
    records = er.records_from_store(store)
    assert records
    kp = next(r for r in records if r.name == "Kenya Power")
    board = next(r for r in records if r.name == "Water Board")
    clusters = {r.record_id: r.record_id for r in records}
    clusters[board.record_id] = kp.record_id  # one merge, as if the model had found it
    pairs = [scored(kp, board, 0.97)]
    resolved = apply.apply_clusters(records, pairs, clusters, "0" * 64)
    ds2, stats = build.build(tables(), REG, MANIFEST, resolved=resolved)
    g = ds2.graph(URIRef(str(ER_GRAPH)))
    assert stats.skipped["mention whose name record the resolver has not seen (unresolved)"] == 0
    mentions = set(union(ds2).subjects(RDF.type, KGL.OrgMention))
    assert set(g.subjects(KGL.resolvedTo, None)) == mentions  # every mention, exact or applied
    assert sum(stats.resolved_mentions.values()) == len(mentions)
    org = ORGANISATION[f"er/{apply.representative([kp, board]).record_id}"]
    assert (org, RDF.type, KGL.Organisation) in g
    assert len(set(g.subjects(KGL.resolvedTo, org))) == 2
    assert {g.value(m, KGL.matchMethod) for m in g.subjects(KGL.resolvedTo, org)} == {
        Literal(er.SPLINK_METHOD)
    }
    label = g.value(org, SKOS.prefLabel)
    assert isinstance(label, Literal) and label.language == build.UNDETERMINED
    report = shacl.validate_dataset(ds2)
    assert (report.integrity, report.results) == ((), ())


def test_a_mention_the_resolver_has_not_seen_stays_unresolved() -> None:
    empty = apply.Applied({}, (), "0" * 64)
    _, stats = build.build(tables(), REG, MANIFEST, resolved=empty)
    exact = build.build(tables(), REG, MANIFEST)[1]
    assert stats.resolved_mentions == exact.resolved_mentions
    unresolved = stats.mentions - sum(exact.resolved_mentions.values())
    assert stats.skipped["mention whose name record the resolver has not seen (unresolved)"] == unresolved > 0
