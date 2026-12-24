"""The sealed test split's layers, checks, choice and build (D-033 step 8), on synthetic rows only."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from kglab import paths, seal
from kglab.eval import score
from kglab.eval.runner import QUESTION_FIELDS

GOLD_A = {"type": "value", "datatype": "id", "values": ["wb-P1"], "labels": {"wb-P1": ["Road Project", "P1"]}}


def _row(
    item_id: str, category: str = "a", question: str = "Which project is document D-9 about?"
) -> dict[str, Any]:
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
        "gold": GOLD_A if category != "f" else {"type": "absent"},
    }


def _layout(tmp_path: Path, rows: list[dict[str, Any]]) -> seal.Layout:
    lay = seal.layout("test", tmp_path)
    seal.read_salt(lay.folder, draw=True)
    seal.write_text(lay.canonical, seal.jsonl(rows))
    return lay


def _drafts(tmp_path: Path, lay: seal.Layout, texts: dict[str, str], name: str = "d.jsonl") -> Path:
    salt = seal.read_salt(lay.folder)
    path = tmp_path / name
    seal.write_text(
        path, seal.jsonl({"key": seal.key_of(salt, i), "paraphrase": t} for i, t in texts.items())
    )
    return path


def _verdicts(tmp_path: Path, lay: seal.Layout, verdicts: dict[str, str], name: str = "v.jsonl") -> Path:
    salt = seal.read_salt(lay.folder)
    path = tmp_path / name
    rows = ({"key": seal.key_of(salt, i), "verdict": v, "reason": "meaning"} for i, v in verdicts.items())
    seal.write_text(path, seal.jsonl(rows))
    return path


def test_the_layouts_keep_test_sealed_and_the_rehearsal_apart(tmp_path: Path) -> None:
    test, dev = seal.layout("test", tmp_path), seal.layout("dev", tmp_path)
    assert test.folder == tmp_path / "sealed"
    assert test.questions.name == "test-questions.jsonl"
    assert test.gold.name == "test-gold.jsonl"
    assert test.manifest == tmp_path / "test-manifest.json"
    assert dev.folder == tmp_path / "rehearsal"
    assert dev.canonical.name == "dev-canonical.jsonl"
    with pytest.raises(seal.SealError):
        seal.layout("train", tmp_path)


def test_the_sealed_folder_is_ignored_by_git() -> None:
    gitignore = (paths.REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "data/questions/v1/sealed/" in gitignore


def test_the_drafting_input_holds_a_key_the_question_and_surfaces_only() -> None:
    rows = [_row("a-x|1"), _row("f-y|2", "f", "When did project P2 close?")]
    items = [json.loads(x) for x in seal.drafting_input(rows, "s" * 64).splitlines()]
    assert [sorted(i) for i in items] == [["key", "question", "surfaces"]] * 2
    assert [i["key"] for i in items] == sorted(i["key"] for i in items)
    assert all("a-x" not in json.dumps(i) and "f-y" not in json.dumps(i) for i in items)
    assert seal.key_of("s" * 64, "a-x|1") != seal.key_of("t" * 64, "a-x|1")
    assert seal.key_of("s" * 64, "a-x|1").isdecimal() and len(seal.key_of("s" * 64, "a-x|1")) == 16


@pytest.mark.parametrize(
    ("paraphrase", "codes"),
    [
        ("Document D-9 concerns which project?", []),
        ("", ["empty"]),
        ("Which project is document D-9 about?", ["unchanged"]),
        ("Which project is document D 9 about, by its title?", ["surface-missing"]),
        ("Is document D-9 about the Road Project?", ["gold-added"]),
        ("In the lab's corpus, document D-9 concerns which project?", ["lab-name"]),
        ("Document D-9 concerns which project, if any?", ["hedge"]),
    ],
)
def test_the_deterministic_checks(paraphrase: str, codes: list[str]) -> None:
    assert seal.checks(_row("a-x|1"), paraphrase) == codes


def test_a_word_the_question_already_holds_is_not_added() -> None:
    row = _row("a-x|1", question="Whether document D-9 names the Road Project, which project is it?")
    assert (
        seal.checks(row, "Which project, the Road Project or another, is document D-9 about, whether or not?")
        == []
    )


def test_drafts_and_verdicts_are_taken_with_the_question_hash_and_refused_when_wrong(tmp_path: Path) -> None:
    lay = _layout(tmp_path, [_row("a-x|1"), _row("a-x|2")])
    found = seal.take_drafts(
        lay, _drafts(tmp_path, lay, {"a-x|1": "Document D-9 concerns which project?"}), 1
    )
    assert found == {"pass": 1, "rows": 1}
    layer = seal.read_jsonl(lay.paraphrases)
    assert layer[0]["question_sha256"] == seal.sha256_text("Which project is document D-9 about?")
    assert layer[0]["base_id"] == "a-x|1"
    with pytest.raises(seal.SealError, match="already drafted"):
        seal.take_drafts(lay, _drafts(tmp_path, lay, {"a-x|1": "Again?"}), 1)
    unknown = tmp_path / "u.jsonl"
    seal.write_text(unknown, seal.jsonl([{"key": "0" * 16, "paraphrase": "x"}]))
    with pytest.raises(seal.SealError, match="unknown"):
        seal.take_drafts(lay, unknown, 2)
    assert seal.take_verdicts(lay, _verdicts(tmp_path, lay, {"a-x|1": "pass"}), 1) == {"pass": 1}
    with pytest.raises(seal.SealError, match="given twice"):
        seal.take_verdicts(lay, _verdicts(tmp_path, lay, {"a-x|1": "pass"}), 1)
    with pytest.raises(seal.SealError, match="no checked draft"):
        seal.take_verdicts(lay, _verdicts(tmp_path, lay, {"a-x|2": "pass"}), 1)


def _layer(
    item: str, draft: int, codes: list[str], text: str = "p", question: str | None = None
) -> dict[str, Any]:
    q = question or _row(item)["question"]
    return {"key": item, "base_id": item, "draft": draft, "checks": codes, "paraphrase": text,
            "question_sha256": seal.sha256_text(q)}  # fmt: skip


def test_the_choice_takes_the_first_verified_draft_then_the_last_checked_one_flagged_then_stops() -> None:
    rows = [_row(f"a|{n}") for n in range(1, 9)]
    layer = [
        _layer("a|1", 1, [], "one"),
        _layer("a|2", 1, ["hedge"]),
        _layer("a|3", 1, [], "three-1"),
        _layer("a|4", 1, ["hedge"]),
        _layer("a|4", 2, ["hedge"]),
        _layer("a|4", 3, [], "four-3"),
        _layer("a|5", 1, ["empty"]),
        _layer("a|5", 2, ["empty"]),
        _layer("a|5", 3, ["empty"]),
        _layer("a|6", 1, [], "stale", question="An older question?"),
        _layer(
            "a|7", 1, [], "seven-1"
        ),  # D-035: passes the checks, fails the verifier; 2 and 3 fail the checks
        _layer("a|7", 2, ["hedge"]),
        _layer("a|7", 3, ["unchanged"]),
        _layer("a|8", 1, [], "eight-1"),  # fails the verifier, and draft 3 is not yet written
        _layer("a|8", 2, ["hedge"]),
    ]
    verdicts = [
        {"key": "a|1", "draft": 1, "verdict": "pass"},
        {"key": "a|4", "draft": 3, "verdict": "fail", "reason": "meaning"},
        {"key": "a|7", "draft": 1, "verdict": "fail", "reason": "ungrammatical"},
        {"key": "a|8", "draft": 1, "verdict": "fail", "reason": "meaning"},
    ]
    chosen, needs = seal.choose(rows, layer, verdicts)
    assert chosen == {
        "a|1": seal.Chosen("one", 1, unverified=False),
        "a|4": seal.Chosen("four-3", 3, unverified=True, reason="meaning"),
        "a|7": seal.Chosen("seven-1", 1, unverified=True, reason="ungrammatical"),
    }
    assert needs == {"a|2": "draft 2", "a|3": "verdict 1", "a|5": "stop", "a|6": "draft 1", "a|8": "draft 3"}


def test_the_final_pair_is_two_rows_a_base_or_nothing() -> None:
    rows = [_row("a-x|1"), _row("f-y|2", "f")]
    chosen = {"a-x|1": seal.Chosen("P one?", 1, False), "f-y|2": seal.Chosen("P two?", 3, True, "meaning")}
    questions_text, gold_text = seal.final_pair(rows, chosen)
    questions = [json.loads(x) for x in questions_text.splitlines()]
    gold = [json.loads(x) for x in gold_text.splitlines()]
    assert [q["id"] for q in questions] == ["a-x|1", "a-x|1~p", "f-y|2", "f-y|2~p"]
    assert [q["variant"] for q in questions] == ["canonical", "paraphrase"] * 2
    assert sorted(questions[1]) == sorted([*QUESTION_FIELDS, "base_id", "variant"])
    assert questions[1]["question"] == "P one?"
    assert gold[1]["gold"] == GOLD_A and gold[1]["base_id"] == "a-x|1"
    assert gold[3].get("unverified") is True and gold[3]["verifier_reason"] == "meaning"
    assert "unverified" not in gold[1] and "verifier_reason" not in gold[1]
    with pytest.raises(seal.SealError, match="1 of 2 base questions"):
        seal.final_pair(rows, {"a-x|1": chosen["a-x|1"]})


def test_the_salted_list_is_sorted_and_hides_ids() -> None:
    q, g = seal.final_pair([_row("a-x|1")], {"a-x|1": seal.Chosen("P?", 1, False)})
    one = seal.salted("a" * 64, q, g)
    assert one == sorted(one) and len(one) == 2
    assert seal.salted("b" * 64, q, g) != one
    assert all("a-x" not in h for h in one)


def test_the_owners_draw_is_fixed_by_its_seed() -> None:
    ids = [f"a|{n}" for n in range(300)]
    drawn = seal.owner_draw(ids)
    assert len(drawn) == seal.OWNER_N == 40
    assert drawn == seal.owner_draw(list(reversed(ids)))
    assert drawn != seal.owner_draw(ids, seed="another")


def test_only_e_rows_may_change() -> None:
    old = [_row("a|1"), _row("e|1", "e")]
    assert seal.only_e_changed(old, [_row("a|1"), _row("e|2", "e")])
    assert not seal.only_e_changed(old, [_row("a|9"), _row("e|1", "e")])


def test_the_second_copy_must_be_outside_the_tree_and_not_synced(tmp_path: Path) -> None:
    assert seal.copy_problem(paths.REPO / "x") == "the copy must be outside the working tree"
    assert (
        seal.copy_problem(tmp_path / "OneDrive" / "seal") == "the copy must not be in a cloud-synced folder"
    )
    assert seal.copy_problem(tmp_path / "seal") is None
    lay = _layout(tmp_path, [_row("a|1")])
    copied = seal.copy_sealed(lay.folder, tmp_path / "copy")
    assert copied == {p.name: seal.sha256_file(p) for p in lay.folder.iterdir()}


def test_the_manifest_holds_counts_and_hashes_but_no_item_text(tmp_path: Path) -> None:
    rows = [_row("a-x|1"), _row("b-y|2", "b")]
    lay = _layout(tmp_path, rows)
    seal.write_text(lay.input(1), seal.drafting_input(rows, seal.read_salt(lay.folder)))
    body = seal.manifest_body(lay, "canonical")
    text = json.dumps(body)
    assert body["counts"]["by_category"] == {"a": 1, "b": 1}
    assert body["layers"][lay.canonical.name]["rows"] == 2
    assert "final" not in body
    assert "document D-9" not in text and "a-x|1" not in text
    seal.write_text(lay.questions, "")
    seal.write_text(lay.gold, "")
    assert seal.manifest_body(lay, "built")["final"]["items"] == 0


def test_the_lexical_summary_counts_reorderings_and_weak_paraphrases() -> None:
    rows = [
        {"id": "x", "question": "What is the title of project P1?"},
        {"id": "y", "question": "Which code?"},
    ]
    finals = [
        {"base_id": "x", "variant": "canonical", "question": "What is the title of project P1?"},
        {"base_id": "x", "variant": "paraphrase", "question": "Of project P1, what is the title?"},
        {"base_id": "y", "variant": "paraphrase", "question": "Name the code, please?"},
    ]
    summary = seal.lexical_summary(rows, seal.jsonl(finals))
    assert summary["zero"] == 1 and summary["below_0_10"] == 1
    assert summary["min"] == 0.0 and summary["max"] == 0.75
    assert seal.lexical_summary(rows, "") == {}


def test_an_error_on_test_is_not_printed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(seal, "QUESTIONS_DIR", tmp_path)
    monkeypatch.setattr(
        seal,
        "layout",
        lambda split, root=tmp_path: seal.Layout(split, tmp_path, tmp_path / "m", tmp_path / "l"),
    )

    def boom(_: Any) -> int:
        raise seal.SealError("a-x|1: Which project is document D-9 about?")

    assert seal.run_command(SimpleNamespace(seal_func=boom, split="test")) == 1
    out = capsys.readouterr().out
    assert "D-9" not in out and "SealError" in out
    assert "D-9" in (tmp_path / seal.ERRORS).read_text(encoding="utf-8")
    assert seal.run_command(SimpleNamespace(seal_func=boom, split="dev")) == 1
    assert "D-9" in capsys.readouterr().out


def test_scoring_with_a_gold_file_refuses_files_that_disagree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = tmp_path / "run"
    run.mkdir()
    (run / "manifest.json").write_text(json.dumps({"split": "dev", "repeat": 1}), encoding="utf-8")
    q, g = tmp_path / "q.jsonl", tmp_path / "g.jsonl"
    seal.write_text(q, seal.jsonl([{"id": "a|1"}, {"id": "a|1~p"}]))
    seal.write_text(g, seal.jsonl([{"id": "a|1", "gold": GOLD_A}]))
    monkeypatch.setattr(score, "checked_questions", lambda run_dir, path: seal.read_jsonl(path))
    with pytest.raises(seal.SealError, match="same ids"):
        seal.score_with_gold(run, q, g)
    (run / "manifest.json").write_text(json.dumps({"split": "test", "repeat": 1}), encoding="utf-8")
    monkeypatch.setattr(seal, "ACCEPTANCE", tmp_path / "acceptance.yaml")
    with pytest.raises(seal.SealError, match=r"sealed\.test_gold_sha256"):
        seal.score_with_gold(run, q, g)


def test_the_verify_input_holds_checked_drafts_without_a_verdict(tmp_path: Path) -> None:
    lay = _layout(tmp_path, [_row("a-x|1"), _row("a-x|2"), _row("a-x|3")])
    texts = {
        "a-x|1": "Document D-9 concerns which project?",
        "a-x|2": "",
        "a-x|3": "D-9 is about which project?",
    }
    seal.take_drafts(lay, _drafts(tmp_path, lay, texts), 1)
    seal.take_verdicts(lay, _verdicts(tmp_path, lay, {"a-x|3": "pass"}), 1)
    items = [json.loads(x) for x in seal.verify_input(lay, 1).splitlines()]
    assert [sorted(i) for i in items] == [["key", "paraphrase", "question", "surfaces"]]
    assert items[0]["paraphrase"] == "Document D-9 concerns which project?"
