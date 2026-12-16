"""The census draw of D-018: units, the three tiers, the block, the audit sample and what raters see."""

from __future__ import annotations

import dataclasses
import json
from datetime import date
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest

from kglab import build, census, cli, organisations, tables
from kglab.config import load_scope
from kglab.namespaces import PROJECT

DAY = date(2015, 6, 1)


def unit(uid: str, **kw: object) -> census.Unit:
    publisher = uid.split(":", maxsplit=1)[0]
    base = census.Unit(
        id=uid,
        publisher=publisher,
        records=(uid,),
        countries=frozenset({"KE"}),
        day=DAY,
        dated_by="approval",
        words=frozenset(),
        identifiers=frozenset({uid.split(":")[1]}),
        text="",
        named_publishers=frozenset(),
    )
    return dataclasses.replace(base, **kw)  # type: ignore[arg-type]


def tiers(a: census.Unit, b: census.Unit) -> tuple[list[str], bool]:
    """The tiers that find a pair and whether it is in the block; a pair never visited has neither."""
    rows = list(census._pairs((a, b)))
    if not rows:
        return [], False
    ((_, _, found, block),) = rows
    return found, block


# ------------------------------------------------------------------------------------------------- the rules


@pytest.mark.parametrize(
    ("title", "words"),
    [
        ("Second Rural Roads Project II", {"second", "rural", "roads"}),
        ("Additional Financing for the Power Sector Development Program", {"power"}),
        (
            "Kenya: Lake Victoria Water & Sanitation (LVWATSAN) Phase III",
            {"kenya", "lake", "victoria", "water", "sanitation", "lvwatsan"},
        ),
        (None, set()),
    ],
)
def test_title_words_drop_the_frozen_stop_list_and_short_words(title: str | None, words: set[str]) -> None:
    assert census.title_words(title) == words


def test_units_of_one_publisher_are_never_paired() -> None:
    a, b = unit("afdb:A-1", words=frozenset({"power"})), unit("afdb:A-2", words=frozenset({"power"}))
    assert list(census._pairs((a, b))) == []


@pytest.mark.parametrize(
    ("days", "inside"),
    [(census.WINDOW_DAYS, True), (census.WINDOW_DAYS + 1, False), (-census.WINDOW_DAYS, True)],
)
def test_the_block_is_three_years_either_side(days: int, inside: bool) -> None:
    a = unit("afdb:A-1", words=frozenset({"power"}))
    b = unit("worldbank:P000001", words=frozenset({"power"}), day=date.fromordinal(DAY.toordinal() + days))
    assert tiers(a, b) == (([census.SIMILAR], True) if inside else ([], False))


def test_the_block_needs_a_shared_study_country_and_takes_an_undated_unit_by_country() -> None:
    a = unit("afdb:A-1", words=frozenset({"power"}))
    assert tiers(a, unit("worldbank:P000001", words=frozenset({"power"}), countries=frozenset({"UG"}))) == (
        [],
        False,
    )
    assert tiers(a, unit("worldbank:P000001", words=frozenset({"power"}), day=None)) == (
        [census.SIMILAR],
        True,
    )


def test_a_cited_pair_in_two_countries_is_outside_the_block_even_in_the_same_year() -> None:
    a = unit("afdb:A-1", words=frozenset({"power"}), text="see P000001")
    b = unit("worldbank:P000001", words=frozenset({"power"}), countries=frozenset({"UG"}))
    assert tiers(a, b) == ([census.EXACT], False)


def test_a_pair_in_the_block_without_a_shared_word_or_evidence_has_no_tier() -> None:
    assert tiers(unit("afdb:A-1", words=frozenset({"power"})), unit("worldbank:P000001")) == ([], True)


def test_co_financing_evidence_names_the_other_publisher_inside_the_block_only() -> None:
    wb = unit("worldbank:P000001", named_publishers=frozenset({"afdb"}))
    assert tiers(unit("afdb:A-1"), wb) == ([census.EVIDENCE], True)
    assert tiers(unit("adb:1234-01"), wb) == ([], True)  # names the AfDB, not ADB
    far = dataclasses.replace(wb, day=date(2030, 1, 1))
    assert tiers(unit("afdb:A-1"), far) == ([], False)


def test_an_exact_reference_needs_no_block_and_a_project_number_must_stand_alone() -> None:
    far = {"countries": frozenset({"UZ"}), "day": date(1990, 1, 1)}
    wb = unit("worldbank:P123456", **far)
    assert tiers(unit("adb:9999-01", text="cofinanced with IDA (P123456)"), wb) == ([census.EXACT], False)
    assert tiers(unit("adb:9999-01", text="ref P1234567"), wb) == ([], False)
    act = unit("afdb:46002-P-KE-0001")
    assert tiers(act, unit("worldbank:P000001", text="see 46002-P-KE-0001", **far)) == ([census.EXACT], False)


def test_the_citation_index_finds_every_pair_the_rule_finds() -> None:
    us = (
        unit("adb:1234-001", text="x 46002-P-KE-0001 y"),
        unit("afdb:46002-P-KE-0001", text="P000001 and P0000012"),
        unit("ebrd:EBRD-12345", text="", countries=frozenset({"UZ"})),
        unit("worldbank:P000001", text="EBRD-12345"),
    )
    brute = {
        (i, j)
        for (i, a), (j, b) in combinations(enumerate(us), 2)
        if census._cites(a, b) or census._cites(b, a)
    }
    assert brute == {(0, 1), (1, 3), (2, 3)}
    assert brute <= census._citations(us)


# ------------------------------------------------------------------------------------------- the real draw


@pytest.fixture(scope="module")
def real() -> tuple[tables.Tables, census.Draw]:
    tabs = tables.read_tables()
    return tabs, census.draw(tabs, organisations.load_registry(), load_scope())


def test_the_units_are_the_records_with_adb_grouped_by_project(
    real: tuple[tables.Tables, census.Draw],
) -> None:
    tabs, result = real
    assert result.counts["units"] == {"adb": 388, "afdb": 158, "ebrd": 134, "gcf": 40, "worldbank": 515}
    assert result.counts["records"] == len(tabs.worldbank) + len(tabs.iati)
    builder = {str(build.wb_project(r.project.id)) for r in tabs.worldbank}
    builder |= {str(build.iati_project(r.activity.identifier)) for r in tabs.iati}
    named = {str(PROJECT[r]) for u in result.units for r in u.records}
    assert named == builder  # each unit names its records as the builder does


def test_candidates_and_audit_are_disjoint_and_the_audit_is_in_the_block_with_no_tier(
    real: tuple[tables.Tables, census.Draw],
) -> None:
    _, result = real
    by_id = {u.id: u for u in result.units}
    cand = {r["pair"] for r in result.candidates}
    assert len(cand) == len(result.candidates) == result.counts["candidates"]
    assert all(r["tiers"] for r in result.candidates)
    assert len(result.audit) == census.AUDIT
    for row in result.audit:
        a, b = by_id[str(row["left"])], by_id[str(row["right"])]
        assert row["pair"] not in cand
        assert tiers(a, b) == ([], True)
    for row in result.candidates:
        assert by_id[str(row["left"])].publisher != by_id[str(row["right"])].publisher
        assert str(row["left"]) < str(row["right"])


def test_each_rated_pair_is_shown_once_blind_to_tier_and_draw(
    real: tuple[tables.Tables, census.Draw],
) -> None:
    tabs, result = real
    groups = census.batches(result, census.describe(tabs))
    items = [i for g in groups for i in g]
    assert all(len(g) <= census.BATCH for g in groups)
    assert sorted(i["item"] for i in items) == sorted(r["pair"] for r in [*result.candidates, *result.audit])
    assert {k for i in items for k in i} == {"item", "record_a", "record_b"}
    shown_keys = {k for i in items for side in ("record_a", "record_b") for k in i[side]}
    assert shown_keys == {
        *("source", "project", "title", "countries", "approved", "closing", "status", "sectors"),
        *("World Bank commitment", "financing plan", "borrower", "implementing agency", "description"),
        *("operations", "organisations"),
    }  # nothing of the draw: no tier, no overlap count, no date gap
    first = {str(r["pair"]): str(r["left"]) for r in [*result.candidates, *result.audit]}
    shown = census.describe(tabs)
    swapped = sum(i["record_a"] != shown[first[str(i["item"])]] for i in items)
    assert 0.4 < swapped / len(items) < 0.6


def test_raters_see_open_tier_text_cut_to_length(real: tuple[tables.Tables, census.Draw]) -> None:
    shown = census.describe(real[0])
    lengths = [len(str(d["description"])) for d in shown.values() if d["description"]]
    assert max(lengths) == census.DESCRIPTION_CHARS


def test_the_committed_draw_is_the_code_s(real: tuple[tables.Tables, census.Draw]) -> None:
    tabs, result = real
    assert census.differences(census.rendered(result, census.describe(tabs))) == []


# ------------------------------------------------------------------------------------------------- the CLI


@pytest.fixture
def census_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, real: tuple[tables.Tables, census.Draw]
) -> Path:
    monkeypatch.setattr(census, "CENSUS_DIR", tmp_path)
    for fn in ("rated", "write_all", "differences"):
        original = getattr(census, fn)
        monkeypatch.setattr(census, fn, lambda *a, _f=original, **k: _f(*a, directory=tmp_path, **k))
    monkeypatch.setattr(census, "draw", lambda *_a: real[1])
    return tmp_path


def test_cli_draws_checks_and_freezes_once_rated(
    census_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["census", "--check"]) == 1
    assert "differs: data/census/candidates.jsonl" in capsys.readouterr().err
    assert cli.main(["census", "--draw"]) == 0
    assert cli.main(["census", "--check"]) == 0
    (census_dir / "batches" / "batch-99.jsonl").write_text("", encoding="utf-8")
    assert cli.main(["census", "--check"]) == 1
    assert "batch-99.jsonl" in capsys.readouterr().err
    write_round(census_dir / "rounds" / "round-1", answer("c-0"))  # one answer freezes the draw
    assert cli.main(["census", "--draw"]) == 1
    assert "frozen" in capsys.readouterr().err
    assert (census_dir / "batches" / "batch-99.jsonl").exists()  # a frozen draw writes nothing


# ------------------------------------------------------------------------------------------------- the key


def answer(item: str, label: str = "same", confidence: object = 4, reason: str = "Same line.") -> str:
    return json.dumps({"item": item, "label": label, "confidence": confidence, "reason": reason})


def write_round(folder: Path, *lines: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "batch-01.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return folder


def test_a_round_rates_each_shown_item_once(tmp_path: Path) -> None:
    got = census.read_round(write_round(tmp_path / "r", answer("a"), answer("b", "different", 2)), ["a", "b"])
    assert got == {
        "a": {"label": "same", "confidence": 4, "reason": "Same line."},
        "b": {"label": "different", "confidence": 2, "reason": "Same line."},
    }


@pytest.mark.parametrize(
    ("lines", "match"),
    [
        ((answer("a"),), "1 shown item"),
        ((answer("a"), answer("b"), answer("c")), "1 rated that were not shown"),
        ((answer("a"), answer("a"), answer("b")), "rated twice"),
        ((answer("a", "maybe"), answer("b")), "label 'maybe'"),
        ((answer("a", confidence=0), answer("b")), "confidence 0"),
        ((answer("a", confidence=6), answer("b")), "confidence 6"),
        ((answer("a", confidence="4"), answer("b")), "confidence '4'"),
        ((answer("a", reason=" "), answer("b")), "no reason"),
    ],
)
def test_a_round_that_breaks_the_rules_is_refused(tmp_path: Path, lines: tuple[str, ...], match: str) -> None:
    with pytest.raises(census.RatingError, match=match):
        census.read_round(write_round(tmp_path / "r", *lines), ["a", "b"])


def test_a_round_with_no_answers_is_refused(tmp_path: Path) -> None:
    with pytest.raises(census.RatingError, match="no answers"):
        census.read_round(tmp_path, ["a"])


@pytest.mark.parametrize(
    ("first", "second", "decided"),
    [
        ("same", "same", "accepted"),
        ("different", "different", "rejected"),
        ("same", "different", "review"),
        ("different", "same", "review"),
        ("unsure", "unsure", "review"),
        ("same", "unsure", "review"),
    ],
)
def test_the_key(first: str, second: str, decided: str) -> None:
    assert census.decision(first, second) == decided


def test_the_near_misses_are_the_rejected_candidates_with_most_shared_words() -> None:
    cands = [
        {
            "pair": f"c-{i:02d}",
            "left": "adb:1",
            "right": f"worldbank:P{i}",
            "tiers": [census.SIMILAR],
            "shared_words": i % 7,
        }
        for i in range(60)
    ]
    audit = [{"pair": "c-audit", "left": "gcf:1", "right": "worldbank:P0", "tiers": [], "shared_words": 0}]
    decisions = [
        {"pair": r["pair"], "round_1": "different", "round_2": "different", "decision": "rejected"}
        for r in [*cands, *audit]
    ]
    decisions[0] = {"pair": "c-00", "round_1": "same", "round_2": "same", "decision": "accepted"}
    out = census.summarise(cands, audit, decisions)
    assert out["candidates"] == {"accepted": 1, "rejected": 59}
    assert out["audit"] == {"rejected": 1}
    near = out["near_misses"]
    assert len(near) == census.NEAR_MISSES and "c-00" not in near and "c-audit" not in near
    words = {str(r["pair"]): int(str(r["shared_words"])) for r in cands}
    assert sorted((words[p] for p in near), reverse=True) == [words[p] for p in near]
    assert min(words[p] for p in near) >= max(words[p] for p in set(words) - set(near) - {"c-00"})


def test_summary_reports_publishers_operations_and_the_miss_bound() -> None:
    def row(pair: str, left: str, right: str) -> dict[str, Any]:
        return {"pair": pair, "left": left, "right": right, "tiers": [census.SIMILAR], "shared_words": 1}

    cands = [
        row("c-1", "adb:1-001", "worldbank:P1"),
        row("c-2", "ebrd:E1", "adb:1-001"),  # joins c-1: one operation of three units
        row("c-3", "afdb:A1", "worldbank:P2"),
        row("c-4", "adb:2-001", "worldbank:P3"),
    ]
    audit = [row(f"c-a{i}", "gcf:G1", f"worldbank:P{9 + i}") for i in range(300)]
    said = {"c-1": "accepted", "c-2": "accepted", "c-3": "accepted", "c-4": "review"}
    decisions = [
        {"pair": r["pair"], "round_1": "x", "round_2": "x", "decision": said.get(r["pair"], "rejected")}
        for r in [*cands, *audit]
    ]
    out = census.summarise(cands, audit, decisions, audit_pool=7198)
    assert out["candidates_by_publishers"] == {
        "adb-ebrd": {"accepted": 1},
        "adb-worldbank": {"accepted": 1, "review": 1},
        "afdb-worldbank": {"accepted": 1},
    }
    assert out["operations_accepted"] == {
        "pairs": 3,
        "units": 5,
        "operations": 2,
        "by_size": {"2": 1, "3": 1},
    }
    bound = out["audit_miss_bound95"]
    assert bound["accepted"] == 0 and bound["drawn"] == 300
    assert bound["matches_missed_at_most"] == pytest.approx(7198 * (1 - 0.05 ** (1 / 300)), abs=0.1)
    assert "audit_miss_bound95" not in census.summarise(cands, audit, decisions)


@pytest.mark.parametrize(("found", "drawn", "bound"), [(0, 300, 0.009937), (1, 10, 0.3942), (5, 5, 1.0)])
def test_the_exact_upper_bound(found: int, drawn: int, bound: float) -> None:
    assert census.upper95(found, drawn) == pytest.approx(bound, abs=5e-4)


def test_cli_key_writes_labels_and_summary(census_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["census", "--key"]) == 2  # nothing drawn yet
    assert "run `kglab census --draw` first" in capsys.readouterr().err
    assert cli.main(["census", "--draw"]) == 0
    shown = [
        json.loads(line)["pair"]
        for name in ("candidates.jsonl", "audit.jsonl")
        for line in (census_dir / name).read_text(encoding="utf-8").splitlines()
    ]
    write_round(census_dir / "rounds" / "round-1", *(answer(p, "different") for p in shown))
    assert cli.main(["census", "--key"]) == 1  # round 2 missing
    assert "no answers" in capsys.readouterr().err
    write_round(census_dir / "rounds" / "round-2", *(answer(p, "different") for p in shown[:-1]))
    assert cli.main(["census", "--key"]) == 1
    write_round(census_dir / "rounds" / "round-2", *(answer(p, "different") for p in shown))
    assert cli.main(["census", "--key"]) == 0
    labels = (census_dir / "labels.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(labels) == len(shown)
    summary = json.loads((census_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["audit"] == {"rejected": census.AUDIT}
    assert len(summary["near_misses"]) == census.NEAR_MISSES


def test_each_batch_is_read_as_sheets_that_hold_every_item_once_in_order(
    real: tuple[tables.Tables, census.Draw],
) -> None:
    tabs, result = real
    files = census.rendered(result, census.describe(tabs))
    for name, text in files.items():
        if not name.startswith("batches/"):
            continue
        ids = [json.loads(line)["item"] for line in text.splitlines()]
        stem = name.removeprefix("batches/").removesuffix(".jsonl")
        sheets = sorted(n for n in files if n.startswith(f"sheets/{stem}-part-"))
        assert len(sheets) == -(-len(ids) // census.SHEET)
        pages = [json.loads(files[s]) for s in sheets]
        assert [i["item"] for page in pages for i in page["answer_each_item_by_its_id"]] == ids
        assert [i["n"] for page in pages for i in page["answer_each_item_by_its_id"]] == list(
            range(1, len(ids) + 1)
        )
        assert all(page["items"] <= census.SHEET for page in pages)
        assert max(len(line) for s in sheets for line in files[s].splitlines()) < 1_000  # readable lines
