"""The template pool (``eval/templates/``): loading and the checks every template passes before it is counted.

A template is one TOML file (docs/FEASIBILITY.md, section 2). Loading refuses a template the tool could not
count honestly: a frame whose placeholders are not its slots, a gold query that does not project every slot
(pyoxigraph substitutes projected variables only), a literal written into a triple pattern, a glossary slot
(a publisher or a registry organisation) with no country beside it, no entity anchor at all, an ADB activity
printed by its title (F1: ADB activities share titles), or a set or count over themes (F3: cross-taxonomy
aggregates quantify over World Bank sectors only). A gold query is refused, too, if it names an excluded
graph or uses ``GRAPH``: the census runs it on one store whose graphs are its own layout.

**(d)'s part and side are computed** (D-027, B3), never typed by hand: a label that decides whether C3 is
assessed must not be. A (d) template is d2 if its gold query reads ``skos:closeMatch`` or ``skos:broadMatch``
(R10), else d1. A d2 template reads both taxonomies, so its side is ``cross``. A d1 template's side comes from
its concept slot types, the scheme constants of its gold query and ``kgl:hasTheme``; exactly one side must
result. A typed ``part`` or ``side`` is checked against the computed one, and only (d) has either.

**(f)'s fields** (D-027, A2 and B5). An (f) template names its kind of absence, ``false-premise`` or
``absent-from-corpus``; the patterns its document check runs (``document_patterns``); its answerable twin
(``answerable``, an (a) to (d) template with the same slots, the same frame and the same signature but for the
category, the kind and the answer type, which for (f) is always ``absent``), or ``"none"`` with
``answerable_reason``; and the fair-reader test (``neighbour``, the neighbouring value in the same publisher's
record or ``"none"``, and ``neighbour_reason``). Only (f) has these fields; :func:`load_pool` checks the
twins.

**(e)'s fields** (D-027, A1.1). An (e) template is one pair of D-025's list (``frame_kinds.LIST``,
which ``design.json`` holds): its ``doc_type`` and ``kind``, the answer ``narrative``, ``fact_sheet =
false``, exactly one slot, of type ``document``, printed by the ``reference`` surface (its id with its
project ids and its date), and a candidates query; no ``gold`` and no ``python``. Its signature is its
category, document type, kind and slot types (D-024), and two files may not share a pair. A pair dropped
for want of an eligible anchor is listed in ``e/dropped.json`` (:data:`E_DROPPED`), and the marker needs a
file or a listed drop for every pair.

**The pool-complete marker** (D-026, G6). ``eval/templates/POOL.json`` lists every template id with the
SHA-256 of its file. Until it exists the census counts no template (:func:`counted`), so no split, draw or
ladder figure can be read while the pool is written; once it exists the pool must match it exactly.
"""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from rdflib.namespace import SKOS
from rdflib.plugins.sparql import prepareQuery

from kglab import gold_dataset, paths
from kglab.feasibility import frame_kinds, signature, tags
from kglab.feasibility.frame_kinds import compiled
from kglab.feasibility.signature import literal_free
from kglab.namespaces import KGL, KGV, PREFIXES

TEMPLATES_DIR = paths.REPO / "eval" / "templates"
POOL_MARKER = "POOL.json"

CATEGORIES = ("a", "b", "c", "d", "e", "f")
CROSS_SOURCE = "x"  # D-026 G-F4: cross-source questions, outside every ladder and confirmatory test
CENSUS_PREDICATES = frozenset({str(KGL.correspondsTo), str(KGL.matchedProject)})
ANSWERS = ("value", "set", "count", "sum", "absent", "narrative")
ENTITY_TYPES = frozenset(
    {
        "project",
        "adb-project",
        "adb-activity",
        "organisation",
        "document",
        "concept:sector",
        "concept:theme",
        "concept:dac",
        "concept:policy-marker",
        "country",
    }
)
GLOSSARY_NEEDING_COUNTRY = frozenset({"publisher", "registry-organisation"})
GLOSSARY_TYPES = GLOSSARY_NEEDING_COUNTRY | {"year", "status", "role", "currency"}
SURFACES = ("id", "title", "name", "code", "reference")  # reference: a document's id, projects and date
MAX_SET = 10
ABSENCE_KINDS = ("false-premise", "absent-from-corpus")  # D-027, B5
F_FIELDS = ("document_patterns", "answerable", "answerable_reason", "neighbour", "neighbour_reason")
NO_TWIN = "none"
E_FIELDS = ("doc_type", "kind")
E_PAIRS = frozenset((t, k) for t, _group, _first, kinds in frame_kinds.LIST for k in kinds)  # D-025's 25
E_DROPPED = TEMPLATES_DIR / "e" / "dropped.json"
NO_ANCHOR = "no eligible anchor"  # the one reason an (e) pair is dropped (D-027, A1.5)
_PLACEHOLDER = re.compile(r"\{([a-z_][a-z0-9_]*)\}")
TAXONOMY_MATCHES = frozenset({str(SKOS.closeMatch), str(SKOS.broadMatch)})  # R10 of D-026
SIDE_OF_SLOT = {"concept:dac": "dac", "concept:sector": "worldbank", "concept:theme": "worldbank"}
SIDE_OF_IRI = {
    str(KGV["dac5"]): "dac",
    str(KGV["dac3"]): "dac",
    str(KGV["wb-sector"]): "worldbank",
    str(KGV["wb-theme"]): "worldbank",
    str(KGL.hasTheme): "worldbank",
}


class TemplateError(ValueError):
    """A template the tool refuses to count, with the file and the reason."""


@dataclass(frozen=True)
class Slot:
    name: str
    type: str
    surface: str


@dataclass(frozen=True)
class Template:
    id: str
    family: str
    category: str
    part: str
    side: str
    absence: str
    cq: str
    reserve: bool
    frame: str
    answer: str
    datatype: str
    unit: str
    superlative: str
    cap: int
    fact_sheet: bool
    python: str
    slots: tuple[Slot, ...]
    candidates: str
    gold: str
    path: Path
    document_patterns: tuple[str, ...] = ()  # (f) only, as the rest below
    answerable: str = ""
    answerable_reason: str = ""
    neighbour: str = ""
    neighbour_reason: str = ""
    doc_type: str = ""  # (e) only, as kind
    kind: str = ""

    @property
    def qualifier(self) -> str:
        """What else separates families within a category: (d)'s part and side, (f)'s kind of absence."""
        return "/".join(x for x in (self.part, self.side, self.absence) if x)


def _fail(path: Path, reason: str) -> TemplateError:
    return TemplateError(f"{path.name}: {reason}")


def _projected(query: str) -> set[str]:
    parsed = prepareQuery(query, initNs=PREFIXES)
    return {str(v) for v in dict(parsed.algebra).get("PV", [])}


def _check(t: Template) -> None:  # noqa: PLR0912, PLR0915 - one check per rule, each with its own message
    p = t.path
    if t.category not in (*CATEGORIES, CROSS_SOURCE):
        raise _fail(p, f"category {t.category!r} is not one of {(*CATEGORIES, CROSS_SOURCE)}")
    if t.answer not in ANSWERS:
        raise _fail(p, f"answer {t.answer!r} is not one of {ANSWERS}")
    if (t.answer == "absent") != (t.category == "f"):
        raise _fail(p, "only category (f) has the answer 'absent', and it always has")
    if (t.answer == "narrative") != (t.category == "e"):
        raise _fail(p, "only category (e) has the answer 'narrative', and it always has (D-027, A1.1)")
    if t.category == "f" and t.absence not in ABSENCE_KINDS:
        raise _fail(p, f"an (f) template's kind of absence is one of {ABSENCE_KINDS} (D-027, B5)")
    if not 1 <= t.cap <= MAX_SET or (t.answer != "set" and t.cap != 1):
        raise _fail(p, f"cap must be 1, or at most {MAX_SET} for a set")
    names = [s.name for s in t.slots]
    if len(set(names)) != len(names):
        raise _fail(p, "two slots share a name")
    if set(_PLACEHOLDER.findall(t.frame)) != set(names):
        raise _fail(
            p, f"the frame's placeholders {sorted(_PLACEHOLDER.findall(t.frame))} are not the slots {names}"
        )
    for s in t.slots:
        if s.type not in ENTITY_TYPES | GLOSSARY_TYPES:
            raise _fail(p, f"slot {s.name}: unknown type {s.type!r}")
        if s.surface not in SURFACES:
            raise _fail(p, f"slot {s.name}: unknown surface {s.surface!r}")
        if s.type == "adb-activity" and s.surface == "title":
            raise _fail(p, f"slot {s.name}: an ADB activity is never printed by its title (F1)")
        if s.surface == "reference" and s.type != "document":
            raise _fail(p, f"slot {s.name}: only a document is printed by its reference (D-027, A1.1)")
    types = {s.type for s in t.slots}
    if not types & ENTITY_TYPES:
        raise _fail(p, "no slot is an entity anchor")
    if types & GLOSSARY_NEEDING_COUNTRY and "country" not in types:
        raise _fail(p, "a publisher or registry slot needs a country slot beside it (F2)")
    if t.answer in ("set", "count") and "concept:theme" in types and t.part == "d2":
        raise _fail(p, "a cross-taxonomy set or count quantifies over sectors only (F3)")
    if t.category == "e":
        _check_e(t)
        return
    try:
        projected = _projected(t.gold)
        _projected(t.candidates)
    except Exception as exc:  # rdflib raises pyparsing's and its own errors
        raise _fail(p, f"a query does not parse: {exc}") from exc
    if missing := sorted(set(names) - projected):
        raise _fail(p, f"the gold query does not project the slots {missing}")
    try:
        gold_dataset.refuse(t.gold)
    except gold_dataset.GoldDatasetError as exc:
        raise _fail(p, str(exc)) from exc
    if gold_dataset.uses(t.gold, "GRAPH"):
        raise _fail(p, "the gold query uses GRAPH; an answer must not depend on which graph a triple sits in")
    _check_census_reads(t)
    if not literal_free(t.gold):
        raise _fail(
            p, "the gold query writes a literal into a triple pattern; slots are bound, never written"
        )


def _check_e(t: Template) -> None:
    """(e)'s rules (D-027, A1.1): one pair of the list, one document slot printed by its reference, a
    candidates query that projects it, no fact sheet."""
    p = t.path
    if (t.doc_type, t.kind) not in E_PAIRS:
        raise _fail(p, f"({t.doc_type!r}, {t.kind!r}) is not a pair of D-025's list in design.json")
    if [(s.type, s.surface) for s in t.slots] != [("document", "reference")]:
        raise _fail(p, "an (e) template has one slot, a document printed by its reference (D-027, A1.1)")
    if t.fact_sheet:
        raise _fail(p, "an (e) question has no fact sheet: fact_sheet = false (D-027, A1.1)")
    try:
        projected = _projected(t.candidates)
    except Exception as exc:  # rdflib raises pyparsing's and its own errors
        raise _fail(p, f"a query does not parse: {exc}") from exc
    if projected != {t.slots[0].name}:
        raise _fail(p, f"the candidates query projects {sorted(projected)}, not the slot {t.slots[0].name!r}")
    try:
        gold_dataset.refuse(t.candidates)
    except gold_dataset.GoldDatasetError as exc:
        raise _fail(p, str(exc)) from exc


def _e_fields(path: Path, data: dict[str, Any], t: Template) -> Template:
    """(e)'s pair, required there; refused elsewhere, as are a gold query and a twin in (e) (A1.1)."""
    present = [k for k in E_FIELDS if k in data]
    has_gold, has_python = "gold" in data.get("sparql", {}), "python" in data
    if t.category != "e":
        if present:
            raise _fail(path, f"only an (e) template has {present}")
        if not has_gold or not has_python:
            raise _fail(path, "a template has a gold query and a Python twin; only (e) has neither")
        return t
    if has_gold or has_python:
        raise _fail(path, "an (e) template has no gold query and no Python twin (D-027, A1.1)")
    if len(present) != len(E_FIELDS):
        raise _fail(path, f"an (e) template names its {' and '.join(E_FIELDS)} (D-027, A1.1)")
    return replace(t, doc_type=str(data["doc_type"]), kind=str(data["kind"]))


def signature_text(t: Template) -> str:
    """A template's signature (D-024): over its gold query, or for (e), its document type and kind."""
    slot_types = [s.type for s in t.slots]
    if t.category == "e":
        return signature.document_signature(doc_type=t.doc_type, kind=t.kind, slot_types=slot_types).text
    return signature.signature(
        t.gold, category=t.category, slot_types=slot_types, answer=t.answer, qualifier=t.qualifier
    ).text


def d_part(gold: str) -> str:
    """d2 if the gold query reads a taxonomy match (R10), else d1 (D-027, B3)."""
    return "d2" if tags.predicates(gold) & TAXONOMY_MATCHES else "d1"


def d_sides(slot_types: Iterable[str], gold: str) -> frozenset[str]:
    """The sides a d1 template's concept slot types, its gold query's scheme constants and ``kgl:hasTheme``
    give (D-027, B3)."""
    named = tags.iris(gold)
    return frozenset(
        {SIDE_OF_SLOT[s] for s in slot_types if s in SIDE_OF_SLOT}
        | {SIDE_OF_IRI[i] for i in named if i in SIDE_OF_IRI}
    )


def _part_and_side(path: Path, data: dict[str, Any], t: Template) -> Template:
    """(d)'s computed part and side, checked against any typed value; no other category has either."""
    typed_part, typed_side = str(data.get("part", "")), str(data.get("side", ""))
    if t.category != "d":
        if typed_part or typed_side:
            raise _fail(path, "only a (d) template has a part and a side (D-027, B3)")
        return t
    try:
        part = d_part(t.gold)
        sides = d_sides((s.type for s in t.slots), t.gold)
    except Exception as exc:  # rdflib raises pyparsing's and its own errors
        raise _fail(path, f"a query does not parse: {exc}") from exc
    if part == "d2":
        side = "cross"
    else:
        if len(sides) != 1:
            found = ", ".join(sorted(sides)) or "none"
            raise _fail(path, f"a d1 template's slots and gold query give one side, not {found} (D-027, B3)")
        (side,) = sides
    if typed_part and typed_part != part:
        raise _fail(path, f"its part is {part}, computed from its gold query, not {typed_part} (D-027, B3)")
    if typed_side and typed_side != side:
        raise _fail(
            path, f"its side is {side}, computed from its slots and gold query, not {typed_side} (D-027, B3)"
        )
    return replace(t, part=part, side=side)


def _f_fields(path: Path, data: dict[str, Any], t: Template) -> Template:
    """(f)'s fields, required there and refused elsewhere (D-027, A2.2, A2.5 and A2.7)."""
    present = [k for k in F_FIELDS if k in data]
    if t.category != "f":
        if present:
            raise _fail(path, f"only an (f) template has {present}")
        return t
    patterns = data.get("document_patterns")
    if not isinstance(patterns, list) or not patterns or not all(isinstance(x, str) and x for x in patterns):
        raise _fail(path, "an (f) template lists its document_patterns, one or more (D-027, A2.2)")
    for x in patterns:
        try:
            compiled(x)  # as the document check matches it
        except re.error as exc:
            raise _fail(path, f"document pattern {x!r} does not compile: {exc}") from exc
    if not any(s.type == "project" for s in t.slots):
        raise _fail(path, "an (f) template has a project slot: its documents are what the check reads (A2.1)")
    text = {k: str(data.get(k, "")).strip() for k in F_FIELDS[1:]}
    if not text["answerable"]:
        raise _fail(path, f"an (f) template names its answerable twin, or {NO_TWIN!r} (D-027, A2.7)")
    if (text["answerable"] == NO_TWIN) != bool(text["answerable_reason"]):
        raise _fail(path, f"answerable_reason is given exactly when answerable is {NO_TWIN!r} (D-027, A2.7)")
    if not text["neighbour"] or not text["neighbour_reason"]:
        raise _fail(
            path, "an (f) template records the fair-reader test: neighbour and neighbour_reason (A2.5)"
        )
    return replace(
        t,
        document_patterns=tuple(patterns),
        answerable=text["answerable"],
        answerable_reason=text["answerable_reason"],
        neighbour=text["neighbour"],
        neighbour_reason=text["neighbour_reason"],
    )


def neutral_signature(t: Template) -> str:
    """A template's signature with its category, qualifier and answer type left out: what an (f) template and
    its answerable twin share (D-027, A2.7)."""
    slot_types = [s.type for s in t.slots]
    return signature.signature(t.gold, category="", slot_types=slot_types, answer="", qualifier="").text


def check_twins(pool: Iterable[Template]) -> None:
    """Each (f) template's answerable twin is in (a) to (d), with equal slots, frame and neutral signature."""
    by_id = {t.id: t for t in pool}
    for t in by_id.values():
        if t.category != "f" or t.answerable == NO_TWIN:
            continue
        twin = by_id.get(t.answerable)
        if twin is None or twin.category not in CATEGORIES[:4]:
            raise _fail(t.path, f"its answerable twin {t.answerable!r} is no (a) to (d) template of the pool")
        if twin.slots != t.slots or twin.frame != t.frame:
            raise _fail(t.path, f"its answerable twin {twin.id} has other slots or another frame (A2.7)")
        if neutral_signature(twin) != neutral_signature(t):
            raise _fail(t.path, f"its answerable twin {twin.id} has another gold query signature (A2.7)")


def _check_census_reads(t: Template) -> None:
    """D-026: R2's refusals, and category ``x`` for every template that reads a census match (G-F4)."""
    named = tags.predicates(t.gold) & CENSUS_PREDICATES
    if named and t.answer == "absent":
        raise _fail(t.path, "an absence of a census match rests on pairs no item verifies (D-026, R2)")
    if tags.negated_predicates(t.gold) & CENSUS_PREDICATES:
        raise _fail(
            t.path,
            "a census match read inside NOT EXISTS, MINUS or OPTIONAL rests on pairs no item verifies"
            " (D-026, R2)",
        )
    if named and t.category != CROSS_SOURCE:
        raise _fail(t.path, "a template that reads a census match is category x (D-026, G-F4)")
    if not named and t.category == CROSS_SOURCE:
        raise _fail(
            t.path, "a category x template reads kgl:correspondsTo or kgl:matchedProject (D-026, G-F4)"
        )


def load(path: Path) -> Template:
    """One template, checked."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        sparql = data["sparql"]
        t = Template(
            id=str(data["id"]),
            family=str(data["family"]),
            category=str(data["category"]),
            part="",
            side="",
            absence=str(data.get("absence", "")),
            cq=str(data.get("cq", "")),
            reserve=bool(data.get("reserve", False)),
            frame=str(data["frame"]),
            answer=str(data["answer"]),
            datatype=str(data.get("datatype", "")),
            unit=str(data.get("unit", "")),
            superlative=str(data.get("superlative", "")),
            cap=int(data.get("cap", 1)),
            fact_sheet=bool(data["fact_sheet"]),
            python=str(data.get("python", "")),
            slots=tuple(Slot(str(s["name"]), str(s["type"]), str(s["surface"])) for s in data["slots"]),
            candidates=str(sparql["candidates"]),
            gold=str(sparql.get("gold", "")),
            path=path,
        )
    except (KeyError, TypeError, ValueError, tomllib.TOMLDecodeError) as exc:
        raise _fail(path, f"cannot be read: {exc!r}") from exc
    if t.id != path.stem:
        raise _fail(path, f"id {t.id!r} is not the file name")
    if path.parent.name != t.category:
        raise _fail(path, f"lives in {path.parent.name}/ but is category {t.category!r}")
    t = _e_fields(path, data, t)
    t = _f_fields(path, data, _part_and_side(path, data, t))
    _check(t)
    return t


def load_pool(directory: Path = TEMPLATES_DIR) -> list[Template]:
    """Every template, sorted by id; refuses duplicate ids."""
    pool = [load(p) for p in sorted(directory.glob("*/*.toml"))]
    ids = [t.id for t in pool]
    if dupes := sorted({i for i in ids if ids.count(i) > 1}):
        msg = f"duplicate template ids: {dupes}"
        raise TemplateError(msg)
    check_twins(pool)
    pairs = [(t.doc_type, t.kind) for t in pool if t.category == "e"]
    if shared := sorted({p for p in pairs if pairs.count(p) > 1}):
        msg = f"two (e) templates share a pair: {shared} (D-027, A1.1)"
        raise TemplateError(msg)
    return sorted(pool, key=lambda t: t.id)


def e_dropped(path: Path = E_DROPPED) -> dict[tuple[str, str], str]:
    """The (e) pairs dropped for want of an eligible anchor, each with its log line (D-027, A1.5)."""
    if not path.is_file():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))["dropped"]
    out: dict[tuple[str, str], str] = {}
    for r in rows:
        pair = (str(r["doc_type"]), str(r["kind"]))
        if pair not in E_PAIRS or r["reason"] != NO_ANCHOR or pair in out:
            msg = f"{path.name}: {pair} is not a pair of the list dropped once for {NO_ANCHOR!r}"
            raise TemplateError(msg)
        out[pair] = str(r["log"])
    return out


def check_e_pairs(pool: Iterable[Template], dropped: Mapping[tuple[str, str], str]) -> None:
    """The marker's (e) rule: each of the list's pairs is a template or a listed drop, never both (A1.5)."""
    written = {(t.doc_type, t.kind) for t in pool if t.category == "e"}
    if both := sorted(written & set(dropped)):
        msg = f"(e) pairs both written and dropped: {both}"
        raise TemplateError(msg)
    if missing := sorted(E_PAIRS - written - set(dropped)):
        msg = f"(e) pairs neither written nor listed as dropped: {missing} (D-027, A1.5)"
        raise TemplateError(msg)


def file_hashes(pool: list[Template]) -> dict[str, str]:
    """Each template id with the SHA-256 of its file's bytes."""
    return {t.id: hashlib.sha256(t.path.read_bytes()).hexdigest() for t in sorted(pool, key=lambda t: t.id)}


def marker_text(pool: list[Template]) -> str:
    """The pool-complete marker for this pool (D-026, G6)."""
    return json.dumps({"complete": True, "templates": file_hashes(pool)}, indent=2, sort_keys=True) + "\n"


def counted(pool: list[Template], directory: Path = TEMPLATES_DIR) -> list[Template]:
    """The templates the census counts: none before the pool-complete marker exists (D-026, G6); after it,
    the whole pool, which must match the marker's ids and file hashes."""
    marker = directory / POOL_MARKER
    if not marker.is_file():
        return []
    listed = json.loads(marker.read_text(encoding="utf-8")).get("templates", {})
    found = file_hashes(pool)
    if listed != found:
        changed = sorted(
            set(listed) ^ set(found) | {i for i in set(listed) & set(found) if listed[i] != found[i]}
        )
        msg = (
            f"the pool differs from {POOL_MARKER} in {changed}; a change after it is a logged one (D-026, G6)"
        )
        raise TemplateError(msg)
    return pool
