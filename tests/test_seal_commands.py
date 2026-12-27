"""The ``kglab seal`` commands and the helpers behind them, run on synthetic rows in a temporary folder.

Nothing here reads ``data/``: every layer, manifest and run is built in ``tmp_path``, and the census, the
corpus and the person-name list are replaced where a command would reach for them.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from kglab import paths, questions, seal, tables
from kglab.eval import names, score

QUESTION = "Which project is document D-9 about?"
PASSING = "Document D-9 concerns which project?"
GOLD = {"type": "value", "datatype": "id", "values": ["wb-P1"], "labels": {"wb-P1": ["Road Project", "P1"]}}


def _row(item_id: str, category: str = "a", question: str = QUESTION) -> dict[str, Any]:
    return {
        "id": item_id,
        "split": "test",
        "category": category,
        "family": f"{category}-fam",
        "template": f"{category}-tpl",
        "slots": {"doc": "wds-9"},
        "surfaces": {"doc": "D-9"},
        "tags": ["none"],
        "question": question,
        "gold": GOLD,
    }


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The questions folder of the commands: ``layout("test")`` and ``layout("dev")`` point into it."""
    monkeypatch.setattr(seal, "QUESTIONS_DIR", tmp_path)
    return tmp_path


def _start(root: Path, rows: list[dict[str, Any]], split: str = "test") -> seal.Layout:
    lay = seal.layout(split, root)
    seal.read_salt(lay.folder, draw=True)
    seal.write_text(lay.canonical, seal.jsonl(rows))
    return lay


def _file(root: Path, lay: seal.Layout, per_id: dict[str, dict[str, Any]], name: str) -> Path:
    salt = seal.read_salt(lay.folder)
    path = root / name
    seal.write_text(path, seal.jsonl({"key": seal.key_of(salt, i)} | body for i, body in per_id.items()))
    return path


def _take(root: Path, lay: seal.Layout, texts: dict[str, str], draft: int = 1, name: str = "d.jsonl") -> None:
    path = _file(root, lay, {i: {"paraphrase": t} for i, t in texts.items()}, name)
    seal.cmd_take(argparse.Namespace(split=lay.split, what="drafts", file=path, draft=draft))


def _judge(
    root: Path, lay: seal.Layout, verdicts: dict[str, str], draft: int = 1, name: str = "v.jsonl"
) -> None:
    body = {i: {"verdict": v, "reason": "meaning" if v == "fail" else ""} for i, v in verdicts.items()}
    path = _file(root, lay, body, name)
    seal.cmd_take(argparse.Namespace(split=lay.split, what="verdicts", file=path, draft=draft))


def _built(root: Path, count: int = 2) -> tuple[seal.Layout, list[dict[str, Any]]]:
    """A test split drafted, verified and built: ``count`` base questions, every paraphrase verified."""
    rows = [
        _row(f"a-x|{n}", question=f"Which project is document D-9 about, case {n}?") for n in range(count)
    ]
    lay = _start(root, rows)
    _take(root, lay, {r["id"]: PASSING for r in rows})
    _judge(root, lay, {r["id"]: "pass" for r in rows})
    assert seal.cmd_build(argparse.Namespace(split="test")) == 0
    return lay, rows


def _no_gold_set(root: Path) -> None:
    assert not (root / "sealed" / seal.OWNER_VERDICTS).exists()


# --- small helpers -------------------------------------------------------------------------------------


def test_the_salt_must_exist_unless_it_is_drawn_and_is_then_kept(tmp_path: Path) -> None:
    with pytest.raises(seal.SealError, match="materialise first"):
        seal.read_salt(tmp_path / "sealed")
    drawn = seal.read_salt(tmp_path / "sealed", draw=True)
    assert len(drawn) == 64 and int(drawn, 16) >= 0
    assert seal.read_salt(tmp_path / "sealed") == drawn
    assert seal.read_salt(tmp_path / "sealed", draw=True) == drawn  # drawn once, never again


def test_gold_strings_hold_values_labels_and_a_single_value() -> None:
    gold = {"values": ["a", " "], "labels": {"a": ["Alpha", "A"]}, "value": 7}
    assert seal.gold_strings(gold) == ["a", "Alpha", "A", "7"]
    assert seal.gold_strings({"type": "absent"}) == []


def test_a_draft_number_out_of_range_is_refused_before_anything_is_read(tmp_path: Path) -> None:
    lay = seal.layout("test", tmp_path)  # no salt, no layers: the range is checked first
    for draft in (0, seal.MAX_DRAFTS + 1):
        with pytest.raises(seal.SealError, match="is not 1 to 3"):
            seal.take_drafts(lay, tmp_path / "none.jsonl", draft)


def test_surfaces_are_the_printed_form_of_each_slot_or_an_error() -> None:
    template = SimpleNamespace(
        id="t1",
        slots=[
            SimpleNamespace(name="doc", type="doc", surface="id"),
            SimpleNamespace(name="yr", type="year", surface="n"),
        ],
    )
    printed = {("doc", "id", "wds-9"): "D-9", ("year", "n", "2020"): "2020"}
    surfaces = SimpleNamespace(printed=lambda t, s, v: printed.get((t, s, v)))
    assert seal.surfaces_of(template, {"doc": "wds-9", "yr": "2020"}, surfaces) == {
        "doc": "D-9",
        "yr": "2020",
    }
    with pytest.raises(seal.SealError, match="t1: a slot has no single printed surface"):
        seal.surfaces_of(template, {"doc": "wds-9", "yr": "1999"}, surfaces)


def test_the_canonical_rows_are_the_censuss_rows_with_their_printed_surfaces(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    template = SimpleNamespace(id="t1", slots=[SimpleNamespace(name="doc", type="doc", surface="id")])
    outcome = SimpleNamespace(outcome=SimpleNamespace(template="t1"))
    context = SimpleNamespace(surfaces=SimpleNamespace(printed=lambda t, s, v: f"printed-{v}"))
    seen: dict[str, Any] = {}

    def select(found: Any, pool: Any, world: Any) -> dict[str, Any]:
        seen["select"] = (found, world)
        return {"test": SimpleNamespace(by_category={"b": [outcome]}), "dev": SimpleNamespace(by_category={})}

    monkeypatch.setattr(questions, "load_pool", lambda: [template])
    monkeypatch.setattr(
        questions, "census", lambda pool: ("found", SimpleNamespace(world="world", context=context))
    )
    monkeypatch.setattr(questions, "select", select)
    monkeypatch.setattr(questions, "CATEGORIES", ("a", "b"))
    monkeypatch.setattr(questions, "row", lambda p, by_id, ctx: {"id": "b|1", "slots": {"doc": "wds-9"}})
    assert seal.canonical_rows("test") == [
        {"id": "b|1", "slots": {"doc": "wds-9"}, "surfaces": {"doc": "printed-wds-9"}}
    ]
    assert seen["select"] == ("found", "world")


def test_the_drafting_input_can_be_limited_to_some_keys() -> None:
    rows = [_row("a|1"), _row("a|2")]
    one = seal.key_of("s" * 64, "a|2")
    items = [json.loads(x) for x in seal.drafting_input(rows, "s" * 64, keys=[one]).splitlines()]
    assert [i["key"] for i in items] == [one]
    assert seal.drafting_input(rows, "s" * 64, keys=[]) == ""


# --- the owner's pack read back ------------------------------------------------------------------------


def _pack(items: int, verdict: str, replacement: str = "", note: str = "") -> str:
    out = []
    for n in range(1, items + 1):
        out += [f"## {n}. key {n:016d}", "", "Question:   q", "", f"{seal._VERDICT_LINE} {verdict}"]
        out += [f"Note: {note}", f"Replacement: {replacement}", ""]
    return "\n".join(out)


def test_the_owner_pack_must_hold_the_drawn_number_of_items() -> None:
    with pytest.raises(seal.SealError, match="holds 2 items, not 3"):
        seal.owner_verdicts(_pack(2, "same"), n=3)
    assert [v["verdict"] for v in seal.owner_verdicts(_pack(3, "SAME", note="fine"), n=3)] == ["same"] * 3


def test_a_same_verdict_with_a_replacement_is_refused() -> None:
    with pytest.raises(seal.SealError, match=r"2 'same' item\(s\) have a replacement"):
        seal.owner_verdicts(_pack(2, "same", replacement="my wording"), n=2)
    kept = seal.owner_verdicts(_pack(2, "different", replacement="my wording", note="why"), n=2)
    assert kept[0] == {
        "item": "1",
        "key": f"{1:016d}",
        "verdict": "different",
        "note": "why",
        "replacement": "my wording",
    }


# --- the second copy -----------------------------------------------------------------------------------


def test_a_copy_inside_the_working_tree_is_refused_and_a_bad_read_back_is_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lay = _start(tmp_path, [_row("a|1")])
    inside = paths.REPO / "kglab-test-copy-never-made"
    with pytest.raises(seal.SealError, match="outside the working tree"):
        seal.copy_sealed(lay.folder, inside)
    assert not inside.exists()

    def damaged(src: Path, dst: Path) -> None:
        Path(dst).write_bytes(Path(src).read_bytes() + b"x")

    monkeypatch.setattr(shutil, "copy2", damaged)
    with pytest.raises(seal.SealError, match="does not read back as the original"):
        seal.copy_sealed(lay.folder, tmp_path / "copy")


# --- the status line of a split ------------------------------------------------------------------------


def test_the_status_follows_the_layers_that_exist(tmp_path: Path) -> None:
    test = seal.layout("test", tmp_path)
    assert seal._status(test) == "canonical; (e) gold provisional"
    seal.write_text(test.paraphrases, "")
    assert seal._status(test) == "drafting; (e) gold provisional"
    seal.write_text(test.questions, "")
    assert seal._status(test) == "built; (e) gold provisional"
    seal.write_text(test.folder / seal.E_STATE, "closed\n")
    assert seal._status(test) == "built; closed"
    dev = seal.layout("dev", tmp_path)
    assert seal._status(dev) == "canonical; rehearsal, never run"
    seal.write_text(dev.questions, "")
    assert seal._status(dev) == "built; rehearsal, never run"


def test_the_counts_are_printed_by_category_and_family(capsys: pytest.CaptureFixture[str]) -> None:
    seal._print_counts([_row("a|1"), _row("a|2"), _row("b|1", "b")])
    assert capsys.readouterr().out == "3 rows; by category {'a': 2, 'b': 1}; 2 families\n"


# --- materialise ---------------------------------------------------------------------------------------


def _materialise(split: str, check: bool = False) -> int:
    return seal.cmd_materialise(argparse.Namespace(split=split, check=check))


def test_materialise_writes_the_layer_once_and_check_compares_it_with_the_manifest(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [_row("a|1"), _row("e|1", "e")]
    monkeypatch.setattr(seal, "canonical_rows", lambda split: [dict(r) for r in rows])
    lay = seal.layout("test", root)
    assert _materialise("test", check=True) == 1  # no manifest yet
    assert "differs from the manifest" in capsys.readouterr().out
    assert not lay.canonical.exists()
    assert _materialise("test") == 0
    assert seal.read_jsonl(lay.canonical) == rows
    assert lay.input(1).is_file() and lay.manifest.is_file()
    assert json.loads(lay.manifest.read_text(encoding="utf-8"))["status"] == "canonical; (e) gold provisional"
    capsys.readouterr()
    assert _materialise("test", check=True) == 0
    assert "as recorded" in capsys.readouterr().out


def test_materialise_again_lets_only_an_e_row_move(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [_row("a|1"), _row("e|1", "e")]
    monkeypatch.setattr(seal, "canonical_rows", lambda split: [dict(r) for r in rows])
    assert _materialise("test") == 0
    lay = seal.layout("test", root)
    first_input = lay.input(1).read_text(encoding="utf-8")
    capsys.readouterr()
    rows[1] = _row("e|1", "e", question="A reworded anchor D-9?")
    assert _materialise("test") == 0
    assert "1 (e) row(s) changed" in capsys.readouterr().out
    assert seal.read_jsonl(lay.canonical)[1]["question"] == "A reworded anchor D-9?"
    assert lay.input(1).read_text(encoding="utf-8") == first_input  # the drafter's input is not rewritten
    rows[0] = _row("a|1", question="Another question about D-9?")
    with pytest.raises(seal.SealError, match=r"rows outside \(e\) changed"):
        _materialise("test")
    assert seal.read_jsonl(lay.canonical)[0]["question"] == QUESTION


def test_the_dev_rehearsal_must_reproduce_the_committed_dev_rows(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [_row("a|1")]
    committed = [{k: v for k, v in r.items() if k != "surfaces"} for r in rows]
    seal.write_text(root / "dev.jsonl", seal.jsonl(committed))
    monkeypatch.setattr(seal, "canonical_rows", lambda split: [dict(r) for r in rows])
    assert _materialise("dev") == 0
    assert seal.layout("dev", root).canonical.is_file()
    seal.write_text(root / "dev.jsonl", seal.jsonl([{**committed[0], "question": "Something else?"}]))
    with pytest.raises(seal.SealError, match=r"not the committed dev\.jsonl"):
        _materialise("dev")


# --- drafting, taking, verifying -----------------------------------------------------------------------


def test_a_later_draft_input_lists_the_items_that_need_it_with_their_reasons(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [_row("a|1"), _row("a|2"), _row("a|3")]
    lay = _start(root, rows)
    salt = seal.read_salt(lay.folder)
    _take(root, lay, {"a|1": QUESTION, "a|2": PASSING, "a|3": "D-9 is about which project?"})
    _judge(root, lay, {"a|2": "fail", "a|3": "pass"})
    assert seal.reasons(lay) == {
        seal.key_of(salt, "a|1"): ["unchanged"],
        seal.key_of(salt, "a|2"): ["verifier: meaning"],
        seal.key_of(salt, "a|3"): [],
    }
    capsys.readouterr()
    assert seal.cmd_input(argparse.Namespace(split="test", draft=2)) == 0
    items = [json.loads(x) for x in lay.input(2).read_text(encoding="utf-8").splitlines()]
    assert {i["key"]: i["reasons"] for i in items} == {
        seal.key_of(salt, "a|1"): ["unchanged"],
        seal.key_of(salt, "a|2"): ["verifier: meaning"],
    }
    assert "2 item(s)" in capsys.readouterr().out


def test_the_first_draft_input_has_no_reasons_and_covers_every_open_item(root: Path) -> None:
    lay = _start(root, [_row("a|1"), _row("a|2")])
    assert seal.cmd_input(argparse.Namespace(split="test", draft=1)) == 0
    items = [json.loads(x) for x in lay.input(1).read_text(encoding="utf-8").splitlines()]
    assert len(items) == 2 and all(sorted(i) == ["key", "question", "surfaces"] for i in items)


def test_reasons_are_empty_before_any_draft(root: Path) -> None:
    assert seal.reasons(_start(root, [_row("a|1")])) == {}


def test_the_commands_take_drafts_and_verdicts_and_write_the_manifest(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lay = _start(root, [_row("a|1"), _row("a|2")])
    _take(root, lay, {"a|1": PASSING, "a|2": "Which project is document D-9 about, if any?"})
    assert "drafts 1: {'hedge': 1, 'pass': 1, 'rows': 2}; manifest " in capsys.readouterr().out
    _judge(root, lay, {"a|1": "pass"})
    assert "verdicts 1: {'pass': 1}; manifest " in capsys.readouterr().out
    body = json.loads(lay.manifest.read_text(encoding="utf-8"))
    assert body["drafts"]["1"]["checks"] == {"hedge": 1, "pass": 1}
    assert body["drafts"]["1"]["verdicts"] == {"pass": 1}


def test_the_verify_input_command_writes_one_file_of_the_drafts_to_check(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lay = _start(root, [_row("a|1"), _row("a|2")])
    _take(root, lay, {"a|1": PASSING, "a|2": PASSING})
    capsys.readouterr()
    assert seal.cmd_verify_input(argparse.Namespace(split="test", draft=1)) == 0
    path = lay.folder / "verify-input-1.jsonl"
    assert len(seal.read_jsonl(path)) == 2
    assert "verify-input-1.jsonl: 2 item(s); " in capsys.readouterr().out


def test_status_counts_what_is_chosen_what_is_missing_and_the_check_codes(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lay = _start(root, [_row("a|1"), _row("a|2"), _row("a|3")])
    assert seal.cmd_status(argparse.Namespace(split="test")) == 0
    out = capsys.readouterr().out
    assert "3 base questions: 0 with a paraphrase (0 unverified)" in out
    assert "still needed: {'draft 1': 3}" in out and "lexical change" not in out
    _take(root, lay, {"a|1": PASSING, "a|2": "Which project is document D-9 about, if any?"})
    _judge(root, lay, {"a|1": "pass"})
    capsys.readouterr()
    assert seal.cmd_status(argparse.Namespace(split="test")) == 0
    out = capsys.readouterr().out
    assert "3 base questions: 1 with a paraphrase (0 unverified)" in out
    assert "still needed: {'draft 1': 1, 'draft 2': 1}" in out
    assert "check codes over every draft: {'hedge': 1}" in out
    assert "lexical change of the chosen: min " in out


# --- building ------------------------------------------------------------------------------------------


def test_build_writes_the_final_pair_and_a_manifest_that_check_accepts(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lay, rows = _built(root, 3)
    out = capsys.readouterr().out
    assert "6 items, 0 paraphrase(s) unverified; manifest " in out
    assert len(seal.read_jsonl(lay.questions)) == len(seal.read_jsonl(lay.gold)) == 6
    manifest = json.loads(lay.manifest.read_text(encoding="utf-8"))
    assert manifest["final"]["items"] == 6 and manifest["status"].startswith("built")
    assert seal.cmd_check(argparse.Namespace(split="test", copy=None)) == 0
    assert "match the manifest" in capsys.readouterr().out
    assert [r["id"] for r in rows] == [q["base_id"] for q in seal.read_jsonl(lay.questions)][::2]


def test_build_stops_for_a_council_when_a_question_has_no_usable_draft(root: Path) -> None:
    lay = _start(root, [_row("a|1"), _row("a|2")])
    for draft in (1, 2, 3):
        _take(
            root,
            lay,
            {"a|1": ""} | ({"a|2": PASSING} if draft == 1 else {}),
            draft=draft,
            name=f"d{draft}.jsonl",
        )
        if draft == 1:
            _judge(root, lay, {"a|2": "pass"})
    with pytest.raises(seal.SealError, match=r"1 base question\(s\) have no draft that passes the checks"):
        seal.cmd_build(argparse.Namespace(split="test"))
    assert not lay.questions.exists()


def test_build_stops_when_more_than_ten_paraphrases_are_unverified(root: Path) -> None:
    rows = [_row(f"a|{n}") for n in range(seal.MAX_UNVERIFIED + 1)]
    lay = _start(root, rows)
    ids = {r["id"]: PASSING for r in rows}
    for draft in (1, 2, 3):
        _take(root, lay, ids, draft=draft, name=f"d{draft}.jsonl")
        _judge(root, lay, dict.fromkeys(ids, "fail"), draft=draft, name=f"v{draft}.jsonl")
    with pytest.raises(seal.SealError, match="11 paraphrases unverified, more than 10"):
        seal.cmd_build(argparse.Namespace(split="test"))
    assert not lay.questions.exists()


def test_a_flagged_paraphrase_is_built_and_counted_in_the_manifest(root: Path) -> None:
    lay = _start(root, [_row("a|1")])
    for draft in (1, 2, 3):
        text = f"Document D-9 concerns which project, take {draft}?"
        _take(root, lay, {"a|1": text}, draft=draft, name=f"d{draft}.jsonl")
        _judge(root, lay, {"a|1": "fail"}, draft=draft, name=f"v{draft}.jsonl")
    assert seal.cmd_build(argparse.Namespace(split="test")) == 0
    final = json.loads(lay.manifest.read_text(encoding="utf-8"))["final"]
    assert final["unverified"] == 1 and final["unverified_reasons"] == {"meaning": 1}
    assert seal.read_jsonl(lay.gold)[1]["unverified"] is True


def test_a_replacement_the_owner_wrote_is_used_in_the_state(root: Path) -> None:
    lay, rows = _built(root, 1)
    salt = seal.read_salt(lay.folder)
    verdict = {"key": seal.key_of(salt, rows[0]["id"]), "verdict": "different", "replacement": "Mine D-9?"}
    seal.write_text(lay.folder / seal.OWNER_VERDICTS, seal.jsonl([verdict]))
    _, chosen, _ = seal._state(lay)
    assert chosen[rows[0]["id"]] == seal.Chosen("Mine D-9?", 0, unverified=False, owner=True)


# --- the drafting log ----------------------------------------------------------------------------------


def test_the_log_records_a_session_by_its_hashes_and_never_its_text(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    drafting = root / "drafting"
    drafting.mkdir()
    (drafting / "paraphrase-draft.md").write_text("the prompt", encoding="utf-8")
    monkeypatch.setattr(seal, "DRAFTING_DIR", drafting)
    lay = _start(root, [_row("a|1")])
    inp, out = root / "in.jsonl", root / "out.jsonl"
    seal.write_text(inp, seal.jsonl([{"key": "1"}]))
    seal.write_text(out, seal.jsonl([{"key": "1", "paraphrase": PASSING}]))

    def log(time: str) -> int:
        return seal.cmd_log(
            argparse.Namespace(
                split="test",
                time=time,
                role="drafter",
                draft=1,
                model="some-model",
                prompt="paraphrase-draft.md",
                input=inp,
                output=out,
                note="a note",
            )
        )

    assert log("2026-12-24T10:00:00Z") == 0
    assert log("2026-12-24T11:00:00Z") == 0
    entries = seal.read_jsonl(lay.log)
    assert [e["time"] for e in entries] == ["2026-12-24T10:00:00Z", "2026-12-24T11:00:00Z"]
    assert entries[0]["prompt_sha256"] == seal.sha256_text("the prompt")
    assert entries[0]["input_sha256"] == seal.sha256_file(inp) and entries[0]["output_rows"] == 1
    assert PASSING not in lay.log.read_text(encoding="utf-8")
    assert "logged drafter 1; manifest " in capsys.readouterr().out
    assert len(json.loads(lay.manifest.read_text(encoding="utf-8"))["drafting_log"]) == 2


# --- the overlap and name scans ------------------------------------------------------------------------

LONG = "Which of the long running regional road upgrade projects is document D-9 about in the programme?"
UNRELATED = "An unrelated document about something else entirely, sharing no run of twelve words."


def _scan_env(root: Path, monkeypatch: pytest.MonkeyPatch, corpus: str | None, known: frozenset[str]) -> None:
    folder = root / "corpus"
    if corpus is not None:
        folder.mkdir()
        (folder / "doc-1.txt").write_text(corpus, encoding="utf-8")
    tables_dir = root / "tables"
    tables_dir.mkdir()
    monkeypatch.setattr(seal, "CORPUS_TEXT", folder)
    monkeypatch.setattr(tables, "TABLES_DIR", tables_dir)
    monkeypatch.setattr(names, "known_names", lambda: known)


def test_the_scan_needs_a_local_corpus(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _start(root, [_row("a|1")])
    _scan_env(root, monkeypatch, None, frozenset())
    with pytest.raises(seal.SealError, match="no local corpus"):
        seal.cmd_scan(argparse.Namespace(split="test"))


def test_a_clean_scan_prints_counts_and_returns_zero(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _start(root, [_row("a|1", question=LONG)])
    _scan_env(root, monkeypatch, UNRELATED, frozenset())
    assert seal.cmd_scan(argparse.Namespace(split="test")) == 0
    out = capsys.readouterr().out
    assert "1 layer file(s) against 1 documents: 0 overlap(s)" in out
    assert "1 question and paraphrase texts: person-name rule hits {}" in out
    assert LONG not in out


def test_a_twelve_word_overlap_with_the_corpus_fails_the_scan(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _start(root, [_row("a|1", question=LONG)])
    _scan_env(root, monkeypatch, f"A report says: {LONG} It goes on.", frozenset())
    assert seal.cmd_scan(argparse.Namespace(split="test")) == 1
    assert "1 overlap(s)" in capsys.readouterr().out


def test_a_known_person_name_in_a_paraphrase_fails_the_scan(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    lay = _start(root, [_row("a|1")])
    _take(root, lay, {"a|1": "Document D-9 concerns which project, Alice Wonderland?"})
    _scan_env(root, monkeypatch, UNRELATED, frozenset({"alice wonderland"}))
    capsys.readouterr()
    assert seal.cmd_scan(argparse.Namespace(split="test")) == 1
    out = capsys.readouterr().out
    assert "2 question and paraphrase texts: person-name rule hits {'known': 1}" in out
    assert "Alice" not in out


# --- the owner's check ---------------------------------------------------------------------------------


def _fill(pack: str, different: int, replacement: str = "Document D-9 concerns which project, again?") -> str:
    out, seen = [], 0
    for line in pack.splitlines():
        if line.startswith(seal._VERDICT_LINE):
            seen += 1
            line = f"{line}{'different' if seen <= different else 'same'}"  # noqa: PLW2901
        elif line.startswith("Replacement:") and seen <= different:
            line = f"{line}{replacement}"  # noqa: PLW2901
        out.append(line)
    return "\n".join(out)


def test_the_owner_pack_is_offered_once_and_only_after_the_pair_is_built(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _start(root, [_row("a|1")])
    with pytest.raises(seal.SealError, match="build the final pair first"):
        seal.cmd_owner_pack(argparse.Namespace())
    shutil.rmtree(root / "sealed")
    lay, _ = _built(root, 50)
    capsys.readouterr()
    assert seal.cmd_owner_pack(argparse.Namespace()) == 0
    assert "40 items written to " in capsys.readouterr().out
    assert (lay.folder / seal.OWNER_PACK).read_text(encoding="utf-8").count(seal._VERDICT_LINE) == 40
    with pytest.raises(seal.SealError, match="the pack is offered once"):
        seal.cmd_owner_pack(argparse.Namespace())


@pytest.mark.parametrize(
    ("different", "head", "next_step"), [(0, "check passed", False), (5, "check failed", True)]
)
def test_the_owner_take_reads_the_pack_back_and_heads_the_result(
    root: Path, capsys: pytest.CaptureFixture[str], different: int, head: str, next_step: bool
) -> None:
    lay, _ = _built(root, 50)
    seal.cmd_owner_pack(argparse.Namespace())
    pack = lay.folder / seal.OWNER_PACK
    pack.write_text(_fill(pack.read_text(encoding="utf-8"), different), encoding="utf-8")
    capsys.readouterr()
    assert seal.cmd_owner_take(argparse.Namespace()) == 0
    out = capsys.readouterr().out
    assert f"paraphrase {head}; manifest " in out and ("then: kglab seal build" in out) is next_step
    taken = seal.read_jsonl(lay.folder / seal.OWNER_VERDICTS)
    assert sum(v["verdict"] == "different" for v in taken) == different
    owner = json.loads(lay.manifest.read_text(encoding="utf-8"))["owner_check"]
    assert owner["owner_written"] == different and owner["failed"] is (different > seal.OWNER_LIMIT)
    with pytest.raises(seal.SealError, match="the check is taken once"):
        seal.cmd_owner_take(argparse.Namespace())


def test_the_owner_take_refuses_other_keys_and_replacements_that_fail_the_checks(root: Path) -> None:
    lay, _ = _built(root, 50)
    seal.cmd_owner_pack(argparse.Namespace())
    pack = lay.folder / seal.OWNER_PACK
    original = pack.read_text(encoding="utf-8")
    first_key = next(x for x in original.splitlines() if x.startswith("## 1. key ")).split()[-1]
    altered = first_key[:-1] + ("0" if first_key[-1] != "0" else "1")
    pack.write_text(_fill(original, 0).replace(first_key, altered, 1), encoding="utf-8")
    with pytest.raises(seal.SealError, match="not the drawn items"):
        seal.cmd_owner_take(argparse.Namespace())
    no_surface = "Which project is it about, then?"  # D-9 is missing
    pack.write_text(_fill(original, 2, replacement=no_surface), encoding="utf-8")
    with pytest.raises(seal.SealError, match="fail the deterministic checks, by item") as caught:
        seal.cmd_owner_take(argparse.Namespace())
    assert "surface-missing" in str(caught.value) and "Which project" not in str(
        caught.value
    )  # item numbers and codes only
    _no_gold_set(root)


# --- check, copy, close --------------------------------------------------------------------------------


def test_check_reports_what_disagrees_and_returns_one(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lay, _ = _built(root, 2)
    copy = root / "copy"
    assert seal.cmd_copy(argparse.Namespace(to=copy)) == 0
    assert "file(s) copied and read back" in capsys.readouterr().out
    assert seal.cmd_check(argparse.Namespace(split="test", copy=copy)) == 0
    assert "the copy matches the folder" in capsys.readouterr().out
    lay.paraphrases.write_text(lay.paraphrases.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert seal.cmd_check(argparse.Namespace(split="test", copy=None)) == 1
    assert "does not match the manifest: {'layer differs': 1" in capsys.readouterr().out


def test_close_e_needs_the_default_flag(root: Path) -> None:
    _built(root, 1)
    with pytest.raises(seal.SealError, match="only --default is built"):
        seal.cmd_close_e(argparse.Namespace(default=False))


# --- scoring with a gold file --------------------------------------------------------------------------


def _scored(question_id: str, category: str = "a", outcome: str = "correct") -> score.Scored:
    return score.Scored(question_id, category, 0, outcome, False, 1.0 if outcome == "correct" else 0.0)


def _score_env(root: Path, monkeypatch: pytest.MonkeyPatch, split: str) -> tuple[Path, Path, Path]:
    run = root / "runs" / "run-1"
    run.mkdir(parents=True)
    (run / "manifest.json").write_text(json.dumps({"split": split, "repeat": 1}), encoding="utf-8")
    questions_path, gold_path = root / "q.jsonl", root / "g.jsonl"
    asked = [
        {"id": "a|1", "base_id": "a|1", "variant": "canonical"},
        {"id": "a|1~p", "base_id": "a|1", "variant": "paraphrase"},
    ]
    seal.write_text(questions_path, seal.jsonl(asked))
    seal.write_text(gold_path, seal.jsonl([{"id": "a|1", "gold": GOLD}, {"id": "a|1~p", "gold": GOLD}]))
    monkeypatch.setattr(score, "checked_questions", lambda run_dir, path: seal.read_jsonl(path))
    return run, questions_path, gold_path


def test_scoring_joins_the_gold_by_id_and_lists_every_item(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run, q, g = _score_env(root, monkeypatch, "dev")
    seen: dict[str, Any] = {}

    def score_run(run_dir: Path, joined: list[dict[str, Any]], repeat: int) -> list[score.Scored]:
        seen["joined"], seen["repeat"] = joined, repeat
        return [_scored("a|1"), _scored("a|1~p", outcome="wrong")]

    monkeypatch.setattr(score, "score_run", score_run)
    body = seal.score_with_gold(run, q, g)
    assert seen["repeat"] == 1 and all(r["gold"] == GOLD for r in seen["joined"])
    assert body["run_id"] == "run-1"
    assert body["questions_sha256"] == seal.sha256_file(q) and body["gold_sha256"] == seal.sha256_file(g)
    assert [(i["question_id"], i["base_id"], i["variant"], i["outcome"]) for i in body["items"]] == [
        ("a|1", "a|1", "canonical", "correct"),
        ("a|1~p", "a|1", "paraphrase", "wrong"),
    ]
    assert body["summary"]["a"]["items"] == 2 and body["summary"]["a"]["correct"] == 1


def test_scoring_on_test_needs_the_gold_file_acceptance_names(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run, q, g = _score_env(root, monkeypatch, "test")
    monkeypatch.setattr(
        score, "score_run", lambda run_dir, joined, repeat: [_scored("a|1"), _scored("a|1~p")]
    )
    acceptance = root / "acceptance.yaml"
    monkeypatch.setattr(seal, "ACCEPTANCE", acceptance)
    acceptance.write_text(f"sealed:\n  test_gold_sha256: {'0' * 64}\n", encoding="utf-8")
    with pytest.raises(seal.SealError, match=r"sealed\.test_gold_sha256"):
        seal.score_with_gold(run, q, g)
    acceptance.write_text(f"sealed:\n  test_gold_sha256: {seal.sha256_file(g)}\n", encoding="utf-8")
    assert seal.score_with_gold(run, q, g)["gold_sha256"] == seal.sha256_file(g)


def test_scoring_refuses_a_gold_id_twice(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run, q, g = _score_env(root, monkeypatch, "dev")
    twice = [{"id": "a|1", "gold": GOLD}, {"id": "a|1", "gold": GOLD}, {"id": "a|1~p", "gold": GOLD}]
    seal.write_text(g, seal.jsonl(twice))
    with pytest.raises(seal.SealError, match="same ids, each once"):
        seal.score_with_gold(run, q, g)


def test_the_score_command_writes_score_json_and_prints_each_category(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run, q, g = _score_env(root, monkeypatch, "dev")
    monkeypatch.setattr(
        score,
        "score_run",
        lambda run_dir, joined, repeat: [_scored("a|1"), _scored("a|1~p", outcome="wrong")],
    )
    args = argparse.Namespace(root=run.parent, run_id="run-1", questions=q, gold=g)
    assert seal.cmd_score(args) == 0
    written = json.loads((run / "score.json").read_text(encoding="utf-8"))
    assert written["run_id"] == "run-1" and len(written["items"]) == 2
    assert "(a) 2 items: correct 1, wrong 1" in capsys.readouterr().out


# --- running a command ---------------------------------------------------------------------------------


def test_a_command_that_succeeds_returns_its_own_code() -> None:
    assert seal.run_command(SimpleNamespace(seal_func=lambda a: 0, split="test")) == 0
    assert seal.run_command(SimpleNamespace(seal_func=lambda a: 3, split="dev")) == 3


def test_the_seal_commands_are_registered_in_the_parser(tmp_path: Path) -> None:
    parser = argparse.ArgumentParser()
    seal.add_parser(parser.add_subparsers(dest="command", required=True), tmp_path)
    args = parser.parse_args(["seal", "take-drafts", "--split", "dev", "--file", "f.jsonl", "--draft", "2"])
    assert args.seal_func is seal.cmd_take and args.what == "drafts" and args.draft == 2
    args = parser.parse_args(["seal", "score", "--run-id", "r", "--questions", "q", "--gold", "g"])
    assert args.seal_func is seal.cmd_score and args.root == tmp_path and args.split == "test"
    assert parser.parse_args(["seal", "close-e", "--default"]).seal_func is seal.cmd_close_e
    assert parser.parse_args(["seal", "check", "--split", "test"]).copy is None
    with pytest.raises(SystemExit):
        parser.parse_args(["seal", "input", "--split", "dev", "--draft", "1"])  # a later draft only
