"""The AI rater's measure (scripts/packs_ai_rater.py): every file is checked against its pack, and a rater
that answers as the key does is measured as agreeing everywhere and catching every decoy."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
PACKS = REPO / "data" / "packs" / "v1"


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("packs_ai_rater", REPO / "scripts" / "packs_ai_rater.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["packs_ai_rater"] = mod
    spec.loader.exec_module(mod)
    return mod


RATER = _script()
KEY = json.loads((PACKS / "key.json").read_text(encoding="utf-8"))["packs"]


def _items(pack: str) -> list[dict[str, Any]]:
    body = json.loads((PACKS / f"{pack}.json").read_text(encoding="utf-8"))
    return [i for s in body["sittings"] for i in s["items"]]


def _as_key(pack: str) -> list[list[str]]:
    """The rows of a rater that answers every item as the key does: a decoy as its rule expects, a pair with
    no single AI label (a D-019 split, a census review pair) unsure."""
    out: list[list[str]] = []
    for it in _items(pack):
        e = KEY[pack]["items"][it["id"]]
        if pack == "pack-b":
            if not it["rows"]:
                out.append([it["id"], "seen", "", "high", "no row"])
            out += [[r["id"], "yes" if e["ai"][r["id"]] else "no", "", "high", "k"] for r in it["rows"]]
            continue
        verdict = e["expect"] if e["decoy"] else (e["ai"] or "unsure")
        ticks = it["names"][0]["id"] if verdict == "not-one" else ""
        out.append([it["id"], verdict, ticks, "high", "k"])
    return out


def _write(folder: Path, rows: dict[str, list[list[str]]]) -> Path:
    folder.mkdir(exist_ok=True)
    for pack, lines in rows.items():
        with (folder / f"{pack}-ai.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "verdict", "ticks", "confidence", "note"])
            w.writerows(lines)
    return folder


@pytest.fixture
def perfect() -> dict[str, list[list[str]]]:
    return {p: _as_key(p) for p in RATER.NAMES}


def test_a_rater_answering_as_the_key_agrees_everywhere_and_catches_every_decoy(
    tmp_path: Path, perfect: dict[str, list[list[str]]]
) -> None:
    report = RATER.measure(_write(tmp_path / "r", perfect), "2026-12-20")
    for pack in RATER.NAMES:
        line = report[pack]["log_line"]
        assert line["answered"] == line["items"] and line["unfinished"] == 0
        assert line["ai"]["disagree"] == 0 and line["ai"]["compared"] > 0
        if isinstance(line["decoys"], dict):
            assert line["decoys"]["caught"] == line["decoys"]["shown"] > 0
    assert report["pack-b"]["log_line"]["decoys"] == "no decoys (D-020)"
    assert report["enrichment"]["log_line"]["named_in_guide"]["items"] == 11
    assert report["pack-b"]["breakdown"]["rows"].keys() <= {
        "key member, rater yes",
        "key not member, rater no",
    }


def test_one_changed_answer_is_one_disagreement_and_a_missed_decoy_one_less_caught(
    tmp_path: Path, perfect: dict[str, list[list[str]]]
) -> None:
    census = perfect["census"]
    real = next(r for r in census if KEY["census"]["items"][r[0]]["ai"] == "same")
    real[1] = "different"
    decoy = next(r for r in census if KEY["census"]["items"][r[0]]["decoy"])
    decoy[1] = "unsure"  # an unsure decoy is not caught
    line = RATER.measure(_write(tmp_path / "r", perfect), "")["census"]["log_line"]
    assert line["ai"]["disagree"] == 1
    assert line["decoys"] == {"shown": 10, "answered": 10, "caught": 9}


def _broken(rows: dict[str, list[list[str]]], pack: str, how: str) -> None:
    lines = rows[pack]
    group = next(i for i, r in enumerate(lines) if r[0].startswith("A-") and r[1] == "one")
    if how == "missing":
        del lines[0]
    elif how == "twice":
        lines.append(list(lines[0]))
    elif how == "stranger":
        lines.append(["A-0000000000", "same", "", "high", "x"])
    elif how == "verdict":
        lines[group][1] = "same"  # a pair's verdict on a group
    elif how == "ticks on one":
        lines[group][2] = lines[group][0] + ".000000"
    elif how == "all ticked":
        item = next(i for i in _items("pack-a") if i["id"] == lines[group][0])
        lines[group][1:3] = ["not-one", ";".join(n["id"] for n in item["names"])]
    elif how == "confidence":
        lines[0][3] = "sure"


@pytest.mark.parametrize(
    "how", ["missing", "twice", "stranger", "verdict", "ticks on one", "all ticked", "confidence"]
)
def test_a_faulty_pack_a_file_is_refused(
    tmp_path: Path, perfect: dict[str, list[list[str]]], how: str
) -> None:
    _broken(perfect, "pack-a", how)
    with pytest.raises(SystemExit):
        RATER.measure(_write(tmp_path / "r", perfect), "")


@pytest.mark.parametrize("how", ["row missing", "row stranger", "seen missing", "row verdict"])
def test_a_faulty_pack_b_file_is_refused(
    tmp_path: Path, perfect: dict[str, list[list[str]]], how: str
) -> None:
    lines = perfect["pack-b"]
    if how == "row missing":
        del lines[next(i for i, r in enumerate(lines) if "." in r[0])]
    elif how == "row stranger":
        lines.append(["B-0000000000.000000", "no", "", "high", "x"])
    elif how == "seen missing":
        del lines[next(i for i, r in enumerate(lines) if r[1] == "seen")]
    else:
        lines[next(i for i, r in enumerate(lines) if "." in r[0])][1] = "same"
    with pytest.raises(SystemExit):
        RATER.measure(_write(tmp_path / "r", perfect), "")


def test_a_wrong_header_is_refused(tmp_path: Path, perfect: dict[str, list[list[str]]]) -> None:
    folder = _write(tmp_path / "r", perfect)
    path = folder / "census-ai.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("ticks,", "tick,", 1), encoding="utf-8")
    with pytest.raises(SystemExit):
        RATER.measure(folder, "")
