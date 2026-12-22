"""The scorer (EVAL_DESIGN section 3): exact match, numbers within 0.5%, sets, (f) abstention, failures."""

from __future__ import annotations

from typing import Any

from kglab.eval import score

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
