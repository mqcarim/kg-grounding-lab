"""Resolver version 2 applied (D-017): which organisation each name record resolves to, and by what evidence.

The input is the committed output of ``kglab er`` (``records.jsonl``, ``pairs.jsonl``, ``clusters.jsonl``),
read and never changed. Each name record that stands for mentions (not a registry label) gets:

* **an organisation.** A cluster that reaches a registry record resolves to that registry organisation; any
  other cluster is a new organisation, ``er/<record id>``, named after its *representative*: the member with
  the most mentions, then the lowest record id. So the identifier does not move while that record stays in
  the cluster. Its preferred label is the representative's name; every other member's name is an
  alternative label.
* **a method and a probability.** Those of the strongest pair that joins the record to another member of its
  cluster: the highest match probability; on a tie, a rule pair before a model pair, the rules in the order of
  :data:`~kglab.er.records.RULE_METHODS` (the strictest first), then the higher match weight, then the lower
  partner record id. A record its cluster shares with no other gets :data:`UNMERGED_METHOD` and probability 1.

The builder writes the result into ``graph:er`` (:mod:`kglab.build`). Mentions an exact crosswalk resolves are
never records (:data:`~kglab.er.records.CROSSWALK_METHODS`), so applying the clusters never changes the
resolver's own input.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from kglab import paths
from kglab.er.io import read_jsonl, read_pairs, read_records
from kglab.er.records import RULE_METHODS, SPLINK_METHOD, NameRecord, ScoredPair

ER_DIR = paths.REPO / "data" / "er"
FILES = ("records.jsonl", "pairs.jsonl", "clusters.jsonl")
UNMERGED_METHOD = "er-unmerged-2"  # a record version 2 merged with no other
MINTED_PREFIX = "er/"  # organisation ids minted for clusters that reach no registry organisation
_ONE = Decimal("1.0")
_RANK = {m: i for i, m in enumerate((*RULE_METHODS, SPLINK_METHOD))}


@dataclass(frozen=True)
class Resolution:
    organisation: str  # a registry organisation id, or MINTED_PREFIX + the representative's record id
    method: str
    probability: Decimal


@dataclass(frozen=True)
class MintedOrganisation:
    id: str  # MINTED_PREFIX + the representative's record id
    label: str
    alt_labels: tuple[str, ...]


@dataclass(frozen=True)
class Applied:
    resolutions: Mapping[str, Resolution]  # by record id; mention records only
    organisations: tuple[MintedOrganisation, ...]  # sorted by id
    sha256: str  # of the three input files, for the activity that applied them


def representative(members: Iterable[NameRecord]) -> NameRecord:
    """The member with the most mentions, then the lowest record id."""
    return min(members, key=lambda r: (-r.mentions, r.record_id))


def _label(r: NameRecord) -> str:
    label = r.name if r.name else r.ref
    if not label:
        msg = f"{r.record_id} has neither a name nor a reference"
        raise ValueError(msg)
    return label


def _strength(p: ScoredPair, partner: str) -> tuple[float, int, float, str]:
    """A sort key: the strongest pair sorts first."""
    weight = float("inf") if p.match_weight is None else p.match_weight
    return (-p.match_probability, _RANK.get(p.method, len(_RANK)), -weight, partner)


def strongest(record: str, cluster: set[str], pairs: Iterable[ScoredPair]) -> ScoredPair | None:
    """The strongest pair joining ``record`` to another member of its cluster, if any."""
    joining = [
        (p, p.right if p.left == record else p.left)
        for p in pairs
        if record in (p.left, p.right) and (p.right if p.left == record else p.left) in cluster - {record}
    ]
    if not joining:
        return None
    return min(joining, key=lambda pp: _strength(*pp))[0]


def apply_clusters(
    records: Sequence[NameRecord], pairs: Sequence[ScoredPair], clusters: Mapping[str, str], sha256: str = ""
) -> Applied:
    """Each mention record's organisation, method and probability, and the organisations minted for them."""
    by_id = {r.record_id: r for r in records}
    if set(by_id) != set(clusters):
        msg = "the clusters do not cover exactly the records"
        raise ValueError(msg)
    members: dict[str, list[NameRecord]] = defaultdict(list)
    for rid, cluster in sorted(clusters.items()):
        members[cluster].append(by_id[rid])
    by_record: dict[str, list[ScoredPair]] = defaultdict(list)
    for p in pairs:
        by_record[p.left].append(p)
        by_record[p.right].append(p)
    resolutions: dict[str, Resolution] = {}
    minted: list[MintedOrganisation] = []
    for group in members.values():
        mentioned = [r for r in group if r.organisation is None]
        if not mentioned:
            continue
        registry = sorted({r.organisation for r in group if r.organisation is not None})
        if len(registry) > 1:
            msg = f"a cluster reaches two registry organisations: {registry}"
            raise ValueError(msg)
        if registry:
            organisation = registry[0]
        else:
            rep = representative(mentioned)
            organisation = MINTED_PREFIX + rep.record_id
            label = _label(rep)
            alts = sorted({_label(r) for r in mentioned} - {label})
            minted.append(MintedOrganisation(organisation, label, tuple(alts)))
        ids = {r.record_id for r in group}
        for r in mentioned:
            pair = strongest(r.record_id, ids, by_record[r.record_id])
            if pair is None:
                if len(group) > 1:
                    msg = f"{r.record_id} shares a cluster but no pair joins it to another member"
                    raise ValueError(msg)
                resolutions[r.record_id] = Resolution(organisation, UNMERGED_METHOD, _ONE)
            else:
                prob = Decimal(repr(float(pair.match_probability)))
                resolutions[r.record_id] = Resolution(organisation, pair.method, prob)
    return Applied(dict(sorted(resolutions.items())), tuple(sorted(minted, key=lambda o: o.id)), sha256)


def load(er_dir: Path = ER_DIR) -> Applied | None:
    """Resolver version 2 applied to its committed output in ``er_dir``; None if there is none."""
    if not all((er_dir / name).exists() for name in FILES):
        return None
    digest = hashlib.sha256()
    for name in FILES:
        digest.update(name.encode("utf-8") + b"\0" + (er_dir / name).read_bytes() + b"\0")
    clusters = {str(row["record_id"]): str(row["cluster"]) for row in read_jsonl(er_dir / "clusters.jsonl")}
    return apply_clusters(
        read_records(er_dir / "records.jsonl"),
        read_pairs(er_dir / "pairs.jsonl"),
        clusters,
        digest.hexdigest(),
    )
