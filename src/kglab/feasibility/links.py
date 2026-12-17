"""The one accessor the Python twins read the link layers through, with a log of every lookup (D-022 F1;
FEASIBILITY.md section 6).

A gold query has a second implementation in Python that reads the normalised tables and the link files and
no SPARQL. What it reads decides the instance's tags and required items, so every read of a link layer goes
through :class:`Links` and is logged:

* ``exact``: a mention's link by an exact rule (the IATI reference or source crosswalk);
* ``resolver``: a mention's link by resolver version 2 (graph:er's other links);
* ``unresolved``: a mention with no link at all;
* ``mentions-of``: an organisation's mention set (its anchor), with the link of each mention found;
* ``part-of``: a registry organisation's ``org:subOrganizationOf``;
* ``decision``: a D-014 decision, a link or a non-link;
* ``match``: a pair the census pack shows (accepted, review or near miss) that touches a record; only an
  accepted pair makes two records correspond (D-026, R2).

What a twin may read without a lookup: the tables (``Links.tables``), the document index
(``Links.documents``) and a mention's printed facts (its
project, role, name and reference), which are source data. A mention's link is never on the mention object,
so a twin cannot read it past the log. ``Links`` keeps no cache and :meth:`Links.begin` empties the log, so
each instance's log holds that instance's reads and nothing else. :mod:`kglab.feasibility.tags` turns a log
into tags and required items.

The mentions come from the builder's own rules (:func:`kglab.build.mention_rows`), the rules that write the
graph's mentions and the gold dataset's exact layer: the twin checks a query against the data, not the
builder against itself.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Literal

from kglab import build
from kglab.documents import DocumentRecord
from kglab.feasibility import standins
from kglab.feasibility.standins import Item
from kglab.organisations import Registry
from kglab.tables import Tables

LookupKind = Literal["exact", "resolver", "unresolved", "mentions-of", "part-of", "decision", "match"]
_SOURCES = standins.Sources()
NONE_LABEL = "none"  # a D-014 non-link


class LinksError(LookupError):
    """A lookup of something no link file decides (an undecided concept, an unknown organisation)."""


@dataclass(frozen=True, order=True)
class Lookup:
    kind: LookupKind
    key: str  # an organisation id; a concept id (decision); a pair id (match); a mention id (unresolved)
    mention: str = ""  # the mention whose link was read (exact, resolver)


@dataclass(frozen=True, order=True)
class Mention:
    """What a record prints about an organisation: no link."""

    id: str
    project: str
    role: str
    name: str | None
    ref: str | None


@dataclass(frozen=True)
class Link:
    organisation: str
    exact: bool


@dataclass(frozen=True)
class Match:
    pair: str
    left: tuple[str, ...]  # the records of one unit
    right: tuple[str, ...]  # the records of the other
    accepted: bool = True  # False: a review pair or a near miss, which stands in as no match


@dataclass
class Links:
    tables: Tables
    registry: Registry
    _mentions: tuple[Mention, ...]
    _links: Mapping[str, Link]  # by mention id; a mention with no link is absent
    _decisions: Mapping[str, str]  # D-014: concept id to its label (dac5:..., dac3:... or none)
    _matches: tuple[Match, ...]  # every pair the census pack shows
    merge_groups: frozenset[str]  # organisations whose resolver cluster holds several records (pack A)
    known: frozenset[str] = frozenset()  # every organisation a link of the full accessor reaches
    documents: tuple[DocumentRecord, ...] = ()  # the World Bank document index: source data, no lookup
    registry_ids: frozenset[str] = field(init=False, default=frozenset())
    _log: list[Lookup] = field(default_factory=list)
    _by_project: dict[str, tuple[Mention, ...]] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        grouped: dict[str, list[Mention]] = {}
        for m in sorted(self._mentions):
            grouped.setdefault(m.project, []).append(m)
        self._by_project = {p: tuple(ms) for p, ms in grouped.items()}
        self.registry_ids = frozenset(o.id for o in self.registry.organisations)

    def only(self, items: Iterable[Item]) -> Links:
        """The accessor as a scenario sees it: the exact links, and the stood-in links of these items only. An
        unverified D-014 decision reads as a non-link, as it is absent from that scenario's graph."""
        items = frozenset(items)
        orgs = {i.id for i in items if i.layer in ("er", "anchor")}
        concepts = {i.id for i in items if i.layer == "enrich"}
        pairs = {i.id for i in items if i.layer == "census"}
        return Links(
            self.tables,
            self.registry,
            self._mentions,
            {m: k for m, k in self._links.items() if k.exact or k.organisation in orgs},
            {c: label if c in concepts else NONE_LABEL for c, label in self._decisions.items()},
            tuple(replace(m, accepted=m.accepted and m.pair in pairs) for m in self._matches),
            self.merge_groups,
            self.known,
            self.documents,
        )

    # ------------------------------------------------------------------ the log

    def begin(self) -> None:
        """Start an instance: empty the log."""
        self._log.clear()

    @property
    def log(self) -> tuple[Lookup, ...]:
        return tuple(self._log)

    # ------------------------------------------------------------------ printed facts: no lookup

    def mentions(self, project: str) -> tuple[Mention, ...]:
        """A project's mentions, as printed (role, name, reference), in mention order."""
        return self._by_project.get(project, ())

    # ------------------------------------------------------------------ organisations

    def _read(self, m: Mention) -> str | None:
        link = self._links.get(m.id)
        if link is None:
            self._log.append(Lookup("unresolved", m.id))
            return None
        self._log.append(Lookup("exact" if link.exact else "resolver", link.organisation, m.id))
        return link.organisation

    def organisation(self, mention: Mention) -> str | None:
        """The organisation a mention resolves to (``kgl:resolvedTo``), or None if no link holds it."""
        return self._read(mention)

    def mentions_of(
        self, organisation: str, *, role: str | None = None, projects: Iterable[str] | None = None
    ) -> tuple[Mention, ...]:
        """An organisation's mentions (its anchor's mention set), within a role and a set of projects.

        Logs the mention set, and the link of each mention found: a registry organisation's resolver links
        are the non-registry records of its cluster that the lookup touches (D-024, Q4).
        """
        if organisation not in self.registry_ids and organisation not in self.known:
            msg = f"no link resolves to organisation {organisation!r}"
            raise LinksError(msg)
        self._log.append(Lookup("mentions-of", organisation))
        scope = None if projects is None else frozenset(projects)
        found = []
        for m in self._mentions:
            if (role is not None and m.role != role) or (scope is not None and m.project not in scope):
                continue
            link = self._links.get(m.id)
            if link is not None and link.organisation == organisation:
                self._log.append(Lookup("exact" if link.exact else "resolver", organisation, m.id))
                found.append(m)
        return tuple(sorted(found))

    def part_of(self, organisation: str) -> str | None:
        """A registry organisation's parent (``org:subOrganizationOf``), the exact layer's 4 triples."""
        for o in self.registry.organisations:
            if o.id == organisation:
                self._log.append(Lookup("part-of", organisation))
                return o.part_of
        msg = f"{organisation!r} is not a registry organisation"
        raise LinksError(msg)

    # ------------------------------------------------------------------ enrichment (D-014)

    def decision(self, concept: str) -> tuple[str, str] | None:
        """A World Bank concept's D-014 decision: (``closeMatch`` or ``broadMatch``, the DAC concept id), or
        None for a non-link. Reading a non-link is a lookup too."""
        label = self._decisions.get(concept)
        if label is None:
            msg = f"no D-014 decision for {concept!r}"
            raise LinksError(msg)
        self._log.append(Lookup("decision", concept))
        if label == NONE_LABEL:
            return None
        level, _, code = label.partition(":")
        return ("closeMatch" if level == "dac5" else "broadMatch", f"{level}-{code}")

    def decisions(self, prefix: str) -> dict[str, tuple[str, str] | None]:
        """Every decision of a taxonomy (``wb-sector-`` or ``wb-theme-``): a reverse lookup reads them all."""
        return {c: self.decision(c) for c in sorted(self._decisions) if c.startswith(prefix)}

    # ------------------------------------------------------------------ the census (D-018)

    def matches(self, project: str) -> tuple[str, ...]:
        """The records an accepted census pair makes correspond to a record (``kgl:correspondsTo``). Every
        pair of the pack that touches the record is logged, matched or not: an answer that rests on a review
        pair or a near miss being no match needs the owner's verdict on it (D-026, R2)."""
        out: set[str] = set()
        for m in self._matches:
            for mine, theirs in ((m.left, m.right), (m.right, m.left)):
                if project in mine:
                    self._log.append(Lookup("match", m.pair))
                    if m.accepted:
                        out.update(theirs)
        return tuple(sorted(out - {project}))


def from_rows(  # noqa: PLR0913 - one argument per link file
    tables: Tables,
    registry: Registry,
    *,
    rows: Iterable[build.MentionRow],
    resolver: Mapping[str, str],
    decisions: Mapping[str, str],
    pairs: Mapping[str, tuple[tuple[str, ...], tuple[str, ...]]],
    merge_groups: frozenset[str],
    shown: Mapping[str, tuple[tuple[str, ...], tuple[str, ...]]] | None = None,
    documents: Iterable[DocumentRecord] = (),
) -> Links:
    """The accessor over the builder's mention rows, the resolver's links by name record, the D-014 labels
    by concept, the accepted pairs' records and the pack's other pairs (``shown``). An exact rule wins over
    the resolver, as in the build."""
    mentions, links = [], {}
    for r in rows:
        mentions.append(Mention(r.mention, r.project, r.role, r.name, r.ref))
        if r.exact is not None:
            links[r.mention] = Link(r.exact[0], exact=True)
        elif r.record in resolver:
            links[r.mention] = Link(resolver[r.record], exact=False)
    every = [(p, a, b, True) for p, (a, b) in pairs.items()]
    every += [(p, a, b, False) for p, (a, b) in (shown or {}).items()]
    matches = tuple(Match(p, tuple(sorted(a)), tuple(sorted(b)), ok) for p, a, b, ok in sorted(every))
    known = frozenset(link.organisation for link in links.values())
    docs = tuple(documents)
    return Links(
        tables, registry, tuple(mentions), links, dict(decisions), matches, merge_groups, known, docs
    )


def load(  # noqa: PLR0913 - the documents are keyword-only
    tables: Tables,
    registry: Registry,
    manifest: dict[str, dict[str, object]],
    units: Mapping[str, tuple[str, ...]],
    sources: standins.Sources = _SOURCES,
    *,
    documents: Iterable[DocumentRecord] = (),
) -> Links:
    """The accessor over the committed link files (the same files the stand-ins are made of)."""
    p = standins.proposals(units, sources)
    return from_rows(
        tables,
        registry,
        rows=build.mention_rows(tables, registry, manifest),
        resolver={record: r.organisation for record, r in p.applied.resolutions.items()},
        decisions=p.labels,
        pairs=p.pairs,
        merge_groups=p.merge_groups,
        shown=p.shown,
        documents=documents,
    )
