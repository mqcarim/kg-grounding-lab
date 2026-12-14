"""Organisation entity resolution: names, records, rules, model check, clusters, the frame and the sample."""

from __future__ import annotations

import dataclasses
import json
import random
import sys
from pathlib import Path
from typing import Any

import pyoxigraph as ox
import pytest
from hypothesis import given
from hypothesis import strategies as st

from kglab import cli, er, organisations, pipeline, serve

# ------------------------------------------------------------------------------------------------ names


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Ministry of Water & Power", "ministry of water and power"),
        ("Ministère de l'Énergie", "ministere de l energie"),
        ("The National Treasury", "national treasury"),
        ("  KENYA   POWER  ", "kenya power"),
        ("Borrowing Country'S Fin.", "borrowing country s fin"),
        ("under_score", "under score"),
    ],
)
def test_names_are_normalised(name: str, expected: str) -> None:
    assert er.normalise_name(name) == expected


@given(st.text(max_size=40))
def test_normalising_is_idempotent(name: str) -> None:
    once = er.normalise_name(name)
    assert er.normalise_name(once) == once


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Germany: Kreditanstalt Fur Wiederaufbau (Kfw)", "Kreditanstalt Fur Wiederaufbau"),  # donor prefix
        ("Ec: European Investment Bank", "European Investment Bank"),
        ("Ministry of Transport (Project Implementation Group)", "Ministry of Transport"),
        (
            "Ministry of Health:  Planning Unit",
            "Ministry of Health: Planning Unit",
        ),  # not a prefix: lower case
    ],
)
def test_the_core_name(name: str, expected: str) -> None:
    assert er.core_name(name) == expected


def test_tokens_drop_stopwords_and_repeats() -> None:
    assert er.tokens("ministry of finance and planning of finance") == ["ministry", "finance", "planning"]


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Nordic Development Fund (Ndf)", ["NDF"]),  # spells the initials
        ("Kenya Power and Lighting Company (KPLC)", ["KPLC"]),  # capitals, and the initials agree
        ("National Electric Power Regulatory Authority (NEPRA)", ["NEPRA"]),  # once, though it is both
        ("Thika Power Company (Pvt)", ["TPC"]),  # (Pvt) is neither initials nor capitals
        ("KfW", ["KFW"]),
        ("Kenya Power", []),  # two words: no initials
        ("Water Board", []),
        ("Energy Water and Sanitation Authority (EWASA)", ["EWASA", "EWSA"]),
        ("Agence (A)", []),  # one letter is not a short form
        ("Uk: British Department For International Development (Dfid)", ["DFID", "BDID"]),  # "For" counts
        ("Agence Francaise de Developpement (AFD)", ["AFD"]),
        ("Ministry of Transport (Project Implementation Group)", []),  # a gloss, not a short form
        ("Rural Roads Agency (rra roads)", ["RRA"]),  # three initials in order, though lower case
    ],
)
def test_abbreviations(name: str, expected: list[str]) -> None:
    assert er.abbreviations(name) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Roads and Highways Department (RHD), Local Government Engineering Department (LGED)", True),
        ("EWURA, Ministry of Energy and Minerals", True),  # an acronym alone is a body
        ("The National Treasury; Kenya Ministry of Finance", True),
        ("Kabeli Energy Limited, Ministry of Energy", True),  # a legal form makes a company
        ("Transport Department, Government of Balochistan", False),  # the government qualifies it
        ("Ministry of Finance, Republic of Tajikistan", False),
        ("Irrigation Department, GOVT.", False),  # the state, though written like an acronym
        ("Ministry of Transport, Highways, Ports and Civil Aviation", False),  # one portfolio
        ("Ministry of Lands, Housing and Urban Development (MoLHUD)", False),
        ("MUFG Bank, Ltd", False),  # a legal form alone is no body
        ("Power Grid Company of Bangladesh, Ltd. (PGCB)", False),
        ("Ministry of Construction, Housing and Communal Services", False),
        ("Ministry of Ecology (formerly State Committee, Agency for Forests)", False),  # commas in a gloss
        ("Kenya Power", False),
    ],
)
def test_names_that_list_bodies(name: str, expected: bool) -> None:
    assert er.lists_bodies(name) is expected


# ------------------------------------------------------------------------------------------------ records


def record(
    name: str | None,
    *,
    source: str = "world-bank",
    ref: str | None = None,
    country: str = "KEN",
    roles: tuple[str, ...] = ("implementing",),
) -> er.NameRecord:
    return er.NameRecord(
        er.record_id(source, name, ref, country),
        source,
        name,
        ref,
        country,
        roles,
        1,
        ("A project",),
        None,
    )


def registry(name: str, organisation: str) -> er.NameRecord:
    blank = record(name, source=er.REGISTRY, country=er.ANY, roles=())
    return dataclasses.replace(blank, organisation=organisation)


def test_a_domestic_public_body() -> None:
    assert record("Ministry of Energy").domestic
    assert not record("Ministry of Energy", roles=("cofinancier",)).domestic  # a donor ministry travels
    assert not record("Ministry of Energy", roles=("borrower", "lender")).domestic
    assert not record("Food and Agriculture Organization").domestic  # not a public-body name
    assert not record(None, ref="XM-1").domestic
    assert not dataclasses.replace(record("Ministry of Energy"), roles=()).domestic


def test_features() -> None:
    f = record("Germany: Kreditanstalt Fur Wiederaufbau (Kfw)", ref="XM-DAC-5-1").features()
    assert f["name_norm"] == "germany kreditanstalt fur wiederaufbau kfw"
    assert f["core_norm"] == "kreditanstalt fur wiederaufbau"
    assert f["first_token"] == "kreditanstalt"
    assert f["tokens"] == ["kreditanstalt", "fur", "wiederaufbau"]
    assert f["abbrevs"] == ["KFW"] and f["abbrev_key"] == "KFW"
    assert f["ref"] == "XM-DAC-5-1"
    empty = record(None, ref="XM-1").features()
    assert empty["name_norm"] is None and empty["core_norm"] is None and empty["first_token"] is None
    assert empty["tokens"] == [] and empty["abbrevs"] == [] and empty["abbrev_key"] is None


@pytest.mark.parametrize(
    ("a", "b", "ok"),
    [
        (record("Ministry of Finance"), record("Ministry of Finance", country="UGA"), False),
        (record("Ministry of Finance"), record("Ministry of Finance"), True),
        (record("Ministry of Finance"), record("Ministry of Finance", country=er.MULTI), True),
        (record("Ministry of Finance"), record("Ministry of Finance", country=er.NONE), True),
        (record("Ministry of Finance"), registry("Ministry of Finance", "x"), True),
        (
            record("Ministry of Finance"),
            record("Ministry of Finance", country="UGA", roles=("cofinancier",)),
            True,
        ),
        (record("UNDP"), record("UNDP", country="UGA"), True),
    ],
)
def test_the_cannot_link_rule(a: er.NameRecord, b: er.NameRecord, ok: bool) -> None:
    assert er.comparable(a.features(), b.features()) is ok
    assert er.comparable(b.features(), a.features()) is ok


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        (record("Kenya Power"), record("Kenya Power and Lighting"), True),  # country and first word
        (record("Kenya Power"), record("Kenya Power", country="UGA"), False),  # the exact-name step's job
        (record("Kenya Power"), record("Kenya Rail", country="UGA"), False),
        (record("Nordic Development Fund (NDF)"), record("NDF", country="UGA"), True),  # a shared short form
        (record(None, ref="XM-1"), record(None, ref="XM-1", country="UGA"), True),
        (record(None, ref="XM-1"), record(None, ref="XM-2", country="UGA"), False),
        (record(None), record(None), False),  # nothing to block on
    ],
)
def test_the_blocking_twin(a: er.NameRecord, b: er.NameRecord, expected: bool) -> None:
    assert er.blocked(a.features(), b.features()) is expected


def test_two_nameless_records_do_not_share_a_name() -> None:
    a, b = record(None, ref="XM-1"), record(None, ref="XM-1", country="UGA")
    assert not er.same_name(a.features(), b.features())
    assert er.scored_by_model(a.features(), b.features())  # the reference is all there is to go on


def test_what_the_model_scores() -> None:
    a, b = record("Kenya Power"), record("Kenya Power and Lighting")
    assert er.scored_by_model(a.features(), b.features())
    assert not er.scored_by_model(a.features(), record("KENYA POWER").features())  # an exact-name pair
    assert not er.scored_by_model(
        registry("Kenya Power", "x").features(), registry("Kenya P", "y").features()
    )
    assert not er.scored_by_model(
        record("Ministry of Finance").features(), record("Ministry of Finance Plan", country="UGA").features()
    )  # not blocked, and cannot-linked


def test_registry_records_cover_every_label() -> None:
    reg = organisations.load_registry()
    recs = er.registry_records(reg)
    labels = {(r.organisation, r.name) for r in recs}
    for org in reg.organisations:
        assert (org.id, org.label) in labels
        assert all((org.id, alt) in labels for alt in org.alt_labels)
    assert {r.country for r in recs} == {er.ANY}
    assert len({r.record_id for r in recs}) == len(recs)


K = "https://mqcarim.github.io/kg-grounding-lab/"


def _quads(
    project: str, pub: str, mentions: list[tuple[str, str, str | None, str | None]], *countries: str
) -> list[ox.Quad]:
    g = ox.NamedNode(K + "graph/src-test")
    p = ox.NamedNode(K + "id/project/" + project)
    out = [ox.Quad(p, ox.NamedNode(K + "ont#reportedBy"), ox.NamedNode(K + "id/organisation/" + pub), g)]
    out.append(
        ox.Quad(
            p,
            ox.NamedNode("http://purl.org/dc/terms/title"),
            ox.Literal(f"Title {project}", language="en"),
            g,
        )
    )
    for c in countries:
        country = ox.NamedNode(K + "vocab/country-" + c)
        out.append(ox.Quad(p, ox.NamedNode(K + "ont#locatedIn"), country, g))
        out.append(ox.Quad(country, ox.NamedNode(K + "ont#iso3166Alpha3"), ox.Literal(c), g))
    for i, (local, role, name, ref) in enumerate(mentions):
        part = ox.NamedNode(f"{K}id/node/{project}-participation-{i}")
        m = ox.NamedNode(K + "id/mention/" + local)
        out.append(ox.Quad(p, ox.NamedNode(K + "ont#hasParticipation"), part, g))
        out.append(
            ox.Quad(
                part, ox.NamedNode(K + "ont#participationRole"), ox.NamedNode(K + "vocab/role-" + role), g
            )
        )
        out.append(ox.Quad(part, ox.NamedNode(K + "ont#orgMention"), m, g))
        if name is not None:
            out.append(ox.Quad(m, ox.NamedNode(K + "ont#mentionName"), ox.Literal(name), g))
        if ref is not None:
            out.append(ox.Quad(m, ox.NamedNode(K + "ont#mentionRef"), ox.Literal(ref), g))
    return out


@pytest.fixture
def store() -> ox.Store:
    s = ox.Store()
    s.extend(
        _quads(
            "a",
            "world-bank",
            [("a-1", "borrower", "Republic of Kenya", None), ("a-2", "implementing", "Kenya Power", None)],
            "KEN",
        )
    )
    s.extend(_quads("b", "world-bank", [("b-1", "implementing", "Kenya Power", None)], "KEN"))
    s.extend(
        _quads(
            "c",
            "afdb",
            [("c-1", "cofinancier", None, "XI-EIB"), ("c-2", "lender", "ADF", "46003")],
            "KEN",
            "SOM",
        )
    )
    s.extend(_quads("d", "gcf", [("d-1", "implementing", "Kenya Power", None)]))
    resolved = ox.NamedNode(K + "id/mention/c-2")
    s.add(
        ox.Quad(
            resolved,
            ox.NamedNode(K + "ont#resolvedTo"),
            ox.NamedNode(K + "id/organisation/african-development-fund"),
            ox.NamedNode(K + "graph/er"),
        )
    )
    return s


def test_records_group_unresolved_mentions(store: ox.Store) -> None:
    recs = er.records_from_store(store)
    seen = {(r.source, r.name, r.ref, r.country): (r.roles, r.mentions, r.titles) for r in recs}
    assert seen == {
        ("world-bank", "Republic of Kenya", None, "KEN"): (("borrower",), 1, ("Title a",)),
        ("world-bank", "Kenya Power", None, "KEN"): (("implementing",), 2, ("Title a", "Title b")),
        ("afdb", None, "XI-EIB", er.MULTI): (("cofinancier",), 1, ("Title c",)),  # two countries
        ("gcf", "Kenya Power", None, er.NONE): (("implementing",), 1, ("Title d",)),  # no country
    }  # the resolved ADF mention is not a record
    assert [r.record_id for r in recs] == sorted(r.record_id for r in recs)


# ------------------------------------------------------------------------------------------------ the model


def model(*levels: tuple[float, float], name: str = "name", null: bool = True) -> dict[str, Any]:
    rows: list[dict[str, Any]] = [{"is_null_level": True}] if null else []
    rows += [{"m_probability": m, "u_probability": u, "label_for_charts": f"level {i}"} for i, (m, u) in
             enumerate(levels)]  # fmt: skip
    return {"comparisons": [{"output_column_name": name, "comparison_levels": rows}]}


@pytest.mark.parametrize(
    "levels",
    [
        [(0.8, 0.001), (0.1, 0.01), (0.05, 0.1), (0.05, 0.889)],  # falling throughout
        [(0.8, 0.001), (0.1, 0.01), (0.001, 0.1), (0.099, 0.889)],  # the tail against a match, in any order
    ],
)
def test_a_sound_model_passes(levels: list[tuple[float, float]]) -> None:
    er.check_model(model(*levels))


@pytest.mark.parametrize(
    ("levels", "match"),
    [
        ([(0.8, 0.001), (1e-9, 0.999)], "below"),  # a veto no evidence can overturn
        ([(0.01, 0.1), (0.99, 0.9)], "first level"),  # exact names count against a match
        ([(0.6, 0.1), (0.4, 0.9)], None),
        ([(0.5, 0.4), (0.5, 0.6)], None),
        ([(0.9, 0.1), (0.1, 0.09)], "first level"),  # nothing counts against a match
        ([(0.028, 0.001), (0.5, 0.01), (0.472, 0.989)], "not ranked"),  # the first, degenerate fit (D-010)
        ([(0.8, 0.001), (0.1, 0.1), (0.1, 0.899)], None),  # a neutral level between is ranked
        ([(0.8, 0.001), (0.1, 0.1), (0.1, 0.1), (0.0, 0.799)], "below"),
        ([(0.8, 0.001), (0.1, 0.1), (0.1, 0.1), (0.0001, 0.799)], "not ranked"),  # 1 then 1: not falling
        ([(0.8, 0.001), (0.1, 0.5), (0.1, 0.1)], "not ranked"),  # after a level against, a neutral one
    ],
)
def test_a_degenerate_model_is_refused(levels: list[tuple[float, float]], match: str | None) -> None:
    if match is None:
        er.check_model(model(*levels))
        return
    with pytest.raises(er.ModelCheckError, match=match):
        er.check_model(model(*levels))


def test_an_untrained_level_is_refused() -> None:
    untrained = model((0.8, 0.001), (0.2, 0.999))
    del untrained["comparisons"][0]["comparison_levels"][2]["m_probability"]
    with pytest.raises(er.ModelCheckError, match="never trained"):
        er.check_model(untrained)


def test_only_the_name_comparison_must_be_ranked() -> None:
    er.check_model(model((0.1, 0.9), (0.9, 0.1), name="ref", null=False))
    with pytest.raises(er.ModelCheckError, match="ref: m = 1e-07"):
        er.check_model(model((1e-7, 0.9), (1, 0.1), name="ref"))


def test_exact_name_pairs() -> None:
    a, b = record("Kenya Power"), record("KENYA POWER", source="afdb")
    c = record("Kenya Power", country="UGA")  # another country, but not a domestic public body
    d, e = record("Ministry of Energy"), record("Ministry of Energy", country="UGA")  # cannot-linked
    r1, r2 = registry("Kenya Power", "kp"), registry("kenya power", "kp2")  # registry-registry: known
    pairs = er.exact_name_pairs([a, b, c, d, e, r1, r2])
    got = {frozenset((p.left, p.right)) for p in pairs}
    ids = [x.record_id for x in (a, b, c, r1)]
    assert {frozenset((x, y)) for i, x in enumerate(ids) for y in ids[i + 1 :]} | {
        frozenset((x.record_id, r2.record_id)) for x in (a, b, c)
    } == got
    assert all(
        p.method == er.EXACT_METHOD and p.match_weight is None and p.match_probability == 1 for p in pairs
    )
    assert all(p.left < p.right for p in pairs)
    assert pairs == sorted(pairs, key=lambda p: (p.left, p.right))


def test_the_saved_model_is_made_byte_stable(tmp_path: Path) -> None:
    path = tmp_path / "model.json"
    path.write_text(
        json.dumps({"linker_uid": "x1", "m": [0.1 + 0.2, {"u": 1 / 3}], "n": 2}), encoding="utf-8"
    )
    er.stabilise_model(path)
    assert json.loads(path.read_text(encoding="utf-8")) == {"m": [0.3, {"u": 0.333333333333}], "n": 2}


# ------------------------------------------------------------------------------------------------ clusters


def pair(a: er.NameRecord, b: er.NameRecord, p: float, w: float = 0.0) -> er.ScoredPair:
    left, right = sorted((a.record_id, b.record_id))
    return er.ScoredPair(left, right, er.SPLINK_METHOD, w, p)


def together(found: dict[str, str], *recs: er.NameRecord) -> bool:
    return len({found[r.record_id] for r in recs}) == 1


def test_clusters_are_joined_at_the_threshold() -> None:
    a, b, c, d, e = (record(f"Water Agency {x}") for x in "abcde")
    found = er.clusters([a, b, c, d, e], [pair(a, b, 0.99), pair(b, c, 0.95), pair(d, e, 0.94)], 0.95)
    assert together(found, a, b, c) and not together(found, d, e)
    assert found[a.record_id] == min(x.record_id for x in (a, b, c))  # named by the least id
    assert found[d.record_id] == d.record_id


def test_registry_labels_start_together_and_two_organisations_never_merge() -> None:
    afdb, afdb2 = registry("African Development Bank", "afdb"), registry("AfDB", "afdb")
    adb = registry("Asian Development Bank", "adb")
    x = record("African Development Bank (ADB)", roles=("cofinancier",))
    found = er.clusters([afdb, afdb2, adb, x], [pair(x, afdb, 0.999), pair(x, adb, 0.99)])
    assert together(found, afdb, afdb2, x)
    assert not together(found, x, adb)  # the weaker pair is refused, not the stronger


def test_a_chain_cannot_join_domestic_bodies_of_two_countries() -> None:
    ken, uga = record("Ministry of Energy"), record("Ministry of Energy", country="UGA")
    multi = record("Ministry of Energy", country=er.MULTI)
    found = er.clusters([ken, uga, multi], [pair(ken, multi, 0.99), pair(multi, uga, 0.98)])
    assert together(found, ken, multi) and not together(found, uga, multi)


def test_a_list_of_bodies_joins_only_its_exact_name() -> None:
    lst = record("Roads Department (RD), Rural Roads Agency (RRA)")
    twin = record("ROADS DEPARTMENT (RD), RURAL ROADS AGENCY (RRA)", source="afdb")
    rd, rra = record("Roads Department"), record("Rural Roads Agency")
    found = er.clusters(
        [lst, twin, rd, rra],
        [*er.exact_name_pairs([lst, twin]), pair(lst, rd, 0.99), pair(twin, rra, 0.99)],
    )
    assert together(found, lst, twin)
    assert not together(found, lst, rd) and not together(found, lst, rra) and not together(found, rd, rra)


@given(st.lists(st.tuples(st.integers(0, 9), st.integers(0, 9), st.floats(0, 1)), max_size=30))
def test_clusters_do_not_depend_on_pair_order(edges: list[tuple[int, int, float]]) -> None:
    recs = [record(f"Body {i}", country=("KEN", "UGA")[i % 2]) for i in range(8)]
    recs += [registry("Bank A", "a"), registry("Bank B", "b")]
    pairs = [pair(recs[a], recs[b], p) for a, b, p in edges if a != b]
    found = er.clusters(recs, pairs, 0.5)
    assert found == er.clusters(recs, list(reversed(pairs)), 0.5)
    assert not together(found, recs[8], recs[9])
    for cluster in set(found.values()):
        members = [r for r in recs if found[r.record_id] == cluster]
        assert len({r.country for r in members if r.domestic}) <= 1


# ------------------------------------------------------------------------------------------------ the frame


def test_the_frame_puts_every_pair_in_one_stratum() -> None:
    a, b = record("Kenya Power"), record("KENYA POWER", source="afdb")  # exact name
    c = record("Kenya Power and Lighting")  # scored against a
    d = record("Kenya Power Lighting", country="UGA", roles=("cofinancier",))  # similar to c, never scored
    e, f = record("Ministry of Energy"), record("Ministry of Energy", country="UGA")  # cannot-linked
    g = record("Kenya Rural Roads Agency Board", country="TZA")  # one word in common with a: other
    h = record("Nothing Shared")
    r1, r2 = registry("Kenya Power Board", "x"), registry("Kenya Power Company", "y")  # registry-registry
    recs = [a, b, c, d, e, f, g, h, r1, r2]
    pairs = [*er.exact_name_pairs([a, b]), pair(a, c, 0.5, er.THRESHOLD_WEIGHT)]
    strata = er.frame(recs, pairs)
    where = {frozenset(m[:2]): name for name, members in strata.items() for m in members}
    assert where[frozenset((a.record_id, b.record_id))] == er.EXACT_STRATUM
    assert where[frozenset((a.record_id, c.record_id))] == "wt..10"  # the threshold opens its stratum
    assert where[frozenset((c.record_id, d.record_id))] == er.UNSCORED_SIMILAR
    assert where[frozenset((e.record_id, f.record_id))] == er.UNSCORED_CANNOT_LINK
    assert where[frozenset((a.record_id, g.record_id))] == er.UNSCORED_OTHER
    assert not any(h.record_id in k for k in where)  # shares no word with anything: outside the frame
    assert frozenset((r1.record_id, r2.record_id)) not in where
    assert sum(len(m) for m in strata.values()) == len(where)  # each pair once


@pytest.mark.parametrize(
    ("weight", "stratum"),
    [(-50.0, "w<-5"), (-5.0, "w-5..0"), (-0.001, "w-5..0"), (0.0, "w0..t"), (4.0, "w0..t"),
     (er.THRESHOLD_WEIGHT, "wt..10"), (9.99, "wt..10"), (10.0, "w>=10"), (1e9, "w>=10")],
)  # fmt: skip
def test_weight_strata(weight: float, stratum: str) -> None:
    assert er.weight_stratum(weight) == stratum


# ------------------------------------------------------------------------------------------------ the sample


def _many() -> tuple[list[er.NameRecord], list[er.ScoredPair]]:
    recs = [record(f"Agency {i:03d} Water", country="KEN" if i % 2 else "UGA") for i in range(60)]
    by_id = sorted(recs, key=lambda r: r.record_id)
    weights = (-8.0, -2.0, 3.0, 7.0, 12.0)
    pairs = [
        pair(by_id[i], by_id[j], 0.5, weights[k % 5])
        for k, (i, j) in enumerate([(i, j) for i in range(30) for j in range(i + 1, 30)][:200])
    ]
    return recs, pairs


def test_the_sample_is_stratified_and_reproducible() -> None:
    recs, pairs = _many()
    strata = ["w<-5", "w-5..0", "w0..t", "wt..10", "w>=10", er.UNSCORED_SIMILAR, er.UNSCORED_CANNOT_LINK]
    sizes = dict.fromkeys(strata, 10)
    first = er.sample_candidates(recs, pairs, sizes=sizes)
    assert first == er.sample_candidates(recs, pairs, sizes=sizes)
    assert first != er.sample_candidates(recs, pairs, sizes=sizes, seed=1)
    by: dict[str, list[er.Candidate]] = {}
    for c in first:
        by.setdefault(c.stratum, []).append(c)
    assert set(by) == set(sizes)
    assert all(len(v) == 10 for v in by.values())
    assert by["wt..10"][0].stratum_size == 40
    assert all(c.match_weight is None for c in by[er.UNSCORED_SIMILAR] + by[er.UNSCORED_CANNOT_LINK])
    assert len({c.pair_id for c in first}) == len(first)


def test_a_small_stratum_is_taken_whole_and_a_topup_never_repeats_a_pair() -> None:
    recs, pairs = _many()
    few = er.sample_candidates(recs, pairs[:3], sizes={"w<-5": 10, "w-5..0": 10, "w0..t": 10})
    assert len(few) == 3 and {c.stratum_size for c in few} == {1}
    first = er.sample_candidates(recs, pairs, sizes={"w>=10": 30})
    more = er.sample_candidates(recs, pairs, sizes={"w>=10": 30}, exclude=frozenset(c.pair_id for c in first))
    assert len(more) == 10 and not {c.pair_id for c in first} & {c.pair_id for c in more}
    assert {c.stratum_size for c in more} == {40}  # the frame's size, not what is left of it


def _candidates(n: int) -> tuple[list[er.Candidate], list[er.NameRecord]]:
    recs = [record(f"Board {i:03d} {'East' if i % 2 else 'West'}") for i in range(2 * n)]
    cands = [
        er.Candidate(er.pair_id(recs[2 * i].record_id, recs[2 * i + 1].record_id), recs[2 * i].record_id,
                     recs[2 * i + 1].record_id, "w<-5", n, -9.0)
        for i in range(n)
    ]  # fmt: skip
    twins = [record("Same Name"), record("SAME NAME", source="afdb")]
    cands.append(er.Candidate("p-twins", twins[0].record_id, twins[1].record_id, er.EXACT_STRATUM, 1, None))
    return cands, recs + twins


def test_the_labeller_never_sees_a_score() -> None:
    cands, recs = _candidates(20)
    rows = er.labelling_file(cands, recs)
    text = json.dumps(rows)
    for word in ("weight", "probability", "stratum", "record_id", "cluster"):
        assert word not in text
    assert set(rows[0]) == {"sample_id", "pair_id", "repeat", "a", "b"}
    assert set(rows[0]["a"]) == {"name", "ref", "publisher", "country", "roles", "mentions", "projects"}
    assert {r["sample_id"] for r in rows} == {er.SAMPLE_ID}
    assert [r["pair_id"] for r in rows] != [c.pair_id for c in cands]  # shuffled
    assert len(rows) == len(cands)  # too few pairs for a repeat 100 pairs on


def test_repeats_come_back_late_swapped_and_only_for_differing_names() -> None:
    cands, recs = _candidates(200)
    rows = er.labelling_file(cands, recs)
    assert len(rows) == len(cands) + er.REPEATS
    assert rows == er.labelling_file(cands, recs)
    position = {(r["pair_id"], r["repeat"]): i for i, r in enumerate(rows)}
    repeats = [r for r in rows if r["repeat"]]
    assert len({r["pair_id"] for r in repeats}) == er.REPEATS
    for r in repeats:
        assert position[r["pair_id"], True] - position[r["pair_id"], False] >= er.REPEAT_GAP
        first = rows[position[r["pair_id"], False]]
        assert (r["a"], r["b"]) == (first["b"], first["a"])
        assert er.normalise_name(r["a"]["name"]) != er.normalise_name(r["b"]["name"])
    assert len(er.labelling_file(cands, recs, repeats=0)) == len(cands)


# ------------------------------------------------------------------------------------------------ the run


def fake_trainer(records: object, model_path: Path) -> list[er.ScoredPair]:
    model_path.write_text("{}", encoding="utf-8")
    ids = sorted(r.record_id for r in records)  # type: ignore[attr-defined]
    return [er.ScoredPair(ids[0], ids[1], er.SPLINK_METHOD, 9.0, 0.99)]


def test_a_run_writes_its_files_and_freezes_the_sample(store: ox.Store, tmp_path: Path) -> None:
    reg = organisations.load_registry()
    summary = er.run(store, reg, tmp_path, sample="new", trainer=fake_trainer)
    assert summary["records"] == 4 + len(er.registry_records(reg))
    assert summary["exact_name_pairs"] >= 1 and summary["scored_pairs"] == 1
    assert summary["drawn"] >= 1 and summary["frame"]
    for name in ("records.jsonl", "pairs.jsonl", "clusters.jsonl", "model.json", "summary.json"):
        assert (tmp_path / name).is_file()
    gold = tmp_path / er.GOLD_DIR
    design = er.read_jsonl(gold / er.DESIGN)
    assert {d["draw"] for d in design} == {1}
    found = {c["record_id"]: c["cluster"] for c in er.read_jsonl(tmp_path / "clusters.jsonl")}
    assert [d["same_cluster"] for d in design] == [found[d["left"]] == found[d["right"]] for d in design]
    assert {d["same_cluster"] for d in design} == {True, False}
    assert {r["pair_id"] for r in er.read_jsonl(gold / er.CANDIDATES)} == {d["pair_id"] for d in design}
    candidates = (gold / er.CANDIDATES).read_bytes()
    with pytest.raises(er.FrozenSampleError, match="frozen"):
        er.run(store, reg, tmp_path, sample="new", trainer=fake_trainer)
    summary_file = (tmp_path / "summary.json").read_bytes()
    plain = er.run(store, reg, tmp_path, trainer=fake_trainer)  # retraining leaves the sample alone
    assert (gold / er.CANDIDATES).read_bytes() == candidates
    assert (tmp_path / "summary.json").read_bytes() == summary_file  # the same, whichever command ran
    assert "drawn" not in plain and plain["gold_sample"]["pairs"] == len(design)
    assert plain["gold_sample"]["shown"] == len(er.read_jsonl(gold / er.CANDIDATES))
    er.run(store, reg, tmp_path, sample="again", trainer=fake_trainer)
    assert (gold / er.CANDIDATES).read_bytes() == candidates  # the same seed draws the same sample
    (gold / er.LABELS).write_text("{}\n", encoding="utf-8")
    with pytest.raises(er.FrozenSampleError, match="never redrawn"):
        er.run(store, reg, tmp_path, sample="again", trainer=fake_trainer)


def test_a_topup_adds_new_pairs_under_the_next_draw(
    store: ox.Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reg = organisations.load_registry()
    monkeypatch.setattr(er, "SAMPLE_SIZES", dict.fromkeys(er.SAMPLE_SIZES, 1))  # leave pairs to top up
    with pytest.raises(er.FrozenSampleError, match="no sample to top up"):
        er.run(store, reg, tmp_path, sample="topup", trainer=fake_trainer)
    er.run(store, reg, tmp_path, sample="new", trainer=fake_trainer)
    gold = tmp_path / er.GOLD_DIR
    before = er.read_jsonl(gold / er.DESIGN)
    shown = er.read_jsonl(gold / er.CANDIDATES)
    summary = er.run(store, reg, tmp_path, sample="topup", trainer=fake_trainer)
    after = er.read_jsonl(gold / er.DESIGN)
    added = after[len(before) :]
    assert after[: len(before)] == before and len(added) == summary["drawn"] > 0
    assert {d["draw"] for d in added} == {2}
    assert len({d["pair_id"] for d in after}) == len(after)
    rows = er.read_jsonl(gold / er.CANDIDATES)
    assert rows[: len(shown)] == shown and not any(r["repeat"] for r in rows[len(shown) :])


def test_jsonl_round_trip(tmp_path: Path) -> None:
    rows = [er.as_row(record("Kenya Power")), {"x": "é"}]
    er.write_jsonl(tmp_path / "a" / "r.jsonl", rows)
    assert er.read_jsonl(tmp_path / "a" / "r.jsonl") == rows
    p = pair(record("A b"), record("A c"), 0.5, 1.0)
    er.write_jsonl(tmp_path / "p.jsonl", [er.as_row(p)])
    assert er.read_pairs(tmp_path / "p.jsonl") == [p]
    r = record("Kenya Power")
    er.write_jsonl(tmp_path / "r.jsonl", [er.as_row(r)])
    assert er.read_records(tmp_path / "r.jsonl") == [r]


def _synthetic_records() -> list[er.NameRecord]:
    """40 organisations, each written two to four ways in one or two countries, and 42 other bodies.

    EM must see every comparison level in each training block, or it leaves an m probability untrained or
    near zero and :func:`er.check_model` refuses the model. So, as in the real data: some names are misspelt;
    some organisations carry a reference, sometimes an older one; a reference is shared by a shorter name with
    no short form in common; and another body shares each organisation's short form.
    """
    rng = random.Random(7)
    words = ["Water", "Power", "Rural", "Roads", "Health", "Energy", "Urban", "Coastal", "Northern", "Grid"]
    kinds = ["Authority", "Company", "Board", "Agency", "Development Fund", "Corporation"]
    out: list[er.NameRecord] = []
    for i in range(40):
        w1, w2, kind = rng.choice(words), rng.choice(words), rng.choice(kinds)
        base = f"{w1} {w2} {kind} {i}"
        short = "".join(w[0] for w in base.split()[:3]).upper()
        variants = [base, f"{base} ({short})", base.upper().replace("COMPANY", "CO.")][: rng.randint(2, 3)]
        if i % 4 == 0:
            variants.append(f"{w1[:-1]} {w2} {kind} {i}")  # misspelt: alike, not identical
        ref = f"XI-{i}" if i % 3 == 0 else None
        for v in variants:
            for c in rng.sample(["KEN", "UGA", "TZA"], rng.randint(1, 2)):
                role = rng.choice(["implementing", "cofinancier"])
                kept = ref if rng.random() < 0.7 else None
                if kept is not None and rng.random() < 0.2:
                    kept += "-old"  # a reference the publisher later changed
                out.append(record(v, country=c, roles=(role,), ref=kept))
        if ref is not None:
            out.append(record(f"{w1} {w2} {i}", ref=ref, roles=("cofinancier",)))
        other = [
            f"{w1} {rng.choice(['Pipeline', 'Planning'])} {kind.split()[0]} Unit",
            f"{w1} {rng.choice(['Policy', 'Port'])} Bureau Office",
            f"{w1[0]}ast {w2[0]}rovincial {kind[0]}ank Team",
        ][i % 3]
        out.append(
            record(
                f"{other} ({short})",
                country=rng.choice(["KEN", "UGA"]),
                roles=("cofinancier",),
                ref=f"XD-{i}",
            )
        )
    out += [record(f"{w} Cooperative Society {i}", country="ETH") for i, w in enumerate(words * 4)]
    out += [record("Ministry of Energy", country=c) for c in ("KEN", "UGA")]
    return list({r.record_id: r for r in out}.values())


def test_splink_trains_and_scores(tmp_path: Path) -> None:
    pytest.importorskip("splink")
    recs = _synthetic_records()
    pairs = er.train(recs, tmp_path / "model.json")
    assert pairs and all(p.left < p.right and p.method == er.SPLINK_METHOD for p in pairs)
    by = {r.record_id: r.features() for r in recs}
    assert all(er.scored_by_model(by[p.left], by[p.right]) for p in pairs)
    variant = [p.match_probability for p in pairs if by[p.left]["core_norm"] == by[p.right]["core_norm"]]
    other = [p.match_probability for p in pairs if by[p.left]["core_norm"] != by[p.right]["core_norm"]]
    assert sum(variant) / len(variant) > sum(other) / len(other)  # the same core name scores higher
    assert "linker_uid" not in (tmp_path / "model.json").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------------------------ CLI


def test_cli_er(
    store: ox.Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(pipeline, "STORE_DIR", tmp_path / "none")
    assert cli.main(["er"]) == 2
    assert "kglab all --offline" in capsys.readouterr().err

    pytest.importorskip("splink")  # the er group; without it every training command refuses, as tested below
    (tmp_path / "store").mkdir()
    monkeypatch.setattr(pipeline, "STORE_DIR", tmp_path / "store")
    monkeypatch.setattr(serve, "open_read_only", lambda _d: store)
    monkeypatch.setattr(er, "ER_DIR", tmp_path / "er")
    monkeypatch.setattr(er, "train", fake_trainer)
    assert cli.main(["er", "--topup"]) == 1
    assert "no sample to top up" in capsys.readouterr().err
    assert cli.main(["er", "--sample"]) == 0
    assert "drawn: " in capsys.readouterr().out
    assert cli.main(["er", "--sample"]) == 1
    assert "frozen" in capsys.readouterr().err
    assert cli.main(["er", "--resample"]) == 0
    assert cli.main(["er", "--topup"]) == 0
    with pytest.raises(SystemExit):
        cli.main(["er", "--sample", "--topup"])  # one way at a time
    capsys.readouterr()

    monkeypatch.setitem(sys.modules, "splink", None)
    assert cli.main(["er"]) == 2
    assert "uv sync --group er" in capsys.readouterr().err


def test_cli_er_evaluate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(er, "ER_DIR", tmp_path)
    monkeypatch.setattr(pipeline, "STORE_DIR", tmp_path / "no-store")  # evaluating needs no store
    assert cli.main(["er", "--evaluate"]) == 2
    assert "label the sample first" in capsys.readouterr().err
    gold = tmp_path / er.GOLD_DIR
    design = [
        {
            "pair_id": f"p{i}",
            "stratum": "w>=10",
            "stratum_size": 10,
            "same_cluster": True,
            "match_weight": 12.0,
        }
        for i in range(4)
    ]
    er.write_jsonl(gold / er.DESIGN, design)
    labels = [
        {"sample_id": er.SAMPLE_ID, "pair_id": f"p{i}", "repeat": False, "label": "same"} for i in range(4)
    ]
    er.write_jsonl(gold / er.LABELS, labels)
    assert cli.main(["er", "--evaluate"]) == 0
    out = capsys.readouterr().out
    assert "precision: 1.000" in out and "recall: 1.000" in out and "top-up due" in out
    report = json.loads((gold / "evaluation.json").read_text(encoding="utf-8"))
    assert report["pairs_labelled"] == 4
    er.write_jsonl(gold / er.LABELS, [*labels, labels[0]])
    assert cli.main(["er", "--evaluate"]) == 1
    assert "labelled twice" in capsys.readouterr().err
