"""Sentences naming people are dropped from free text (RESEARCH_NOTES F5)."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from kglab.normalise.privacy import drop_named_people


@pytest.mark.parametrize(
    ("text", "expected", "dropped"),
    [
        # the three in-scope World Bank cases, paraphrased with invented names
        (
            "Support reforms. Mr. Alder Quill is the co-task leader of this project.",
            "Support reforms.",
            1,
        ),
        (
            "Before FY09, Mr. Alder Quill was the co-task leader of this project. The aim is stability.",
            "The aim is stability.",
            1,
        ),
        (
            "Help those affected. Mr. Alder Quill and Ms. Bree Tamsin are the co-task leaders.",
            "Help those affected.",
            1,
        ),
        ("Dr. Bree Tamsin leads.", None, 1),  # nothing left: absent, not empty
        ("The TTL changed in 2010. Works continue.", "Works continue.", 1),
        ("The task team leader is new! Roads are built.", "Roads are built.", 1),
        ("Improve water supply. Reduce losses.", "Improve water supply. Reduce losses.", 0),
        ("Mrs Bree Tamsin", None, 1),  # no full stop after the honorific
        (None, None, 0),
    ],
)
def test_sentences_naming_people_are_dropped(text: str | None, expected: str | None, dropped: int) -> None:
    assert drop_named_people(text) == (expected, dropped)


@pytest.mark.parametrize(
    "text",
    [
        "Mr. Alder Quill is the co-task leader.",  # one sentence, though "Mr." ends with a full stop
        "Prof. Alder Quill advises.",
        "Ms. Bree Tamsin advises.",
    ],
)
def test_an_honorific_does_not_end_a_sentence(text: str) -> None:
    assert drop_named_people(text) == (None, 1)


@pytest.mark.parametrize(
    "text",
    ["Promote MSMEs and SMEs.", "Build 2 toll-free roads.", "Mrsa testing."],
)
def test_words_that_only_look_like_honorifics_are_kept(text: str) -> None:
    assert drop_named_people(text) == (text, 0)


@given(st.text(alphabet=st.characters(whitelist_categories=("Ll", "Nd", "Zs"))))
def test_text_without_capitals_is_never_changed(text: str) -> None:
    assert drop_named_people(text) == (text, 0)
