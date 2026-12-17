"""The Python twins of the gold queries, by the name a template gives in ``python`` (FEASIBILITY.md 2).

A twin reads the records through :mod:`kglab.feasibility.facts` (the tables and the document index, read on
their own, not through the builder) and the link layers through the
:class:`~kglab.feasibility.links.Links` accessor only, so every lookup of an unverified layer is logged and
becomes a tag and a required item. It returns a :class:`~kglab.feasibility.answers.TwinAnswer`. A template
whose twin is missing is refused when its candidates are checked.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping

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


# ---------------------------------------------------------------------------------------------- (b)


def _document_records(links: Links, document: str) -> list[facts.Record]:
    return [r for r, _ in _facts(links).document(document)]


def _organisations(links: Links, records: Iterable[facts.Record], role: str) -> frozenset[str]:
    """The organisations the records' mentions in a role resolve to (each lookup logged)."""
    found = {links.organisation(m) for r in records for m in links.mentions(r.id) if m.role == role}
    return frozenset(o for o in found if o is not None)


@twin("b_document_project_country")
def b_document_project_country(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return TwinAnswer(frozenset(c for r in _document_records(links, slots["document"]) for c in r.countries))


@twin("b_document_project_status")
def b_document_project_status(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    found = {r.status for r in _document_records(links, slots["document"])}
    return TwinAnswer(frozenset(s for s in found if s is not None))


def _document_date(kind: str) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        records = _document_records(links, slots["document"])
        return TwinAnswer(frozenset(r.dates[kind].isoformat() for r in records if kind in r.dates))

    return read


for _kind in ("approval", "closing"):
    twin(f"b_document_project_date_{_kind}")(_document_date(_kind))


def _document_organisation(role: str) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        return TwinAnswer(_organisations(links, _document_records(links, slots["document"]), role))

    return read


for _role in ("lender", "implementing", "borrower"):
    twin(f"b_document_project_{_role}")(_document_organisation(_role))


@twin("b_document_project_sector")
def b_document_project_sector(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    return TwinAnswer(frozenset(c for r in _document_records(links, slots["document"]) for c in f.sectors(r)))


def _regions(f: facts.Facts, records: Iterable[facts.Record]) -> frozenset[str]:
    return frozenset(f.regions[c] for r in records for c in r.countries if c in f.regions)


@twin("b_document_project_region")
def b_document_project_region(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return TwinAnswer(_regions(_facts(links), _document_records(links, slots["document"])))


@twin("b_project_region")
def b_project_region(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    return TwinAnswer(_regions(f, [f.record(slots["project"])]))


def _adb_records(links: Links, project: str) -> list[facts.Record]:
    f = _facts(links)
    return [f.record(r) for r in f.adb_projects.get(project, ())]


@twin("b_adb_activity_siblings")
def b_adb_activity_siblings(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    activity = slots["activity"]
    project = f.record(activity).source_project
    siblings = f.adb_projects.get(project, ()) if project is not None else ()
    return TwinAnswer(frozenset(siblings) - {activity})


@twin("b_adb_project_country")
def b_adb_project_country(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return TwinAnswer(frozenset(c for r in _adb_records(links, slots["project"]) for c in r.countries))


def _adb_organisation(role: str) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        return TwinAnswer(_organisations(links, _adb_records(links, slots["project"]), role))

    return read


for _role in ("implementing", "accountable"):
    twin(f"b_adb_project_{_role}")(_adb_organisation(_role))


@twin("b_adb_project_sector")
def b_adb_project_sector(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    return TwinAnswer(frozenset(c for r in _adb_records(links, slots["project"]) for c in f.sectors(r)))


def _adb_date(kind: str) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        records = _adb_records(links, slots["project"])
        return TwinAnswer(frozenset(r.dates[kind].isoformat() for r in records if kind in r.dates))

    return read


for _kind in ("start-planned", "end-planned"):
    twin(f"b_adb_project_{_kind.replace('-', '_')}")(_adb_date(_kind))


def _shared(role: str) -> Twin:
    """Other projects in a country that share an organisation in a role with a project."""

    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        f = _facts(links)
        project, country = slots["project"], slots["country"]
        found: set[str] = set()
        for o in sorted(_organisations(links, [f.record(project)], role)):
            found |= {m.project for m in links.mentions_of(o, role=role) if f.located(m.project, country)}
        return TwinAnswer(frozenset(found - {project}))

    return read


for _role in ("implementing", "borrower"):
    twin(f"b_shared_{_role}")(_shared(_role))


def _organisation_projects(role: str) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        f = _facts(links)
        mentions = links.mentions_of(slots["organisation"], role=role)
        return TwinAnswer(frozenset(m.project for m in mentions if f.located(m.project, slots["country"])))

    return read


for _role in ("implementing", "cofinancier", "borrower"):
    twin(f"b_organisation_{_role}_projects")(_organisation_projects(_role))


@twin("b_cofinancier_also_lender")
def b_cofinancier_also_lender(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    """CQ02 in one country: an organisation that co-finances one record there and lends to another."""
    f = _facts(links)
    country = slots["country"]
    cofinanced: dict[str, set[str]] = {}
    lent: dict[str, set[str]] = {}
    for r in sorted(f.records.values(), key=lambda r: r.id):
        if country not in r.countries:
            continue
        for o in _organisations(links, [r], "cofinancier"):
            cofinanced.setdefault(o, set()).add(r.id)
        for o in _organisations(links, [r], "lender"):
            lent.setdefault(o, set()).add(r.id)
    return TwinAnswer(
        frozenset(o for o, ps in cofinanced.items() if any(p1 != p2 for p1 in ps for p2 in lent.get(o, ())))
    )
