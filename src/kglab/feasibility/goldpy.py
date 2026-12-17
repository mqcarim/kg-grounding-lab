"""The Python twins of the gold queries, by the name a template gives in ``python`` (FEASIBILITY.md 2).

A twin reads the records through :mod:`kglab.feasibility.facts` (the tables and the document index, read on
their own, not through the builder) and the link layers through the
:class:`~kglab.feasibility.links.Links` accessor only, so every lookup of an unverified layer is logged and
becomes a tag and a required item. It returns a :class:`~kglab.feasibility.answers.TwinAnswer`. A template
whose twin is missing is refused when its candidates are checked.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from kglab.feasibility import facts
from kglab.feasibility.answers import TwinAnswer, decimal
from kglab.feasibility.instances import Twin
from kglab.feasibility.links import Links

TWINS: dict[str, Twin] = {}


def twin(name: str) -> Callable[[Twin], Twin]:
    def register(f: Twin) -> Twin:
        if name in TWINS:
            msg = f"two twins named {name!r}"
            raise ValueError(msg)
        TWINS[name] = f
        return f

    return register


def _facts(links: Links) -> facts.Facts:
    return facts.of(links.tables, links.documents)


def _one(value: str | None) -> TwinAnswer:
    return TwinAnswer(frozenset() if value is None else frozenset({value}))


# ---------------------------------------------------------------------------------------------- (a)


@twin("a_project_status")
def a_project_status(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return _one(_facts(links).record(slots["project"]).status)


def _date(kind: str) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        when = _facts(links).record(slots["project"]).dates.get(kind)
        return _one(None if when is None else when.isoformat())

    return read


for _kind in ("approval", "closing", "start-planned", "end-actual"):
    twin(f"a_date_{_kind.replace('-', '_')}")(_date(_kind))


@twin("a_project_country")
def a_project_country(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return TwinAnswer(frozenset(_facts(links).record(slots["project"]).countries))


@twin("a_theme_share")
def a_theme_share(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    r = _facts(links).record(slots["project"])
    theme = slots["theme"]
    shares = {decimal(c.share) for c in r.classifications if c.concept == theme and c.share is not None}
    return TwinAnswer(frozenset(shares))


@twin("a_adb_activity_project")
def a_adb_activity_project(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return _one(_facts(links).record(slots["activity"]).source_project)


@twin("a_commitment_amount")
def a_commitment_amount(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    r = _facts(links).record(slots["project"])
    amounts = {
        decimal(f.amount)
        for f in r.financings
        if f.flow == "flow-commitment" and f.currency == slots["currency"]
    }
    return TwinAnswer(frozenset(amounts))


@twin("a_lending_instrument")
def a_lending_instrument(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    r = _facts(links).record(slots["project"])
    return TwinAnswer(frozenset(f.instrument for f in r.financings if f.instrument is not None))


@twin("a_safeguard_category")
def a_safeguard_category(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return TwinAnswer(frozenset(_facts(links).record(slots["project"]).safeguards))


@twin("a_document_type")
def a_document_type(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return TwinAnswer(frozenset(d.type for _, d in _facts(links).document(slots["document"])))


@twin("a_document_date")
def a_document_date(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    found = _facts(links).document(slots["document"])
    return TwinAnswer(frozenset(d.issued.isoformat() for _, d in found if d.issued is not None))


@twin("a_document_project")
def a_document_project(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return TwinAnswer(frozenset(r.id for r, _ in _facts(links).document(slots["document"])))


@twin("a_marker_significance")
def a_marker_significance(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    r = _facts(links).record(slots["project"])
    marker = slots["marker"]
    return TwinAnswer(
        frozenset(
            c.significance for c in r.classifications if c.concept == marker and c.significance is not None
        )
    )


def _printed(role: str) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        names = {m.name for m in links.mentions(slots["project"]) if m.role == role and m.name is not None}
        return TwinAnswer(frozenset(names))

    return read


for _role in ("borrower", "implementing"):
    twin(f"a_printed_{_role}")(_printed(_role))


@twin("a_project_lender")
def a_project_lender(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    found = {links.organisation(m) for m in links.mentions(slots["project"]) if m.role == "lender"}
    return TwinAnswer(frozenset(o for o in found if o is not None))


@twin("a_project_title")
def a_project_title(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return _one(_facts(links).record(slots["project"]).title)
