"""One normalisation for both implementations' answers (FEASIBILITY.md section 2), and what a Python twin
returns besides its answer.

An answer is a frozenset of normalised strings: one string for a value, a count or a sum, several for a set,
none when there is no answer. A lab IRI becomes its local path (``wb-P181434``, ``er/r-015a...``,
``country-ZWE``, ``dac5-74020``); a number becomes a plain decimal (``1500``, ``0.25``); a date its ISO form;
a string its text. A count of zero is no answer, as a ``GROUP BY`` with nothing to group gives no row.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import pyoxigraph as ox

from kglab.namespaces import ID, KGV

_XSD = "http://www.w3.org/2001/XMLSchema#"
_NUMBERS = frozenset(f"{_XSD}{t}" for t in ("integer", "decimal", "double", "float", "long", "int"))
_ID_KINDS = ("project/", "organisation/", "document/", "source-project/", "mention/", "node/", "match/")


class AnswerError(ValueError):
    """A term the normalisation cannot read."""


def decimal(value: Decimal | int | str) -> str:
    """A number as a plain decimal with no exponent and no trailing zeros: ``1500``, ``0.25``."""
    try:
        d = Decimal(str(value))
    except InvalidOperation as exc:
        msg = f"{value!r} is not a number"
        raise AnswerError(msg) from exc
    text = format(d.normalize(), "f")
    return "0" if text in ("-0", "") else text


def iri(value: str) -> str:
    """A lab IRI as its local path; any other IRI as itself."""
    if value.startswith(str(KGV)):
        return value[len(str(KGV)) :]
    for kind in _ID_KINDS:
        if value.startswith(f"{ID}{kind}"):
            return value[len(f"{ID}{kind}") :]
    return value


def term(t: object) -> str:
    """A SPARQL result term, normalised."""
    if isinstance(t, ox.NamedNode):
        return iri(t.value)
    if isinstance(t, ox.Literal):
        if t.datatype.value in _NUMBERS:
            return decimal(t.value)
        return t.value
    msg = f"cannot normalise {t!r}"
    raise AnswerError(msg)


def of_rows(rows: Iterable[object], variable: str = "answer") -> frozenset[str]:
    """The answer of a gold query's rows: every bound ``?answer``; a count of zero is no answer."""
    out: set[str] = set()
    for row in rows:
        assert isinstance(row, ox.QuerySolution)
        value = row[variable]
        if value is not None:
            out.add(term(value))
    return frozenset() if out == {"0"} else frozenset(out)


@dataclass(frozen=True)
class TwinAnswer:
    """A Python twin's answer, and what the instance checks need (FEASIBILITY.md section 4).

    ``members``: what a set or count is made of (a set's answer itself when None); ``population``: what it
    is drawn from; ``tie``: the top of a superlative is shared; ``currencies``, ``measures``: what a sum adds.
    """

    answer: frozenset[str]
    members: frozenset[str] | None = None
    population: frozenset[str] | None = None
    tie: bool = False
    currencies: frozenset[str] = frozenset()
    measures: frozenset[str] = frozenset()
