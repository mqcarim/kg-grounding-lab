"""The pool-complete marker (D-026, G6; D-027, M1 and M2): what it hashes, the log, and the refusals."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from kglab import cli, gold_dataset, paths
from kglab.feasibility import authoring, doccheck, headings, world
from kglab.feasibility import marker as mk
from kglab.feasibility import templates as tp
from tests.test_feasibility_doccheck import template
from tests.test_feasibility_templates import write

FIXED = (
    "data/feasibility/v1/headings.json",
    "data/feasibility/v1/document-check.json",
    "data/documents/worldbank.jsonl",
    "data/feasibility/v1/gold-dataset.json",
    "data/feasibility/v1/design.json",
    "src/kglab/gold_dataset.py",
)


def tree(root: Path) -> Path:
    """A repository with M1's files and two feasibility modules; returns its templates folder."""
    for name in (*FIXED, "src/kglab/feasibility/a.py", "src/kglab/feasibility/b.py"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(f"{name}\n", encoding="utf-8", newline="\n")
    folder = root / "eval" / "templates"
    folder.mkdir(parents=True)
    return folder


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def test_the_marker_hashes_m1s_files() -> None:
    """D-027, M1, over the repository itself."""
    names = mk.frozen_files()
    assert set(FIXED) <= set(names)
    assert {"src/kglab/feasibility/marker.py", "src/kglab/feasibility/run.py"} <= set(names)
    assert all((paths.REPO / n).is_file() for n in names)
    assert not any("__pycache__" in n or n.startswith("eval/") for n in names)


def test_the_census_counts_no_template_before_the_marker_and_the_whole_pool_after(tmp_path: Path) -> None:
    folder = tree(tmp_path)
    pool = [tp.load(write(folder))]
    assert mk.counted(pool, folder, tmp_path) == []
    (folder / mk.MARKER).write_text(mk.text(pool, tmp_path), encoding="utf-8")
    body = json.loads((folder / mk.MARKER).read_text(encoding="utf-8"))
    assert set(body["files"]) == {*FIXED, "src/kglab/feasibility/a.py", "src/kglab/feasibility/b.py"}
    assert body["files"]["src/kglab/feasibility/a.py"] == sha("src/kglab/feasibility/a.py\n")
    assert mk.counted(pool, folder, tmp_path) == pool
    changed = tp.load(write(folder, frame="How many activities does ADB list for its project {project}?"))
    with pytest.raises(mk.MarkerError, match=r"the pool differs from POOL\.json in \['b-activities'\]"):
        mk.counted([changed], folder, tmp_path)
    with pytest.raises(mk.MarkerError, match=r"differs from POOL\.json"):
        mk.counted([], folder, tmp_path)


def test_a_frozen_file_may_differ_only_by_a_logged_line_with_its_decision(tmp_path: Path) -> None:
    folder = tree(tmp_path)
    pool = [tp.load(write(folder))]
    (folder / mk.MARKER).write_text(mk.text(pool, tmp_path), encoding="utf-8")
    design = "data/feasibility/v1/design.json"
    (tmp_path / design).write_text("new\n", encoding="utf-8", newline="\n")
    with pytest.raises(
        mk.MarkerError, match=r"files differ from POOL\.json and its log: \['data/feasibility/v1/design"
    ):
        mk.counted(pool, folder, tmp_path)
    log = folder / mk.LOG
    log.write_text(json.dumps({"file": design, "sha256": sha("new\n"), "decision": "D-027, A2.4"}) + "\n")
    assert mk.counted(pool, folder, tmp_path) == pool
    (tmp_path / "src/kglab/feasibility/c.py").write_text("x\n", encoding="utf-8")  # a module after the marker
    with pytest.raises(mk.MarkerError, match=r"src/kglab/feasibility/c\.py"):
        mk.counted(pool, folder, tmp_path)
    (tmp_path / "src/kglab/feasibility/c.py").unlink()
    (tmp_path / "src/kglab/feasibility/b.py").unlink()  # a module taken away
    with pytest.raises(mk.MarkerError, match=r"src/kglab/feasibility/b\.py"):
        mk.counted(pool, folder, tmp_path)
    with log.open("a", encoding="utf-8") as f:
        f.write(
            json.dumps({"file": "src/kglab/feasibility/b.py", "sha256": None, "decision": "D-028"}) + "\n"
        )
    assert mk.counted(pool, folder, tmp_path) == pool
    for bad in (
        {"file": design, "sha256": "0"},  # no decision
        {"file": design, "sha256": "0", "decision": "because"},
        {"file": design, "decision": "D-027"},  # no hash
        {"sha256": "0", "decision": "D-027"},  # names nothing
        {"file": design, "template": "b-x", "sha256": "0", "decision": "D-027"},
    ):
        log.write_text(json.dumps(bad) + "\n", encoding="utf-8")
        with pytest.raises(mk.MarkerError, match="names no file or template"):
            mk.counted(pool, folder, tmp_path)


def test_a_template_may_differ_only_by_a_logged_drop_or_fix(tmp_path: Path) -> None:
    folder = tree(tmp_path)
    first = tp.load(write(folder))
    other = tp.load(write(folder, id="b-other", family="b-other"))
    (folder / mk.MARKER).write_text(mk.text([first, other], tmp_path), encoding="utf-8")
    fixed = tp.load(write(folder, frame="How many activities does ADB list for its project {project}?"))
    log = [
        {
            "template": "b-activities",
            "sha256": hashlib.sha256(fixed.path.read_bytes()).hexdigest(),
            "decision": "D-028",
        },
        {"template": "b-other", "sha256": None, "decision": "D-028"},
    ]
    (folder / mk.LOG).write_text("".join(json.dumps(r) + "\n" for r in log), encoding="utf-8")
    assert mk.counted([fixed], folder, tmp_path) == [fixed]
    with pytest.raises(mk.MarkerError, match="b-other"):
        mk.counted([fixed, other], folder, tmp_path)  # dropped, yet still in the pool


def test_the_marker_refuses_to_hash_a_file_that_does_not_exist(tmp_path: Path) -> None:
    tree(tmp_path)
    (tmp_path / "data/feasibility/v1/headings.json").unlink()
    with pytest.raises(mk.MarkerError, match=r"headings\.json"):
        mk.text([], tmp_path)


# --------------------------------------------------------------------------------------------- M2's refusals

GOLD = {"gold_quads": 3, "unused_dac_concepts_dropped": {"dac3": 13, "dac5": 42}}


def ready_tree(root: Path, pool: list[tp.Template]) -> mk.Ready:
    """A repository where every rule holds for ``pool``, with an empty document index."""
    tree(root)
    results = {
        "documents": {},
        "templates": {t.id: {"patterns_sha256": doccheck.patterns_sha256(t), "hits": []} for t in pool},
    }
    (root / "data/feasibility/v1/document-check.json").write_text(json.dumps(results), encoding="utf-8")
    (root / "data/feasibility/v1/headings.json").write_text(json.dumps({"documents": {}}), encoding="utf-8")
    (root / "data/feasibility/v1/gold-dataset.json").write_text(
        gold_dataset.summary_text(GOLD), encoding="utf-8"
    )
    (root / "data/feasibility/v1/design.json").write_text("design\n", encoding="utf-8")
    return mk.Ready(
        authoring_done=True,
        e_dropped=dict.fromkeys(tp.E_PAIRS, "log"),
        index=(),
        codes={},
        gold=GOLD,
        design="design\n",
    )


def test_complete_pool_refuses_each_rule_of_m2(tmp_path: Path) -> None:
    f = replace(template("f-x"), answerable="a-x", neighbour="none", neighbour_reason="another flow")
    ready = ready_tree(tmp_path, [f])
    assert mk.refusal([f], ready, tmp_path) is None
    assert "authoring run" in str(mk.refusal([f], replace(ready, authoring_done=False), tmp_path))
    assert "neither written nor listed" in str(mk.refusal([f], replace(ready, e_dropped={}), tmp_path))
    assert "gold-dataset.json is not the build's" in str(
        mk.refusal([f], replace(ready, gold={**GOLD, "gold_quads": 4}), tmp_path)
    )
    assert "design.json is stale" in str(mk.refusal([f], replace(ready, design="other\n"), tmp_path))
    without = (
        replace(f, document_patterns=()),
        replace(f, answerable=""),
        replace(f, neighbour=""),
        replace(f, neighbour_reason=""),
    )
    for n, lacking in enumerate(without):
        ready_tree(tmp_path / str(n), [lacking])
        assert "(f) files without" in str(mk.refusal([lacking], ready, tmp_path / str(n)))
    assert "is stale" in str(mk.refusal([f, replace(f, id="f-y")], ready, tmp_path))  # results lack f-y
    for name in ("document-check.json", "headings.json"):  # each alone
        path = tmp_path / "data/feasibility/v1" / name
        kept = path.read_bytes()
        path.unlink()
        assert f"{name} is missing" in str(mk.refusal([f], ready, tmp_path))
        path.write_bytes(kept)
    assert mk.refusal([f], ready, tmp_path) is None
    assert doccheck.RESULTS.name == "document-check.json"
    assert headings.RESULTS.name == "headings.json"
    (tmp_path / "data/feasibility/v1/gold-dataset.json").unlink()
    ready_tree(tmp_path / "again", [f])
    (tmp_path / "again/data/feasibility/v1/gold-dataset.json").unlink()
    assert "gold-dataset.json is not" in str(mk.refusal([f], ready, tmp_path / "again"))
    (tmp_path / "again/data/feasibility/v1/design.json").unlink()
    (tmp_path / "again/data/feasibility/v1/gold-dataset.json").write_text(
        gold_dataset.summary_text(GOLD), encoding="utf-8"
    )
    assert "design.json is stale" in str(mk.refusal([f], ready, tmp_path / "again"))


def test_complete_pool_prints_the_authoring_run_and_writes_nothing_when_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(world, "load", lambda _pool: SimpleNamespace(context=None, gold={}))
    monkeypatch.setattr(authoring, "run", lambda *_a: (["a-x  done, passing 9"], False))
    assert cli.main(["feasibility", "--complete-pool"]) == 2
    captured = capsys.readouterr()
    assert "a-x  done, passing 9" in captured.out
    assert "the pool is not complete: the authoring run" in captured.err
    assert not (tp.TEMPLATES_DIR / mk.MARKER).exists()
