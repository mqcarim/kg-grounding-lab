"""Pack B's anchors: a seeded, stratified draw of 30 organisations (D-022 F2; D-024 Q2; FEASIBILITY.md 7).

* **The frame.** A resolver cluster whose records all lie in one study country, with 3 or more mentions, that
  holds no registry record (so it is no publisher or registry organisation). On the committed clusters that is
  147: 58 with several records and 89 with one. An anchor is *eligible* if it also gives at least one valid
  instance in an organisation-slot template under S4; the caller says which.
* **Two strata,** several records and one record. Within a country and stratum, clusters are ordered by the
  digest of ``20261216|packB|<representative record>`` (the record the resolver names its organisation
  after).
* **Rounds.** 1: one several-record cluster per country, dev countries first; 2: one one-record cluster per
  country, in the same order; 3: one more several-record cluster for each of the 4 test countries with the
  most eligible clusters, ties by code. A country with no cluster left in a stratum takes its turn from the
  other. Countries are in code order (alpha-2 and alpha-3 order agree for the 13).
* **The owner-time cap.** Each anchor shows every name record that could be it: its cluster, its blocking
  candidates and the D-013 labelled pairs that involve it. If the rows pass 600, anchors are cut from the end
  of the draw until they fit; the cut is reported, never redrawn.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from kglab import paths
from kglab.feasibility.draw import ordered

MIN_MENTIONS = 3
ROW_CAP = 600
EXTRA_ROUND_COUNTRIES = 4
NOT_ONE_COUNTRY = frozenset({"multi", "any", "none"})
MINTED_PREFIX = "er/"


class PackBError(ValueError):
    """Clusters the draw cannot read."""


@dataclass(frozen=True)
class Cluster:
    organisation: str  # the organisation the resolver resolves the cluster to
    records: tuple[str, ...]  # its name records, sorted
    countries: frozenset[str]  # its records' countries (alpha-3, or multi, any, none)
    mentions: int
    registry: bool  # holds a registry record

    @property
    def several(self) -> bool:
        return len(self.records) > 1

    @property
    def country(self) -> str:
        return next(iter(self.countries)) if len(self.countries) == 1 else "multi"

    @property
    def representative(self) -> str:
        return self.organisation.removeprefix(MINTED_PREFIX)


def in_frame(c: Cluster) -> bool:
    """One study country, 3 or more mentions, no registry record."""
    return (
        not c.registry
        and len(c.countries) == 1
        and c.country not in NOT_ONE_COUNTRY
        and c.mentions >= MIN_MENTIONS
    )


@dataclass(frozen=True)
class Drawn:
    organisation: str
    country: str
    several: bool
    round: int
    rows: int


@dataclass(frozen=True)
class PackB:
    anchors: tuple[Drawn, ...]  # in draw order, after the cut
    cut: tuple[Drawn, ...]  # cut from the end to keep the rows at or under the cap, in draw order
    frame: int
    frame_several: int

    @property
    def rows(self) -> int:
        return sum(a.rows for a in self.anchors)


def draw(  # noqa: PLR0913 - the draw's inputs, each named in the resolution
    clusters: Iterable[Cluster],
    *,
    eligible: Iterable[str],
    dev_countries: Iterable[str],
    test_countries: Iterable[str],
    rows: Mapping[str, int],
    cap: int = ROW_CAP,
    extra_countries: int = EXTRA_ROUND_COUNTRIES,
) -> PackB:
    """The rounds of F2, then the row cap."""
    frame = [c for c in clusters if in_frame(c)]
    allowed = frozenset(eligible)
    pool = [c for c in frame if c.organisation in allowed]
    lanes: dict[tuple[str, bool], list[Cluster]] = defaultdict(list)
    for c in pool:
        lanes[c.country, c.several].append(c)
    for key, members in lanes.items():
        lanes[key] = ordered("packB", members, lambda c: c.representative)
    dev, test = sorted(dev_countries), sorted(test_countries)
    taken: list[Drawn] = []

    def take(country: str, several: bool, round_: int) -> None:
        for stratum in (several, not several):  # no cluster left in a stratum: the turn passes to the other
            if lanes[country, stratum]:
                c = lanes[country, stratum].pop(0)
                taken.append(Drawn(c.organisation, country, c.several, round_, rows[c.organisation]))
                return

    for country in dev + test:
        take(country, several=True, round_=1)
    for country in dev + test:
        take(country, several=False, round_=2)
    eligible_by_country = {k: sum(1 for c in pool if c.country == k) for k in test}
    busiest = sorted(test, key=lambda k: (-eligible_by_country[k], k))[:extra_countries]
    for country in busiest:
        take(country, several=True, round_=3)
    kept = list(taken)
    while kept and sum(a.rows for a in kept) > cap:
        kept.pop()
    return PackB(tuple(kept), tuple(taken[len(kept) :]), len(frame), sum(1 for c in frame if c.several))


# ---------------------------------------------------------------------------------------------- the inputs


@dataclass(frozen=True)
class Sources:
    er_dir: Path = paths.REPO / "data" / "er"
    labelled: Path = paths.REPO / "data" / "er" / "gold-v2"  # D-013's holdout


def load(
    organisation_of: Mapping[str, str], sources: Sources = Sources()
) -> tuple[list[Cluster], dict[str, int]]:
    """Every cluster that resolves mentions, and each one's candidate rows; ``organisation_of`` maps a mention
    record to the organisation the resolver resolves it to."""
    from kglab.er.io import read_jsonl  # noqa: PLC0415 (the resolver package is heavy to import)

    records = {str(r["record_id"]): r for r in read_jsonl(sources.er_dir / "records.jsonl")}
    members: dict[str, list[str]] = defaultdict(list)
    for r in read_jsonl(sources.er_dir / "clusters.jsonl"):
        members[str(r["cluster"])].append(str(r["record_id"]))
    partners: dict[str, set[str]] = defaultdict(set)
    labelled = {str(r["pair_id"]) for r in read_jsonl(sources.labelled / "labels.jsonl")}
    design = [r for r in read_jsonl(sources.labelled / "design.jsonl") if str(r["pair_id"]) in labelled]
    for r in [*read_jsonl(sources.er_dir / "pairs.jsonl"), *design]:
        left, right = str(r["left"]), str(r["right"])
        partners[left].add(right)
        partners[right].add(left)
    clusters, rows = [], {}
    for recs in members.values():
        orgs = {organisation_of[r] for r in recs if r in organisation_of}
        if not orgs:
            continue  # a cluster of registry records alone resolves no mention
        if len(orgs) != 1:
            msg = f"a cluster resolves to {sorted(orgs)}, not one organisation"
            raise PackBError(msg)
        org = orgs.pop()
        shown = set(recs).union(*(partners[r] for r in recs))
        rows[org] = len(shown)
        clusters.append(
            Cluster(
                org,
                tuple(sorted(recs)),
                frozenset(str(records[r]["country"]) for r in recs),
                sum(int(records[r]["mentions"]) for r in recs),
                any(records[r]["organisation"] for r in recs),
            )
        )
    return sorted(clusters, key=lambda c: c.organisation), rows
