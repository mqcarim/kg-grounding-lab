"""Clusters: the connected components of the pairs at the cluster threshold, under the cannot-link rules."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence

from kglab.er.names import lists_bodies
from kglab.er.records import NameRecord, ScoredPair, _specific
from kglab.er.rules import siblings

CLUSTER_THRESHOLD = 0.95  # match probability, fixed before any label is seen (D-010)
THRESHOLD_WEIGHT = math.log2(CLUSTER_THRESHOLD / (1 - CLUSTER_THRESHOLD))  # 4.25 bits


def clusters(
    records: Sequence[NameRecord], pairs: Iterable[ScoredPair], threshold: float = CLUSTER_THRESHOLD
) -> dict[str, str]:
    """Clusters of the pairs at or above ``threshold``, each named by its least record id.

    Each registry organisation's labels start as one cluster. Pairs are then joined strongest first, and a
    join is refused if the merged cluster would hold two registry organisations (the registry says they
    differ) or domestic public bodies of two countries (the cannot-link rule, applied to whole clusters so
    that a chain of pairs cannot break it). Without the first check, "African Development Bank", whose
    initials are ADB, chains the African and Asian banks together. A name that lists several bodies
    (:func:`lists_bodies`) joins only records of exactly its name, or it would chain the bodies it lists.
    And a pair joins no two clusters that hold siblings (:func:`siblings`), so no chain can join them.
    """
    parent = {r.record_id: r.record_id for r in records}
    orgs = {r.record_id: frozenset({r.organisation} if r.organisation is not None else ()) for r in records}
    countries = {
        r.record_id: frozenset({r.country} if r.domestic and _specific(r.country) else ()) for r in records
    }
    norm = {r.record_id: r.canonical for r in records}
    listing = {r.record_id for r in records if r.name and lists_bodies(r.name)}
    features = {r.record_id: r.features() for r in records}
    members = {r.record_id: [r.record_id] for r in records}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: str, y: str, *, check_siblings: bool = True) -> None:
        a, b = find(x), find(y)
        if a == b or len(orgs[a] | orgs[b]) > 1 or len(countries[a] | countries[b]) > 1:
            return
        if check_siblings and any(siblings(features[i], features[j]) for i in members[a] for j in members[b]):
            return
        root, child = min(a, b), max(a, b)
        parent[child] = root
        orgs[root] |= orgs[child]
        countries[root] |= countries[child]
        members[root] += members.pop(child)

    by_org: dict[str, list[str]] = defaultdict(list)
    for r in records:
        if r.organisation is not None:
            by_org[r.organisation].append(r.record_id)
    for ids in by_org.values():
        for other in ids[1:]:
            union(ids[0], other, check_siblings=False)  # the registry says these labels are one organisation
    strong = [p for p in pairs if p.match_probability >= threshold]
    for p in sorted(strong, key=lambda p: (-p.match_probability, p.left, p.right)):
        if (p.left in listing or p.right in listing) and norm[p.left] != norm[p.right]:  # canonical names
            continue  # a list of bodies is one organisation with no single body (guide rule 4)
        union(p.left, p.right)
    return {r: find(r) for r in sorted(parent)}
