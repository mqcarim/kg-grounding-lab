"""The owner's verification packs (D-020, as amended by D-022, D-024 and D-027; docs/PACKS.md).

Four packs, built from frozen, committed inputs and opened in one offline page
(``tools/labelling/pack.html``):

* **pack A** (``pack-a``): the resolver's merge groups, the misses D-013 and D-019 found, the pairs D-019's
  two models split on, and decoys;
* **the enrichment pack** (``enrichment``): the whitelist of D-014 decisions, a random 40 of the rest, decoys;
* **pack B** (``pack-b``): each anchor organisation's candidate name records, without cluster ids or scores;
* **the census pack** (``census``): the census's accepted and review pairs, its near misses, decoys.

A pack file shows only what the owner judges. What each item stands for (the stand-in item it verifies,
the AI label, whether it is a decoy) is in ``key.json``, which the page never reads. Every draw orders by
the SHA-256 of ``20261216|<purpose>|<stable id>`` (:mod:`kglab.feasibility.draw`), so the packs are
byte-identical on every machine; ``kglab packs --check`` rebuilds them in CI.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from kglab import census, enrich, paths
from kglab.feasibility.draw import digest, ordered

VERSION = "packs-1"
PACKS_DIR = paths.REPO / "data" / "packs" / "v1"
GOLD_LINKS_DIR = paths.REPO / "data" / "gold-links" / "v1"
KEY = "key.json"
PACKS = ("pack-a", "enrichment", "pack-b", "census")
PREFIX = {"pack-a": "A", "enrichment": "E", "pack-b": "B", "census": "C"}
DECOYS = {"pack-a": 10, "enrichment": 10, "census": 10}
RANDOM_REST = 40  # D-020: a random 40 of the decisions outside the whitelist
ROW_CAP = 600  # D-022 F2: pack B's candidate rows
ENRICHMENT_CAP = 160  # D-022 plan step 6
VERDICTS: dict[str, tuple[str, ...]] = {
    "group": ("one", "not-one", "unsure"),
    "pair": ("same", "different", "unsure"),
    "row": ("yes", "no", "unsure"),
    "anchor": ("seen",),  # an anchor with no row to mark
    "link": ("correct", "wrong", "unsure"),
    "project-pair": ("same", "different", "unsure"),
}
# The sitting order of D-022 (F6): pack A (the 14 D-019 pairs first), the enrichment whitelist, pack B, the
# census pack, the random 40.
SITTINGS = (
    ("pack-a", "pack-a"),
    ("enrichment", "whitelist"),
    ("pack-b", "pack-b"),
    ("census", "census"),
    ("enrichment", "random-40"),
)
# Registry organisations one might call one group: no decoy pairs them (PACKS.md section 3).
NOT_CERTAINLY_DISTINCT = frozenset({frozenset({"afdb", "african-development-fund"})})
DECOY_FAMILIES = ("1", "2", "3")  # DAC's social, economic infrastructure and production families
TWIN_GAP = 10  # an enrichment decoy is never this close to the real item of its sector
# A group called "not one" with no name ticked, or every name: the page exports it, the ingest keeps it and
# counts it unanswered (the pre-tag audit's M1), as it does an anchor with rows still to mark ("partial").
UNFINISHED = "unfinished"
# Concepts docs/ENRICHMENT_GUIDE.md (frozen) quotes by name, with their code or the rule that gives it: the
# log reports their items apart (the pre-tag audit's minor 2). A test derives the set from the guide.
GUIDE_NAMED = frozenset(
    {
        "Health",
        "Other Energy and Extractives",
        "Other Transportation",
        "Primary Education",
        "Public Administration",
        "Public Administration - Financial Sector",
        "Public Administration - Social Protection",
        "Rural Development",
        "Social Protection",
    }
)


class PackError(ValueError):
    """An input the packs cannot be built from, or a verdict file that does not fit its pack."""


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def opaque(pack: str, what: str) -> str:
    """An item's id: says nothing of its kind, whether it is a decoy, or what it stands for."""
    return f"{PREFIX[pack]}-{digest(f'pack|{pack}', what)[:10]}"


def _sub(item: str, what: str) -> str:
    """A name's or a row's id inside an item."""
    return f"{item}.{digest(f'part|{item}', what)[:6]}"


def _swapped(purpose: str, what: str) -> bool:
    return int(digest(purpose, what)[0], 16) >= 8


@dataclass(frozen=True)
class Sources:
    """The frozen inputs, each hashed into the key."""

    er_dir: Path = paths.REPO / "data" / "er"
    enrich_dir: Path = paths.REPO / "data" / "enrich"
    census_dir: Path = paths.REPO / "data" / "census"
    feasibility_dir: Path = paths.REPO / "data" / "feasibility" / "v1"

    def files(self) -> list[Path]:
        er = self.er_dir
        return [
            er / "records.jsonl",
            er / "clusters.jsonl",
            er / "pairs.jsonl",
            er / "gold-v2" / "design.jsonl",
            er / "gold-v2" / "labels.jsonl",
            er / "gold-v2-addendum" / "design.jsonl",
            er / "gold-v2-addendum" / "labels.jsonl",
            self.enrich_dir / "links.jsonl",
            self.enrich_dir / "concepts.jsonl",
            self.enrich_dir / "targets.jsonl",
            self.census_dir / "candidates.jsonl",
            self.census_dir / "labels.jsonl",
            self.census_dir / "summary.json",
            self.feasibility_dir / "anchors.json",
            self.feasibility_dir / "whitelist.json",
        ]


# ---------------------------------------------------------------------------------------- entity resolution


@dataclass(frozen=True)
class Er:
    records: dict[str, dict[str, Any]]
    clusters: dict[str, list[str]]  # cluster id -> its records, sorted
    cluster_of: dict[str, str]
    organisation_of: dict[str, str]  # cluster id -> the organisation it resolves to
    mentioned: frozenset[str]  # clusters that resolve a mention: only these are stand-in items (D-024)

    def view(self, record: str) -> dict[str, Any]:
        """A name record as the owner sees it (``label.html``'s card): no cluster, score or method."""
        r = self.records[record]
        return {
            "name": r["name"],
            "ref": r["ref"],
            "publisher": r["source"],
            "country": r["country"],
            "roles": list(r["roles"]),
            "mentions": r["mentions"],
            "projects": list(r["titles"]),
        }


def load_er(sources: Sources) -> Er:
    from kglab.er import apply as er_apply  # noqa: PLC0415 (the resolver package is heavy to import)

    records = {str(r["record_id"]): r for r in _rows(sources.er_dir / "records.jsonl")}
    clusters: dict[str, list[str]] = defaultdict(list)
    cluster_of = {}
    for r in _rows(sources.er_dir / "clusters.jsonl"):
        clusters[str(r["cluster"])].append(str(r["record_id"]))
        cluster_of[str(r["record_id"])] = str(r["cluster"])
    applied = er_apply.load(sources.er_dir)
    if applied is None:
        msg = f"no resolver output in {sources.er_dir}"
        raise PackError(msg)
    organisation_of: dict[str, str] = {}
    for record, res in applied.resolutions.items():
        c = cluster_of[record]
        if organisation_of.setdefault(c, res.organisation) != res.organisation:
            msg = f"cluster {c} resolves to two organisations"
            raise PackError(msg)
    mentioned = frozenset(organisation_of)
    for c, members in clusters.items():  # a cluster of registry records alone: its registry organisation
        if c not in organisation_of:
            orgs = {records[r]["organisation"] for r in members}
            if len(orgs) == 1 and None not in orgs:
                organisation_of[c] = str(orgs.pop())
    return Er(records, {c: sorted(m) for c, m in clusters.items()}, cluster_of, organisation_of, mentioned)


def _misses(er: Er, folder: Path) -> list[tuple[str, str, str]]:
    """The labelled pairs the key calls *same* that the resolver keeps apart: (pair id, left, right), once
    each."""
    design = {str(r["pair_id"]): r for r in _rows(folder / "design.jsonl")}
    seen: dict[frozenset[str], tuple[str, str, str]] = {}
    for row in _rows(folder / "labels.jsonl"):
        if row["label"] != "same":
            continue
        d = design[str(row["pair_id"])]
        left, right = str(d["left"]), str(d["right"])
        if er.cluster_of[left] != er.cluster_of[right]:
            seen.setdefault(frozenset((left, right)), (str(row["pair_id"]), left, right))
    return sorted(seen.values())


def _splits(folder: Path) -> list[tuple[str, str, str, str, str]]:
    """The addendum pairs its two rounds label differently: (pair id, left, right, round 1, round 2)."""
    design = {str(r["pair_id"]): r for r in _rows(folder / "design.jsonl")}
    out = []
    for row in _rows(folder / "labels.jsonl"):
        if row["round_1"] != row["round_2"]:
            d = design[str(row["pair_id"])]
            out.append((str(row["pair_id"]), str(d["left"]), str(d["right"]), row["round_1"], row["round_2"]))
    return sorted(out)


def _pair_item(er: Er, pack: str, what: str, left: str, right: str) -> tuple[dict[str, Any], list[str]]:
    a, b = (right, left) if _swapped(f"{pack}|side", what) else (left, right)
    return {"id": opaque(pack, what), "kind": "pair", "a": er.view(a), "b": er.view(b)}, [a, b]


def _group_item(
    er: Er, pack: str, what: str, records: Iterable[str]
) -> tuple[dict[str, Any], dict[str, str]]:
    item = opaque(pack, what)
    shown = ordered(f"{pack}|names|{what}", records, lambda r: r)
    names = {_sub(item, r): r for r in shown}
    return {"id": item, "kind": "group", "names": [{"id": n, **er.view(r)} for n, r in names.items()]}, names


def pack_a(er: Er, sources: Sources) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Sitting order: the 14 D-019 pairs, then the groups, the D-013 misses and the decoys, mixed by the
    seed."""
    key: dict[str, Any] = {}
    first: list[tuple[str, dict[str, Any]]] = []
    rest: list[tuple[str, dict[str, Any]]] = []
    addendum = sources.er_dir / "gold-v2-addendum"
    for pid, left, right in _misses(er, addendum):
        item, shown = _pair_item(er, "pack-a", f"d019-miss|{pid}", left, right)
        key[item["id"]] = {"what": f"D-019 miss {pid}", "records": shown, "ai": "same", "decoy": False}
        first.append((f"d019|{pid}", item))
    for pid, left, right, r1, r2 in _splits(addendum):
        item, shown = _pair_item(er, "pack-a", f"d019-split|{pid}", left, right)
        key[item["id"]] = {
            "what": f"D-019 split {pid}",
            "records": shown,
            "ai": None,
            "rounds": [r1, r2],
            "decoy": False,
        }
        first.append((f"d019|{pid}", item))
    for pid, left, right in _misses(er, sources.er_dir / "gold-v2"):
        item, shown = _pair_item(er, "pack-a", f"d013-miss|{pid}", left, right)
        key[item["id"]] = {"what": f"D-013 miss {pid}", "records": shown, "ai": "same", "decoy": False}
        rest.append((f"d013|{pid}", item))
    for c, members in sorted(er.clusters.items()):
        if len(members) < 2 or c not in er.organisation_of:
            continue
        org = er.organisation_of[c]
        item, names = _group_item(er, "pack-a", f"group|{org}", members)
        standin = (
            f"er:{org}" if c in er.mentioned else None
        )  # a group of registry records alone stands in nothing
        key[item["id"]] = {
            "what": f"merge group {org}",
            "standin": standin,
            "names": names,
            "ai": "one",
            "decoy": False,
        }
        rest.append((f"group|{org}", item))
    for item, names, a, b in _er_decoys(er):
        key[item["id"]] = {
            "what": f"decoy {a} with {b}",
            "names": names,
            "ai": None,
            "decoy": True,
            "expect": "not-one",
        }
        rest.append((f"decoy|{a}|{b}", item))
    items = [i for _, i in ordered("pack-a|order|first", first, lambda x: x[0])]
    items += [i for _, i in ordered("pack-a|order|rest", rest, lambda x: x[0])]
    return items, key


def _er_decoys(er: Er) -> list[tuple[dict[str, Any], dict[str, str], str, str]]:
    """Two registry organisations, certainly distinct, shown as one group: at most two names a side, each a
    name of two words or more, so no side is a bare acronym ("ADF" alone could be read as anything)."""
    by_org: dict[str, list[str]] = {}
    for c, members in er.clusters.items():
        org = er.organisation_of.get(c)
        if org and any(er.records[r]["organisation"] for r in members):
            by_org[org] = members
    pairs = [
        (a, b)
        for a in sorted(by_org)
        for b in sorted(by_org)
        if a < b and frozenset({a, b}) not in NOT_CERTAINLY_DISTINCT
    ]
    out = []
    for a, b in ordered("decoy|pack-a", pairs, lambda p: f"{p[0]}|{p[1]}")[: DECOYS["pack-a"]]:
        full = {
            org: [r for r in by_org[org] if len(str(er.records[r]["name"] or "").split()) >= 2]
            for org in (a, b)
        }
        shown = [r for org in (a, b) for r in ordered(f"decoy|pack-a|{org}", full[org], lambda r: r)[:2]]
        item, names = _group_item(er, "pack-a", f"decoy|{a}|{b}", shown)
        out.append((item, names, a, b))
    return out


def pack_b(er: Er, sources: Sources) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Each anchor: its reference record (the record the resolver names it after), then every other record
    that could be it (its cluster, its blocking candidates, the D-013 labelled pairs that involve it), mixed
    by the seed so the cluster's own records do not come first. Anchors are mixed too: the draw's order would
    say which hold several records."""
    anchors = json.loads((sources.feasibility_dir / "anchors.json").read_text(encoding="utf-8"))["pack_b"]
    partners: dict[str, set[str]] = defaultdict(set)
    labelled = {str(r["pair_id"]) for r in _rows(sources.er_dir / "gold-v2" / "labels.jsonl")}
    design = [r for r in _rows(sources.er_dir / "gold-v2" / "design.jsonl") if str(r["pair_id"]) in labelled]
    for r in [*_rows(sources.er_dir / "pairs.jsonl"), *design]:
        partners[str(r["left"])].add(str(r["right"]))
        partners[str(r["right"])].add(str(r["left"]))
    cluster_by_org = {org: c for c, org in er.organisation_of.items()}
    key: dict[str, Any] = {}
    items = []
    for a in ordered("pack-b|order", anchors["anchors"], lambda x: str(x["organisation"])):
        org = str(a["organisation"])
        members = er.clusters[cluster_by_org[org]]
        shown = set(members).union(*(partners[r] for r in members))
        if len(shown) != a["rows"]:
            msg = f"pack B anchor {org}: {len(shown)} rows, the census counted {a['rows']}"
            raise PackError(msg)
        reference = org.removeprefix("er/")
        if reference not in members:
            msg = f"pack B anchor {org}: its reference record is not in its cluster"
            raise PackError(msg)
        item = opaque("pack-b", f"anchor|{org}")
        rows = {_sub(item, r): r for r in ordered(f"pack-b|rows|{org}", shown - {reference}, lambda r: r)}
        items.append(
            {
                "id": item,
                "kind": "anchor",
                "reference": er.view(reference),
                "rows": [{"id": rid, **er.view(r)} for rid, r in rows.items()],
            }
        )
        key[item] = {
            "what": f"anchor {org}",
            "standin": f"anchor:{org}",
            "reference": reference,
            "rows": rows,
            "several": a["several"],
            "ai": {rid: r in members for rid, r in rows.items()},
            "decoy": False,
        }
    return items, key


# ---------------------------------------------------------------------------------------------- enrichment


def _link_view(concept: enrich.Concept, label: str, tgts: Mapping[str, enrich.Target]) -> dict[str, Any]:
    """A decision as ``spot-check.html`` shows a link: the concept as the labellers saw it, the link as a
    reader of the graph meets it, or no DAC code for a non-link; never how it was reached."""
    view: dict[str, Any] = {
        "concept": {
            "name": concept.name,
            "kind": concept.kind,
            "broader": list(concept.path),
            "projects_using_it": concept.uses,
            "example_projects": list(concept.projects),
        },
    }
    if label == enrich.NONE:
        view["proposal"] = None
        return view
    level, _, code = label.partition(":")
    t = tgts[f"{level}-{code}"]
    under = [
        f"{u.code} {u.name}"
        for u in sorted(tgts.values(), key=lambda u: u.code)
        if u.level == 5 and t.level == 3 and t.code in (u.category, enrich.group(u.category, tgts))
    ]
    view["proposal"] = {
        "code": t.code,
        "name": t.name,
        "relation": "close match" if t.level == 5 else "broad match",
        "category": "" if t.level == 3 else t.category_name,
        "codes_under": under,
    }
    return view


def _family(label: str, tgts: Mapping[str, enrich.Target]) -> str | None:
    if label in (enrich.NONE, enrich.UNSURE):
        return None
    return enrich.category(label, tgts)[0]


def pack_enrichment(sources: Sources) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, int]]:
    """The whitelist (sitting 2) with the decoys, then a random 40 of the rest (sitting 5).

    The random 40 are the first 40 of the decisions outside the whitelist by the digest of
    ``20261216|enrichment|random-40|<concept>``. Every decoy sits in the whitelist sitting: the whitelist
    holds all 62 sector decisions and the rest are themes, so a sector there would mark itself (chair's
    ruling 3)."""
    links = _rows(sources.enrich_dir / "links.jsonl")
    concepts = {c.id: c for c in enrich.read_concepts(sources.enrich_dir / "concepts.jsonl")}
    tgts = enrich.read_targets(sources.enrich_dir / "targets.jsonl")
    white = json.loads((sources.feasibility_dir / "whitelist.json").read_text(encoding="utf-8"))["concepts"]
    by_concept = {str(r["concept"]): r for r in links}
    if missing := sorted(set(white) - set(by_concept)):
        msg = f"the whitelist names concepts with no D-014 decision: {missing}"
        raise PackError(msg)
    rest = ordered("enrichment|random-40", [c for c in by_concept if c not in set(white)], lambda c: c)
    drawn = rest[:RANDOM_REST]
    key: dict[str, Any] = {}
    parts: dict[str, list[tuple[str, dict[str, Any]]]] = {"whitelist": [], "random-40": []}
    for part, members in (("whitelist", sorted(white)), ("random-40", drawn)):
        for c in members:
            label = str(by_concept[c]["label"])
            item = {
                "id": opaque("enrichment", f"decision|{c}"),
                "kind": "link",
                **_link_view(concepts[c], label, tgts),
            }
            key[item["id"]] = {
                "what": f"decision {c}",
                "standin": f"enrich:{c}",
                "label": label,
                "ai": "correct",
                "part": part,
                "decoy": False,
            }
            parts[part].append((f"decision|{c}", item))
    twins: dict[str, str] = {}
    for c, label in _enrich_decoys([by_concept[c] for c in sorted(white)], links, concepts, tgts):
        item = {
            "id": opaque("enrichment", f"decoy|{c}"),
            "kind": "link",
            **_link_view(concepts[c], label, tgts),
        }
        key[item["id"]] = {
            "what": f"decoy {c} shown as {label}",
            "label": label,
            "ai": None,
            "part": "whitelist",
            "decoy": True,
            "expect": "wrong",
        }
        parts["whitelist"].append((f"decoy|{c}", item))
        twins[item["id"]] = opaque("enrichment", f"decision|{c}")
    first, salt = _spread(parts["whitelist"], twins)
    second = [i for _, i in ordered("enrichment|order|random-40", parts["random-40"], lambda x: x[0])]
    return first + second, key, {"whitelist": len(first), "random-40": len(second), "order_salt": salt}


def _spread(
    members: list[tuple[str, dict[str, Any]]], twins: Mapping[str, str]
) -> tuple[list[dict[str, Any]], int]:
    """The whitelist in draw order, with no decoy within :data:`TWIN_GAP` places of the real item of its
    sector: the first salt ``k`` (purpose ``enrichment|order|whitelist|k``) whose order meets that."""
    for salt in range(1000):
        mixed = [i for _, i in ordered(f"enrichment|order|whitelist|{salt}", members, lambda x: x[0])]
        at = {i["id"]: n for n, i in enumerate(mixed)}
        if all(abs(at[d] - at[t]) > TWIN_GAP for d, t in twins.items()):
            return mixed, salt
    msg = "no order keeps the enrichment decoys away from their twins"
    raise PackError(msg)


def _enrich_decoys(
    white: Sequence[Mapping[str, Any]],
    links: Sequence[Mapping[str, Any]],
    concepts: Mapping[str, enrich.Concept],
    tgts: Mapping[str, enrich.Target],
) -> list[tuple[str, str]]:
    """A linked World Bank sector shown a second time with a DAC code that is wrong by rule (D-020; the
    chair's ruling 2): of DAC's social (1), economic infrastructure (2) or production (3) families; not the
    family of its decision nor of either labelling round's answer; at the same level as its decision, so with
    the same relation shown; in no category that a decision of a sector of the same World Bank major sector
    (the code's first letter) links to, nor that a decision of a sector sharing a content word with its name
    links to ("Public Administration - Financial Sector" never meets a government code); and sharing no
    content word with its name."""
    major: dict[str, set[str]] = defaultdict(set)
    by_word: dict[str, set[str]] = defaultdict(set)
    for r in links:
        cid = str(r["concept"])
        if cid.startswith("wb-sector-") and str(r["label"]) != enrich.NONE:
            cat = enrich.category(str(r["label"]), tgts)
            major[concepts[cid].code[:1]].add(cat)
            for w in census.title_words(concepts[cid].name):
                by_word[w].add(cat)
    out: list[tuple[str, str]] = []
    sectors = [
        r for r in white if str(r["concept"]).startswith("wb-sector-") and str(r["label"]) != enrich.NONE
    ]
    for row in ordered("decoy|enrichment", sectors, lambda r: str(r["concept"])):
        label = str(row["label"])
        fams = {_family(str(row[k]), tgts) for k in ("label", "round_1", "round_2")}
        c = concepts[str(row["concept"])]
        words = census.title_words(c.name)
        near = set().union(*(by_word[w] for w in words)) if words else set()
        level = label.partition(":")[0]
        choices = [
            t
            for t in tgts.values()
            if f"dac{t.level}" == level
            and t.category[0] in DECOY_FAMILIES
            and t.category[0] not in fams
            and t.category not in enrich.GRAB_BAGS
            and t.category not in major[c.code[:1]]
            and t.category not in near
            and not census.title_words(f"{t.name} {t.category_name}") & words
        ]
        if choices:
            t = ordered(f"decoy|enrichment|{c.id}", choices, lambda t: t.id)[0]
            out.append((c.id, f"dac{t.level}:{t.code}"))
        if len(out) == DECOYS["enrichment"]:
            return out
    msg = f"only {len(out)} enrichment decoys can be drawn"
    raise PackError(msg)


# -------------------------------------------------------------------------------------------------- census


def pack_census(sources: Sources) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Every accepted and review pair and the 30 near misses, as the census raters saw them, and decoys."""
    from kglab import organisations, tables  # noqa: PLC0415
    from kglab.config import load_scope  # noqa: PLC0415

    tabs = tables.read_tables()
    shown = census.describe(tabs)
    result = census.draw(tabs, organisations.load_registry(), load_scope())
    candidates = {str(r["pair"]): r for r in _rows(sources.census_dir / "candidates.jsonl")}
    decided = {str(r["pair"]): str(r["decision"]) for r in _rows(sources.census_dir / "labels.jsonl")}
    near = json.loads((sources.census_dir / "summary.json").read_text(encoding="utf-8"))["near_misses"]
    ai: dict[str, str | None] = {p: "same" for p, d in decided.items() if d == "accepted"}
    ai |= {p: None for p, d in decided.items() if d == "review"}
    ai |= {p: "different" for p in near if p not in ai}
    key: dict[str, Any] = {}
    mixed: list[tuple[str, dict[str, Any]]] = []

    def add(what: str, left: str, right: str, entry: dict[str, Any]) -> None:
        a, b = (right, left) if _swapped("census|side", what) else (left, right)
        item: dict[str, Any] = {
            "id": opaque("census", what),
            "kind": "project-pair",
            "a": shown[a],
            "b": shown[b],
        }
        key[item["id"]] = {**entry, "units": [a, b]}
        mixed.append((what, item))

    for p in sorted(ai):
        c = candidates[p]
        add(
            f"pair|{p}",
            str(c["left"]),
            str(c["right"]),
            {"what": f"census pair {p}", "standin": f"census:{p}", "ai": ai[p], "decoy": False},
        )
    for a, b in _census_decoys(result.units, set(candidates), shown):
        add(
            f"decoy|{a.id}|{b.id}",
            a.id,
            b.id,
            {"what": f"decoy {a.id} with {b.id}", "ai": None, "decoy": True, "expect": "different"},
        )
    return [i for _, i in ordered("census|order", mixed, lambda x: x[0])], key


def _dates(view: Mapping[str, Any]) -> list[date]:
    """Every date a unit's record view shows: approval and closing, each operation's start and end."""
    found = [view.get("approved"), view.get("closing")]
    for o in view.get("operations", []):
        found += [o.get("first commitment or start"), o.get("end (actual, else planned)")]
    return sorted(date.fromisoformat(str(d)) for d in found if d)


def _decade_after(day: date) -> date:
    """The same calendar day ten years on (28 February for 29 February)."""
    try:
        return day.replace(year=day.year + 10)
    except ValueError:
        return day.replace(year=day.year + 10, day=28)


def _apart(one: Sequence[date], other: Sequence[date]) -> bool:
    """Both dated, and the later one's first date more than ten calendar years after the earlier's last."""
    if not one or not other:
        return False
    early, late = (one, other) if one[0] <= other[0] else (other, one)
    return late[0] > _decade_after(early[-1])


def _census_decoys(
    units: Iterable[census.Unit], candidates: set[str], shown: Mapping[str, Mapping[str, Any]]
) -> list[tuple[census.Unit, census.Unit]]:
    """Two units of different publishers in one study country that share a title word, dated more than ten
    years apart, that no tier of the census pairs; no unit in two decoys. "Dated apart" is read on every date
    the page shows (the chair's M5): the later unit's first date is more than ten calendar years after every
    date of the earlier one."""
    by_country: dict[str, list[census.Unit]] = defaultdict(list)
    for u in units:
        for c in u.countries:
            by_country[c].append(u)
    dates = {u.id: _dates(shown[u.id]) for us in by_country.values() for u in us}
    pool: dict[str, tuple[census.Unit, census.Unit]] = {}
    for members in by_country.values():
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                if (
                    a.publisher == b.publisher
                    or not (a.words & b.words)
                    or not _apart(dates[a.id], dates[b.id])
                ):
                    continue
                left, right = sorted((a, b), key=lambda u: u.id)
                pid = census.pair_id(left.id, right.id)
                if pid not in candidates and pid not in pool:
                    pool[pid] = (left, right)
    out: list[tuple[census.Unit, census.Unit]] = []
    used: set[str] = set()
    for pid in ordered("decoy|census", sorted(pool), lambda p: p):
        a, b = pool[pid]
        if a.id in used or b.id in used:
            continue
        out.append((a, b))
        used |= {a.id, b.id}
        if len(out) == DECOYS["census"]:
            return out
    msg = f"only {len(out)} census decoys can be drawn"
    raise PackError(msg)


# ---------------------------------------------------------------------------------------------- the files

INSTRUCTIONS = {
    "pack-a": [
        "Judge by docs/LABELLING_GUIDE.md (version 2), the guide the AI labellers followed. Read it first.",
        "Each item is a proposal made by the lab's resolver or by AI labellers; the page cannot hide that.",
        "A group: are all these names one organisation? If not, press Not one and tick (1 to 9) each name"
        " that is not the same organisation as the rest. A pair: are the two records the same organisation?",
        "A look-up on the web is allowed, as the guide's section 4 says; say so in the note.",
    ],
    "enrichment": [
        "Judge by docs/ENRICHMENT_GUIDE.md (version 2), the guide the AI labellers followed. Read it first.",
        "Each item is a World Bank sector or theme and the DAC purpose code proposed for it, or no code.",
        "Correct: the code covers what the concept means (a broad match covers it from above). Wrong: it does"
        " not, or a code fits where none is proposed. A wrong strength of match (close for broad) is wrong;"
        " say so in the note.",
    ],
    "pack-b": [
        "Judge by docs/LABELLING_GUIDE.md (version 2). Each item is one organisation, shown by one of its"
        " name records (the reference). Below it are name records that could be the same organisation, in no"
        " particular order.",
        "Mark every row: Y it is the reference's organisation, N it is not, U unsure. When no row is shown,"
        " press S to confirm you have seen it.",
    ],
    "census": [
        "Judge by docs/PROJECT_MATCH_GUIDE.md (version 1), the guide the AI raters followed. Read it first.",
        "Each item is two project records from different publishers. Do they describe the same financed"
        " operation, jointly or in parallel? Read every field, the description included.",
    ],
}
TITLES = {
    "pack-a": "ER pack A: merge groups and pairs",
    "enrichment": "Enrichment pack: sector and theme links",
    "pack-b": "ER pack B: anchor organisations",
    "census": "Census pack: project pairs",
}


def _dump(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


def _pack_file(pack: str, sittings: list[tuple[str, list[dict[str, Any]]]]) -> str:
    return _dump(
        {
            "pack": pack,
            "version": VERSION,
            "title": TITLES[pack],
            "instructions": INSTRUCTIONS[pack],
            "verdicts": {k: list(v) for k, v in VERDICTS.items()},
            "sittings": [{"name": name, "items": items} for name, items in sittings],
        }
    )


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build(sources: Sources = Sources()) -> dict[str, str]:
    """Every file of ``data/packs/v1/`` by name, as the bytes ``--write`` writes."""
    er = load_er(sources)
    a_items, a_key = pack_a(er, sources)
    first = sum(1 for k in a_key.values() if k["what"].startswith("D-019"))
    b_items, b_key = pack_b(er, sources)
    e_items, e_key, sizes = pack_enrichment(sources)
    c_items, c_key = pack_census(sources)
    files = {
        "pack-a.json": _pack_file("pack-a", [("pack-a", a_items)]),
        "enrichment.json": _pack_file(
            "enrichment",
            [("whitelist", e_items[: sizes["whitelist"]]), ("random-40", e_items[sizes["whitelist"] :])],
        ),
        "pack-b.json": _pack_file("pack-b", [("pack-b", b_items)]),
        "census.json": _pack_file("census", [("census", c_items)]),
    }
    rows = sum(len(i["rows"]) + 1 for i in b_items)
    if rows > ROW_CAP:
        msg = f"pack B shows {rows} rows, over the cap of {ROW_CAP}"
        raise PackError(msg)
    if len(e_items) > ENRICHMENT_CAP:
        msg = f"the enrichment pack holds {len(e_items)} items, over the cap of {ENRICHMENT_CAP}"
        raise PackError(msg)
    keys = {"pack-a": a_key, "enrichment": e_key, "pack-b": b_key, "census": c_key}
    files[KEY] = _dump(
        {
            "version": VERSION,
            "seed": 20261216,
            "inputs": {
                str(p.relative_to(paths.REPO).as_posix()): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sources.files()
            },
            "sittings": [{"pack": p, "sitting": s} for p, s in SITTINGS],
            "counts": {
                "pack-a": {"items": len(a_items), "d019_first": first},
                "enrichment": {"items": len(e_items), **sizes},
                "pack-b": {"anchors": len(b_items), "rows": rows},
                "census": {"items": len(c_items)},
            },
            "packs": {
                p: {"file": f"{p}.json", "sha256": sha256(files[f"{p}.json"]), "items": keys[p]}
                for p in PACKS
            },
        }
    )
    return files


def differences(files: Mapping[str, str], folder: Path = PACKS_DIR) -> list[str]:
    """The files that differ from what is committed (or are missing)."""
    out = []
    for name, text in files.items():
        path = folder / name
        if not path.exists() or path.read_bytes() != text.encode("utf-8"):
            out.append(name)
    return out


def write(files: Mapping[str, str], folder: Path = PACKS_DIR) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_bytes(text.encode("utf-8"))


# ---------------------------------------------------------------------------------------------- the verdicts


def read_key(folder: Path = PACKS_DIR) -> dict[str, Any]:
    key: dict[str, Any] = json.loads((folder / KEY).read_text(encoding="utf-8"))
    return key


@dataclass(frozen=True)
class Verdict:
    item: str
    verdict: str  # an anchor's: "done" when every row is marked, else "partial"; "seen" when it has no row
    note: str
    date: str
    seconds: int
    ticked: tuple[str, ...] = ()  # a group's names that are not the rest's organisation
    rows: tuple[tuple[str, str], ...] = ()  # an anchor's rows: (row id, yes|no|unsure)

    def as_row(self) -> dict[str, Any]:
        return {
            "item": self.item,
            "verdict": self.verdict,
            "ticked": list(self.ticked),
            "rows": dict(self.rows),
            "note": self.note,
            "date": self.date,
            "seconds": self.seconds,
        }

    @classmethod
    def from_row(cls, r: Mapping[str, Any]) -> Verdict:
        return cls(
            str(r["item"]),
            str(r["verdict"]),
            str(r["note"]),
            str(r["date"]),
            int(r["seconds"]),
            tuple(r["ticked"]),
            tuple(sorted(r["rows"].items())),
        )


def _fail(line: int, text: str) -> PackError:
    return PackError(f"line {line}: {text}")


def parse_verdicts(text: str, pack: Mapping[str, Any], pack_sha256: str) -> list[Verdict]:
    """An export of the page, checked line by line against its pack; any bad line refuses the whole file."""
    items = {i["id"]: i for s in pack["sittings"] for i in s["items"]}
    out: dict[str, Verdict] = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise _fail(n, "not JSON") from exc
        if not isinstance(row, dict):
            raise _fail(n, "not a verdict")
        if row.get("pack") != pack["pack"] or row.get("pack_sha256") != pack_sha256:
            raise _fail(n, f"a verdict for another pack or another version of it ({row.get('pack')!r})")
        given = row.get("item")
        item = items.get(given) if isinstance(given, str) else None
        if item is None:
            raise _fail(n, f"{row.get('item')!r} is not an item of {pack['pack']}")
        if item["id"] in out:
            raise _fail(n, f"{item['id']} twice")
        day = row.get("date")
        if not (isinstance(day, str) and len(day) == 10 and _is_date(day)):
            raise _fail(n, "no date (YYYY-MM-DD)")
        seconds = row.get("seconds", 0)
        if not isinstance(seconds, int) or isinstance(seconds, bool) or seconds < 0:
            raise _fail(n, "seconds is not a whole number")
        note = row.get("note", "")
        if not isinstance(note, str):
            raise _fail(n, "the note is not text")
        out[item["id"]] = _checked(n, item, row, Verdict(item["id"], "seen", note, day, seconds))
    return sorted(out.values(), key=lambda v: v.item)


def _is_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _anchor(n: int, item: Mapping[str, Any], row: Mapping[str, Any], base: Verdict) -> Verdict:
    known = {r["id"] for r in item["rows"]}
    if not known:  # nothing to mark: the owner confirms having seen that no other record could be it
        if row.get("verdict") != "seen":
            raise _fail(n, f"{item['id']} has no row to mark: its verdict is 'seen'")
        return base
    rows = row.get("rows")
    if not isinstance(rows, dict) or not rows:
        raise _fail(n, "an anchor needs its rows")
    if bad := sorted(set(rows) - known):
        raise _fail(n, f"rows {bad} are not rows of {item['id']}")
    if bad := sorted(k for k, v in rows.items() if v not in VERDICTS["row"]):
        raise _fail(n, f"rows {bad} have no verdict of {VERDICTS['row']}")
    done = "done" if set(rows) == known else "partial"
    return Verdict(base.item, done, base.note, base.date, base.seconds, rows=tuple(sorted(rows.items())))


def _checked(n: int, item: Mapping[str, Any], row: Mapping[str, Any], base: Verdict) -> Verdict:
    """``base`` holds the line's item, note, date and seconds, checked already."""
    kind = item["kind"]
    if kind == "anchor":
        return _anchor(n, item, row, base)
    verdict = row.get("verdict")
    if verdict not in VERDICTS[kind]:
        raise _fail(n, f"{verdict!r} is not a verdict for a {kind} ({', '.join(VERDICTS[kind])})")
    ticked: tuple[str, ...] = ()
    if kind == "group":
        raw = row.get("ticked", [])
        names = {x["id"] for x in item["names"]}
        if not isinstance(raw, list) or not all(isinstance(x, str) for x in raw):
            raise _fail(n, "ticked is not a list of name ids")
        if bad := sorted(set(raw) - names):
            raise _fail(n, f"{bad} are not names of {item['id']}")
        if verdict != "not-one" and raw:
            raise _fail(n, f"names ticked on a verdict of {verdict!r}")
        ticked = tuple(sorted(set(raw)))
        if verdict == "not-one" and not 0 < len(ticked) < len(names):
            verdict = UNFINISHED  # no name ticked, or every name: kept as given, counted unanswered
    return Verdict(base.item, str(verdict), base.note, base.date, base.seconds, ticked=ticked)


def complete(v: Verdict) -> bool:
    """Whether a verdict is finished: not a group left unfinished, not an anchor with rows still to mark."""
    return v.verdict not in (UNFINISHED, "partial")


# The owner's statements about name records, from pack A and pack B: (record, record, same?). Decoys say
# nothing.
Statement = tuple[str, str, bool]


def statements(pack: str, verdicts: Iterable[Verdict], key: Mapping[str, Any]) -> list[Statement]:
    out: list[Statement] = []
    for v in verdicts:
        e = key[v.item]
        if e["decoy"]:
            continue
        if pack == "pack-a" and "names" in e:
            if v.verdict not in ("one", "not-one"):
                continue
            odd = [e["names"][x] for x in v.ticked]
            rest = [r for x, r in e["names"].items() if x not in v.ticked]
            out += [(rest[0], r, True) for r in rest[1:]]
            out += [(r, o, False) for r in rest for o in odd]
        elif pack == "pack-a" and v.verdict in ("same", "different"):
            a, b = e["records"]
            out.append((a, b, v.verdict == "same"))
        elif pack == "pack-b":
            out += [(e["reference"], e["rows"][r], x == "yes") for r, x in v.rows if x != "unsure"]
    return out


class _Joined:
    """The records the owner's *same* statements join, by union-find."""

    def __init__(self, said: Iterable[Statement]) -> None:
        self.up: dict[str, str] = {}
        for a, b, same in said:
            if same:
                self.up[self.find(a)] = self.find(b)

    def find(self, x: str) -> str:
        root = x
        while self.up.get(root, root) != root:
            root = self.up[root]
        while x != root:  # path compression
            self.up[x], x = root, self.up[x]
        return root

    def members(self) -> dict[str, set[str]]:
        out: dict[str, set[str]] = defaultdict(set)
        for x in list(self.up):
            out[self.find(x)].add(x)
        for root in list(out):
            out[root].add(root)
        return out


# A question the owner has left open: what it is, the records it would join, and whether an item must hold all
# of them to be clear of it (a merge group: its other names must be ticked) or need only have judged them (a
# pair or an unsure row: the other record shown and marked).
Doubt = tuple[str, set[str], bool]


def _open(verdicts: Mapping[str, Sequence[Verdict]], keys: Mapping[str, Mapping[str, Any]]) -> list[Doubt]:
    """What the owner has left open about name records (the chair's B3, with the pre-tag audit's M3): a pack A
    pair or group not settled (unsure, unfinished or unanswered: pack A's items are the known questions about
    the resolver's groups), and a pack B row marked unsure. Unanswered pack B rows are not here: they are
    candidates, not doubts, and an anchor is verified only with every row marked."""
    given = {v.item: v for v in verdicts.get("pack-a", ())}
    out: list[Doubt] = []
    for item, e in sorted(keys.get("pack-a", {}).items()):
        v = given.get(item)
        if e["decoy"]:
            continue
        if "names" in e and (v is None or v.verdict not in ("one", "not-one")):
            out.append((item, set(e["names"].values()), True))
        elif "names" not in e and (v is None or v.verdict not in ("same", "different")):
            out.append((item, set(e["records"]), False))
    for v in verdicts.get("pack-b", ()):
        e = keys["pack-b"][v.item]
        out += [
            (f"{v.item} row {r}", {e["reference"], e["rows"][r]}, False) for r, x in v.rows if x == "unsure"
        ]
    return out


def _cluster(anchor: Mapping[str, Any]) -> set[str]:
    """An anchor's resolver cluster: its reference and the rows the resolver put with it."""
    return {anchor["reference"], *(anchor["rows"][r] for r, inside in anchor["ai"].items() if inside)}


def _anchor_conflict(
    v: Verdict, keys: Mapping[str, Mapping[str, Any]], called: Mapping[str, str]
) -> str | None:
    """The chair's B3 for an anchor, beyond what joins and splits show: a row it takes that sits in another
    anchor's cluster; for an anchor of several records, a record of its own cluster marked *is not*, or its
    pack A group called *not one* (``called``: pack A's verdicts)."""
    anchors = keys["pack-b"]
    e = anchors[v.item]
    taken = {e["rows"][r] for r, x in v.rows if x == "yes"}
    if others := sorted(i for i, o in anchors.items() if i != v.item and _cluster(o) & taken):
        return f"it takes records of the cluster of {others}"
    if not e["several"]:
        return None
    if rejected := sorted(r for r, x in v.rows if x == "no" and e["ai"][r]):
        return f"the owner marks records of its own cluster as not it: {rejected}"
    split = sorted(
        i
        for i, g in keys.get("pack-a", {}).items()
        if e["reference"] in g.get("names", {}).values() and not g["decoy"] and called.get(i) == "not-one"
    )
    return f"its pack A group {split} is called not one" if split else None


def settle(
    verdicts: Mapping[str, Sequence[Verdict]], keys: Mapping[str, Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """Every stand-in item the owner judged, as ``verified`` (gold may read it, with what the owner says is
    true), ``refuted`` (the proposal is wrong and nothing replaces it: an instance that crosses it is
    dropped), or ``unverified`` with the reason when the owner's own verdicts conflict (the chair's B2 and
    B3). Unsure and unanswered items give no line: they stay unverified (D-020).

    An organisation is verified only if the records the owner's *same* statements join to its records are its
    records, no more, and the owner calls no two of them different: a confirmed miss that joins a merge group
    to another record leaves the group's mention set incomplete, and gold must not read it. Nor is it verified
    while the owner has left open (:func:`_open`) whether one of its records goes with a record it was not
    judged with (the chair's B3; the pre-tag audit's M3). A project pair is verified unless the owner's
    verdicts on project pairs contradict each other (:func:`_torn`)."""
    torn = _torn(verdicts.get("census", ()), keys.get("census", {}))
    said = [
        s
        for pack in ("pack-a", "pack-b")
        for s in statements(pack, verdicts.get(pack, ()), keys.get(pack, {}))
    ]
    joined = _Joined(said)
    groups = joined.members()
    apart = [(a, b) for a, b, same in said if not same]
    doubts = _open(verdicts, keys)
    called = {v.item: v.verdict for v in verdicts.get("pack-a", ())}
    out = []
    for pack, vs in sorted(verdicts.items()):
        for v in vs:
            e = keys[pack][v.item]
            standin = e.get("standin")
            if standin is None:
                continue
            line: dict[str, Any] = {"item": standin, "pack": pack, "pack_item": v.item, "date": v.date}
            records: set[str] | None = None
            conflict: str | None = None
            if pack == "pack-a" and v.verdict in ("one", "not-one"):
                if v.verdict == "not-one":
                    out.append({**line, "state": "refuted", "verdict": "not one organisation"})
                    continue
                records = judged = set(e["names"].values())
                line |= {"state": "verified", "verdict": "one organisation", "records": sorted(records)}
            elif pack == "pack-b" and (
                v.verdict == "seen" or (v.verdict == "done" and all(x != "unsure" for _, x in v.rows))
            ):
                records = {e["reference"], *(e["rows"][r] for r, x in v.rows if x == "yes")}
                judged = {e["reference"], *(e["rows"][r] for r, _x in v.rows)}
                as_proposed = all((x == "yes") == e["ai"][r] for r, x in v.rows)
                conflict = _anchor_conflict(v, keys, called)
                line |= {
                    "state": "verified",
                    "verdict": "mention set",
                    "records": sorted(records),
                    "as_proposed": as_proposed,
                }
            elif pack == "enrichment" and v.verdict in ("correct", "wrong"):
                state = "verified" if v.verdict == "correct" else "refuted"
                out.append({**line, "state": state, "verdict": v.verdict, "label": e["label"]})
                continue
            elif pack == "census" and v.verdict in ("same", "different"):
                line |= {"state": "verified", "verdict": v.verdict, "as_proposed": e["ai"] == v.verdict}
                if reason := torn.get(v.item):
                    line |= {"state": "unverified", "reason": reason}
                out.append(line)
                continue
            else:
                continue
            reach = groups.get(joined.find(next(iter(records))), set()) | records
            if reason := conflict or _unsettled(records, judged, reach, apart, doubts):
                line |= {"state": "unverified", "reason": reason}
            out.append(line)
    return sorted(out, key=lambda x: (x["item"], x["pack"]))


def _torn(verdicts: Sequence[Verdict], keys: Mapping[str, Any]) -> dict[str, str]:
    """The project pairs whose verdicts contradict each other, with the reason (the re-audit's N4, by the
    chair's B3: never guess a winner): a pair called *different* whose two projects the owner's *same* pairs
    join into one operation, and every *same* pair of that operation."""
    units = {v.item: keys[v.item]["units"] for v in verdicts if not keys[v.item]["decoy"]}
    same = [v.item for v in verdicts if v.item in units and v.verdict == "same"]
    joined = _Joined((units[i][0], units[i][1], True) for i in same)
    split = {
        v.item: joined.find(units[v.item][0])
        for v in verdicts
        if v.item in units
        and v.verdict == "different"
        and joined.find(units[v.item][0]) == joined.find(units[v.item][1])
    }
    out = dict.fromkeys(split, "the owner's same verdicts on other project pairs join its two projects")
    for i in same:
        if joined.find(units[i][0]) in split.values():
            out[i] = f"the owner calls a pair of this operation different: {sorted(split)}"
    return out


def _unsettled(
    records: set[str],
    judged: set[str],
    reach: set[str],
    apart: Sequence[tuple[str, str]],
    doubts: Sequence[Doubt],
) -> str | None:
    """Why an organisation's records are not settled by the owner's verdicts, if they are not: the owner's
    *same* statements reach past them; the owner calls two of them different; or a question left open joins
    one of them to a record the item does not hold (a group) or did not judge (a pair, an unsure row)."""
    if extra := sorted(reach - records):
        return f"the owner's verdicts join it to {extra}"
    if split := sorted(f"{a} {b}" for a, b in apart if a in records and b in records):
        return f"the owner calls records of it different: {split}"
    if left := [d for d, s, whole in doubts if s & records and not s <= (records if whole else judged)]:
        return f"the owner has left open {left}, which join it to more"
    return None


def _agrees(v: Verdict, entry: Mapping[str, Any]) -> bool | None:
    """Whether a definite verdict agrees with the AI label; None when there is nothing to compare."""
    ai = entry.get("ai")
    if ai is None or not complete(v):
        return None
    if isinstance(ai, dict):  # an anchor's rows
        judged = [(r, x) for r, x in v.rows if x != "unsure"]
        return all((x == "yes") == ai[r] for r, x in judged) if judged else None
    if v.verdict == "unsure":
        return None
    return bool(v.verdict == ai)


def triggers(settled: Iterable[Mapping[str, Any]], keys: Mapping[str, Mapping[str, Any]]) -> dict[str, int]:
    """D-022's trigger counts as D-018 defines them, from every pack's settled items at once, so that a later
    export that unsettles an item lowers them (the pre-tag audit's M2): the pairs of distinct name records
    inside a merge group verified as one organisation; the project pairs verified as the same operation, and
    the operations they form."""
    lines = list(settled)
    pairs = sum(
        len(s["records"]) * (len(s["records"]) - 1) // 2
        for s in lines
        if s["pack"] == "pack-a" and s["state"] == "verified"
    )
    same = [
        keys["census"][s["pack_item"]]["units"]
        for s in lines
        if s["pack"] == "census" and s["state"] == "verified" and s["verdict"] == "same"
    ]
    formed = _Joined((a, b, True) for a, b in same).members()
    return {
        "organisation_pairs_verified": pairs,
        "project_pairs_same": len(same),
        "operations_formed": len(formed),
    }


def guide_named(body: Mapping[str, Any]) -> frozenset[str]:
    """The enrichment items whose concept the frozen guide names (:data:`GUIDE_NAMED`)."""
    return frozenset(
        i["id"] for s in body["sittings"] for i in s["items"] if i["concept"]["name"] in GUIDE_NAMED
    )


def summary(
    pack: str,
    verdicts: Sequence[Verdict],
    key: Mapping[str, Any],
    total: int,
    apart: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    """The verification log's line (D-020): items, time, decoy catch rate, disagreement with the AI labels.
    Items in ``apart`` (those the guide answers by name) are reported on their own, and left out of the
    rest."""
    done = [v for v in verdicts if complete(v)]

    def compared(vs: Iterable[Verdict]) -> dict[str, int]:
        found = [a for v in vs if not key[v.item]["decoy"] and (a := _agrees(v, key[v.item])) is not None]
        return {"compared": len(found), "disagree": sum(1 for a in found if not a)}

    def decoys(shown: Iterable[str]) -> dict[str, int] | str:
        ids = set(shown)
        if not ids:
            return "no decoys (D-020)"
        given = [v for v in done if v.item in ids]
        # an unsure or unanswered decoy is not caught: the rate is over the decoys shown (the chair's minor 1)
        caught = sum(1 for v in given if v.verdict == key[v.item]["expect"])
        return {"shown": len(ids), "answered": len(given), "caught": caught}

    line: dict[str, Any] = {
        "pack": pack,
        "items": total,
        "answered": len(done),
        "unfinished": len(verdicts) - len(done),
        "minutes": round(sum(v.seconds for v in verdicts) / 60, 1),
        "decoys": decoys(i for i, e in key.items() if e["decoy"] and i not in apart),
        "ai": compared(v for v in done if v.item not in apart),
        "unsure": sum(1 for v in done if v.verdict == "unsure" and v.item not in apart),
        "first_date": min((v.date for v in verdicts), default=None),
        "last_date": max((v.date for v in verdicts), default=None),
    }
    if apart:
        line["named_in_guide"] = {
            "items": len(apart),
            "answered": sum(1 for v in done if v.item in apart),
            "decoys": decoys(i for i in apart if key[i]["decoy"]),
            "ai": compared(v for v in done if v.item in apart),
        }
    if (
        pack == "pack-b"
    ):  # an anchor's verdict is its rows: count the anchors with an unsure row, and the rows
        marks = [x for v in verdicts for _, x in v.rows]
        line["unsure"] = sum(1 for v in done if any(x == "unsure" for _, x in v.rows))
        line["rows"] = {"marked": len(marks), "unsure": marks.count("unsure")}
        # the several-record anchors were shown as pack A groups first (the chair's M2)
        line["ai_by_stratum"] = {
            name: compared(v for v in done if key[v.item]["several"] is several)
            for name, several in (("several records", True), ("one record", False))
        }
    return line


def ingest(
    text: str,
    *,
    today: str,
    packs_dir: Path = PACKS_DIR,
    out: Path = GOLD_LINKS_DIR,
    allow_drop: bool = False,
) -> dict[str, Any]:
    """Check an export against its committed pack; write its verdicts, every pack's settled items again, and a
    log line. An export that lacks a verdict an earlier one held is refused unless ``allow_drop`` (a browser
    that lost its storage must not erase verdicts; the chair's M6)."""
    try:
        first = next((json.loads(line) for line in text.splitlines() if line.strip()), None)
    except json.JSONDecodeError:
        first = None
    if not isinstance(first, dict) or first.get("pack") not in PACKS:
        msg = "the file names no pack: is it an export of tools/labelling/pack.html?"
        raise PackError(msg)
    pack = str(first["pack"])
    raw = (packs_dir / f"{pack}.json").read_text(encoding="utf-8")
    full_key = read_key(packs_dir)
    key = full_key["packs"][pack]
    if sha256(raw) != key["sha256"]:
        msg = f"{pack}.json differs from the key: the committed pack has changed"
        raise PackError(msg)
    body = json.loads(raw)
    verdicts = parse_verdicts(text, body, key["sha256"])
    before = {r["item"]: r for r in _read_lines(out / f"{pack}.jsonl")}
    now = {v.item: v.as_row() for v in verdicts}
    if (dropped := sorted(set(before) - set(now))) and not allow_drop:
        msg = f"this export lacks {len(dropped)} verdicts an earlier one held ({dropped[:3]}...): import the"
        msg += " earlier export into the page and export again, or pass --allow-drop"
        raise PackError(msg)
    total = sum(len(s["items"]) for s in body["sittings"])
    line = {
        "ingested": today,
        "pack_sha256": key["sha256"],
        **summary(
            pack, verdicts, key["items"], total, guide_named(body) if pack == "enrichment" else frozenset()
        ),
        "changes": {
            "added": len(set(now) - set(before)),
            "dropped": len(dropped),
            "changed": sum(1 for i in set(now) & set(before) if now[i] != before[i]),
        },
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{pack}.jsonl").write_bytes(_jsonl(now[i] for i in sorted(now)).encode("utf-8"))
    every = {p: [Verdict.from_row(r) for r in _read_lines(out / f"{p}.jsonl")] for p in PACKS}
    keys = {p: full_key["packs"][p]["items"] for p in PACKS}
    settled = settle(every, keys)
    (out / "verified.jsonl").write_bytes(_jsonl(settled).encode("utf-8"))
    line["settled"] = dict(sorted(Counter(s["state"] for s in settled).items()))
    line["trigger"] = triggers(settled, keys)  # from all packs, at every ingest
    with (out / "log.jsonl").open("ab") as fh:
        fh.write(_jsonl([line]).encode("utf-8"))
    return line


def _jsonl(rows: Iterable[Mapping[str, Any]]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)


def _read_lines(path: Path) -> list[dict[str, Any]]:
    return _rows(path) if path.exists() else []
