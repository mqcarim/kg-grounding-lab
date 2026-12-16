"""One normalisation for both implementations' answers (FEASIBILITY.md section 2)."""

from __future__ import annotations

from decimal import Decimal

import pyoxigraph as ox
import pytest

from kglab.feasibility import answers

XSD = "http://www.w3.org/2001/XMLSchema#"


@pytest.mark.parametrize(
    ("value", "expected"),
    [(Decimal("1500.00"), "1500"), ("1E+3", "1000"), ("0.250", "0.25"), (0, "0"), ("-0.0", "0"), (7, "7")],
)
def test_a_number_is_a_plain_decimal(value: object, expected: str) -> None:
    assert answers.decimal(value) == expected  # type: ignore[arg-type]


def test_a_term_is_normalised_by_kind() -> None:
    base = "https://w3id.org/kg-grounding-lab/"
    assert answers.term(ox.NamedNode(base + "id/project/wb-P1")) == "wb-P1"
    assert answers.term(ox.NamedNode(base + "id/organisation/er/r-1")) == "er/r-1"
    assert answers.term(ox.NamedNode(base + "vocab/country-KEN")) == "country-KEN"
    assert answers.term(ox.NamedNode("https://example.org/x")) == "https://example.org/x"
    assert answers.term(ox.Literal("12.50", datatype=ox.NamedNode(XSD + "decimal"))) == "12.5"
    assert answers.term(ox.Literal("2019-01-02", datatype=ox.NamedNode(XSD + "date"))) == "2019-01-02"
    assert answers.term(ox.Literal("Kenya", language="en")) == "Kenya"
    with pytest.raises(answers.AnswerError):
        answers.term(ox.BlankNode("b"))
    with pytest.raises(answers.AnswerError):
        answers.decimal("many")


def _rows(values: str) -> ox.QuerySolutions:
    rows = ox.Store().query(f"SELECT ?answer WHERE {{ VALUES ?answer {{ {values} }} }}")
    assert isinstance(rows, ox.QuerySolutions)
    return rows


def test_rows_give_a_set_and_a_count_of_zero_is_no_answer() -> None:
    assert answers.of_rows(_rows('1 2 "x"')) == frozenset({"1", "2", "x"})
    assert answers.of_rows(_rows("0")) == frozenset()
    assert answers.of_rows(_rows("UNDEF")) == frozenset()
    assert answers.of_rows(_rows("0 1")) == frozenset({"0", "1"})  # a zero among others is an answer
