"""The pool-complete marker (D-026, G6; D-027, M1 and M2): what it hashes, the log, and the refusals."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from kglab import chunks, cli, documents, feasibility, gold_dataset, paths
from kglab.feasibility import authoring, doccheck, frame_kinds, headings, world
from kglab.feasibility import marker as mk
from kglab.feasibility import templates as tp
from tests.test_feasibility_doccheck import template
from tests.test_feasibility_templates import write

DECISIONS = "## D-027 What the pool needs.\n\n## D-028 A later ruling.\n"


def tree(root: Path) -> Path:
    """A repository with the marker's fixed files, two feasibility modules and a DECISIONS.md citing D-027 and
    D-028; returns its templates folder."""
    for name in (*mk.FIXED, "src/kglab/feasibility/a.py", "src/kglab/feasibility/b.py", "docs/DECISIONS.md"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        body = DECISIONS if name.endswith("DECISIONS.md") else f"{name}\n"
        (root / name).write_text(body, encoding="utf-8", newline="\n")
    folder = root / "eval" / "templates"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def line(**row: object) -> str:
    return json.dumps(row) + "\n"


def test_the_marker_hashes_m1s_files_named_as_the_modules_name_them() -> None:
    """D-027, M1, over the repository itself; the fixed names are the modules' paths, never read from them."""
    names = mk.frozen_files()
    assert set(mk.FIXED) <= set(names)
    assert {"src/kglab/feasibility/marker.py", "src/kglab/feasibility/run.py"} <= set(names)
    assert all((paths.REPO / n).is_file() for n in names)
    assert not any("__pycache__" in n for n in names)
    for path in (
        headings.RESULTS, doccheck.RESULTS, documents.INDEX, gold_dataset.SUMMARY_FILE,
        feasibility.FEASIBILITY_DIR / frame_kinds.DESIGN, tp.E_DROPPED, Path(chunks.__file__),
        Path(documents.__file__), Path(gold_dataset.__file__),
    ):  # fmt: skip
        assert path.resolve().relative_to(paths.REPO.resolve()).as_posix() in mk.FIXED
    assert "eval/templates/f/patterns-first.json" in mk.FIXED
    assert "D-027" in mk.decisions()


def test_the_census_counts_no_template_before_the_marker_and_the_whole_pool_after(tmp_path: Path) -> None:
    folder = tree(tmp_path)
    (tmp_path / "src/kglab/feasibility/sub").mkdir()
    (tmp_path / "src/kglab/feasibility/sub/c.py").write_text("c\n", encoding="utf-8", newline="\n")
    pool = [tp.load(write(folder))]
    assert mk.counted(pool, folder, tmp_path) == []
    mk.write(mk.text(pool, tmp_path), folder)
    body = json.loads((folder / mk.MARKER).read_text(encoding="utf-8"))
    assert (body["complete"], body["version"]) == (True, mk.VERSION)
    module = {"src/kglab/feasibility/a.py", "src/kglab/feasibility/b.py", "src/kglab/feasibility/sub/c.py"}
    assert set(body["files"]) == {*mk.FIXED, *module}
    assert body["files"]["src/kglab/feasibility/a.py"] == sha("src/kglab/feasibility/a.py\n")
    assert mk.counted(pool, folder, tmp_path) == pool
    changed = tp.load(write(folder, frame="How many activities does ADB list for its project {project}?"))
    now = hashlib.sha256(changed.path.read_bytes()).hexdigest()
    with pytest.raises(mk.MarkerError, match=rf"its log: \['b-activities: now {now}'\]"):
        mk.counted([changed], folder, tmp_path)
    with pytest.raises(mk.MarkerError, match=r"b-activities: now absent"):
        mk.counted([], folder, tmp_path)


def test_the_marker_is_written_once(tmp_path: Path) -> None:
    folder = tree(tmp_path)
    mk.write(mk.text([], tmp_path), folder)
    with pytest.raises(mk.MarkerError, match="written once"):
        mk.write(mk.text([], tmp_path), folder)
    (folder / mk.MARKER).unlink()
    (folder / mk.LOG).write_text("", encoding="utf-8")  # an old log would be read against a new marker
    with pytest.raises(mk.MarkerError, match="written once"):
        mk.write(mk.text([], tmp_path), folder)


def test_the_marker_must_be_whole_and_of_its_version(tmp_path: Path) -> None:
    folder = tree(tmp_path)
    for body in (
        "{",
        "[]",
        '{"complete": true, "version": 1, "templates": {}}',
        '{"version": 1, "templates": {}, "files": {}}',
    ):
        (folder / mk.MARKER).write_text(body, encoding="utf-8")
        with pytest.raises(mk.MarkerError, match=r"POOL\.json"):
            mk.counted([], folder, tmp_path)


def test_a_carriage_return_in_a_hashed_file_is_refused(tmp_path: Path) -> None:
    """CI checks files out with LF; a CRLF copy here would hash differently there."""
    folder = tree(tmp_path)
    (tmp_path / "src/kglab/feasibility/a.py").write_bytes(b"a\r\n")
    with pytest.raises(mk.MarkerError, match="carriage return"):
        mk.text([], tmp_path)
    (tmp_path / "src/kglab/feasibility/a.py").write_bytes(b"a\n")
    template = write(folder)
    template.write_bytes(template.read_bytes().replace(b"\n", b"\r\n"))
    with pytest.raises(mk.MarkerError, match="carriage return"):
        mk.text([tp.load(template)], tmp_path)


def test_a_frozen_file_may_differ_only_by_a_logged_line_with_its_decision(tmp_path: Path) -> None:
    folder = tree(tmp_path)
    pool = [tp.load(write(folder))]
    mk.write(mk.text(pool, tmp_path), folder)
    design = "data/feasibility/v1/design.json"
    (tmp_path / design).write_text("new\n", encoding="utf-8", newline="\n")
    with pytest.raises(
        mk.MarkerError, match=rf"files differ from POOL\.json and its log: \['{design}: now {sha('new\n')}"
    ):
        mk.counted(pool, folder, tmp_path)
    log = folder / mk.LOG
    log.write_text(
        line(file=design, sha256=sha("x\n"), decision="D-027, A2.4")
        + line(file=design, sha256=sha("new\n"), decision="D-027, A2.4"),
        encoding="utf-8",
    )
    assert mk.counted(pool, folder, tmp_path) == pool  # the last line for a file holds
    log.write_text(
        line(file=design, sha256=sha("new\n"), decision="D-027")
        + line(file=design, sha256=sha("x\n"), decision="D-027"),
        encoding="utf-8",
    )
    with pytest.raises(mk.MarkerError, match=r"design\.json"):
        mk.counted(pool, folder, tmp_path)
    log.write_text(line(file=design, sha256=sha("new\n"), decision="D-027"), encoding="utf-8")
    (tmp_path / "src/kglab/feasibility/c.py").write_text("x\n", encoding="utf-8", newline="\n")  # added later
    with pytest.raises(mk.MarkerError, match=r"src/kglab/feasibility/c\.py: now "):
        mk.counted(pool, folder, tmp_path)
    (tmp_path / "src/kglab/feasibility/c.py").unlink()
    (tmp_path / "src/kglab/feasibility/b.py").unlink()  # a module taken away
    with pytest.raises(mk.MarkerError, match=r"src/kglab/feasibility/b\.py: now absent"):
        mk.counted(pool, folder, tmp_path)
    with log.open("a", encoding="utf-8") as f:
        f.write(line(file="src/kglab/feasibility/b.py", sha256=None, decision="D-028"))
    assert mk.counted(pool, folder, tmp_path) == pool


@pytest.mark.parametrize(
    ("row", "why"),
    [
        ({"file": "data/feasibility/v1/design.json", "sha256": "0" * 64}, "cite an entry"),
        (
            {"file": "data/feasibility/v1/design.json", "sha256": "0" * 64, "decision": "because"},
            "cite an entry",
        ),
        (
            {"file": "data/feasibility/v1/design.json", "sha256": "0" * 64, "decision": "D-099"},
            "cite an entry",
        ),
        ({"file": "data/feasibility/v1/design.json", "decision": "D-027"}, "64 hex digits"),
        ({"file": "data/feasibility/v1/design.json", "sha256": "0", "decision": "D-027"}, "64 hex digits"),
        ({"file": "data/feasibility/v1/design.json", "sha256": 5, "decision": "D-027"}, "64 hex digits"),
        ({"sha256": "0" * 64, "decision": "D-027"}, "names one file or one template"),
        ({"file": "x", "template": "b-x", "sha256": "0" * 64, "decision": "D-027"}, "names one file"),
        ({"file": "README.md", "sha256": "0" * 64, "decision": "D-027"}, "not a file the marker freezes"),
        (
            {"file": "src/kglab/feasibility/notes.txt", "sha256": "0" * 64, "decision": "D-027"},
            "not a file the marker freezes",
        ),
        ({"template": "b-new", "change": "defect fix", "sha256": "0" * 64, "decision": "D-027"}, "drop"),
        ({"template": "b-activities", "change": "rewrite", "sha256": "0" * 64, "decision": "D-027"}, "drop"),
        ({"template": "b-activities", "change": "drop", "sha256": "0" * 64, "decision": "D-027"}, "drop"),
        ({"template": "b-activities", "change": "defect fix", "sha256": None, "decision": "D-027"}, "drop"),
        ({"template": "b-activities", "sha256": None, "decision": "D-027"}, "drop"),
    ],
)
def test_a_log_line_that_breaks_a_rule_is_refused(tmp_path: Path, row: dict[str, object], why: str) -> None:
    folder = tree(tmp_path)
    pool = [tp.load(write(folder))]
    mk.write(mk.text(pool, tmp_path), folder)
    (folder / mk.LOG).write_text(json.dumps(row) + "\n", encoding="utf-8")
    with pytest.raises(mk.MarkerError, match=why):
        mk.counted(pool, folder, tmp_path)


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"complete": False}, "not a version-1 marker"),
        ({"version": 2}, "not a version-1 marker"),
        ({"templates": []}, "not a version-1 marker"),
        ({"files": None}, "not a version-1 marker"),
    ],
)
def test_a_marker_that_is_not_a_whole_version_1_marker_is_refused(
    tmp_path: Path, change: dict[str, object], why: str
) -> None:
    folder = tree(tmp_path)
    mk.write(mk.text([], tmp_path), folder)
    body = json.loads((folder / mk.MARKER).read_text(encoding="utf-8"))
    (folder / mk.MARKER).write_text(json.dumps(body | change), encoding="utf-8")
    with pytest.raises(mk.MarkerError, match=why):
        mk.counted([], folder, tmp_path)
    (folder / mk.MARKER).write_text("[", encoding="utf-8")
    with pytest.raises(mk.MarkerError, match="is not JSON"):
        mk.counted([], folder, tmp_path)


def test_a_malformed_log_is_refused_cleanly(tmp_path: Path) -> None:
    folder = tree(tmp_path)
    mk.write(mk.text([], tmp_path), folder)
    for body in (b"{\n", b"[1]\n", b"\xff\n"):
        (folder / mk.LOG).write_bytes(body)
        with pytest.raises(mk.MarkerError):
            mk.counted([], folder, tmp_path)
    with pytest.raises(mk.MarkerError, match="not UTF-8"):
        mk.counted([], folder, tmp_path)
    (folder / mk.LOG).write_text(line(template=["b-x"], change="drop", sha256=None, decision="D-027"))
    with pytest.raises(mk.MarkerError, match="changes only by a drop"):
        mk.counted([], folder, tmp_path)  # a template named by a list, not an id
    (folder / mk.LOG).unlink()
    (folder / mk.MARKER).write_bytes(b"\xff{}")
    with pytest.raises(mk.MarkerError, match="is not JSON"):
        mk.counted([], folder, tmp_path)
    (tmp_path / "docs" / "DECISIONS.md").unlink()
    with pytest.raises(mk.MarkerError, match=r"DECISIONS\.md is missing"):
        mk.decisions(tmp_path)


def test_a_template_may_differ_only_by_a_logged_drop_or_fix(tmp_path: Path) -> None:
    folder = tree(tmp_path)
    first = tp.load(write(folder))
    other = tp.load(write(folder, id="b-other", family="b-other"))
    mk.write(mk.text([first, other], tmp_path), folder)
    fixed = tp.load(write(folder, frame="How many activities does ADB list for its project {project}?"))
    log = [
        {
            "template": "b-activities",
            "change": "defect fix",
            "sha256": hashlib.sha256(fixed.path.read_bytes()).hexdigest(),
            "decision": "D-028",
        },
        {"template": "b-other", "change": "drop", "sha256": None, "decision": "D-028"},
    ]
    (folder / mk.LOG).write_text("".join(json.dumps(r) + "\n" for r in log), encoding="utf-8")
    assert mk.counted([fixed], folder, tmp_path) == [fixed]
    with pytest.raises(mk.MarkerError, match="b-other"):
        mk.counted([fixed, other], folder, tmp_path)  # dropped, yet still in the pool
    assert mk.dropped(folder) == {"b-other"}  # a defect fix is no drop
    assert mk.dropped(tmp_path / "elsewhere") == frozenset()  # no log, nothing dropped
    (folder / mk.MARKER).unlink()  # the mutation runner's copy: the log without the marker
    assert mk.dropped(folder) == {"b-other"}
    (folder / mk.LOG).write_text("\n{\n", encoding="utf-8")
    with pytest.raises(mk.MarkerError, match="line 2 is not JSON"):
        mk.dropped(folder)


def test_log_change_computes_the_hash_and_refuses_what_the_rules_refuse(tmp_path: Path) -> None:
    folder = tree(tmp_path)
    first = tp.load(write(folder))
    other = tp.load(write(folder, id="b-other", family="b-other"))
    with pytest.raises(mk.MarkerError, match="before the marker"):
        mk.log_change("data/feasibility/v1/design.json", "D-027", [], directory=folder, root=tmp_path)
    mk.write(mk.text([first, other], tmp_path), folder)
    (tmp_path / "data/feasibility/v1/design.json").write_text("new\n", encoding="utf-8", newline="\n")
    row = mk.log_change("data/feasibility/v1/design.json", "D-027, A2.4", [], directory=folder, root=tmp_path)
    assert row == {
        "file": "data/feasibility/v1/design.json",
        "sha256": sha("new\n"),
        "decision": "D-027, A2.4",
    }
    fixed = tp.load(write(folder, frame="How many activities does ADB list for its project {project}?"))
    row = mk.log_change(
        "b-activities", "D-028", [fixed], change="defect fix", directory=folder, root=tmp_path
    )
    assert row["sha256"] == hashlib.sha256(fixed.path.read_bytes()).hexdigest()
    other.path.unlink()
    assert (
        mk.log_change("b-other", "D-028", [fixed], change="drop", directory=folder, root=tmp_path)["sha256"]
        is None
    )
    assert mk.counted([fixed], folder, tmp_path) == [fixed]
    for name, change in (("b-activities", "rewrite"), ("README.md", ""), ("b-activities", "drop")):
        with pytest.raises(mk.MarkerError):
            mk.log_change(name, "D-028", [fixed], change=change, directory=folder, root=tmp_path)
    with pytest.raises(mk.MarkerError, match="cite an entry"):
        mk.log_change("data/feasibility/v1/design.json", "D-099", [], directory=folder, root=tmp_path)
    assert len((folder / mk.LOG).read_text(encoding="utf-8").splitlines()) == 3  # refused lines never written


def test_a_drop_stays_a_drop_and_only_a_hashed_file_is_taken_away(tmp_path: Path) -> None:
    """G6: a dropped template never returns, by log_change or by a line written by hand; a null line takes
    away only a file the marker or an earlier line hashed; a log left without its last newline stays whole."""
    folder = tree(tmp_path)
    first = tp.load(write(folder))
    other = tp.load(write(folder, id="b-other", family="b-other"))
    mk.write(mk.text([first, other], tmp_path), folder)
    assert [p.name for p in folder.iterdir() if p.name.startswith("POOL")] == [mk.MARKER]  # no temporary left
    kept = other.path.read_bytes()
    other.path.unlink()
    mk.log_change("b-other", "D-028", [first], change="drop", directory=folder, root=tmp_path)
    other.path.write_bytes(kept)
    with pytest.raises(mk.MarkerError, match="never returns"):
        mk.log_change(
            "b-other", "D-028", [first, other], change="defect fix", directory=folder, root=tmp_path
        )
    log = folder / mk.LOG
    dropped = log.read_bytes()
    back = line(
        template="b-other", change="defect fix", sha256=hashlib.sha256(kept).hexdigest(), decision="D-028"
    )
    log.write_bytes(dropped + back.encode())
    with pytest.raises(mk.MarkerError, match="never returns"):
        mk.counted([first, other], folder, tmp_path)
    log.write_bytes(dropped)
    with pytest.raises(mk.MarkerError, match="nothing hashed it"):
        mk.log_change("src/kglab/feasibility/c.py", "D-028", [first], directory=folder, root=tmp_path)
    (tmp_path / "src/kglab/feasibility/b.py").unlink()
    log.write_bytes(dropped.rstrip(b"\n"))  # a hand edit that lost the last newline
    row = mk.log_change("src/kglab/feasibility/b.py", "D-028", [first], directory=folder, root=tmp_path)
    assert row["sha256"] is None
    assert [json.loads(x)["sha256"] for x in log.read_text(encoding="utf-8").splitlines()] == [None, None]
    assert mk.counted([first], folder, tmp_path) == [first]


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
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.setattr(tp, "TEMPLATES_DIR", tmp_path)  # where the command looks for, and writes, the marker
    monkeypatch.setattr(cli, "_feasibility_headings", lambda **_k: 0)
    monkeypatch.setattr(cli, "_feasibility_document_check", lambda *_a, **_k: 0)
    monkeypatch.setattr(world, "load", lambda _pool: SimpleNamespace(context=None, gold={}))
    monkeypatch.setattr(authoring, "run", lambda *_a: (["a-x  done, passing 9"], False))
    assert cli.main(["feasibility", "--complete-pool"]) == 2
    captured = capsys.readouterr()
    assert "a-x  done, passing 9" in captured.out
    assert "the pool is not complete: the authoring run" in captured.err
    assert not (tmp_path / mk.MARKER).exists()
    monkeypatch.setattr(cli, "_feasibility_document_check", lambda *_a, **_k: 1)  # stale against the texts
    assert cli.main(["feasibility", "--complete-pool"]) == 2
    assert "a local results file is not what the texts give" in capsys.readouterr().err
    (tmp_path / mk.LOG).write_text("", encoding="utf-8")
    assert cli.main(["feasibility", "--complete-pool"]) == 2
    assert "written once" in capsys.readouterr().err


def test_log_change_refuses_before_the_marker(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.setattr(tp, "TEMPLATES_DIR", tmp_path)
    args = ["feasibility", "--log-change", "data/feasibility/v1/design.json", "--decision", "D-027, A2.4"]
    assert cli.main(args) == 2
    assert "before the marker nothing is logged" in capsys.readouterr().err


def test_complete_pool_writes_the_marker_once_every_rule_holds(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.setattr(tp, "TEMPLATES_DIR", tmp_path)
    monkeypatch.setattr(cli, "_feasibility_headings", lambda **_k: 0)
    monkeypatch.setattr(cli, "_feasibility_document_check", lambda *_a, **_k: 0)
    designed: list[list[str]] = []
    texts: list[list[str]] = []

    def design(written: list[tp.Template]) -> tuple[None, None, str]:
        designed.append([t.id for t in written])
        return None, None, "design\n"

    def text(pool: list[tp.Template]) -> str:
        texts.append([t.id for t in pool])
        return '{"complete": true}\n'

    monkeypatch.setattr(cli, "_feasibility_design", design)
    monkeypatch.setattr(world, "load", lambda _pool: SimpleNamespace(context=None, gold=GOLD))
    monkeypatch.setattr(authoring, "run", lambda *_a: (["a-x  done, passing 9"], True))
    monkeypatch.setattr(documents, "read_index", list)
    monkeypatch.setattr(frame_kinds, "instrument_codes", lambda path: {"P1": path.name})
    seen: list[mk.Ready] = []

    def refusal(_pool: object, ready: mk.Ready) -> None:
        seen.append(ready)

    monkeypatch.setattr(mk, "refusal", refusal)
    monkeypatch.setattr(mk, "text", text)
    assert cli.main(["feasibility", "--complete-pool"]) == 0
    out = capsys.readouterr().out
    assert "a-x  done, passing 9" in out
    assert "pool complete: " in out
    assert (tmp_path / mk.MARKER).read_bytes() == b'{"complete": true}\n'
    assert (seen[0].authoring_done, seen[0].gold, seen[0].design, seen[0].index) == (
        True,
        GOLD,
        "design\n",
        (),
    )
    written = [t.id for t in tp.load_pool()]
    assert texts == designed == [written]  # the whole written pool, hashed and designed
    assert seen[0].e_dropped == tp.e_dropped()  # the committed drop list, never a stand-in
    assert seen[0].codes == {"P1": "worldbank.jsonl"}  # the normalised World Bank records' codes
    assert cli.main(["feasibility", "--complete-pool"]) == 2  # once
    assert "written once" in capsys.readouterr().err


def test_log_change_passes_the_name_decision_and_change(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.setattr(tp, "TEMPLATES_DIR", tmp_path)
    calls: list[tuple[object, ...]] = []

    def log_change(name: str, decision: str, pool: list[tp.Template], *, change: str) -> dict[str, object]:
        calls.append((name, decision, change))
        assert [t.id for t in pool] == [t.id for t in tp.load_pool()]  # the written pool
        return {"template": name, "change": change, "sha256": None, "decision": decision}

    monkeypatch.setattr(mk, "log_change", log_change)
    args = ["feasibility", "--log-change", "b-x", "--decision", "D-027, A2.4", "--change", "drop"]
    assert cli.main(args) == 0
    assert calls == [("b-x", "D-027, A2.4", "drop")]
    assert 'logged in POOL-log.jsonl: {"change": "drop", "decision": "D-027, A2.4"' in capsys.readouterr().out
    assert cli.main(["feasibility", "--log-change", "data/feasibility/v1/design.json"]) == 0
    assert calls[-1] == ("data/feasibility/v1/design.json", "", "")  # the marker module refuses a bare one


def test_a_refused_input_is_an_error_line_never_a_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from kglab.feasibility import ladder, run  # noqa: PLC0415

    def refused(*_a: object, **_k: object) -> None:
        raise ValueError("a replacement refused")

    monkeypatch.setattr(world, "load", refused)
    assert cli.main(["feasibility", "--authoring", "--only", "a-actual-end-date"]) == 2
    assert "a replacement refused" in capsys.readouterr().err
    monkeypatch.setattr(world, "load", lambda _pool: SimpleNamespace(context=None, maps=None, world=None))
    monkeypatch.setattr(run, "evaluate_pool", lambda *_a: {})

    def ladder_refuses(*_a: object, **_k: object) -> None:
        raise ladder.LadderError("more drawn instances than planned")

    monkeypatch.setattr(run, "census", ladder_refuses)
    monkeypatch.setattr("kglab.feasibility.instances.rerunner", lambda _c: None)
    with pytest.raises(cli.InputError, match="LadderError: more drawn instances than planned"):
        cli._feasibility_census([])
