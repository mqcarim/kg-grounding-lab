"""Organisation entity resolution: names, records, the cannot-link rule, clusters and the gold sample."""

from __future__ import annotations

import dataclasses
import json
import random
import sys
from pathlib import Path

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
    ],
)
def test_abbreviations(name: str, expected: list[str]) -> None:
    assert er.abbreviations(name) == expected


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
        er.record_id(source, name, ref, country), source, name, ref, country, roles, 1, ("A project",), None
    )


def test_a_domestic_public_body() -> None:
    assert record("Ministry of Energy").domestic
    assert not record("Ministry of Energy", roles=("cofinancier",)).domestic  # a donor ministry travels
    assert not record("Ministry of Energy", roles=("borrower", "lender")).domestic
    assert not record("Food and Agriculture Organization").domestic  # not a public-body name
    assert not record(None, ref="XM-1").domestic
    assert not dataclasses.replace(record("Ministry of Energy"), roles=()).domestic


@pytest.mark.parametrize(
    ("a", "b", "ok"),
    [
        (record("Ministry of Finance"), record("Ministry of Finance", country="UGA"), False),
        (record("Ministry of Finance"), record("Ministry of Finance"), True),
        (record("Ministry of Finance"), record("Ministry of Finance", country=er.MULTI), True),
        (record("Ministry of Finance"), record("Ministry of Finance", country=er.NONE), True),
        (
            record("Ministry of Finance"),
            record("Ministry of Finance", source="registry", country=er.ANY),
            True,
        ),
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
        (record("Kenya Power"), record("Kenya Power", country="UGA"), True),  # same name
        (record("Kenya Power"), record("Kenya Rail", country="UGA"), False),
        (record("Nordic Development Fund (NDF)"), record("NDF", country="UGA"), True),  # a shared short form
        (record(None, ref="XM-1"), record(None, ref="XM-1", country="UGA"), True),
        (record(None, ref="XM-1"), record(None, ref="XM-2", country="UGA"), False),
        (record(None), record(None), False),  # nothing to block on
    ],
)
def test_the_blocking_twin(a: er.NameRecord, b: er.NameRecord, expected: bool) -> None:
    assert er.blocked(a.features(), b.features()) is expected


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


# ------------------------------------------------------------------------------------------------ clusters


def pair(a: str, b: str, p: float, w: float = 0.0) -> er.ScoredPair:
    return er.ScoredPair(a, b, w, p)


def test_clusters_are_connected_components_at_the_threshold() -> None:
    found = er.clusters("abcde", [pair("a", "b", 0.99), pair("b", "c", 0.95), pair("d", "e", 0.94)], 0.95)
    assert found == {"a": "a", "b": "a", "c": "a", "d": "d", "e": "e"}


@given(st.lists(st.tuples(st.integers(0, 9), st.integers(0, 9), st.floats(0, 1)), max_size=30))
def test_clusters_do_not_depend_on_pair_order(edges: list[tuple[int, int, float]]) -> None:
    ids = [str(i) for i in range(10)]
    pairs = [pair(str(a), str(b), p) for a, b, p in edges]
    assert er.clusters(ids, pairs, 0.5) == er.clusters(ids, list(reversed(pairs)), 0.5)
    for p in pairs:
        if p.match_probability >= 0.5:
            assert er.clusters(ids, pairs, 0.5)[p.left] == er.clusters(ids, pairs, 0.5)[p.right]


# ------------------------------------------------------------------------------------------------ the sample


def _many() -> tuple[list[er.NameRecord], list[er.ScoredPair]]:
    recs = [record(f"Agency {i:03d} Water", country="KEN" if i % 2 else "UGA") for i in range(60)]
    ids = sorted(r.record_id for r in recs)
    pairs = [
        er.ScoredPair(ids[i], ids[j], w, 0.5)
        for (i, j), w in zip(
            [(i, j) for i in range(30) for j in range(i + 1, 30)][:200],
            [(-8.0, -2.0, 3.0, 7.0, 12.0)[k % 5] for k in range(200)],
            strict=True,
        )
    ]
    return recs, pairs


def test_the_sample_is_stratified_and_reproducible() -> None:
    recs, pairs = _many()
    first = er.sample_candidates(recs, pairs, per_stratum=10, outside=5)
    assert first == er.sample_candidates(recs, pairs, per_stratum=10, outside=5)
    by = {c.stratum: c for c in first}
    assert set(by) == {"w-inf..-5", "w-5..0", "w0..5", "w5..10", "w10..inf", "outside-blocking"}
    assert sum(c.stratum == "w5..10" for c in first) == 10
    assert by["w5..10"].stratum_size == 40 and by["w5..10"].inclusion_probability == 0.25
    outside = [c for c in first if c.stratum == "outside-blocking"]
    assert len(outside) == 5 and all(c.match_weight is None for c in outside)
    scored = {(p.left, p.right) for p in pairs}
    assert not any((c.left, c.right) in scored for c in outside)
    assert len({c.pair_id for c in first}) == len(first)


def test_a_small_stratum_is_taken_whole() -> None:
    recs, pairs = _many()
    few = er.sample_candidates(recs, pairs[:3], per_stratum=10, outside=0)
    assert len(few) == 3 and all(c.inclusion_probability == 1 for c in few)


def test_the_labeller_never_sees_a_score() -> None:
    recs, pairs = _many()
    rows = er.labelling_file(er.sample_candidates(recs, pairs, per_stratum=4, outside=2), recs)
    text = json.dumps(rows)
    for word in ("weight", "probability", "stratum", "record_id"):
        assert word not in text
    assert set(rows[0]) == {"pair_id", "a", "b"}
    assert set(rows[0]["a"]) == {"name", "ref", "publisher", "country", "roles", "mentions", "projects"}


def test_cannot_linked_pairs_can_be_drawn_from_outside_blocking() -> None:
    a, b = record("Ministry of Finance"), record("Ministry of Finance", country="UGA")
    cands = er.sample_candidates([a, b], [], per_stratum=5, outside=5)
    assert [(c.stratum, {c.left, c.right}) for c in cands] == [
        ("outside-blocking", {a.record_id, b.record_id})
    ]


# ------------------------------------------------------------------------------------------------ the run


def fake_trainer(records: object, model_path: Path) -> list[er.ScoredPair]:
    model_path.write_text("{}", encoding="utf-8")
    ids = sorted(r.record_id for r in records)  # type: ignore[attr-defined]
    return [er.ScoredPair(ids[0], ids[1], 9.0, 0.99)]


def test_a_run_writes_its_files_and_freezes_the_sample(store: ox.Store, tmp_path: Path) -> None:
    reg = organisations.load_registry()
    summary = er.run(store, reg, tmp_path, sample="new", trainer=fake_trainer)
    assert summary["records"] == 4 + len(er.registry_records(reg))
    assert summary["clusters"] == summary["records"] - 1
    assert summary["candidates"] >= 1
    for name in ("records.jsonl", "pairs.jsonl", "clusters.jsonl", "model.json", "summary.json"):
        assert (tmp_path / name).is_file()
    candidates = (tmp_path / "gold" / er.CANDIDATES).read_bytes()
    with pytest.raises(er.FrozenSampleError, match="frozen"):
        er.run(store, reg, tmp_path, sample="new", trainer=fake_trainer)
    er.run(store, reg, tmp_path, trainer=fake_trainer)  # retraining leaves the sample alone
    assert (tmp_path / "gold" / er.CANDIDATES).read_bytes() == candidates
    er.run(store, reg, tmp_path, sample="again", trainer=fake_trainer)
    (tmp_path / "gold" / er.LABELS).write_text("{}\n", encoding="utf-8")
    with pytest.raises(er.FrozenSampleError, match="never redrawn"):
        er.run(store, reg, tmp_path, sample="again", trainer=fake_trainer)


def test_the_saved_model_is_made_byte_stable(tmp_path: Path) -> None:
    path = tmp_path / "model.json"
    path.write_text(
        json.dumps({"linker_uid": "x1", "m": [0.1 + 0.2, {"u": 1 / 3}], "n": 2}), encoding="utf-8"
    )
    er.stabilise_model(path)
    assert json.loads(path.read_text(encoding="utf-8")) == {"m": [0.3, {"u": 0.333333333333}], "n": 2}


def test_jsonl_round_trip(tmp_path: Path) -> None:
    rows = [er.as_row(record("Kenya Power")), {"x": "é"}]
    er.write_jsonl(tmp_path / "a" / "r.jsonl", rows)
    assert er.read_jsonl(tmp_path / "a" / "r.jsonl") == rows


def _synthetic_records() -> list[er.NameRecord]:
    """40 organisations, each written two or three ways, in one or two countries, plus 40 singletons.

    Every comparison level must occur in the data, or EM drives its m probability to zero (Splink then
    refuses the model): some organisations carry an IATI reference, as in the real data.
    """
    rng = random.Random(7)
    words = ["Water", "Power", "Rural", "Roads", "Health", "Energy", "Urban", "Coastal", "Northern", "Grid"]
    kinds = ["Authority", "Company", "Board", "Agency", "Development Fund", "Corporation"]
    out: list[er.NameRecord] = []
    for i in range(40):
        base = f"{rng.choice(words)} {rng.choice(words)} {rng.choice(kinds)} {i}"
        short = "".join(w[0] for w in base.split()[:3]).upper()
        variants = [base, f"{base} ({short})", base.upper().replace("COMPANY", "CO.")][: rng.randint(2, 3)]
        ref = f"XI-{i}" if i % 3 == 0 else None  # IATI publishers give a reference to some organisations
        for v in variants:
            for c in rng.sample(["KEN", "UGA", "TZA"], rng.randint(1, 2)):
                role = rng.choice(["implementing", "cofinancier"])
                out.append(record(v, country=c, roles=(role,), ref=ref if rng.random() < 0.7 else None))
    out += [record(f"{w} Cooperative Society {i}", country="ETH") for i, w in enumerate(words * 4)]
    out += [record("Ministry of Energy", country=c) for c in ("KEN", "UGA")]
    return list({r.record_id: r for r in out}.values())


def test_splink_trains_and_scores(tmp_path: Path) -> None:
    pytest.importorskip("splink")
    recs = _synthetic_records()
    pairs = er.train(recs, tmp_path / "model.json")
    assert pairs and all(p.left < p.right for p in pairs)
    by = {r.record_id: r for r in recs}
    assert not any(by[p.left].name == by[p.right].name == "Ministry of Energy" for p in pairs)  # cannot-link
    same = [p.match_probability for p in pairs if by[p.left].name == by[p.right].name]
    other = [p.match_probability for p in pairs if by[p.left].name != by[p.right].name]
    assert sum(same) / len(same) > sum(other) / len(other)  # the same name scores higher on average
    assert "linker_uid" not in (tmp_path / "model.json").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------------------------ CLI


def test_cli_er(
    store: ox.Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(pipeline, "STORE_DIR", tmp_path / "none")
    assert cli.main(["er"]) == 2
    assert "kglab all --offline" in capsys.readouterr().err

    (tmp_path / "store").mkdir()
    monkeypatch.setattr(pipeline, "STORE_DIR", tmp_path / "store")
    monkeypatch.setattr(serve, "open_read_only", lambda _d: store)
    monkeypatch.setattr(er, "ER_DIR", tmp_path / "er")
    monkeypatch.setattr(er, "train", fake_trainer)
    assert cli.main(["er", "--sample"]) == 0
    assert "candidates: " in capsys.readouterr().out
    assert cli.main(["er", "--sample"]) == 1
    assert "frozen" in capsys.readouterr().err
    assert cli.main(["er", "--resample"]) == 0

    monkeypatch.setitem(sys.modules, "splink", None)
    assert cli.main(["er"]) == 2
    assert "uv sync --group er" in capsys.readouterr().err
