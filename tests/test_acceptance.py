"""``acceptance.yaml`` against what it freezes (D-033 step 9): EVAL_DESIGN, the census table, the
``dev-freeze`` record and the test manifest. Every value it states is read here from its source, so the file
cannot drift from the design, and a later change to the design fails until ``acceptance.yaml`` is re-hashed
with a post hoc mark.

The sealed files are git-ignored, so their hashes are checked against the committed manifest, not the
files."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

from kglab import paths
from kglab.eval import guard, runner

REPO = paths.REPO
ACCEPTANCE = REPO / "acceptance.yaml"
DESIGN = REPO / "docs" / "EVAL_DESIGN.md"
TABLE = REPO / "data" / "feasibility" / "v1" / "table.json"
FREEZE = REPO / "eval" / "dev-freeze.json"
MANIFEST = REPO / "data" / "questions" / "v1" / "test-manifest.json"
CATEGORIES = ("a", "b", "c", "d", "e", "f")
ARMS = ("closed_book", "kg_sparql", "vector", "hybrid_ppr")
SCENARIO = "S0"  # in force since D-031 (SCENARIO_IN_FORCE.md)
DASH, ALPHA, KAPPA = "\u2013", "\u03b1", "\u03ba"  # as EVAL_DESIGN writes them


@pytest.fixture(scope="module")
def keys() -> dict[str, str]:
    return guard.flat_keys(ACCEPTANCE.read_text(encoding="utf-8"))


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _design() -> str:
    return DESIGN.read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _sequence(key: str) -> list[str]:
    """The items of a top-level ``key:`` block's sequence (``- ...``, wrapped lines joined), from the raw
    text: the guard's reader skips sequences."""
    lines = ACCEPTANCE.read_text(encoding="utf-8").splitlines()
    path, items, inside = key.split("."), [], False
    depth = 0
    for line in lines:
        stripped, indent = line.strip(), len(line) - len(line.lstrip(" "))
        if not stripped or stripped.startswith("#"):
            continue
        if depth < len(path) and stripped.split(":")[0] == path[depth] and indent == 2 * depth:
            depth += 1
            inside = depth == len(path)
            continue
        if inside:
            if indent < 2 * len(path):
                break
            if stripped.startswith("- "):
                items.append(stripped[2:])
            else:
                items[-1] += " " + stripped
    return [i.split("  #")[0].strip() for i in items]


def test_the_file_reads_and_names_the_design_by_its_hash(keys: dict[str, str]) -> None:
    assert keys["tag"] == guard.TAG
    assert keys["design.file"] == "docs/EVAL_DESIGN.md"
    assert keys["design.sha256"] == hashlib.sha256(DESIGN.read_bytes()).hexdigest(), (
        "EVAL_DESIGN changed: re-hash it in acceptance.yaml and, after the tag, mark the change post hoc"
    )
    assert keys["scenario"] == SCENARIO
    assert _sequence("design.decisions") == [
        "docs/DECISIONS.md, D-001 to D-035; the changes table at the end of EVAL_DESIGN"
    ]
    assert "## D-035 " in (REPO / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    assert "## D-036 " not in (REPO / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    assert SCENARIO in (REPO / "docs" / "SCENARIO_IN_FORCE.md").read_text(encoding="utf-8")


def test_the_counts_are_the_census_table_s0(keys: dict[str, str]) -> None:
    table = _json(TABLE)["categories"]
    test = {c: int(table[c][SCENARIO]["test"]) for c in CATEGORIES}
    dev = {c: int(table[c][SCENARIO]["dev"]) for c in CATEGORIES}
    for c in CATEGORIES:
        assert int(keys[f"counts.test.{c}"]) == test[c]
        assert int(keys[f"counts.dev.{c}"]) == dev[c]
    assert int(keys["counts.test.base"]) == sum(test.values()) == 264
    assert int(keys["counts.test.items"]) == 2 * sum(test.values()) == 528
    assert int(keys["counts.dev.base"]) == sum(dev.values()) == 66
    assert _json(MANIFEST)["counts"]["by_category"] == test


def _confirmatory_rows() -> dict[str, tuple[str, str, int]]:
    section = _design().split("## 4. Confirmatory family", 1)[1].split("\n\n**", 1)[0]
    rows = re.findall(r"^\| (C\d) \| ([^|]+) \| ([^|]+) \| (\d+) \|$", section, re.M)
    return {i: (cat.strip(), pred.strip(), int(n)) for i, cat, pred, n in rows}


def test_the_confirmatory_family_is_section_4s(keys: dict[str, str]) -> None:
    rows = _confirmatory_rows()
    assert sorted(rows) == ["C1", "C2", "C3", "C4", "C5"]
    assert int(keys["confirmatory.tests"]) == len(rows)
    for test_id, (category, prediction, n) in rows.items():
        assert keys[f"confirmatory.{test_id}.category"] == category
        assert keys[f"confirmatory.{test_id}.prediction"] == prediction
        assert int(keys[f"confirmatory.{test_id}.n"]) == n
    design = _design()
    assert f"Holm over the {len(rows)} tests at {ALPHA} = {keys['confirmatory.alpha']}" in design
    assert keys["confirmatory.multiplicity"] == "holm"
    statistic = _sequence("confirmatory.statistic")
    assert len(statistic) == 1
    assert _flat(statistic[0].replace("a two-sided", "A two-sided").split("; McNemar")[0]) in _flat(design)
    assert "it reduces to McNemar's exact test" in design
    for test_id in ("C4", "C5"):  # section 7's failure paths and D-035
        assert int(keys[f"confirmatory.{test_id}.n_if_e_not_assessed"]) == 200
    assert f"C4 and C5 are computed on (a){DASH}(d) only (n = 200)" in design
    resamples, seed = int(keys["intervals.bootstrap_resamples"]), keys["intervals.bootstrap_seed"]
    assert f"{resamples:,} resamples and seed {seed}" in design
    assert f"{round(float(keys['intervals.level']) * 100)}% cluster bootstrap" in design


def test_the_judge_bar_is_section_7s(keys: dict[str, str]) -> None:
    design = _design()
    kappa = f"{KAPPA} ≥ {keys['judge.kappa_min']}, with a cluster-bootstrap lower bound"
    assert f"{kappa} ≥ {keys['judge.kappa_lb_min']}" in design
    assert f"MCC ≥ {keys['judge.mcc_min']}" in design
    assert f"negative-specific agreement ≥ {keys['judge.negative_agreement_min']}" in design
    accepted = round(float(keys["judge.accepts_rejected_max"]) * 100)
    assert f"accepts at most {accepted}% of the answers the owner rejected" in design
    assert f"**Sample.** {keys['judge.sample']} test-output items" in design
    assert f"In addition, {keys['judge.relabels']} of the {keys['judge.sample']} are re-labelled" in design
    assert f"The seed is the string `{keys['judge.sample_seed']}`" in _flat(design)
    assert "**Substitute:** the next model by the same rule" in _flat(design)
    assert _sequence("judge.selection")[0].startswith("section 1's rule for the API tiers")


def test_the_leakage_seed_is_section_6s(keys: dict[str, str]) -> None:
    section = _flat(_design().split("## 6. Leakage", 1)[1].split("## 7.", 1)[0])
    assert f"**The seed** is the string `{keys['leakage.embargo_seed']}`" in section
    assert f"flag is set on {round(float(keys['leakage.embargo_share']) * 100)}% of projects" in section
    assert f"**Probes.** {keys['leakage.probes']}," in section


def test_the_floor_is_the_measured_one(keys: dict[str, str]) -> None:
    design = _design()
    assert f"Run `{keys['floor.run']}`" in design
    valid, total = int(keys["floor.valid"]), int(keys["floor.questions"])
    assert f"{valid} of\nthe {total} (a){DASH}(d) questions valid, {valid / total:.2f}" in design
    assert f"validity is below {keys['floor.rule']}" in design
    assert valid / total >= float(keys["floor.rule"])
    assert keys["floor.sparql_model"] == keys["primary.model"]


def test_the_frozen_hashes_are_the_dev_freeze_records(keys: dict[str, str]) -> None:
    record = _json(FREEZE)
    assert keys["dev_freeze.record_sha256"] == hashlib.sha256(FREEZE.read_bytes()).hexdigest()
    tagged = subprocess.run(
        ["git", "rev-parse", "-q", "--verify", "refs/tags/dev-freeze^{commit}"],
        cwd=REPO, capture_output=True, text=True, check=False,
    )  # fmt: skip
    if tagged.returncode == 0:  # a shallow CI checkout may lack the tag
        assert keys["dev_freeze.commit"] == tagged.stdout.strip()
    assert keys["dev_freeze.tag"] == "dev-freeze"
    assert sorted(record["arms"]) == sorted(ARMS)
    assert int(keys["primary.repeat"]) == record["test"]["repeat"] == 1
    assert _sequence("primary.arms") == list(ARMS)
    pins = {m["name"]: m["digest"] for m in _json(REPO / "eval" / "models.json")["models"]}
    assert pins[keys["primary.model"]] == keys["primary.digest"]
    for arm in ARMS:
        model = record["arms"][arm]["model"]
        assert model["name"] == keys["primary.model"]
        assert model["digest"] == keys["primary.digest"]
        assert keys[guard.frozen_key(arm, model["name"])] == record["arms"][arm]["test_frozen_sha256"]
        final = _json(REPO / "data" / "runs" / record["arms"][arm]["run"] / "manifest.json")
        assert runner.frozen_sha256({**final, "repeat": 1}) == record["arms"][arm]["test_frozen_sha256"]
        for name, digest in pins.items():  # every pinned model: the same settings, its own name and digest
            other = {**final, "repeat": 1, "model": {"name": name, "digest": digest}}
            assert keys[guard.frozen_key(arm, name)] == runner.frozen_sha256(other)
    assert len([k for k in keys if k.startswith("frozen.")]) == len(ARMS) * len(pins)
    assert "differ from the\n      frozen ones in the model and its digest only" in ACCEPTANCE.read_text(
        encoding="utf-8"
    )


def test_the_sealed_files_are_the_manifests(keys: dict[str, str]) -> None:
    manifest = _json(MANIFEST)
    final = manifest["final"]
    assert keys["sealed.manifest"] == "data/questions/v1/test-manifest.json"
    for key, name in (("test_questions", "test-questions.jsonl"), ("test_gold", "test-gold.jsonl")):
        assert keys[f"sealed.{key}"] == f"data/questions/v1/sealed/{name}"
        assert keys[f"sealed.{key}_sha256"] == final[name]
    assert int(keys["sealed.items"]) == final["items"] == int(keys["counts.test.items"])
    assert int(keys["sealed.paraphrases_unverified"]) == final["unverified"]
    assert int(keys["sealed.paraphrases_unverified"]) <= 10  # D-035: more than 10 of 264 stops for a council
    assert keys["sealed.status"] == manifest["status"]
    assert keys["sealed.canonical_sha256"] == manifest["layers"]["test-canonical.jsonl"]["sha256"]
    assert (REPO / ".gitignore").read_text(encoding="utf-8").count("data/questions/v1/sealed/") == 1


def test_a_sealed_file_on_disk_has_the_registered_hash(keys: dict[str, str]) -> None:
    """Only where the sealed files exist (the maintainer's tree, not CI): the bytes are the registered
    ones."""
    present = [k for k in ("test_questions", "test_gold") if (REPO / keys[f"sealed.{k}"]).is_file()]
    if not present:
        pytest.skip("the sealed files are git-ignored and not here")
    for key in present:
        path = REPO / keys[f"sealed.{key}"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == keys[f"sealed.{key}_sha256"]
