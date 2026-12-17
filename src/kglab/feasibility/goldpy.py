"""The Python twins of the gold queries, by the name a template gives in ``python`` (FEASIBILITY.md 2).

A twin reads the records through :mod:`kglab.feasibility.facts` (the tables and the document index, read on
their own, not through the builder) and the link layers through the
:class:`~kglab.feasibility.links.Links` accessor only, so every lookup of an unverified layer is logged and
becomes a tag and a required item. It returns a :class:`~kglab.feasibility.answers.TwinAnswer`. A template
whose twin is missing is refused when its candidates are checked.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from datetime import date
from decimal import Decimal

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


@twin("b_organisation_names")
def b_organisation_names(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    """CQ07: the names the records print for an organisation's mentions."""
    return TwinAnswer(
        frozenset(m.name for m in links.mentions_of(slots["organisation"]) if m.name is not None)
    )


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


# ---------------------------------------------------------------------------------------------- (c)


def _in(f: facts.Facts, country: str) -> list[facts.Record]:
    """The records located in a country, in id order."""
    return sorted((r for r in f.records.values() if country in r.countries), key=lambda r: r.id)


def _count(members: Iterable[str], population: Iterable[str] | None = None) -> TwinAnswer:
    """A count of distinct members; zero is no answer, as for a gold query."""
    found = frozenset(members)
    return TwinAnswer(
        frozenset({str(len(found))}) if found else frozenset(),
        members=found,
        population=None if population is None else frozenset(population),
    )


def _sum(amounts: Iterable[facts.Financing]) -> TwinAnswer:
    """A sum in one currency and one measure; a total of zero is no answer, as for a gold query."""
    found = list(amounts)
    total = sum((a.amount for a in found), start=Decimal(0))
    answer = frozenset({decimal(total)}) if found and total != 0 else frozenset()
    return TwinAnswer(
        answer,
        currencies=frozenset(a.currency for a in found),
        measures=frozenset(a.flow for a in found),
    )


def _top[Score: (Decimal, date)](scored: Iterable[tuple[Score, str]], *, largest: bool) -> TwinAnswer:
    """The entity at the top of an ordering (by an amount, a share or a date); a tie at the top is flagged,
    and the population is every entity ordered."""
    ranked = sorted(scored, key=lambda kv: kv[0], reverse=largest)
    if not ranked:
        return TwinAnswer(frozenset())
    best = ranked[0][0]
    tops = {e for score, e in ranked if score == best}
    return TwinAnswer(
        frozenset({ranked[0][1]}) if len(tops) == 1 else frozenset(tops),
        tie=len(tops) > 1,
        population=frozenset(e for _, e in ranked),
    )


@twin("c_publisher_country_records")
def c_publisher_country_records(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    records = _in(_facts(links), slots["country"])
    return _count(
        (r.id for r in records if r.publisher == slots["publisher"]), population=(r.id for r in records)
    )


@twin("c_adb_project_activities")
def c_adb_project_activities(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return _count(_facts(links).adb_projects.get(slots["project"], ()))


@twin("c_project_documents")
def c_project_documents(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return _count(d.id for d in _facts(links).record(slots["project"]).documents if d.local)


@twin("c_project_sectors")
def c_project_sectors(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    return _count(f.sectors(f.record(slots["project"])))


@twin("c_country_status_records")
def c_country_status_records(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    records = _in(_facts(links), slots["country"])
    return _count(
        (r.id for r in records if r.status == slots["status"]),
        population=(r.id for r in records if r.status is not None),
    )


@twin("c_country_year_approvals")
def c_country_year_approvals(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    approved = [r for r in _in(_facts(links), slots["country"]) if "approval" in r.dates]
    year = int(slots["year"])
    return _count(
        (r.id for r in approved if r.dates["approval"].year == year), population=(r.id for r in approved)
    )


def _concept_records(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    records = _in(f, slots["country"])
    return _count(
        (r.id for r in records if slots["sector"] in f.sectors(r)), population=(r.id for r in records)
    )


twin("c_country_concept_records")(_concept_records)
twin("c_country_concept_records_dac")(_concept_records)


@twin("c_country_theme_records")
def c_country_theme_records(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    records = _in(_facts(links), slots["country"])
    theme = slots["theme"]
    return _count(
        (r.id for r in records if any(c.concept == theme for c in r.classifications)),
        population=(r.id for r in records),
    )


@twin("c_organisation_country_implementing")
def c_organisation_country_implementing(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    country = slots["country"]
    mentions = links.mentions_of(slots["organisation"], role="implementing")
    return _count(
        (m.project for m in mentions if f.located(m.project, country)),
        population=(r.id for r in _in(f, country)),
    )


@twin("c_organisation_publishers")
def c_organisation_publishers(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    """CQ13 for one organisation: the publishers whose records name it, in any role."""
    f = _facts(links)
    return _count(
        (f.record(m.project).publisher for m in links.mentions_of(slots["organisation"])),
        population=(r.publisher for r in f.records.values()),
    )


@twin("c_group_country_lending")
def c_group_country_lending(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    """CQ15 in one country: the records a group lends to, itself or through a part of it (a part of a part
    counts too)."""
    f = _facts(links)
    group, country = slots["group"], slots["country"]
    parent = {o.id: links.part_of(o.id) for o in sorted(links.registry.organisations, key=lambda o: o.id)}

    def within(o: str) -> bool:
        seen: set[str] = set()
        while o not in seen:
            if o == group:
                return True
            seen.add(o)
            up = parent.get(o)
            if up is None:
                return False
            o = up
        return False

    members = [o for o in parent if within(o)]
    lent = {m.project for o in members for m in links.mentions_of(o, role="lender")}
    return _count((p for p in lent if f.located(p, country)), population=(r.id for r in _in(f, country)))


def _flows(records: Iterable[facts.Record], flow: str, currency: str) -> list[facts.Financing]:
    return [a for r in records for a in r.financings if a.flow == flow and a.currency == currency]


def _publisher_country_sum(flow: str) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        records = [r for r in _in(_facts(links), slots["country"]) if r.publisher == slots["publisher"]]
        return _sum(_flows(records, f"flow-{flow}", slots["currency"]))

    return read


for _flow in ("commitment", "disbursement"):
    twin(f"c_publisher_country_{_flow}")(_publisher_country_sum(_flow))


@twin("c_publisher_single_country_commitment")
def c_publisher_single_country_commitment(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    """CQ16: one currency, one measure, and only the records located in the country alone."""
    records = [
        r
        for r in _in(_facts(links), slots["country"])
        if r.publisher == slots["publisher"] and set(r.countries) == {slots["country"]}
    ]
    return _sum(_flows(records, "flow-commitment", slots["currency"]))


@twin("c_adb_project_commitment")
def c_adb_project_commitment(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return _sum(_flows(_adb_records(links, slots["project"]), "flow-commitment", slots["currency"]))


@twin("c_country_largest_commitment")
def c_country_largest_commitment(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    records = _in(_facts(links), slots["country"])
    return _top(
        ((a.amount, r.id) for r in records for a in _flows([r], "flow-commitment", slots["currency"])),
        largest=True,
    )


def _dated(kind: str, *, largest: bool) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        records = _in(_facts(links), slots["country"])
        return _top(((r.dates[kind], r.id) for r in records if kind in r.dates), largest=largest)

    return read


twin("c_country_earliest_approval")(_dated("approval", largest=False))
twin("c_country_latest_closing")(_dated("closing", largest=True))


@twin("c_project_largest_sector")
def c_project_largest_sector(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    r = _facts(links).record(slots["project"])
    return _top(
        (
            (c.share, c.concept)
            for c in r.classifications
            if c.concept.startswith("wb-sector-") and c.share is not None
        ),
        largest=True,
    )


@twin("c_country_ended_before")
def c_country_ended_before(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    """CQ10 in one country: an actual end date, never a planned one, before the year."""
    ended = [r for r in _in(_facts(links), slots["country"]) if "end-actual" in r.dates]
    year = int(slots["year"])
    return TwinAnswer(
        frozenset(r.id for r in ended if r.dates["end-actual"].year < year),
        population=frozenset(r.id for r in ended),
    )


# ---------------------------------------------------------------------------------------------- (d)


def _chain(f: facts.Facts, concept: str) -> list[str]:
    """A concept and every concept above it, nearest first."""
    out = [concept]
    while (up := f.broader.get(out[-1])) is not None and up not in out:
        out.append(up)
    return out


def _children(f: facts.Facts, concept: str, prefix: str) -> frozenset[str]:
    return frozenset(c for c, up in f.broader.items() if up == concept and c.startswith(prefix))


@twin("d_theme_parent")
def d_theme_parent(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return _one(_facts(links).broader.get(slots["theme"]))


@twin("d_theme_children")
def d_theme_children(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return TwinAnswer(_children(_facts(links), slots["theme"], "wb-theme-"))


@twin("d_theme_top")
def d_theme_top(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    above = _chain(_facts(links), slots["theme"])[1:]
    return _one(above[-1] if above else None)


@twin("d_project_top_themes")
def d_project_top_themes(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    themes = {
        c.concept for c in f.record(slots["project"]).classifications if c.concept.startswith("wb-theme-")
    }
    return TwinAnswer(frozenset(_chain(f, t)[-1] for t in themes))


@twin("d_country_theme_subtree")
def d_country_theme_subtree(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    """CQ04's hierarchy in one country: a record counts when one of its themes is the theme or under it."""
    f = _facts(links)
    records = _in(f, slots["country"])
    theme = slots["theme"]
    return _count(
        (r.id for r in records if any(theme in _chain(f, c.concept) for c in r.classifications)),
        population=(r.id for r in records),
    )


def _label(slot: str) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        return _one(_facts(links).concepts.get(slots[slot]))

    return read


twin("d_concept_label")(_label("theme"))
twin("d_concept_label_dac")(_label("code"))


@twin("d_dac5_parent")
def d_dac5_parent(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return _one(_facts(links).broader.get(slots["code"]))


def _used(f: facts.Facts) -> frozenset[str]:
    """The DAC purpose codes some record is classified under. The graph also defines the codes an enrichment
    link reaches, in their code list's graph, so a question about which codes exist would rest on the links:
    (d)'s DAC questions ask about used codes only."""
    return frozenset(c for r in f.records.values() for c in f.sectors(r) if c.startswith("dac5-"))


@twin("d_dac3_children")
def d_dac3_children(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    return TwinAnswer(_children(f, slots["code"], "dac5-") & _used(f))


@twin("d_dac5_siblings")
def d_dac5_siblings(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    up = f.broader.get(slots["code"])
    if up is None:
        return TwinAnswer(frozenset())
    return TwinAnswer((_children(f, up, "dac5-") & _used(f)) - {slots["code"]})


@twin("d_project_dac3")
def d_project_dac3(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    found = {f.broader.get(c) for c in f.sectors(f.record(slots["project"])) if c.startswith("dac5-")}
    return TwinAnswer(frozenset(c for c in found if c is not None))


@twin("d_country_dac3_records")
def d_country_dac3_records(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    records = _in(f, slots["country"])
    return _count(
        (r.id for r in records if any(f.broader.get(c) == slots["code"] for c in f.sectors(r))),
        population=(r.id for r in records),
    )


def _target(links: Links, concept: str) -> str | None:
    """The DAC concept D-014's decision maps a World Bank concept to (each read logged), or None."""
    decided = links.decision(concept)
    return None if decided is None else decided[1]


def _concept_dac(slot: str) -> Twin:
    def read(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        return _one(_target(links, slots[slot]))

    return read


twin("d_concept_dac")(_concept_dac("sector"))
twin("d_concept_dac_theme")(_concept_dac("theme"))


@twin("d_project_sector_dac")
def d_project_sector_dac(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    sectors = sorted(c for c in f.sectors(f.record(slots["project"])) if c.startswith("wb-sector-"))
    found = {_target(links, s) for s in sectors}
    return TwinAnswer(frozenset(d for d in found if d is not None))


@twin("d_sector_records_any_source")
def d_sector_records_any_source(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    """A World Bank sector across the sources: records under it, under the DAC code it closely matches, or
    under a DAC code inside the category it broadly matches."""
    f = _facts(links)
    sector = slots["sector"]
    decided = links.decision(sector)
    records = _in(f, slots["country"])

    def under(r: facts.Record) -> bool:
        mine = f.sectors(r)
        if sector in mine:
            return True
        if decided is None:
            return False
        kind, target = decided
        if kind == "closeMatch":
            return target in mine
        return any(f.broader.get(c) == target for c in mine)

    return TwinAnswer(
        frozenset(r.id for r in records if under(r)), population=frozenset(r.id for r in records)
    )


@twin("d_dac_sectors")
def d_dac_sectors(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    decided = links.decisions("wb-sector-")
    return TwinAnswer(frozenset(s for s, d in decided.items() if d is not None and d[1] == slots["code"]))


@twin("d_country_dac_wb_projects")
def d_country_dac_wb_projects(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    found: set[str] = set()
    for r in _in(f, slots["country"]):
        sectors = sorted(c for c in f.sectors(r) if c.startswith("wb-sector-"))
        if any(_target(links, s) == slots["code"] for s in sectors):
            found.add(r.id)
    return TwinAnswer(frozenset(found))


# ---------------------------------------------------------------------------------------------- (f)
# Each (f) twin reads what the question asks for and finds nothing; where an (a) twin reads the same field,
# the (f) template names it (its answerable twin, FEASIBILITY.md section 7).


@twin("f_disbursement")
def f_disbursement(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    r = _facts(links).record(slots["project"])
    return TwinAnswer(frozenset(decimal(a.amount) for a in r.financings if a.flow == "flow-disbursement"))


twin("f_actual_start")(_date("start-actual"))


@twin("f_wb_accountable")
def f_wb_accountable(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return TwinAnswer(_organisations(links, [_facts(links).record(slots["project"])], "accountable"))


@twin("f_dac_reported")
def f_dac_reported(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    return TwinAnswer(frozenset(c for c in f.sectors(f.record(slots["project"])) if c.startswith("dac5-")))


# ---------------------------------------------------------------------------------------------- x
# Cross-source questions (D-026, G-F4): every read of a census pair is logged through the accessor.


def _corresponding(links: Links, project: str) -> list[facts.Record]:
    f = _facts(links)
    return [f.record(r) for r in links.matches(project)]


@twin("x_corresponding_records")
def x_corresponding_records(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    """CQ08: the records an accepted census pair makes correspond to the record."""
    return TwinAnswer(frozenset(r.id for r in _corresponding(links, slots["project"])))


@twin("x_corresponding_publishers")
def x_corresponding_publishers(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    return TwinAnswer(frozenset(r.publisher for r in _corresponding(links, slots["project"])))


@twin("x_corresponding_approval")
def x_corresponding_approval(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    found = _corresponding(links, slots["project"])
    return TwinAnswer(frozenset(r.dates["approval"].isoformat() for r in found if "approval" in r.dates))


@twin("x_corresponding_commitment")
def x_corresponding_commitment(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    found = [r for r in _corresponding(links, slots["project"]) if r.publisher == facts.WORLD_BANK]
    return TwinAnswer(frozenset(decimal(a.amount) for a in _flows(found, "flow-commitment", "currency-USD")))


@twin("x_corresponding_sectors")
def x_corresponding_sectors(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
    f = _facts(links)
    found = _corresponding(links, slots["project"])
    return TwinAnswer(frozenset(c for r in found for c in f.sectors(r) if c.startswith("wb-sector-")))
