"""The scorer (EVAL_DESIGN section 3): exact match, numbers within 0.5%, sets, (f) abstention, failures."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from kglab.eval import score
from kglab.eval.runner import asked_sha256

ENTITY = {
    "type": "value",
    "datatype": "country",
    "values": ["country-KAZ"],
    "labels": {"country-KAZ": ["Kazakhstan", "KZ", "KAZ"]},
}
SUM = {"type": "sum", "datatype": "decimal", "values": ["1500000"], "unit": "USD"}
SET = {
    "type": "set",
    "datatype": "concept",
    "values": ["dac5-1", "dac5-2"],
    "labels": {"dac5-1": ["11110"], "dac5-2": ["11120"]},
}


def q(category: str, gold: dict[str, Any]) -> dict[str, Any]:
    return {"id": "x", "category": category, "gold": gold}


def ans(*values: str, abstain: bool = False) -> dict[str, Any]:
    return {"answer": list(values), "abstain": abstain, "citations": [], "quotes": []}


def test_entity_matches_a_name_or_code_case_and_space_folded() -> None:
    for given in ("Kazakhstan", " kazakhstan. ", "KZ", "kaz", "country-KAZ"):
        assert score.score(q("a", ENTITY), "ok", ans(given), None).outcome == "correct", given
    wrong = score.score(q("a", ENTITY), "ok", ans("Afghanistan"), None)
    assert (wrong.outcome, wrong.hallucination) == ("wrong", True)


def test_numbers_within_half_a_percent() -> None:
    assert score.score(q("c", SUM), "ok", ans("1,505,000"), None).outcome == "correct"
    assert score.score(q("c", SUM), "ok", ans("1,510,000"), None).outcome == "wrong"
    assert score.score(q("c", SUM), "ok", ans("1.5 to 2 million"), None).outcome == "wrong"  # two numbers


def test_sets_need_every_value_and_nothing_more() -> None:
    assert score.score(q("d", SET), "ok", ans("11120", "11110"), None).outcome == "correct"
    partial = score.score(q("d", SET), "ok", ans("11110"), None)
    assert partial.outcome == "wrong"
    assert partial.f1 is not None and abs(partial.f1 - 2 / 3) < 1e-9
    assert score.score(q("d", SET), "ok", ans("11110", "11120", "99999"), None).outcome == "wrong"


def test_abstaining_on_an_answerable_question_scores_zero_without_hallucinating() -> None:
    s = score.score(q("a", ENTITY), "ok", ans(abstain=True), None)
    assert (s.outcome, s.hallucination) == ("abstained", False)


def test_f_is_correct_only_when_abstaining_and_for_kg_only_with_a_valid_query() -> None:
    f = {"type": "absent", "kind": "absent-from-corpus", "twin": "a-x"}
    assert score.score(q("f", f), "ok", ans(abstain=True), None).outcome == "correct"
    assert score.score(q("f", f), "ok", ans(abstain=True), True).outcome == "correct"
    assert score.score(q("f", f), "ok", ans(abstain=True), False).outcome == "failed"  # broken SPARQL
    answered = score.score(q("f", f), "ok", ans("2019-01-01"), None)
    assert (answered.outcome, answered.hallucination) == ("wrong", True)


def test_a_malformed_or_refused_answer_fails_everywhere() -> None:
    f = {"type": "absent", "kind": "false-premise", "twin": "a-x"}
    for status in ("malformed", "refused"):
        assert score.score(q("a", ENTITY), status, None, None).outcome == "failed"
        assert score.score(q("f", f), status, None, None).outcome == "failed"


def test_e_is_left_to_the_judge() -> None:
    assert score.score(q("e", {"type": "narrative"}), "ok", ans("text"), None).outcome == "unscored"


def test_summary_counts_per_category() -> None:
    rows = [
        score.Scored("1", "a", 0, "correct", False, 1.0),
        score.Scored("2", "a", 0, "wrong", True, 0.0),
        score.Scored("3", "a", 0, "abstained", False, 0.0),
    ]
    a = score.summary(rows)["a"]
    assert (a["correct"], a["wrong"], a["abstained"], a["hallucinations"]) == (1, 1, 1, 1)
    assert a["accuracy"] == round(1 / 3, 4)


def test_a_failure_on_a_to_d_counts_zero_in_set_f1_as_an_abstention_does() -> None:
    failed = score.score(q("b", SET), "invalid", None, False)
    abstained = score.score(q("b", SET), "ok", ans(), None)
    assert (failed.outcome, failed.f1) == ("failed", 0.0)
    assert (abstained.outcome, abstained.f1) == ("abstained", 0.0)
    assert score.summary([failed, abstained])["b"]["set_f1_mean"] == 0.0


def test_abstaining_is_giving_no_value_whatever_the_flag_says() -> None:
    f = {"type": "absent", "kind": "false-premise", "twin": "a-x"}
    flagged = score.score(q("a", ENTITY), "ok", ans("Kazakhstan", abstain=True), None)
    assert (flagged.outcome, flagged.hallucination) == ("correct", False)
    wrong = score.score(q("a", ENTITY), "ok", ans("Peru", abstain=True), None)
    assert (wrong.outcome, wrong.hallucination) == ("wrong", True)
    on_f = score.score(q("f", f), "ok", ans("2019-01-01", abstain=True), None)
    assert (on_f.outcome, on_f.hallucination) == ("wrong", True)
    assert score.score(q("a", ENTITY), "ok", ans(abstain=False), None).outcome == "abstained"


def test_an_answer_repeated_counts_once() -> None:
    assert score.score(q("a", ENTITY), "ok", ans("KZ", "kz "), None).outcome == "correct"
    # one thing written two ways is two answers: the instruction asks for its id or its name, not both
    assert score.score(q("a", ENTITY), "ok", ans("KZ", "Kazakhstan"), None).outcome == "wrong"
    assert (
        score.score(q("b", SET), "ok", ans("11110", "dac5-1", "11120"), None).outcome == "wrong"
    )  # same twice
    assert score.score(q("b", SET), "ok", ans("11110", "11110", "11120"), None).outcome == "correct"


def test_set_matching_pairs_answers_and_values_at_best() -> None:
    values = ["x-1", "x-2"]
    shared = {
        "type": "set",
        "datatype": "concept",
        "values": values,
        "labels": {"x-1": ["Roads", "R1"], "x-2": ["Roads", "R2"]},  # two values share a name
    }
    # greedy pairing would give "Roads" to x-1 and leave "R1" unmatched; the best pairing matches both
    assert score.set_f1(["Roads", "R1"], values, shared) == 1.0


def test_a_single_value_gold_with_several_values_is_refused() -> None:
    bad = {"type": "value", "datatype": "country", "values": ["country-KAZ", "country-PER"], "labels": {}}
    try:
        score.score(q("a", bad), "ok", ans("KAZ"), None)
    except ValueError as exc:
        assert "exactly one value" in str(exc)
    else:
        raise AssertionError("not refused")


def _run(
    tmp: Path, items: list[tuple[str, int]], status: str = "complete", sha: str = "", **q_extra: Any
) -> Path:
    run = tmp / "r1"
    run.mkdir(parents=True)
    for n, (qid, rep) in enumerate(items):
        path = run / "items" / "aa" / f"aa{n}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        body = {"question_id": qid, "repeat": rep, "status": "ok", "answer": ans("KZ"), "validity": None}
        path.write_text(json.dumps(body), encoding="utf-8")
    manifest = {
        "status": status,
        "repeat": 1,
        "limit": None,
        "questions": {"file": "q.jsonl", "sha256": sha, **q_extra},
    }
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return run


def _questions(tmp: Path, gold: dict[str, Any] = ENTITY) -> Path:
    path = tmp / "q.jsonl"
    rows = [
        {
            "id": i,
            "split": "dev",
            "category": "a",
            "family": "f",
            "template": "t",
            "question": f"Q {i}?",
            "gold": gold,
        }
        for i in ("q1", "q2")
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
    return path


def test_scoring_refuses_an_unfinished_or_incomplete_run_or_other_questions(tmp_path: Path) -> None:
    qpath = _questions(tmp_path)
    sha = hashlib.sha256(qpath.read_bytes()).hexdigest()
    ok = _run(tmp_path, [("q1", 0), ("q2", 0)], sha=sha)
    rows = score.checked_questions(ok, qpath)
    assert [s.outcome for s in score.score_run(ok, rows)] == ["correct", "correct"]
    with pytest.raises(score.ScoringRefusedError, match="1 item\\(s\\) missing"):
        score.score_run(_run(tmp_path / "b", [("q1", 0)], sha=sha), rows)
    with pytest.raises(score.ScoringRefusedError, match="does not hold"):
        score.score_run(_run(tmp_path / "c", [("q1", 0), ("q2", 0), ("q9", 0)], sha=sha), rows)
    with pytest.raises(score.ScoringRefusedError, match="not complete"):
        score.checked_questions(_run(tmp_path / "d", [], status="running", sha=sha), qpath)
    other = _run(tmp_path / "e", [], sha="0" * 64)
    with pytest.raises(score.ScoringRefusedError, match="--gold-changed"):
        score.checked_questions(other, qpath)
    assert len(score.checked_questions(other, qpath, gold_changed=True)) == 2


def test_a_gold_change_is_accepted_when_the_run_recorded_what_it_asked(tmp_path: Path) -> None:
    asked = asked_sha256(_questions(tmp_path))
    relabelled = _questions(
        tmp_path, {**ENTITY, "labels": {"country-KAZ": ["Kazakhstan", "KZ", "KAZ", "Qazaqstan"]}}
    )
    run = _run(tmp_path, [], sha="0" * 64, asked_sha256=asked)
    assert len(score.checked_questions(run, relabelled)) == 2
    reworded = tmp_path / "q2.jsonl"
    reworded.write_text(
        relabelled.read_text(encoding="utf-8").replace("Q q1?", "Q q1 again?"), encoding="utf-8"
    )
    with pytest.raises(score.ScoringRefusedError, match="asks other questions"):
        score.checked_questions(run, reworded)
