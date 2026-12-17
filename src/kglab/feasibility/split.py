"""Which side of the dev and test split an entity is on (D-022, resolution F2).

Dev is three whole study countries (D-023); test is the other ten. A project, record or operation is dev
if every study country it names is a dev country, else test. An ADB activity follows its source project. A
document follows its projects and is usable only if they are all on one side. An organisation is dev or test
if every project that mentions it is; one that spans both sides is ``both``: it anchors test questions only,
scoped to a test country. A concept that is the only anchor of a question splits by a hash of its scheme and
code.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

import pyoxigraph as ox

from kglab import build
from kglab.documents import DocumentRecord
from kglab.feasibility import answers
from kglab.feasibility.countries import local_id
from kglab.feasibility.draw import digest
from kglab.namespaces import KGL
from kglab.tables import Tables

Side = Literal["dev", "test", "both"]
DEV: Literal["dev"] = "dev"
TEST: Literal["test"] = "test"
BOTH: Literal["both"] = "both"
CONCEPT_PURPOSE = "concept"
CONCEPT_DEV_MODULUS = 5  # a lone concept is dev if its digest's first 8 hex digits are divisible by 5


def side_of_countries(countries: Iterable[str], dev: frozenset[str]) -> Side:
    """Dev if every study country named is a dev country, else test. Naming none is test (never seen)."""
    named = frozenset(countries)
    return DEV if named and named <= dev else TEST


def side_of_sides(sides: Iterable[Side]) -> Side:
    """The side of an entity that follows several others: one side if they agree, else ``both``."""
    seen = set(sides)
    if not seen:
        return TEST
    if seen == {DEV}:
        return DEV
    if seen == {TEST}:
        return TEST
    return BOTH


def concept_side(scheme: str, code: str) -> Side:
    """A concept that is the only anchor: dev if int(first 8 hex digits of the digest) % 5 == 0."""
    head = digest(CONCEPT_PURPOSE, f"{scheme}:{code}")[:8]
    return DEV if int(head, 16) % CONCEPT_DEV_MODULUS == 0 else TEST


@dataclass(frozen=True)
class Split:
    """The side of every record, ADB source project, document and organisation."""

    dev_countries: frozenset[str]
    records: dict[str, Side]  # by the builder's local id (wb-..., iati-...)
    adb_projects: dict[str, Side]  # by ADB project number
    documents: dict[str, Side]  # by document id; BOTH means unusable
    organisations: dict[str, Side]

    def summary(self) -> dict[str, dict[str, int]]:
        def count(sides: Mapping[str, Side]) -> dict[str, int]:
            return {s: sum(1 for v in sides.values() if v == s) for s in (DEV, TEST, BOTH)}

        return {
            "records": count(self.records),
            "adb_projects": count(self.adb_projects),
            "documents": count(self.documents),
            "organisations": count(self.organisations),
        }


def split(
    dev: frozenset[str],
    records: Mapping[str, frozenset[str]],
    adb_activities: Mapping[str, str],
    documents: Mapping[str, frozenset[str]],
    organisations: Mapping[str, frozenset[str]],
) -> Split:
    """The split of every entity.

    ``records``: each record's study countries. ``adb_activities``: each ADB activity record's source project
    number. ``documents``: each document's projects (record ids). ``organisations``: the records that mention
    each organisation.
    """
    by_project: dict[str, set[str]] = {}
    for record, project in adb_activities.items():
        by_project.setdefault(project, set()).update(records[record])
    adb = {p: side_of_countries(c, dev) for p, c in sorted(by_project.items())}
    record_side: dict[str, Side] = {
        r: adb[adb_activities[r]] if r in adb_activities else side_of_countries(c, dev)
        for r, c in sorted(records.items())
    }
    docs = {d: side_of_sides(record_side[r] for r in rs) for d, rs in sorted(documents.items())}
    orgs = {o: side_of_sides(record_side[r] for r in rs) for o, rs in sorted(organisations.items())}
    return Split(dev, record_side, adb, docs, orgs)


# ---------------------------------------------------------------------------------------------- the inputs

_MENTIONED_BY = f"""
SELECT DISTINCT ?org ?project WHERE {{
  ?project <{KGL.hasParticipation}> ?x . ?x <{KGL.orgMention}> ?m . ?m <{KGL.resolvedTo}> ?org .
}}"""


def adb_activities(tables: Tables) -> dict[str, str]:
    """Each ADB activity record that names a source project, with that project's number."""
    return {
        local_id(build.iati_project(r.activity.identifier)): r.activity.parent_project
        for r in tables.iati
        if r.activity.source == "adb" and r.activity.parent_project
    }


def document_projects(index: Iterable[DocumentRecord]) -> dict[str, frozenset[str]]:
    """Each World Bank document's projects, as record ids (a document can serve several)."""
    out: dict[str, set[str]] = {}
    for d in index:
        out.setdefault(d.id, set()).add(local_id(build.wb_project(d.project)))
    return {d: frozenset(rs) for d, rs in sorted(out.items())}


def organisation_records(store: ox.Store) -> dict[str, frozenset[str]]:
    """Each organisation's mentioning records, as the build resolves them (exact and resolver links). An
    organisation is keyed by its local path, as answers and slots spell it (``er/r-...`` for a resolver
    cluster), not by its last segment."""
    out: dict[str, set[str]] = {}
    rows = store.query(_MENTIONED_BY, use_default_graph_as_union=True)
    assert isinstance(rows, ox.QuerySolutions)
    for row in rows:
        org, project = row["org"], row["project"]
        assert isinstance(org, ox.NamedNode) and isinstance(project, ox.NamedNode)
        out.setdefault(answers.iri(org.value), set()).add(local_id(project.value))
    return {o: frozenset(rs) for o, rs in sorted(out.items())}
