"""The recall addendum of D-019: who is drawn, with what chance, and what raters see."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from kglab import cli, er
from kglab.er import addendum
from kglab.er.sample import UNSCORED_CANNOT_LINK, UNSCORED_OTHER, frame, pair_id

Loaded = tuple[Any, Any, dict[str, str], frozenset[str], frozenset[str]]

# ------------------------------------------------------------------------------------------------- the rules


@pytest.mark.parametrize(
    ("jaccard", "name"),
    [
        (0.0, "j<0.2"),
        (0.1999, "j<0.2"),
        (0.2, "j0.2..0.4"),
        (0.3999, "j0.2..0.4"),
        (0.4, "j>=0.4"),
        (1.0, "j>=0.4"),
    ],
)
def test_bands_are_half_open_and_cover_zero_to_one(jaccard: float, name: str) -> None:
    assert addendum.band(jaccard) == name


def feats(country: str | None, words: list[str]) -> dict[str, Any]:
    return {"country_key": country, "frame_tokens": words}


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        (feats("KE", ["water"]), feats("KE", ["water"]), "same-country/j>=0.4"),
        (feats("KE", ["water"]), feats("UG", ["water"]), "other-country/j>=0.4"),
        (feats(None, ["water"]), feats(None, ["water"]), "other-country/j>=0.4"),  # unknown is no evidence
        (feats("KE", ["a", "b", "c"]), feats("KE", ["a", "d", "e", "f"]), "same-country/j<0.2"),  # 1/6
        (feats("KE", ["a", "b", "c"]), feats("KE", ["a", "d", "e"]), "same-country/j0.2..0.4"),
        (feats("KE", ["a", "b"]), feats("KE", ["a", "c", "d"]), "same-country/j0.2..0.4"),
    ],
)
def test_substratum_is_country_then_word_band(a: dict[str, Any], b: dict[str, Any], expected: str) -> None:
    assert addendum.substratum(a, b) == expected


@pytest.mark.parametrize(
    ("sizes", "n", "expected"),
    [
        ({"a": 5, "b": 15}, 4, {"a": 1, "b": 3}),
        ({"a": 1, "b": 1, "c": 1}, 2, {"a": 1, "b": 1, "c": 0}),  # equal remainders go by name
        ({"a": 10, "b": 30}, 3, {"a": 1, "b": 2}),  # 0.75 and 2.25: the larger remainder wins the last
        ({"a": 2, "b": 2}, 9, {"a": 2, "b": 2}),  # never above a sub-stratum's size
    ],
)
def test_allocation_is_largest_remainder(sizes: dict[str, int], n: int, expected: dict[str, int]) -> None:
    assert addendum.allocate(sizes, n) == expected


# -------------------------------------------------------------------------------------------- the real draw


@pytest.fixture(scope="module")
def loaded() -> Loaded:
    return addendum.load(er.ER_DIR)


@pytest.fixture(scope="module")
def real(loaded: Loaded) -> tuple[list[addendum.Drawn], dict[str, Any]]:
    records, pairs, found, development, before = loaded
    return addendum.draw(records, pairs, found, development=development, drawn_before=before)


def test_the_draw_has_d019s_counts(real: tuple[list[addendum.Drawn], dict[str, Any]]) -> None:
    drawn, counts = real
    assert counts["population"] == {UNSCORED_OTHER: 67_534, UNSCORED_CANNOT_LINK: 1_113}
    assert counts["drawn_before"] == 30
    assert Counter(d.stratum for d in drawn) == {
        UNSCORED_OTHER: addendum.OTHER_N,
        UNSCORED_CANNOT_LINK: 1_113,
    }
    assert len({d.pair_id for d in drawn}) == len(drawn)


def test_every_pair_left_has_the_same_chance(
    loaded: Loaded, real: tuple[list[addendum.Drawn], dict[str, Any]]
) -> None:
    records, pairs, _, development, before = loaded
    drawn, counts = real
    eligible = sum(counts["substrata"].values())
    assert eligible == 67_534 - 30
    for name, size in counts["substrata"].items():
        assert abs(counts["allocation"][name] - addendum.OTHER_N * size / eligible) < 1
    features = {r.record_id: r.features() for r in records}
    for d in drawn:
        assert d.pair_id not in development
        if d.stratum == UNSCORED_OTHER:
            assert d.pair_id not in before
            assert d.substratum == addendum.substratum(features[d.left], features[d.right])
            assert d.substratum_size == counts["substrata"][d.substratum]
    cannot = {pair_id(a, b) for a, b, _ in frame(records, pairs)[UNSCORED_CANNOT_LINK]} - development
    assert cannot == {d.pair_id for d in drawn if d.stratum == UNSCORED_CANNOT_LINK}  # a census


def test_the_committed_draw_is_the_code_s(
    loaded: Loaded, real: tuple[list[addendum.Drawn], dict[str, Any]]
) -> None:
    files = addendum.rendered(*real, loaded[0])
    assert addendum.differences(files, er.ER_DIR / addendum.FOLDER) == []


def test_raters_see_each_pair_once_without_stratum_score_or_prediction(
    loaded: Loaded, real: tuple[list[addendum.Drawn], dict[str, Any]]
) -> None:
    files = addendum.rendered(*real, loaded[0])
    sheets = [json.loads(t) for name, t in sorted(files.items()) if name.startswith("sheets/")]
    items = [i for s in sheets for i in s["label_each_pair_by_its_id"]]
    assert all(s["items"] == len(s["label_each_pair_by_its_id"]) <= addendum.SHEET for s in sheets)
    assert [i["n"] for i in items] == list(range(1, len(items) + 1))
    assert sorted(i["pair_id"] for i in items) == sorted(d.pair_id for d in real[0])
    assert {k for i in items for k in i} == {"n", "sample_id", "pair_id", "a", "b"}
    shown = json.dumps(sheets)
    for hidden in ("stratum", "same_cluster", "jaccard", "weight", "repeat"):
        assert hidden not in shown


# ------------------------------------------------------------------------------------------------- the CLI


def test_cli_draws_checks_and_freezes_once_labelled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, loaded: Loaded, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(er, "ER_DIR", tmp_path)
    monkeypatch.setattr(addendum, "load", lambda _d: loaded)
    folder = tmp_path / addendum.FOLDER
    assert cli.main(["addendum", "--check"]) == 1
    assert f"differs: data/er/{addendum.FOLDER}/design.jsonl" in capsys.readouterr().err
    assert cli.main(["addendum", "--draw"]) == 0
    assert "4613 pairs" in capsys.readouterr().out
    assert cli.main(["addendum", "--check"]) == 0
    (folder / "sheets" / "sheet-99.json").write_text("{}", encoding="utf-8")
    assert cli.main(["addendum", "--check"]) == 1
    assert "sheet-99.json" in capsys.readouterr().err
    (folder / "rounds" / "round-1").mkdir(parents=True)
    (folder / "rounds" / "round-1" / "sheet-01.jsonl").write_text("", encoding="utf-8")
    assert cli.main(["addendum", "--draw"]) == 1  # one answer file freezes the draw
    assert "frozen" in capsys.readouterr().err
    assert (folder / "sheets" / "sheet-99.json").exists()  # a frozen draw writes nothing


def test_cli_without_the_resolver_s_outputs_says_what_to_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(er, "ER_DIR", tmp_path)
    assert cli.main(["addendum", "--check"]) == 2
    assert "run `kglab er` first" in capsys.readouterr().err
