"""Semantic enrichment (D-014): the frame, the split, the matcher, the key, the scores and the graph links."""

from __future__ import annotations

import hashlib
import json
import re
import zlib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from rdflib import RDF, SKOS, URIRef
from rdflib.namespace import PROV

from kglab import build, cli, enrich, paths, shacl
from kglab import tables as kg_tables
from kglab.namespaces import ENRICH_GRAPH, KGL, KGV, PROV_GRAPH
from kglab.tables import WbRow
from tests.test_build import MANIFEST, PAGE_KE, REG, tables, wb_project

CATS = [
    {"code": "120", "name": "I.2. Health", "status": "active"},
    {"code": "121", "name": "I.2.a. Health, general", "status": "active"},
    {"code": "122", "name": "I.2.b. Basic health", "status": "active"},
    {"code": "140", "name": "I.4. Water supply and sanitation", "status": "active"},
    {"code": "230", "name": "II.3. Energy", "status": "active"},
    {"code": "236", "name": "II.3.f. Energy distribution", "status": "active"},
    {"code": "430", "name": "IV.2. Other Multisector", "status": "active"},
    {"code": "920", "name": "SUPPORT TO NGOs", "status": "withdrawn"},
]
SECTORS = [
    {"code": code, "category": cat, "name": name, "status": status}
    for code, cat, name, status in [
        ("12110", "121", "Health policy and administrative management", "active"),
        ("12220", "122", "Basic health care", "active"),
        ("14020", "140", "Water supply and sanitation - large systems", "active"),
        ("23630", "236", "Electric power transmission and distribution", "active"),
        ("43040", "430", "Rural development", "active"),
        ("1513010", "121", "A seven-digit code", "active"),
        ("12181", "121", "Medical education", "withdrawn"),
    ]
]
TGTS = {t.id: t for t in enrich.targets(SECTORS, CATS)}


def words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower())


def fake_embed(texts: Sequence[str]) -> list[list[float]]:
    """Bag of words hashed into a fixed number of slots: cosine similarity is word overlap, which is enough to
    test the matcher's logic without a model."""
    out = []
    for t in texts:
        v = [1e-9] * 1024
        for w in words(t):
            v[zlib.crc32(w.encode()) % 1024] += 1.0
        out.append(v)
    return out


def concept(cid: str, name: str, path: tuple[str, ...] = (), split: str = enrich.TEST) -> enrich.Concept:
    kind, code = cid.split("-", 2)[1:]
    return enrich.Concept(cid, kind, code, name, path, ("A project",), 1, split)


# ------------------------------------------------------------------------------------------------ the frame


def test_concepts_take_the_most_used_name_and_the_theme_path() -> None:
    theme = {"code": "811", "name": "Mitigation", "level1_code": "80", "level1_name": "Environment",
             "level2_code": "81", "level2_name": "Climate change"}  # fmt: skip
    lt, energy_lt = {"code": "LT", "name": "Transmission"}, {"code": "LT", "name": "Energy Transmission"}
    projects: list[dict[str, Any]] = [
        {"title": "B", "sectors": {"shares": [lt]}, "themes": [theme]},
        {"title": "A", "sectors": {"shares": [energy_lt, {"code": None, "name": "No code"}]}, "themes": []},
        {"title": "C", "sectors": {"shares": [energy_lt]}, "themes": None},
    ]
    got = {c.id: c for c in enrich.concepts(projects)}
    assert sorted(got) == ["wb-sector-LT", "wb-theme-80", "wb-theme-81", "wb-theme-811"]
    assert got["wb-sector-LT"].name == "Energy Transmission" and got["wb-sector-LT"].uses == 3
    assert got["wb-sector-LT"].projects == ("A", "B", "C")
    assert got["wb-theme-811"].path == ("Environment", "Climate change") and got["wb-theme-80"].path == ()
    assert enrich.concept_text(got["wb-theme-811"]) == "Environment: Climate change: Mitigation"


def test_the_split_is_seeded_stable_and_about_one_third() -> None:
    ids = [f"wb-theme-{i}" for i in range(3000)]
    dev = [i for i in ids if enrich.split_of(i) == enrich.DEV]
    assert 0.30 < len(dev) / len(ids) < 0.37
    assert [enrich.split_of(i) for i in ids[:50]] == [enrich.split_of(i) for i in ids[:50]]
    assert [enrich.split_of(i, seed=1) for i in ids[:50]] != [enrich.split_of(i) for i in ids[:50]]
    items = enrich.with_splits([concept("wb-sector-LT", "x", split="")])
    assert items[0].split == enrich.split_of("wb-sector-LT")


def test_targets_are_active_five_digit_codes_and_categories() -> None:
    assert sorted(TGTS) == [
        "dac3-120", "dac3-121", "dac3-122", "dac3-140", "dac3-230", "dac3-236", "dac3-430",
        "dac5-12110", "dac5-12220", "dac5-14020", "dac5-23630", "dac5-43040",
    ]  # fmt: skip
    t = TGTS["dac5-23630"]
    assert (t.level, t.category, t.category_name) == (5, "236", "II.3.f. Energy distribution")
    assert enrich.target_text(t) == "Energy distribution: Electric power transmission and distribution"
    assert enrich.target_text(TGTS["dac3-120"]) == "Health"


def test_groups_and_categories() -> None:
    assert enrich.group("121", TGTS) == "120"  # 120 Health holds no code of its own: a group
    assert enrich.group("140", TGTS) == "140"  # 140 holds codes and has no group above it
    assert enrich.group("236", TGTS) == "230"
    assert enrich.group(enrich.NONE, TGTS) == enrich.NONE
    own = {**TGTS, "dac3-141": enrich.Target("dac3-141", 3, "141", "A category under 140", "141", "x")}
    assert enrich.group("141", own) == "141"  # 140 holds codes of its own, so it is a category, not a group
    assert enrich.category("dac5:12220", TGTS) == "122" and enrich.category("dac3:120", TGTS) == "120"
    for bad in ("dac5:99999", "dac3:430", "dac9:1"):  # unknown, a grab-bag category, nonsense
        with pytest.raises(ValueError, match="not an active DAC code"):
            enrich.check_label(bad, TGTS)
    enrich.check_label("dac5:43040", TGTS)  # a grab-bag category's own codes are fine


# ------------------------------------------------------------------------------------------------ the matcher


def test_the_matcher_links_by_threshold_and_never_to_a_grab_bag() -> None:
    items = [
        concept("wb-sector-LT", "Electric power transmission and distribution"),
        concept("wb-theme-60", "Health"),
        concept("wb-theme-99", "Other multisector"),
        concept("wb-theme-22", "Jobs"),
    ]
    tg = list(TGTS.values())
    method = enrich.Method(("leaf",), ("name",), False, enrich.Thresholds(0.9, 0.5))
    sims = enrich.similarities(fake_embed, items, tg, method)
    got = [enrich.predict(row, tg, method.thresholds, c.id) for c, row in zip(items, sims, strict=True)]
    assert [p.label for p in got] == ["dac5:23630", "dac3:120", enrich.NONE, enrich.NONE]
    assert got[0].score == pytest.approx(1.0) and got[0].best5 == "dac5-23630"
    assert got[2].best3 != "dac3-430"  # 430 matches the name word for word, but is never a cover
    lower = enrich.predict(sims[1], tg, enrich.Thresholds(1.1, 1.1), "wb-theme-60")  # bars above any score
    assert lower.label == enrich.NONE and lower.score == lower.best5_score


def test_the_method_averages_its_ways_of_writing_each_side() -> None:
    items = [concept("wb-theme-811", "Transmission", ("Energy",))]
    tg = [TGTS["dac5-23630"]]
    one = enrich.similarities(
        fake_embed, items, tg, enrich.Method(("path",), ("name",), False, enrich.Thresholds(1, 1))
    )
    two = enrich.similarities(
        fake_embed, items, tg, enrich.Method(("leaf",), ("name",), False, enrich.Thresholds(1, 1))
    )
    both = enrich.similarities(
        fake_embed, items, tg, enrich.Method(("path", "leaf"), ("name",), False, enrich.Thresholds(1, 1))
    )
    assert both[0][0] == pytest.approx((one[0][0] + two[0][0]) / 2)
    data = {"concept_texts": ["leaf"], "target_texts": ["name", "scoped"], "query_prefix": True,
            "thresholds": {"dac5": 0.8, "dac3": 0.7}, "model": enrich.MODEL}  # fmt: skip
    m = enrich.Method.from_json(data)
    assert m.target_texts == ("name", "scoped") and m.thresholds.dac3 == 0.7 and m.query_prefix


# ------------------------------------------------------------------------------------- the key and the scores


def test_the_key_keeps_what_both_rounds_say() -> None:
    assert enrich.consensus("dac5:12110", "dac5:12110", TGTS) == ("dac5:12110", "121")
    assert enrich.consensus("dac5:12110", "dac3:121", TGTS) == (enrich.UNSURE, "121")  # one category
    assert enrich.consensus("dac5:12110", "dac5:12220", TGTS) == (enrich.UNSURE, enrich.UNSURE)
    assert enrich.consensus(enrich.NONE, enrich.NONE, TGTS) == (enrich.NONE, enrich.NONE)
    items = [concept("wb-theme-1", "a"), concept("wb-theme-2", "b")]
    r1 = [{"concept": "wb-theme-1", "label": "dac5:12110"}, {"concept": "wb-theme-2", "label": "none"}]
    r2 = [{"concept": "wb-theme-1", "label": "dac3:121"}, {"concept": "wb-theme-2", "label": "none"}]
    key = enrich.key_from_rounds(r1, r2, items, TGTS)
    assert [(k["label"], k["category"]) for k in key] == [(enrich.UNSURE, "121"), ("none", "none")]
    agree = enrich.agreement(key, TGTS)
    assert (agree["items"], agree["exact"], agree["category"], agree["group"]) == (2, 1, 2, 2)
    with pytest.raises(enrich.LabelError, match="round 2 does not label exactly"):
        enrich.key_from_rounds(r1, r2[:1], items, TGTS)
    with pytest.raises(enrich.LabelError, match="round 1, wb-theme-2"):
        enrich.key_from_rounds([r1[0], {**r1[1], "label": "dac3:430"}], r2, items, TGTS)


def test_kappa() -> None:
    assert enrich._kappa([("a", "a"), ("b", "b")]) == 1.0
    assert enrich._kappa([("a", "b"), ("b", "a")]) == -1.0
    assert enrich._kappa([("a", "a"), ("a", "a")]) == 1.0  # one label only: agreement is all there is
    assert enrich._kappa([]) is None


def test_the_scores() -> None:
    key = [
        {"concept": "c1", "label": "dac5:12110", "category": "121"},  # exact hit
        {"concept": "c2", "label": enrich.UNSURE, "category": "121"},  # category only: a hit there
        {"concept": "c3", "label": "dac3:120", "category": "120"},  # predicted too narrow: group hit only
        {"concept": "c4", "label": "none", "category": "none"},  # a link written where none belongs
        {"concept": "c5", "label": "dac5:14020", "category": "140"},  # missed: predicted none
        {"concept": "c6", "label": enrich.UNSURE, "category": enrich.UNSURE},  # left out
    ]
    preds = [
        {"concept": "c1", "label": "dac5:12110"}, {"concept": "c2", "label": "dac5:12110"},
        {"concept": "c3", "label": "dac5:12220"}, {"concept": "c4", "label": "dac5:23630"},
        {"concept": "c5", "label": "none"}, {"concept": "c6", "label": "none"},
    ]  # fmt: skip
    rep = enrich.evaluate(preds, key, TGTS)
    assert (rep["exact"]["k"], rep["exact"]["n"]) == (1, 4)
    assert (rep["category"]["k"], rep["category"]["n"]) == (2, 5)
    assert (rep["group"]["k"], rep["group"]["n"]) == (3, 5)
    assert (rep["precision"]["k"], rep["precision"]["n"]) == (2, 4)  # c1, c2 right; c3, c4 wrong
    assert (rep["coverage"]["k"], rep["coverage"]["n"]) == (2, 4)  # c1, c2 of c1, c2, c3, c5
    assert [e["concept"] for e in rep["errors"]] == ["c3", "c4", "c5"]
    with pytest.raises(ValueError, match="no prediction for c9"):
        enrich.evaluate(preds, [*key, {"concept": "c9", "label": "none", "category": "none"}], TGTS)


@pytest.mark.parametrize(
    ("first", "second", "link", "basis"),
    [
        ("dac5:12110", "dac5:12110", "dac5:12110", enrich.AGREED),
        (enrich.NONE, enrich.NONE, enrich.NONE, enrich.AGREED),
        (enrich.UNSURE, enrich.UNSURE, enrich.NONE, enrich.NO_LINK),
        ("dac5:12110", "dac3:121", "dac3:121", enrich.CATEGORY),  # a code and its own category
        ("dac5:12110", "dac5:12220", "dac3:120", enrich.GROUP),  # two categories of the Health group
        ("dac3:120", "dac5:12220", "dac3:120", enrich.GROUP),  # the group itself and a code under it
        ("dac5:14020", "dac5:23630", enrich.NONE, enrich.SPLIT),  # nothing holds both
        ("dac5:14020", enrich.NONE, enrich.NONE, enrich.SPLIT),
        (enrich.UNSURE, "dac5:14020", enrich.NONE, enrich.SPLIT),
        ("dac5:43040", "dac5:43041", enrich.NONE, enrich.SPLIT),  # 430 is a grab-bag: never the link
    ],
)
def test_the_published_link_is_the_narrowest_dac_concept_holding_both_labels(
    first: str, second: str, link: str, basis: str
) -> None:
    tgts = {**TGTS, "dac5-43041": enrich.Target("dac5-43041", 5, "43041", "Rural land policy", "430", "x")}
    assert enrich.published(first, second, tgts) == (link, basis)
    assert enrich.published(second, first, tgts) == (link, basis)  # the order of the rounds does not matter


def test_links_from_keys_keep_both_rounds_for_the_record() -> None:
    keys = [{"concept": "c2", "round_1": "dac5:12110", "round_2": "dac3:121"},
            {"concept": "c1", "round_1": "none", "round_2": "none"}]  # fmt: skip
    assert enrich.links_from_keys(keys, TGTS) == [
        {"concept": "c1", "label": "none", "basis": "agreed", "round_1": "none", "round_2": "none"},
        {"concept": "c2", "label": "dac3:121", "basis": "category", "round_1": "dac5:12110",
         "round_2": "dac3:121"},
    ]  # fmt: skip


def _links(n: int) -> tuple[list[dict[str, Any]], dict[str, enrich.Concept]]:
    labels = ["dac5:12110", "dac3:120", "none"]
    links = [{"concept": f"wb-theme-{i}", "label": labels[i % 3], "basis": "agreed"} for i in range(n)]
    return links, {r["concept"]: concept(r["concept"], f"Theme {i}") for i, r in enumerate(links)}


def test_coverage_by_use_weights_each_concept_by_its_projects() -> None:
    items = [
        enrich.Concept("wb-sector-A", "sector", "A", "a", (), (), 10),
        enrich.Concept("wb-sector-B", "sector", "B", "b", (), (), 30),
        enrich.Concept("wb-theme-1", "theme", "1", "c", (), (), 5),
        enrich.Concept("wb-theme-2", "theme", "2", "d", (), (), 5),
    ]
    links = [
        {"concept": "wb-sector-A", "label": "dac3:311"},
        {"concept": "wb-sector-B", "label": "none"},
        {"concept": "wb-theme-1", "label": "dac5:12110"},
    ]  # wb-theme-2 has no row: not linked
    usage = enrich.usage_coverage(items, links)
    assert usage["sector"] == {"uses": 40, "linked": 10, "share": 0.25}
    assert usage["theme"] == {"uses": 10, "linked": 5, "share": 0.5}
    assert usage["all"] == {"uses": 50, "linked": 15, "share": 0.3}
    assert enrich.usage_coverage([], [])["all"]["share"] is None


def test_the_committed_coverage_by_use_is_the_audit_s() -> None:
    """The audit counted 5,016 of 7,516 uses on linked concepts; the committed report must say the same."""
    report = json.loads((enrich.ENRICH_DIR / enrich.REPORT).read_text(encoding="utf-8"))
    assert report["usage"]["all"] == {"uses": 7516, "linked": 5016, "share": 0.6674}


def test_the_spot_check_draws_written_links_by_a_seed_and_shows_no_basis() -> None:
    links, items = _links(90)
    sample = enrich.spot_sample(links, items, TGTS)
    assert len(sample) == enrich.SPOT_SIZE and all(r["link"] != enrich.NONE for r in sample)
    assert sample == enrich.spot_sample(
        list(reversed(links)), items, TGTS
    )  # the order of the file: no matter
    assert sample != enrich.spot_sample(links, items, TGTS, seed=1)
    assert len({r["sample_id"] for r in sample}) == 1 and sample[0]["sample_id"].startswith("enrich-spot-")
    assert not any("basis" in r or "round_1" in r for r in sample)  # how the link was reached is not shown
    group = next(r for r in sample if r["link"] == "dac3:120")
    assert group["relation"] == "broad match" and group["codes_under"] == [
        "12110 Health policy and administrative management", "12220 Basic health care"]  # fmt: skip
    code = next(r for r in sample if r["link"] == "dac5:12110")
    assert code["relation"] == "close match" and code["codes_under"] == []
    assert code["target_category"] == "I.2.a. Health, general"
    changed = [{**links[0], "label": "dac5:12220"}, *links[1:]]
    assert enrich.spot_sample(changed, items, TGTS)[0]["sample_id"] != sample[0]["sample_id"]


def test_the_spot_check_scores_the_owners_verdicts() -> None:
    links, items = _links(6)
    sample = enrich.spot_sample(links, items, TGTS)  # four written links
    checks = [{"sample_id": r["sample_id"], "concept": r["concept"], "link": r["link"], "verdict": v}
              for r, v in zip(sample, ("correct", "correct", "wrong", "unsure"), strict=True)]  # fmt: skip
    got = enrich.spot_score(checks, sample)
    assert (got["drawn"], got["checked"], got["complete"]) == (4, 4, True)
    assert (got["correct"], got["wrong"], got["unsure"]) == (2, 1, 1)
    assert (got["precision"]["k"], got["precision"]["n"]) == (2, 3)  # unsure is left out
    assert got["wrong_links"] == [sample[2]["concept"]]
    assert enrich.spot_score(checks[:2], sample)["complete"] is False
    for bad, error in [
        ({**checks[0], "sample_id": "enrich-spot-other"}, "not a link of this draw"),
        ({**checks[0], "concept": "wb-theme-99"}, "not a link of this draw"),
        ({**checks[0], "link": "dac5:12220"}, "was checked as"),
        ({**checks[0], "verdict": "maybe"}, "unknown verdict"),
    ]:
        with pytest.raises(enrich.LabelError, match=error):
            enrich.spot_score([bad], sample)
    with pytest.raises(enrich.LabelError, match="checked twice"):
        enrich.spot_score([checks[0], checks[0]], sample)


def test_wilson() -> None:
    lo, hi = enrich.wilson(8, 10) or (0, 0)
    assert lo == pytest.approx(0.4902, abs=1e-4) and hi == pytest.approx(0.9433, abs=1e-4)
    assert enrich.wilson(0, 0) is None
    assert enrich.wilson(10, 10)[1] == pytest.approx(1.0)  # type: ignore[index]


# ------------------------------------------------------------------------------------------- packs and files


def test_the_labelling_pack_shows_no_score() -> None:
    text = enrich.dac_list(TGTS)
    assert (
        "GROUP dac3:120  I.2. Health" in text
        and "CATEGORY dac3:121  I.2.a. Health, general (in group 120)" in text
    )
    assert "dac3:430  IV.2. Other Multisector  [grab-bag: never a cover, rule 8]" in text
    assert "    dac5:23630  Electric power transmission and distribution" in text and "1513010" not in text
    item = enrich.labelling_items([concept("wb-theme-811", "Mitigation", ("Environment",))])[0]
    assert set(item) == {"concept", "kind", "name", "broader", "projects_using_it", "example_projects"}


def test_files_round_trip(tmp_path: Path) -> None:
    items = [concept("wb-theme-811", "Mitigation", ("Environment",))]
    enrich.write_jsonl(tmp_path / enrich.CONCEPTS, [enrich.as_row(c) for c in items])
    enrich.write_jsonl(tmp_path / enrich.TARGETS, [enrich.as_row(t) for t in TGTS.values()])
    assert enrich.read_concepts(tmp_path / enrich.CONCEPTS) == items
    assert enrich.read_targets(tmp_path / enrich.TARGETS) == TGTS
    assert enrich.frozen_links(tmp_path) == ({}, None)
    enrich.write_jsonl(tmp_path / enrich.PREDICTIONS, [{"concept": "wb-theme-811", "label": "dac3:120"}])
    assert enrich.frozen_links(tmp_path) == ({}, None)  # the baseline is scored, never published
    enrich.write_jsonl(tmp_path / enrich.LINKS, [{"concept": "wb-theme-811", "label": "dac3:230"}])
    assert enrich.frozen_links(tmp_path) == ({"wb-theme-811": "dac3:230"}, TGTS)
    enrich.write_jsonl(tmp_path / enrich.LINKS, [{"concept": "wb-theme-811", "label": "dac3:999"}])
    with pytest.raises(ValueError, match="not an active DAC code"):
        enrich.frozen_links(tmp_path)


# ------------------------------------------------------------------------------------------------ the graph


def _built(links: dict[str, str]) -> tuple[object, object]:
    t = tables(WbRow(PAGE_KE, wb_project()))
    return build.build(t, REG, MANIFEST, links=links, targets=TGTS)


def test_links_enter_their_own_graph_with_provenance() -> None:
    ds, stats = _built({
        "wb-sector-LT": "dac5:23630",  # a purpose code no record uses: defined from its code list
        "wb-theme-80": "dac3:120",  # a group: a broadMatch, and 121 put under it if 121 is in the graph
        "wb-theme-81": "none",
        "wb-sector-ZZ": "dac5:12110",  # not in the graph: skipped
    })  # fmt: skip
    g = ds.graph(URIRef(str(ENRICH_GRAPH)))  # type: ignore[attr-defined]
    assert set(g) == {
        (KGV["wb-sector-LT"], SKOS.closeMatch, KGV["dac5-23630"]),
        (KGV["wb-theme-80"], SKOS.broadMatch, KGV["dac3-120"]),
    }
    assert stats.links == {"sector to dac5": 1, "theme to dac3": 1}  # type: ignore[attr-defined]
    code = ds.graph(URIRef(str(build.codelist_graph("iati/codelists/Sector.json"))))  # type: ignore[attr-defined]
    assert (KGV["dac5-23630"], SKOS.broader, KGV["dac3-236"]) in code
    cat = ds.graph(URIRef(str(build.codelist_graph("iati/codelists/SectorCategory.json"))))  # type: ignore[attr-defined]
    assert (KGV["dac3-236"], RDF.type, KGL.Sector) in cat and (KGV["dac3-120"], RDF.type, KGL.Sector) in cat
    prov = ds.graph(URIRef(str(PROV_GRAPH)))  # type: ignore[attr-defined]
    activity = prov.value(URIRef(str(ENRICH_GRAPH)), PROV.wasGeneratedBy)
    assert (activity, RDF.type, KGL.EnrichmentActivity) in prov
    assert (URIRef(str(ENRICH_GRAPH)), RDF.type, KGL.DerivedGraph) in prov
    report = shacl.validate_dataset(ds)  # type: ignore[arg-type]
    assert report.passes(0), report.summary()


def test_a_category_is_put_under_a_linked_group() -> None:
    ds, _ = _built({"wb-sector-LT": "dac5:12110", "wb-theme-80": "dac3:120"})
    g = ds.graph(URIRef(str(ENRICH_GRAPH)))  # type: ignore[attr-defined]
    assert (KGV["dac3-121"], SKOS.broader, KGV["dac3-120"]) in g
    assert (KGV["dac3-140"], SKOS.broader, KGV["dac3-120"]) not in g  # 140 is in no group


def test_no_links_no_graph_and_links_need_targets() -> None:
    ds, _ = build.build(tables(WbRow(PAGE_KE, wb_project())), REG, MANIFEST)
    assert len(ds.graph(URIRef(str(ENRICH_GRAPH)))) == 0
    none_written, _ = _built({"wb-theme-81": "none", "wb-sector-ZZ": "dac5:12110"})  # nothing to write
    prov = none_written.graph(URIRef(str(PROV_GRAPH)))  # type: ignore[attr-defined]
    assert (URIRef(str(ENRICH_GRAPH)), None, None) not in prov  # no empty graph described
    with pytest.raises(ValueError, match="need the DAC targets"):
        build.build(tables(WbRow(PAGE_KE, wb_project())), REG, MANIFEST, links={"wb-sector-LT": "none"})


# ------------------------------------------------------------------------------------------------ the command


def _frame(folder: Path) -> list[enrich.Concept]:
    items = [concept("wb-sector-LT", "Transmission", split=enrich.DEV), concept("wb-theme-80", "Health")]
    enrich.write_jsonl(folder / enrich.CONCEPTS, [enrich.as_row(c) for c in items])
    enrich.write_jsonl(folder / enrich.TARGETS, [enrich.as_row(t) for t in TGTS.values()])
    return items


def test_cli_enrich_evaluate_builds_the_key_publishes_and_scores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(enrich, "ENRICH_DIR", tmp_path)
    _frame(tmp_path)
    assert cli.main(["enrich", "--evaluate"]) == 2
    assert "no split has both labelling rounds" in capsys.readouterr().err
    dev = enrich.gold_dir(enrich.DEV, tmp_path)
    row = {"concept": "wb-sector-LT", "label": "dac5:23630"}
    enrich.write_jsonl(dev / enrich.ROUNDS[0], [row])
    enrich.write_jsonl(dev / enrich.ROUNDS[1], [row])
    enrich.write_jsonl(tmp_path / enrich.PREDICTIONS, [row, {"concept": "wb-theme-80", "label": "none"}])
    assert cli.main(["enrich", "--evaluate"]) == 0
    out = capsys.readouterr().out
    assert "dev: rounds agree" in out and "exact: 1.000 (1/1" in out and "test:" not in out
    report = json.loads((dev / enrich.REPORT).read_text(encoding="utf-8"))
    assert report["agreement"]["exact"] == 1 and report["concepts"] == 1  # only the split's own links
    assert enrich.read_jsonl(dev / enrich.LABELS)[0]["category"] == "236"
    assert enrich.frozen_links(tmp_path)[0] == {"wb-sector-LT": "dac5:23630"}  # what the rounds agree on
    summary = json.loads((tmp_path / enrich.REPORT).read_text(encoding="utf-8"))
    assert summary["labelled"] == 1 and summary["spot_check"]["status"].startswith("waits")
    assert not (tmp_path / enrich.SPOT_DIR).exists()  # no draw until every concept is labelled
    enrich.write_jsonl(dev / enrich.ROUNDS[1], [{**row, "label": "dac3:430"}])
    assert cli.main(["enrich", "--evaluate"]) == 1
    assert "dev: round 2, wb-sector-LT" in capsys.readouterr().err


def test_cli_enrich_spot_check_is_drawn_then_scored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(enrich, "ENRICH_DIR", tmp_path)
    _frame(tmp_path)
    rounds = {enrich.DEV: [{"concept": "wb-sector-LT", "label": "dac5:23630"}],
              enrich.TEST: [{"concept": "wb-theme-80", "label": "dac5:12110"}]}  # fmt: skip
    for split, rows in rounds.items():
        for name in enrich.ROUNDS:
            enrich.write_jsonl(enrich.gold_dir(split, tmp_path) / name, rows)
    assert cli.main(["enrich", "--evaluate"]) == 0
    assert "spot-check pending: 2 links drawn" in capsys.readouterr().out
    spot = tmp_path / enrich.SPOT_DIR
    sample = enrich.read_jsonl(spot / enrich.SPOT_SAMPLE)
    assert (
        json.loads((tmp_path / enrich.REPORT).read_text(encoding="utf-8"))["spot_check"]["status"]
        == "pending"
    )
    checks = [{"sample_id": r["sample_id"], "concept": r["concept"], "link": r["link"], "verdict": v}
              for r, v in zip(sample, ("correct", "wrong"), strict=True)]  # fmt: skip
    enrich.write_jsonl(spot / enrich.SPOT_CHECKS, checks[:1])
    assert cli.main(["enrich", "--evaluate"]) == 0
    assert "1 of 2 judged" in capsys.readouterr().out
    assert (
        json.loads((tmp_path / enrich.REPORT).read_text(encoding="utf-8"))["spot_check"]["status"]
        == "partial"
    )
    enrich.write_jsonl(spot / enrich.SPOT_CHECKS, checks)
    assert cli.main(["enrich", "--evaluate"]) == 0
    assert "precision: 0.500 (1/2" in capsys.readouterr().out
    done = json.loads((tmp_path / enrich.REPORT).read_text(encoding="utf-8"))["spot_check"]
    assert done["status"] == "done" and done["wrong_links"] == [checks[1]["concept"]]
    for name in enrich.ROUNDS:  # the links change: the verdicts no longer hold
        changed = [{"concept": "wb-theme-80", "label": "dac5:12220"}]
        enrich.write_jsonl(enrich.gold_dir(enrich.TEST, tmp_path) / name, changed)
    assert cli.main(["enrich", "--evaluate"]) == 1
    assert "not a link of this draw" in capsys.readouterr().err


def test_cli_enrich_predict_and_pack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                     capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    monkeypatch.setattr(enrich, "ENRICH_DIR", tmp_path)
    _frame(tmp_path)
    assert cli.main(["enrich", "--predict"]) == 2  # no method chosen yet
    assert "choose it on the development split" in capsys.readouterr().err
    method = {"concept_texts": ["leaf"], "target_texts": ["name"], "query_prefix": False,
              "thresholds": {"dac5": 0.9, "dac3": 0.5}, "model": enrich.MODEL}  # fmt: skip
    (tmp_path / enrich.METHOD).write_text(json.dumps(method), encoding="utf-8")
    monkeypatch.setattr(enrich, "fastembed_model", lambda _cache: fake_embed)
    assert cli.main(["enrich", "--predict"]) == 0
    got = {r["concept"]: r["label"] for r in enrich.read_jsonl(tmp_path / enrich.PREDICTIONS)}
    assert got == {"wb-sector-LT": enrich.NONE, "wb-theme-80": "dac3:120"}
    enrich.write_jsonl(enrich.gold_dir(enrich.TEST, tmp_path) / enrich.ROUNDS[0], [])
    assert cli.main(["enrich", "--predict"]) == 1  # test labels exist: frozen
    assert "frozen" in capsys.readouterr().err
    assert cli.main(["enrich", "--pack", enrich.DEV, str(tmp_path / "pack")]) == 0
    items = enrich.read_jsonl(tmp_path / "pack" / "items-dev.jsonl")
    assert [i["concept"] for i in items] == ["wb-sector-LT"]
    assert (tmp_path / "pack" / "ENRICHMENT_GUIDE.md").read_bytes() == (
        paths.REPO / "docs" / "ENRICHMENT_GUIDE.md"
    ).read_bytes()


def _model_folder(folder: Path) -> dict[str, str]:
    """A stand-in model folder, and the SHA-256 of its files: the pinned files of a test."""
    folder.mkdir(parents=True)
    pins = {}
    for name, data in (("model.onnx", b"weights"), ("tokenizer.json", b"{}")):
        (folder / name).write_bytes(data)
        pins[name] = hashlib.sha256(data).hexdigest()
    return pins


def test_the_pinned_model_files_pass(tmp_path: Path) -> None:
    pins = _model_folder(tmp_path / "m")
    enrich.check_model_files(tmp_path / "m", pins)
    (tmp_path / "m" / "extra.txt").write_bytes(b"not read by fastembed")
    enrich.check_model_files(tmp_path / "m", pins)


def test_a_changed_model_file_is_refused_naming_both_hashes(tmp_path: Path) -> None:
    pins = _model_folder(tmp_path / "m")
    (tmp_path / "m" / "model.onnx").write_bytes(b"other weights")
    found = hashlib.sha256(b"other weights").hexdigest()
    with pytest.raises(enrich.ModelMismatchError) as exc:
        enrich.check_model_files(tmp_path / "m", pins)
    assert f"model.onnx: expected sha256 {pins['model.onnx']}, found {found}" in str(exc.value)
    assert "tokenizer.json" not in str(exc.value)
    assert f"revision {enrich.MODEL_REVISION}" in str(exc.value)


def test_a_missing_model_file_is_refused(tmp_path: Path) -> None:
    pins = _model_folder(tmp_path / "m")
    (tmp_path / "m" / "tokenizer.json").unlink()
    with pytest.raises(
        enrich.ModelMismatchError, match=r"tokenizer\.json: expected sha256 \w+, found no file"
    ):
        enrich.check_model_files(tmp_path / "m", pins)


def test_the_model_is_pinned_by_revision_and_every_file_fastembed_reads() -> None:
    assert re.fullmatch(r"[0-9a-f]{40}", enrich.MODEL_REVISION)
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in enrich.MODEL_FILES.values())
    assert {"model_optimized.onnx", "tokenizer.json", "tokenizer_config.json"} <= set(enrich.MODEL_FILES)
    snapshot = enrich.model_snapshot(Path("cache"))
    assert (
        snapshot == Path("cache/models--Qdrant--bge-small-en-v1.5-onnx-Q/snapshots") / enrich.MODEL_REVISION
    )


def test_cli_enrich_predict_refuses_a_model_that_is_not_the_pinned_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(enrich, "ENRICH_DIR", tmp_path)
    _frame(tmp_path)
    method = {"concept_texts": ["leaf"], "target_texts": ["name"], "query_prefix": False,
              "thresholds": {"dac5": 0.9, "dac3": 0.5}, "model": enrich.MODEL}  # fmt: skip
    (tmp_path / enrich.METHOD).write_text(json.dumps(method), encoding="utf-8")

    def wrong_model(_cache: Path) -> enrich.Embed:
        raise enrich.ModelMismatchError("model.onnx: expected sha256 aa, found bb")

    monkeypatch.setattr(enrich, "fastembed_model", wrong_model)
    assert cli.main(["enrich", "--predict"]) == 1
    assert capsys.readouterr().err == "error: model.onnx: expected sha256 aa, found bb\n"
    assert not (tmp_path / enrich.PREDICTIONS).exists()


def test_cli_enrich_frame_is_refused_once_frozen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                 capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    monkeypatch.setattr(enrich, "ENRICH_DIR", tmp_path / "enrich")
    monkeypatch.setattr(enrich, "CODELISTS_DIR", tmp_path / "lists")
    monkeypatch.setattr(kg_tables, "TABLES_DIR", tmp_path / "tables")
    assert cli.main(["enrich"]) == 2
    assert "needs the normalised tables" in capsys.readouterr().err
    project = {"title": "A", "sectors": {"shares": [{"code": "LT", "name": "Transmission"}]}, "themes": []}
    enrich.write_jsonl(tmp_path / "tables" / "worldbank.jsonl", [{"project": project}])
    (tmp_path / "lists").mkdir()
    (tmp_path / "lists" / "Sector.json").write_text(json.dumps({"data": SECTORS}), encoding="utf-8")
    (tmp_path / "lists" / "SectorCategory.json").write_text(json.dumps({"data": CATS}), encoding="utf-8")
    assert cli.main(["enrich"]) == 0
    assert "1 concepts (" in capsys.readouterr().out
    assert [c.id for c in enrich.read_concepts(tmp_path / "enrich" / enrich.CONCEPTS)] == ["wb-sector-LT"]
    enrich.write_jsonl(
        tmp_path / "enrich" / enrich.PREDICTIONS, [{"concept": "wb-sector-LT", "label": "none"}]
    )
    assert cli.main(["enrich"]) == 0  # the same frame: written again, nothing changes
    capsys.readouterr()
    project["sectors"]["shares"][0]["name"] = "Renamed"  # type: ignore[index]
    enrich.write_jsonl(tmp_path / "tables" / "worldbank.jsonl", [{"project": project}])
    assert cli.main(["enrich"]) == 1
    assert "the links are frozen" in capsys.readouterr().err


# ------------------------------------------------------------------------------------ the committed data


def test_the_committed_links_are_the_rounds_consensus() -> None:
    """The published links, the keys and the reports in data/enrich follow from the committed rounds by the
    rules above, and the spot-check sample from the links: nothing in them was edited by hand."""
    folder = enrich.ENRICH_DIR
    items = enrich.read_concepts(folder / enrich.CONCEPTS)
    tgts = enrich.read_targets(folder / enrich.TARGETS)
    keys = []
    for split in (enrich.DEV, enrich.TEST):
        gold = enrich.gold_dir(split, folder)
        rounds = [enrich.read_jsonl(gold / r) for r in enrich.ROUNDS]
        assert {r["guide_version"] for r in rounds[0] + rounds[1]} == {enrich.GUIDE_VERSION}
        assert {r["labeller"] for r in rounds[0]} != {r["labeller"] for r in rounds[1]}
        key = enrich.key_from_rounds(rounds[0], rounds[1], [c for c in items if c.split == split], tgts)
        assert enrich.read_jsonl(gold / enrich.LABELS) == key
        report = json.loads((gold / enrich.REPORT).read_text(encoding="utf-8"))
        assert report["agreement"] == enrich.agreement(key, tgts)
        mine = {c.id for c in items if c.split == split}
        baseline = [p for p in enrich.read_jsonl(folder / enrich.PREDICTIONS) if p["concept"] in mine]
        assert report["category"] == json.loads(json.dumps(enrich.evaluate(baseline, key, tgts)["category"]))
        keys += key
    links = enrich.links_from_keys(keys, tgts)
    assert enrich.read_jsonl(folder / enrich.LINKS) == links
    assert len(links) == len(items)
    sample = enrich.spot_sample(links, {c.id: c for c in items}, tgts)
    assert enrich.read_jsonl(folder / enrich.SPOT_DIR / enrich.SPOT_SAMPLE) == sample
    summary = json.loads((folder / enrich.REPORT).read_text(encoding="utf-8"))
    assert summary["links_id"] == enrich.links_id(links) and summary["labelled"] == len(items)
    assert summary["usage"] == enrich.usage_coverage(items, links)
