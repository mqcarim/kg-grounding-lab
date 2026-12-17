"""Instances: every slot binding a template's candidates query gives, checked (FEASIBILITY.md section 4).

A binding is evaluated on the gold dataset with every item stood in (S4: every cluster, D-014 decision and
accepted pair treated as verified), so the census counts what the packs could unlock. It is an instance only
if every check passes, in this order; the first that fails is recorded, never the answer:

1. ``surface``: each slot's printed surface names exactly one entity of its type;
2. ``answer``: the answer is not empty and is within the cap. (f) inverts it: both implementations give
   nothing on the bare gold dataset and on the S4 stand-ins;
3. ``tie-currency``: a superlative's top is not shared; a sum adds one currency and one measure;
4. ``population``: the answer is not the whole population it is drawn from;
5. ``agree``: the SPARQL and Python answers are equal;
6. ``guard``: the twin looked up every link layer its query reads (static; for a non-empty answer, as an
   absence depends on no lookup), and the query gives the same answer with only the instance's required
   items stood in (per instance);
7. ``local-document`` and ``document``, (f) only: no anchor record has a local document, and the template's
   document patterns match none of the anchors' open text nor any chunk that names an anchor
   (:mod:`kglab.feasibility.doccheck`; D-027, A2);
8. ``study-country``: every country slot holds a study country (D-027, B1);
9. ``split``: its anchors are on one side, the family's (section 5);
10. ``full-graph``, (f) only: the query gives nothing on the full build graph either, read through a separate
    path that returns a flag (D-024, Q6).

The twin's log gives the instance's tags and required items (section 6).

**(e)** has no gold query and no twin, so its checks are its own, in this order (D-027, A1.3): ``surface``
(the document's id prints one document), ``heading`` (``headings.json`` lists the kind for the document) and
``split``. An instance is an eligible anchor, tagged ``none``: available in every scenario, it unlocks
nothing. Its candidates must be exactly its stratum's documents (A1.2), or the run stops.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Literal

import pyoxigraph as ox

from kglab.feasibility import answers, doccheck, headings, tags
from kglab.feasibility.answers import TwinAnswer
from kglab.feasibility.layered import Layered
from kglab.feasibility.links import Links
from kglab.feasibility.split import BOTH, DEV, TEST, Side, concept_side
from kglab.feasibility.standins import Item
from kglab.feasibility.surfaces import Surfaces
from kglab.feasibility.templates import GLOSSARY_TYPES, Template

Check = Literal[
    "surface",
    "heading",
    "answer",
    "tie-currency",
    "population",
    "agree",
    "guard",
    "local-document",
    "document",
    "study-country",
    "split",
    "full-graph",
]
CHECKS: tuple[Check, ...] = (
    "surface",
    "heading",
    "answer",
    "tie-currency",
    "population",
    "agree",
    "guard",
    "local-document",
    "document",
    "study-country",
    "split",
    "full-graph",
)
AGGREGATE_ANSWERS = frozenset({"set", "count", "sum"})
CONCEPT_SCHEMES = ("wb-sector", "wb-theme", "dac5", "dac3", "iati-policy-marker")

Twin = Callable[[Links, Mapping[str, str]], TwinAnswer]
FullGraphFlag = Literal["nothing", "equal", "different"]
# (f)'s separate read of the full build graph: the query, its binding and the normalised gold answer in, one
# flag out (D-026, R11); no answer comes back
FullGraph = Callable[[str, Mapping[ox.Variable, ox.NamedNode | ox.Literal], frozenset[str]], FullGraphFlag]


class InstanceError(ValueError):
    """A template the census cannot evaluate (a candidates row that misses a slot, a twin that is missing)."""


@dataclass(frozen=True)
class Sides:
    """Which side of the split each anchor is on (:mod:`kglab.feasibility.split`)."""

    dev_countries: frozenset[str]  # alpha-3 codes
    records: Mapping[str, Side]  # by local id
    mixed: frozenset[str]  # records that name a dev and a test country (test only, scoped to a test country)
    adb_projects: Mapping[str, Side]  # by the source project's local id (adb-...)
    documents: Mapping[str, Side]
    organisations: Mapping[str, Side]
    study_countries: frozenset[str]  # alpha-3 codes: the split is defined over these only

    def of(self, slot_type: str, entity: str) -> Side:
        if slot_type in ("project", "adb-activity"):
            return BOTH if entity in self.mixed else self.records[entity]
        if slot_type == "adb-project":
            return self.adb_projects[entity]
        if slot_type == "document":
            return self.documents[entity]
        if slot_type == "organisation":
            return self.organisations[entity]
        if slot_type == "country":
            code = entity.removeprefix("country-")
            if code not in self.study_countries:
                msg = f"{entity} is not a study country and has no side"
                raise InstanceError(msg)
            return DEV if code in self.dev_countries else TEST
        msg = f"no side for a {slot_type} slot"
        raise InstanceError(msg)


def touches_dev(answer: frozenset[str], sides: Sides) -> bool:
    """An answer holds an entity that is not on the test side alone: a dev-country entity, or one that spans
    both sides (a spanning organisation, a mixed record), or a dev country."""
    for a in answer:
        if a.startswith("country-"):
            if a.removeprefix("country-") in sides.dev_countries:
                return True
            continue
        if a in sides.mixed:
            return True
        for side_of in (sides.records, sides.adb_projects, sides.documents, sides.organisations):
            if side_of.get(a, TEST) != TEST:
                return True
    return False


def concept_scheme(entity: str) -> tuple[str, str]:
    """A concept's scheme and code from its local id (``wb-sector-AB`` is ``wb-sector`` and ``AB``)."""
    for scheme in CONCEPT_SCHEMES:
        if entity.startswith(f"{scheme}-"):
            return scheme, entity[len(scheme) + 1 :]
    msg = f"{entity!r} is in no concept scheme the split knows"
    raise InstanceError(msg)


def in_study(template: Template, slots: Mapping[str, str], study_countries: frozenset[str]) -> bool:
    """The study-country check, just before the split (D-027, B1): every country slot holds one of the 13
    study countries. A country outside them has no side, and the graph holds its records only where they also
    name a study country, so a question about it would be answered from part of its records. It reads the
    fixed list, never the draw."""
    named = {slots[s.name].removeprefix("country-") for s in template.slots if s.type == "country"}
    return named <= study_countries


def side(template: Template, slots: Mapping[str, str], sides: Sides, family_side: Side) -> bool:
    """Check 9, the split: every anchor on the family's side; one that spans both sides anchors test
    questions only, beside a test country, and never fills an organisation slot of an aggregate (F2). Every
    country slot holds a study country (:func:`in_study` runs first)."""
    aggregate = template.answer in AGGREGATE_ANSWERS or bool(template.superlative)
    countries = [sides.of("country", slots[s.name]) for s in template.slots if s.type == "country"]
    seen: list[Side] = list(countries)
    spanning = False
    for s in template.slots:
        if s.type in GLOSSARY_TYPES or s.type == "country":
            continue
        if s.type.startswith("concept:"):
            if not countries:
                seen.append(concept_side(*concept_scheme(slots[s.name])))
            continue
        found = sides.of(s.type, slots[s.name])
        if found == BOTH:
            if s.type == "organisation" and aggregate:
                return False
            spanning = True
            found = TEST
        seen.append(found)
    if spanning and TEST not in countries:
        return False
    return bool(seen) and set(seen) == {family_side}


@dataclass(frozen=True)
class Outcome:
    template: str
    slots: tuple[tuple[str, str], ...]  # (slot, normalised value), in slot order
    failed: Check | None  # the first check that failed; None for an instance
    tags: tuple[str, ...] = ()
    items: tuple[str, ...] = ()  # layer:id
    touches_dev: bool = False  # a test instance whose answer holds an entity on the dev side (F2's report)
    full_graph: str = ""  # a competency question's instance: the full graph's flag (F7.14; D-026, R11)
    answer_digest: str = field(default="", compare=False)  # in memory only, for R9's flag; never written

    @property
    def ok(self) -> bool:
        return self.failed is None


@dataclass
class Context:
    layered: Layered
    links: Links
    surfaces: Surfaces
    sides: Sides
    twins: Mapping[str, Twin]
    every: frozenset[Item]  # S4: every item
    full_graph: FullGraph | None = None  # (f)'s separate path to the full build graph
    document_check: doccheck.DocumentCheck | None = None  # (f)'s two document checks (D-027, A2)
    kinds: headings.Kinds | None = None  # (e)'s strata and heading check (D-027, A1.2 to A1.4)

    def sparql(
        self, query: str, items: frozenset[Item], bound: Mapping[ox.Variable, ox.NamedNode | ox.Literal]
    ) -> frozenset[str]:
        return answers.of_rows(self.layered.query(query, items, bound))


def candidates(template: Template, ctx: Context) -> list[dict[str, ox.NamedNode | ox.Literal]]:
    """Every binding of the template's slots that its candidates query gives over S4, without repeats."""
    seen: dict[tuple[str, ...], dict[str, ox.NamedNode | ox.Literal]] = {}
    for row in ctx.layered.query(template.candidates, ctx.every):
        binding: dict[str, ox.NamedNode | ox.Literal] = {}
        for s in template.slots:
            value = row[s.name]
            if not isinstance(value, ox.NamedNode | ox.Literal):
                msg = f"{template.id}: a candidates row does not bind slot {s.name}"
                raise InstanceError(msg)
            binding[s.name] = value
        seen.setdefault(tuple(str(binding[s.name]) for s in template.slots), binding)
    out = [seen[k] for k in sorted(seen)]
    if template.category == "e":
        kinds = _kinds(template, ctx)
        try:
            kinds.check_candidates(
                template.id,
                template.doc_type,
                template.kind,
                (answers.term(b[s.name]) for b in out for s in template.slots),
            )
        except headings.HeadingsError as exc:
            raise InstanceError(str(exc)) from exc
    return out


def _kinds(template: Template, ctx: Context) -> headings.Kinds:
    if ctx.kinds is None:
        msg = f"{template.id}: (e) needs the strata and the heading check, and the context has none"
        raise InstanceError(msg)
    return ctx.kinds


def evaluate_e(
    template: Template, binding: Mapping[str, ox.NamedNode | ox.Literal], family_side: Side, ctx: Context
) -> Outcome:
    """(e)'s three checks (D-027, A1.3): surface, heading, split. An instance is tagged ``none``."""
    kinds = _kinds(template, ctx)
    slots = {s.name: answers.term(binding[s.name]) for s in template.slots}
    key = tuple((s.name, slots[s.name]) for s in template.slots)
    if not all(ctx.surfaces.unique(s.type, s.surface, slots[s.name]) for s in template.slots):
        return Outcome(template.id, key, "surface")
    if not all(kinds.heading(slots[s.name], template.kind) for s in template.slots):
        return Outcome(template.id, key, "heading")
    if not side(template, slots, ctx.sides, family_side):
        return Outcome(template.id, key, "split", ("none",))
    return Outcome(template.id, key, None, ("none",))


def _answer_holds(  # noqa: PLR0913 - what check 2 reads
    template: Template,
    gold: frozenset[str],
    python: TwinAnswer,
    *,
    twin: Twin,
    slots: Mapping[str, str],
    bound: Mapping[ox.Variable, ox.NamedNode | ox.Literal],
    ctx: Context,
) -> bool:
    """Check 2: an answer within the cap; for (f), nothing from either side on the bare gold dataset and on
    S4. The twin reads the bare gold dataset through the accessor with no item stood in."""
    if template.answer != "absent":
        return bool(gold) and len(gold) <= template.cap
    if gold or python.answer or ctx.sparql(template.gold, frozenset(), bound):
        return False
    return not twin(ctx.links.only(()), slots).answer


def _documents_failed(template: Template, slots: Mapping[str, str], ctx: Context) -> Check | None:
    """Check 7, (f) only: the first of the two document checks the binding fails, or None."""
    if template.category != "f":
        return None
    if ctx.document_check is None:
        msg = f"{template.id}: (f) needs the document checks, and the context has none"
        raise InstanceError(msg)
    return ctx.document_check.failed(template, doccheck.anchors(template, slots))


def evaluate(  # noqa: PLR0911, PLR0912 - one return per failed check, in order
    template: Template, binding: Mapping[str, ox.NamedNode | ox.Literal], family_side: Side, ctx: Context
) -> Outcome:
    """One binding through every check."""
    if template.category == "e":
        return evaluate_e(template, binding, family_side, ctx)
    twin = ctx.twins.get(template.python)
    if twin is None:
        msg = f"{template.id}: no Python twin named {template.python!r}"
        raise InstanceError(msg)
    slots = {s.name: answers.term(binding[s.name]) for s in template.slots}
    key = tuple((s.name, slots[s.name]) for s in template.slots)
    bound = {ox.Variable(name): value for name, value in binding.items()}

    def out(failed: Check | None, need: tags.Requirement | None = None) -> Outcome:
        if need is None:
            return Outcome(template.id, key, failed)
        return Outcome(template.id, key, failed, tuple(need.sorted_tags), tuple(need.sorted_items))

    if not all(ctx.surfaces.unique(s.type, s.surface, slots[s.name]) for s in template.slots):
        return out("surface")
    gold = ctx.sparql(template.gold, ctx.every, bound)
    ctx.links.begin()
    python = twin(ctx.links, slots)
    need = tags.derive(
        ctx.links.log,
        merge_groups=ctx.links.merge_groups,
        registry_ids=ctx.links.registry_ids,
    )
    if not _answer_holds(template, gold, python, twin=twin, slots=slots, bound=bound, ctx=ctx):
        return out("answer", need)
    if (template.superlative and python.tie) or (
        template.answer == "sum" and (len(python.currencies) != 1 or len(python.measures) > 1)
    ):
        return out("tie-currency", need)
    members = python.answer if python.members is None else python.members
    if python.population is not None and members == python.population:
        return out("population", need)
    if gold != python.answer:
        return out("agree", need)
    try:
        if gold:  # an absence depends on no lookup: the inverted check 2 and the rerun below cover it
            tags.static_guard(template.gold, need)
    except tags.TagError:
        return out("guard", need)
    if ctx.sparql(template.gold, need.items, bound) != gold:
        return out("guard", need)
    failed = _documents_failed(template, slots, ctx)
    if failed is not None:
        return out(failed, need)
    if not in_study(template, slots, ctx.sides.study_countries):
        return out("study-country", need)
    if not side(template, slots, ctx.sides, family_side):
        return out("split", need)
    if template.answer == "absent" and (
        ctx.full_graph is None or ctx.full_graph(template.gold, bound, gold) != "nothing"
    ):
        return out("full-graph", need)
    flag = ctx.full_graph(template.gold, bound, gold) if template.cq and ctx.full_graph is not None else ""
    return replace(
        out(None, need),
        touches_dev=family_side == TEST and touches_dev(gold, ctx.sides),
        full_graph=flag,
        answer_digest=answer_digest(gold),
    )


def answer_digest(answer: frozenset[str]) -> str:
    """A normalised answer's SHA-256, to tell two answers apart without keeping either."""
    return hashlib.sha256("\n".join(sorted(answer)).encode()).hexdigest()


Rerun = Callable[[Template, tuple[tuple[str, str], ...], frozenset[str]], str]


def rerunner(ctx: Context) -> Rerun:
    """G7's rerun: a placed instance's answer digest with exactly a scenario's items stood in. The binding is
    found again from the template's candidates (once per template); an item with no stand-in adds nothing."""
    bindings: dict[str, dict[tuple[tuple[str, str], ...], dict[str, ox.NamedNode | ox.Literal]]] = {}

    def rerun(template: Template, slots: tuple[tuple[str, str], ...], items: frozenset[str]) -> str:
        if template.id not in bindings:
            bindings[template.id] = {
                tuple((s.name, answers.term(b[s.name])) for s in template.slots): b
                for b in candidates(template, ctx)
            }
        bound = {ox.Variable(k): v for k, v in bindings[template.id][slots].items()}
        known = frozenset(i for i in map(Item.parse, items) if _stands_in(i, ctx))
        return answer_digest(ctx.sparql(template.gold, known, bound))

    return rerun


def _stands_in(item: Item, ctx: Context) -> bool:
    return (Item("er", item.id) if item.layer == "anchor" else item) in ctx.layered.items
