"""The write-time screen: long strings, words copied from a source shown, and names are withheld."""

from __future__ import annotations

import json
from pathlib import Path

from kglab.eval import canonical, sha256_text
from kglab.eval.cache import Cache, KeyFields, Record
from kglab.eval.runner import store
from kglab.eval.screen import ANSWER_WORDS, Screen

SOURCE = (
    "The irrigation scheme rehabilitated forty canals across the northern valley and trained local water user"
    " associations in maintenance during the first phase of the operation."
)
FACT = (
    "Northern Valley Irrigation and Water Users Associations Support Project Additional Financing Phase Two"
)


def _answer(**kw: list[str]) -> dict[str, object]:
    return {"answer": [], "abstain": False, "citations": [], "quotes": []} | kw


def test_a_value_passes_and_a_copied_run_of_twelve_words_is_withheld() -> None:
    screen = Screen()
    shown = f"Question: what did it do?\n{SOURCE}"
    assert screen.problems(_answer(answer=["forty canals"]), local=SOURCE, shown=shown) == []
    copied = "rehabilitated forty canals across the northern valley and trained local water user associations"
    assert screen.problems(_answer(answer=[copied]), local=SOURCE, shown=shown) == [
        "answer 1 shares 12 words in a row with a source shown"
    ]
    # the same words in another case and with other punctuation are the same words
    assert screen.problems(_answer(citations=[copied.upper().replace(" ", ", ")]), local=SOURCE, shown=shown)
    # eleven words are not a copy
    assert screen.problems(_answer(answer=[" ".join(copied.split()[:11])]), local=SOURCE, shown=shown) == []


def test_words_the_prompt_shows_outside_the_sources_are_exempt() -> None:
    local = f"[wb-1]\nThe {FACT} closed in 2020."
    shown = f"Facts:\nwb-P1 | title | {FACT}\nSources:\n{local}\nQuestion: which project?"
    assert Screen().problems(_answer(answer=[FACT]), local=local, shown=shown) == []
    assert Screen().problems(_answer(answer=[FACT]), local=local, shown=local) != []


def test_a_long_answer_or_citation_is_withheld_and_quotes_are_left_to_their_caps() -> None:
    long = " ".join(["word"] * (ANSWER_WORDS + 1))
    assert Screen().problems(_answer(answer=["ok", long], citations=[long], quotes=[long])) == [
        f"answer 2 has {ANSWER_WORDS + 1} words (cap {ANSWER_WORDS})",
        f"citations 1 has {ANSWER_WORDS + 1} words (cap {ANSWER_WORDS})",
    ]


def test_names_are_withheld_in_every_field_and_the_reason_quotes_no_text() -> None:
    screen = Screen(known=frozenset({"amara quist"}))
    found = screen.problems(
        _answer(answer=["Amara Quist"], citations=["Mr. Quistgaard"], quotes=["write to a.q@example.org"])
    )
    assert found == [
        "answer 1 breaks the name rule known",
        "citations 1 breaks the name rule honorific",
        "quotes 1 breaks the name rule email",
    ]
    assert not any("Quist" in f or "example" in f for f in found)


def test_the_settings_hash_the_contact_list_without_holding_it() -> None:
    settings = Screen(known=frozenset({"amara quist"})).settings
    assert settings["known_names"] == 1
    assert settings["known_names_sha256"] == sha256_text(canonical(["amara quist"]))
    assert "amara" not in json.dumps(settings)
    assert Screen().settings["known_names_sha256"] != settings["known_names_sha256"]


def test_store_writes_a_screened_answer_as_refused_with_its_answer_withheld(tmp_path: Path) -> None:
    fields = KeyFields(
        "vector", "q1", "m@sha256:" + "0" * 64, {"seed": 42}, "t" * 64, (("wb-1", "s" * 64),), None
    )
    record = Record(fields, "ok", _answer(answer=["Dr. Quill"]), None, "o" * 64, 10, "stop")
    cache = Cache(tmp_path, "run-1")
    kept = store(cache, record, Screen())
    assert kept.status == "refused" and kept.answer is None
    assert kept.error == "q1: withheld: answer 1 breaks the name rule honorific"
    assert cache.get(record.key) == kept
    clean = Record(fields, "ok", _answer(answer=["wb-P1"]), None, "o" * 64, 10, "stop")
    assert store(Cache(tmp_path, "run-2"), clean, Screen()).status == "ok"
