"""Check 1: a slot's printed surface names exactly one entity of its type (FEASIBILITY.md section 4).

A slot prints its entity by id, title, name or code; an (e) document by its reference: its id, then in
brackets its project id or ids and its date, as "wds-1 (project P123456; 2015-03-01)" (D-027, A1.1), since an
arm with no index by document id cannot find a document from its id alone. Check 1 reads the id; a document
with no project or with two dates has no reference, and one with no date prints without it.

The check reads every entity of the slot's universe with the printed property and fails if the entity has no
such value or several, or if its value, compared with case and spacing folded, also names another entity of
the universe. A name is compared with every ``prefLabel`` and
``altLabel``, so a name that is another organisation's short form fails. Projects and ADB activities share one
universe (``kgl:Project``): a question that prints a title cannot say which kind of record it means. A year is
a literal and is unique by construction. The index is read once, over the gold dataset with every item stood
in, because an organisation the resolver minted has its label only there.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

import pyoxigraph as ox

from kglab.feasibility.answers import iri

PREFIXES = """PREFIX kgl: <https://w3id.org/kg-grounding-lab/ont#>
PREFIX kgv: <https://w3id.org/kg-grounding-lab/vocab/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX dcterms: <http://purl.org/dc/terms/>
"""
# Each slot type's universe, as a pattern binding ?e.
UNIVERSES: dict[str, str] = {
    "project": "?e a kgl:Project .",
    "adb-activity": "?e a kgl:Project .",
    "adb-project": "?e a kgl:SourceProject .",
    "organisation": "?e a kgl:Organisation .",
    "registry-organisation": "?e a kgl:Organisation .",
    "publisher": "?e a kgl:Organisation .",
    "document": "?e a kgl:Document .",
    "concept:sector": "?e skos:inScheme kgv:wb-sector .",
    "concept:theme": "?e skos:inScheme kgv:wb-theme .",
    "concept:dac": "VALUES ?scheme { kgv:dac5 kgv:dac3 } ?e skos:inScheme ?scheme .",
    "concept:policy-marker": "?e skos:inScheme kgv:iati-policy-marker .",
    "country": "?e a kgl:Country .",
    "status": "?e skos:inScheme kgv:activity-status .",
    "role": "?e skos:inScheme kgv:org-role .",
    "currency": "?e skos:inScheme kgv:currency .",
}
PRINTED: dict[str, str] = {
    "id": "dcterms:identifier",
    "title": "dcterms:title",
    "name": "skos:prefLabel",
    "code": "skos:notation",
    "reference": "dcterms:identifier",  # (e) prints a document's id, projects and date; check 1 is on the id
}
_ALSO = {"name": "skos:altLabel"}  # other values a printed name could be taken for
_PROJECTS = "SELECT ?e ?s WHERE { ?e a kgl:Document . ?p kgl:hasDocument ?e . ?p dcterms:identifier ?s }"
_DATES = "SELECT ?e ?s WHERE { ?e a kgl:Document ; dcterms:issued ?s }"
LITERAL_TYPES = frozenset({"year"})
_SPACE = re.compile(r"\s+")


def fold(text: str) -> str:
    return _SPACE.sub(" ", text).strip().casefold()


Query = Callable[[str], ox.QuerySolutions]


@dataclass
class Surfaces:
    """The printed surfaces of every slot type, read once per (type, surface) from ``query``."""

    query: Query
    _printed: dict[tuple[str, str], dict[str, list[str]]] = field(default_factory=dict, repr=False)
    _names: dict[tuple[str, str], dict[str, set[str]]] = field(default_factory=dict, repr=False)
    _parts: dict[str, dict[str, set[str]]] = field(default_factory=dict, repr=False)

    def _read(self, slot_type: str, surface: str) -> None:
        key = (slot_type, surface)
        if key in self._printed:
            return
        universe = UNIVERSES[slot_type]
        printed: dict[str, list[str]] = defaultdict(list)
        names: dict[str, set[str]] = defaultdict(set)
        properties = [PRINTED[surface]] + ([_ALSO[surface]] if surface in _ALSO else [])
        for prop in properties:
            rows = self.query(f"{PREFIXES}SELECT ?e ?s WHERE {{ {universe} ?e {prop} ?s }}")
            for row in rows:
                e, s = row["e"], row["s"]
                assert isinstance(e, ox.NamedNode) and isinstance(s, ox.Literal)
                local = iri(e.value)
                if prop == PRINTED[surface]:
                    printed[local].append(s.value)
                names[fold(s.value)].add(local)
        self._printed[key] = dict(printed)
        self._names[key] = dict(names)

    def _part(self, which: str, entity: str) -> set[str]:
        if which not in self._parts:
            found: dict[str, set[str]] = defaultdict(set)
            for row in self.query(PREFIXES + (_PROJECTS if which == "projects" else _DATES)):
                e, s = row["e"], row["s"]
                assert isinstance(e, ox.NamedNode) and isinstance(s, ox.Literal)
                found[iri(e.value)].add(s.value)
            self._parts[which] = dict(found)
        return self._parts[which].get(entity, set())

    def _value(self, slot_type: str, surface: str, entity: str) -> str | None:
        """The one value of the printed property, or None if the entity has none or several."""
        self._read(slot_type, surface)
        values = sorted(set(self._printed[slot_type, surface].get(entity, [])))
        return values[0] if len(values) == 1 else None

    def printed(self, slot_type: str, surface: str, entity: str) -> str | None:
        """The one surface an entity prints, or None if it has none or several."""
        if slot_type in LITERAL_TYPES:
            return entity
        value = self._value(slot_type, surface, entity)
        if value is None or surface != "reference":
            return value
        projects, dates = sorted(self._part("projects", entity)), sorted(self._part("dates", entity))
        if not projects or len(dates) > 1:
            return None
        said = f"project{'s' if len(projects) > 1 else ''} {', '.join(projects)}"
        return f"{value} ({'; '.join([said, *dates])})"

    def unique(self, slot_type: str, surface: str, entity: str) -> bool:
        """Check 1 for one slot: the entity prints one surface and its value names no other entity."""
        if slot_type in LITERAL_TYPES:
            return True
        value = self._value(slot_type, surface, entity)
        names = self._names[slot_type, surface]
        return (
            value is not None
            and self.printed(slot_type, surface, entity) is not None
            and (names.get(fold(value), set()) == {entity})
        )
