"""The prompt templates, the one answer schema, and the closed_book arm."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

from kglab.eval import EvalError, arms, prompts
from kglab.eval.prompts import MalformedAnswerError
from tests._paths import REPO

QUESTION = arms.Question("q1", "dev", "a", "a-fam", "a-t1", "What is {this}?")


def test_the_one_instruction_says_answer_from_your_sources_or_abstain() -> None:
    text = prompts.template_text("instruction")
    assert text.startswith("Answer the question from your sources. ")
    assert "a value they give for another one is not the answer." in text
    assert "If your sources do not state the answer, abstain." in text
    for field in ("answer", "abstain", "citations", "quotes"):
        assert f'"{field}"' in text
    assert "20 words" in text  # under the 25-word cap the record checks (it cut no fewer quotes; prompts.py)
    for name in ("kg-grounding", "world bank", "iati", "corpus", "lab"):
        # no prompt names the lab or its corpus (EVAL_DESIGN section 1)
        assert not re.search(rf"\b{name}\b", text, re.IGNORECASE)


def test_the_passage_arms_say_how_a_fact_sheet_writes_a_thing_and_ask_for_its_id_or_its_name() -> None:
    # template 4's round: the vector arm had answered "Implementation (status-2)" (EVAL_DESIGN section 1)
    for name in ("vector", "hybrid_ppr"):
        text = prompts.template_text(name)
        assert (
            "a fact sheet writes a thing as its name followed by its id in round brackets" in text.casefold()
        )
        assert "id or its name, not both." in text


def test_a_template_sha_is_the_sha256_of_its_bytes() -> None:
    path = REPO / "eval" / "prompts" / "closed_book.txt"
    assert prompts.template_sha("closed_book") == hashlib.sha256(path.read_bytes()).hexdigest()
    assert prompts.template_sha("closed_book.txt") == prompts.template_sha("closed_book")


def test_a_template_with_a_carriage_return_is_refused(tmp_path: Path) -> None:
    (tmp_path / "x.txt").write_bytes(b"Question: {question}\r\n")
    with pytest.raises(EvalError, match="carriage return"):
        prompts.template_sha("x", tmp_path)


def test_a_template_is_read_once_per_process(tmp_path: Path) -> None:
    (tmp_path / "y.txt").write_bytes(b"First: {question}\n")
    first = prompts.template_sha("y", tmp_path)
    (tmp_path / "y.txt").write_bytes(b"Edited: {question}\n")
    assert prompts.template_sha("y", tmp_path) == first
    assert prompts.template_text("y", tmp_path) == "First: {question}\n"


def test_closed_book_adds_no_sources() -> None:
    arm = arms.ClosedBook()
    messages, chunks, sha = arm.prompt(QUESTION)
    assert chunks == ()
    assert arm.corpus_manifest_sha is None
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[0]["content"] == prompts.template_text("instruction")
    assert messages[1]["content"].endswith("\n\nQuestion: What is {this}?\n")  # the brace kept as it is
    assert "your only source is what you already know" in messages[1]["content"]  # memory, not documents
    assert "Cite nothing" in messages[1]["content"]
    assert sha == prompts.combined_sha(["instruction", "closed_book"])
    assert dict(arm.template_shas()) == {
        "instruction": prompts.template_sha("instruction"),
        "closed_book": prompts.template_sha("closed_book"),
    }
    assert arms.config_sha(arm) == arms.config_sha(arms.get("closed_book"))


def test_an_arm_not_built_yet_is_refused() -> None:
    with pytest.raises(EvalError, match="unknown arm 'no_such_arm'"):
        arms.get("no_such_arm")


def test_a_template_needs_exactly_one_question_slot() -> None:
    with pytest.raises(EvalError, match="exactly once"):
        prompts.fill("no slot", "q")


def test_the_schema_requires_four_fields_and_no_more() -> None:
    schema = prompts.ANSWER_SCHEMA
    assert schema["required"] == ["answer", "abstain", "citations", "quotes"]
    assert set(schema["properties"]) == set(schema["required"])
    assert schema["additionalProperties"] is False
    assert schema["properties"]["abstain"] == {"type": "boolean"}


def test_a_good_answer_parses() -> None:
    good = {"quotes": [], "answer": ["1", "2"], "abstain": False, "citations": ["c1"]}
    assert prompts.parse_answer(json.dumps(good)) == good


@pytest.mark.parametrize(
    ("content", "match"),
    [
        ("Rwanda", "not JSON"),
        ("", "not JSON"),
        ('["Rwanda"]', "not a JSON object but a list"),
        ('{"answer": ["x"], "abstain": false, "citations": []}', "missing field.*quotes"),
        ('{"answer": ["x"], "abstain": false, "citations": [], "quotes": [], "secret words": 1}', "1 field"),
        ('{"answer": ["x"], "abstain": "no", "citations": [], "quotes": []}', "abstain is not a boolean"),
        ('{"answer": "x", "abstain": false, "citations": [], "quotes": []}', "not a list of strings: answer"),
        ('{"answer": [1], "abstain": false, "citations": [], "quotes": [null]}', "answer, quotes"),
    ],
)
def test_a_malformed_answer_is_named_without_quoting_it(content: str, match: str) -> None:
    with pytest.raises(MalformedAnswerError, match=match) as info:
        prompts.parse_answer(content)
    assert "Rwanda" not in str(info.value)
    assert "secret" not in str(info.value)


def test_the_arms_whose_sources_carry_labels_cite_the_id_without_its_label() -> None:
    for name in ("hybrid_ppr", "kg_sparql_verbalise"):
        assert "each id alone, without its label." in prompts.template_text(name), name
    assert "without its label" not in prompts.template_text("vector")  # its passages carry no label
