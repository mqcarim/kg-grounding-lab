"""The dev-country draw of D-022 (resolution F2): each rule on a small scope, then the committed draw."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from kglab import cli, feasibility, tables
from kglab.config import Region, load_scope
from kglab.feasibility import countries as fc
from kglab.feasibility.draw import digest, ordered
from tests.test_build import tables as synthetic_tables

# A scope of two regions of two countries: four combinations, A1-B1, A1-B2, A2-B1, A2-B2.
SCOPE = dataclasses.replace(
    load_scope(),
    regions=(Region("a", "A", ("A1", "A2"), ()), Region("b", "B", ("B1", "B2"), ())),
)


def _records(**by_combo: int) -> dict[str, frozenset[str]]:
    """Records named by country sets: ``A1_B1=3`` gives three records naming A1 and B1."""
    out: dict[str, frozenset[str]] = {}
    for combo, n in by_combo.items():
        for i in range(n):
            out[f"{combo}-{i}"] = frozenset(combo.split("_"))
    return out


def _by_name(combos: list[fc.Combination]) -> dict[str, fc.Combination]:
    return {c.name: c for c in combos}


ALL_CLUSTERS = {"A1": 1, "A2": 1, "B1": 1, "B2": 1}


# --------------------------------------------------------------------------------------------- the device


def test_the_digest_is_sha256_of_seed_purpose_and_id() -> None:
    # printf '%s' '20261216|dev-countries|RW-PK-KZ' | sha256sum
    assert digest("dev-countries", "RW-PK-KZ").startswith("0b037c9bffc33c87")


def test_ordered_sorts_by_digest_not_by_id() -> None:
    ids = [f"x{i}" for i in range(20)]
    drawn = ordered("p", ids, str)
    assert sorted(drawn) == sorted(ids)
    assert drawn == sorted(ids, key=lambda i: digest("p", i))
    assert drawn != sorted(ids)


# ------------------------------------------------------------------------------------------------ rules


def test_rule_1_bounds_are_inclusive_at_15_and_25_percent() -> None:
    # 20 records. Inside A1-B1: A1 and B1 alone, 5 (25%). Inside A2-B2: 5 (25%). Inside A1-B2: A1 alone and
    # A1_B2, 9 (45%). Inside A2-B1: B1 alone and A2_B1, 6 (30%).
    records = _records(A1=3, A2_B2=5, A1_B2=6, B1=2, A2_B1=4)
    got = _by_name(fc.combinations(SCOPE, records, [], ALL_CLUSTERS))
    assert got["A1-B1"].wholly_inside == 3 + 2  # A1 alone and B1 alone are inside A1-B1
    assert got["A2-B2"].wholly_inside == 5
    assert "1" not in got["A2-B2"].failed  # 25% exactly
    assert "1" in got["A1-B2"].failed  # 3 + 6 = 45%
    assert got["A2-B1"].wholly_inside == 2 + 4  # 30%
    assert "1" in got["A2-B1"].failed


def test_rule_1_lower_bound() -> None:
    records = _records(A1=3, B2=17)  # A1-B1 holds 3 of 20 (15%); A2-B1 holds none
    got = _by_name(fc.combinations(SCOPE, records, [], ALL_CLUSTERS))
    assert "1" not in got["A1-B1"].failed
    assert "1" in got["A2-B1"].failed


def test_a_record_with_no_study_country_is_inside_no_combination() -> None:
    records = {"none": frozenset(), **_records(A1=1)}
    got = _by_name(fc.combinations(SCOPE, records, [], ALL_CLUSTERS))
    assert got["A1-B1"].wholly_inside == 1


def test_rule_2_allows_a_quarter_of_the_operations_and_no_more() -> None:
    records = _records(A1_B1=1, A2_B2=1, A1_B2=1, A2_B1=1)
    ops = [frozenset({"A1"}), frozenset({"B1"}), frozenset({"A2"}), frozenset({"B2", "A2"})] + [
        frozenset({"X"})
    ] * 4
    got = _by_name(fc.combinations(SCOPE, records, ops, ALL_CLUSTERS))
    assert got["A1-B1"].operations_touching == 2  # 2 of 8 = 25%
    assert "2" not in got["A1-B1"].failed
    assert got["A2-B2"].operations_touching == 2  # one operation touching both counts once
    assert got["A2-B1"].operations_touching == 3  # 37.5%
    assert "2" in got["A2-B1"].failed


def test_rule_3_needs_a_multi_source_cluster_in_every_country() -> None:
    records = _records(A1_B1=1, A2_B2=1, A1_B2=1, A2_B1=1)
    got = _by_name(fc.combinations(SCOPE, records, [], {"A1": 2, "B1": 1, "A2": 1}))
    assert got["A1-B1"].failed == ()
    assert got["A1-B2"].failed == ("3",)
    assert got["A1-B2"].multi_source_clusters == {"A1": 2, "B2": 0}


def test_the_dev_combination_is_the_qualifying_one_with_the_smallest_digest() -> None:
    records = _records(A1_B1=1, A2_B2=1, A1_B2=1, A2_B1=1)
    combos = fc.combinations(SCOPE, records, [], ALL_CLUSTERS)
    assert all(c.qualifies for c in combos)
    expected = min(combos, key=lambda c: digest("dev-countries", c.name))
    assert fc.dev_combination(combos) == expected
    failing = [dataclasses.replace(c, failed=("1",)) if c == expected else c for c in combos]
    assert fc.dev_combination(failing) != expected  # never a combination that fails a rule


def test_no_qualifying_combination_is_an_error() -> None:
    combos = fc.combinations(SCOPE, _records(A1_B1=1), [], {})
    with pytest.raises(ValueError, match="no combination"):
        fc.dev_combination(combos)


def test_combinations_take_one_country_per_region_in_region_order() -> None:
    names = [c.name for c in fc.combinations(SCOPE, _records(A1=1), [], ALL_CLUSTERS)]
    assert names == ["A1-B1", "A1-B2", "A2-B1", "A2-B2"]


# ------------------------------------------------------------------------------------------ the inputs


def test_operations_are_connected_components_with_their_units_countries() -> None:
    units = {"u1": frozenset({"A1"}), "u2": frozenset({"B1"}), "u3": frozenset(), "u4": frozenset({"A2"})}
    ops = fc.operations([("u1", "u2"), ("u2", "u3"), ("u4", "u4")], units)
    assert ops == [frozenset({"A1", "B1"}), frozenset({"A2"})]


def test_multi_source_clusters_are_single_country_with_several_sources() -> None:
    records = [
        {"record_id": "r1", "country": "AAA", "source": "world-bank"},
        {"record_id": "r2", "country": "AAA", "source": "adb"},  # c1: one country, two sources
        {"record_id": "r3", "country": "AAA", "source": "adb"},
        {"record_id": "r4", "country": "AAA", "source": "adb"},  # c2: one source
        {"record_id": "r5", "country": "AAA", "source": "adb"},
        {"record_id": "r6", "country": "BBB", "source": "gcf"},  # c3: two countries
        {"record_id": "r7", "country": "multi", "source": "adb"},
        {"record_id": "r8", "country": "multi", "source": "gcf"},  # c4: no study country
    ]
    clusters = {
        "r1": "c1",
        "r2": "c1",
        "r3": "c2",
        "r4": "c2",
        "r5": "c3",
        "r6": "c3",
        "r7": "c4",
        "r8": "c4",
    }
    got = fc.multi_source_clusters(records, clusters, {"AAA": "A1", "BBB": "B1"})
    assert dict(got) == {"A1": 1}


def test_record_countries_are_the_study_countries_each_record_names() -> None:
    base = synthetic_tables()
    first = base.worldbank[0]
    named = dataclasses.replace(
        first.project, countries=(*first.project.countries, "SO")
    )  # Somalia: not studied
    t = dataclasses.replace(base, worldbank=(dataclasses.replace(first, project=named), *base.worldbank[1:]))
    got = fc.record_countries(t, load_scope())
    assert got[f"wb-{first.project.id}"] == frozenset(first.project.countries)
    assert len(got) == len(t.worldbank) + len(t.iati)
    assert all(c <= set(load_scope().countries) for c in got.values())
    assert all(k.startswith(("wb-", "iati-")) for k in got)


# ------------------------------------------------------------------------------------------ the command


def test_cli_writes_and_checks_the_draw(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(feasibility, "FEASIBILITY_DIR", tmp_path / "v1")
    assert cli.main(["feasibility", "--check"]) == 1
    assert "FAIL" in capsys.readouterr().out
    assert cli.main(["feasibility", "--write"]) == 0
    out = capsys.readouterr().out
    assert "dev countries RW-PK-KZ" in out
    assert out.count("qualifies  ") == 45
    assert cli.main(["feasibility", "--check"]) == 0
    (tmp_path / "v1" / fc.OUTPUT).write_text("{}\n", encoding="utf-8")
    assert cli.main(["feasibility", "--check"]) == 1


def test_cli_needs_the_tables_and_the_inputs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(fc, "default_inputs", lambda: fc.Inputs(*(tmp_path / n for n in "abcd")))
    assert cli.main(["feasibility", "--write"]) == 2
    assert "must be committed" in capsys.readouterr().err

    def missing() -> tables.Tables:
        raise FileNotFoundError("data/normalised/tables.json")

    monkeypatch.setattr(tables, "read_tables", missing)
    assert cli.main(["feasibility", "--write"]) == 2
    assert "kglab normalise" in capsys.readouterr().err


# ------------------------------------------------------------------------------------- the committed draw


def test_the_committed_draw_is_the_councils() -> None:
    """D-022: 45 of 80 qualify; all 20 with Uzbekistan fail rule 2; dev is the smallest digest of the 45."""
    got = json.loads((feasibility.FEASIBILITY_DIR / fc.OUTPUT).read_text(encoding="utf-8"))
    assert got["records"] == 1404
    assert got["accepted_census_operations"] == 17
    assert len(got["combinations"]) == 80
    assert got["qualifying"] == 45
    assert all("2" in c["fails"] for c in got["combinations"] if "UZ" in c["countries"])
    assert got["failing_by_rule"]["3"] == 0
    shares = [c["wholly_inside"] / got["records"] for c in got["combinations"]]
    assert round(min(shares), 3) == 0.168
    assert round(max(shares), 3) == 0.291
    by_name = {c["countries"]: c for c in got["combinations"]}
    assert by_name["RW-NP-KZ"]["wholly_inside"] == 236  # the chair's own counts
    assert by_name["RW-LK-KZ"]["wholly_inside"] == 243
    qualifying = [c for c in got["combinations"] if not c["fails"]]
    assert got["dev"] == min(qualifying, key=lambda c: c["sha256"])["countries"]
    assert got["dev_countries"] == got["dev"].split("-")
    assert sorted(got["dev_countries"] + got["test_countries"]) == sorted(load_scope().countries)
    assert set(got["inputs"]) >= {"data/census/labels.jsonl", "data/er/clusters.jsonl", "tables_scope_sha256"}


def test_the_committed_draw_reproduces(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["feasibility", "--check"]) == 0
    assert "45 of 80 combinations qualify" in capsys.readouterr().out
