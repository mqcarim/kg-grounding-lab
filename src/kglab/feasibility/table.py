"""The census table: ``table.json`` and ``TABLE.md`` (D-022's outputs and F5; FEASIBILITY.md 1 and 8).

* **Packs.** Pack A verifies the merge groups (layer ``er``), pack B the drawn anchors (``anchor``), the
  enrichment pack the whitelist (``enrich``), the census pack every pair it shows (``census``; D-026).
  The owner minutes are the estimates of Asks 3 to 5 of the Phase 2 close (pack A and pack B 45 to 60
  each, the enrichment pack 45 to 60, the census 30 to 45).
* **Scenarios** are the presets of D-022: S0 nothing; S1 pack A; S2 pack A and the enrichment whitelist; S3
  packs A and B; S4 every pack.
* **Per category and scenario**, the ladder's rung (``kglab.feasibility.ladder``) and the anchors its
  instances name. **Per pack**, the families and instances it unlocks alone (over S0) and last (over S4
  without it), per estimated owner minute: every valid instance counts, drawn or reserve, both splits.
* **The further reports** F2 and F5 ask for: (d)'s sides, (d1) alone, (b) without ``er-verified`` families,
  dev families sharing a test signature, test answers touching a dev entity, the concept split, pack B
  against its frame and what its cut costs, unmerged organisations, (f) by absence kind and one full-graph
  instance per competency question.

The table holds counts and ids, never an answer.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

from kglab.feasibility import ladder
from kglab.feasibility.allocate import PLANNED, Split
from kglab.feasibility.faudit import FAILED
from kglab.feasibility.ladder import Entry, FamilyRow
from kglab.feasibility.packb import PackB
from kglab.feasibility.templates import CATEGORIES, FIXTURE_ONLY_CQS

PACKS = ("A", "B", "enrichment", "census")
PACK_LAYER = {"A": "er", "B": "anchor", "enrichment": "enrich", "census": "census"}
PACK_MINUTES = {"A": (45, 60), "B": (45, 60), "enrichment": (45, 60), "census": (30, 45)}
SCENARIOS: dict[str, tuple[str, ...]] = {
    "S0": (),
    "S1": ("A",),
    "S2": ("A", "enrichment"),
    "S3": ("A", "B"),
    "S4": PACKS,
}
C3_SIDE_FLOOR = 3  # C3 is assessed only with 3 d1 test families on each side of (d) (F5; D-027, B3)
PACK_A_NOTE = (
    "Pack A verifies that a registry cluster's merge is right, not that no mention of it was missed."
)
CENSUS_NOTE = (
    "The census pack's items are every pair it shows: the AI-accepted pairs, the review pairs and the near"
    " misses (D-026, R2). It verifies the pairs shown, not that no match was missed."
)


OUTSIDE_SLOTS_NOTE = "such an instance survives only when its organisation was also drawn as a slot anchor"


class TableError(ValueError):
    """A pack item outside its layer, or a scenario the presets do not name."""


def pack_items(
    *, groups: Iterable[str], anchors: Iterable[str], whitelist: Iterable[str], pairs: Iterable[str]
) -> dict[str, frozenset[str]]:
    """Each pack's items as ``layer:id``."""
    ids = {"A": groups, "B": anchors, "enrichment": whitelist, "census": pairs}
    return {p: frozenset(f"{PACK_LAYER[p]}:{i}" for i in ids[p]) for p in PACKS}


def scenarios(packs: Mapping[str, frozenset[str]]) -> dict[str, frozenset[str]]:
    for p, items in packs.items():
        if stray := sorted(i for i in items if not i.startswith(f"{PACK_LAYER[p]}:")):
            msg = f"pack {p} holds items of another layer: {stray[:3]}"
            raise TableError(msg)
    return {s: frozenset().union(*(packs[p] for p in members)) for s, members in SCENARIOS.items()}


def _available(entries: Iterable[Entry], items: frozenset[str]) -> list[Entry]:
    return [e for e in entries if ladder.available(e, items)]


def _gain(entries: list[Entry], before: frozenset[str], after: frozenset[str]) -> dict[str, int]:
    had = {e.id for e in _available(entries, before)}
    new = [e for e in _available(entries, after) if e.id not in had]
    return {"instances": len(new), "families": len({e.family for e in new})}


def unlocks(entries: Iterable[Entry], packs: Mapping[str, frozenset[str]]) -> dict[str, dict[str, Any]]:
    """Per pack: what it unlocks alone (over S0) and last (over S4 without it), and per estimated minute."""
    every = list(entries)
    full = frozenset().union(*packs.values())
    out: dict[str, dict[str, Any]] = {}
    for p in PACKS:
        alone = _gain(every, frozenset(), packs[p])
        last = _gain(every, full - packs[p], full)
        low, high = PACK_MINUTES[p]
        out[p] = {
            "items": len(packs[p]),
            "minutes": [low, high],
            "alone": alone,
            "last": last,
            "alone_instances_per_minute": [
                round(alone["instances"] / high, 2),
                round(alone["instances"] / low, 2),
            ],
        }
    return out


@dataclass(frozen=True)
class Inputs:
    """What the table reads besides the instances and families."""

    packs: Mapping[str, frozenset[str]]
    packb: PackB | None = None
    concept_split: Mapping[str, Mapping[str, int]] = field(default_factory=dict)  # F2 side -> D-014 side -> n
    lost_to_unmerged: Mapping[str, int] = field(default_factory=dict)  # category -> slot instances lost
    cut_cost: Mapping[str, int] = field(default_factory=dict)  # category -> instances lost to pack B's cut
    f_families: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)  # D-027, A2.7
    late_failures: Mapping[str, Mapping[str, int]] = field(default_factory=dict)  # D-027, B1
    e_families: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)  # D-027, A1.5 and A1.6
    e_replacements: Mapping[str, Mapping[str, int]] = field(default_factory=dict)
    f_audit: Mapping[str, Any] = field(default_factory=dict)  # D-027, A2.4; empty until the pack is drawn
    cqs: tuple[str, ...] = ()  # every competency question
    discards: Mapping[str, Mapping[str, Mapping[str, int]]] = field(default_factory=dict)  # R8: kind, why
    sensitivity: Mapping[str, Mapping[str, str]] = field(
        default_factory=dict
    )  # R8: status had they been dealt
    duplicates: Mapping[str, Mapping[str, int]] = field(default_factory=dict)  # R9: bindings, differing
    outside_slots: Mapping[str, Mapping[str, int]] = field(default_factory=dict)  # R1: instances, survive
    beyond_cap: Mapping[str, int] = field(default_factory=dict)  # R3
    disjoint: Mapping[str, bool] = field(default_factory=dict)  # reviewer G5; a category absent is disjoint
    in_both_splits: tuple[str, ...] = ()  # the entities that anchor both splits
    cross: Mapping[str, Any] = field(default_factory=dict)  # category x's block (G-F4)


def _row(rung: ladder.Rung, by_id: Mapping[str, Entry]) -> dict[str, Any]:
    out = asdict(rung)
    out["status"] = rung.status
    out["by_source"] = dict(rung.by_source)
    out["by_country"] = dict(rung.by_country)
    out["anchors_test"] = len({a for i in rung.test for a in by_id[i].anchors})
    out["anchors_dev"] = len({a for i in rung.dev for a in by_id[i].anchors})
    out["test"] = len(rung.test)
    out["dev"] = len(rung.dev)
    out["reasons"] = list(rung.reasons)
    return out


def _tags(entries: Iterable[Entry]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for e in entries:
        out[e.family].update(e.tags)
    return out


def statuses(
    entries: Iterable[Entry],
    families: Mapping[str, FamilyRow],
    items: Mapping[str, frozenset[str]],
    disjoint: Mapping[str, bool],
    planned: Mapping[Split, Mapping[str, int]] = PLANNED,
) -> dict[str, dict[str, str]]:
    """Each category's ladder status under each scenario (R8's sensitivity block reads this)."""
    every = list(entries)
    return {
        c: {
            s: ladder.climb(
                c, every, families, items[s], disjoint=disjoint.get(c, True), planned=planned
            ).status
            for s in SCENARIOS
        }
        for c in CATEGORIES
    }


def build(
    entries: Iterable[Entry],
    families: Mapping[str, FamilyRow],
    inputs: Inputs,
    planned: Mapping[Split, Mapping[str, int]] = PLANNED,
) -> dict[str, Any]:
    """``table.json``'s content."""
    every = list(entries)
    by_id = {e.id: e for e in every}
    if len(by_id) != len(every):
        msg = "two instances share an id"
        raise TableError(msg)
    items = scenarios(inputs.packs)
    joint = {c: inputs.disjoint.get(c, True) for c in CATEGORIES}
    rungs = {
        (c, s): ladder.climb(c, every, families, items[s], disjoint=joint[c], planned=planned)
        for c in CATEGORIES
        for s in SCENARIOS
    }
    categories = {c: {s: _row(rungs[c, s], by_id) for s in SCENARIOS} for c in CATEGORIES}

    tags = _tags(every)
    sides: dict[str, dict[str, Any]] = {}
    d1: dict[str, str] = {}
    b_plain: dict[str, dict[str, Any]] = {}
    for s in SCENARIOS:
        counted = {by_id[i].family for i in rungs["d", s].test} - {
            f for f, r in families.items() if r.reserve
        }
        held = Counter(families[f].side for f in counted)  # a reserve family never counts (R6)
        sides[s] = {
            "dac": held["dac"],
            "worldbank": held["worldbank"],
            "d2": held["cross"],  # a d2 family reads both taxonomies and is evidence for neither side
            "c3_assessed": held["dac"] >= C3_SIDE_FLOOR and held["worldbank"] >= C3_SIDE_FLOOR,
        }
        d1_entries = [e for e in every if e.category == "d" and families[e.family].part == "d1"]
        d1[s] = ladder.climb("d", d1_entries, families, items[s], disjoint=joint["d"], planned=planned).status
        plain = [e for e in every if e.category == "b" and "er-verified" not in tags[e.family]]
        rung = ladder.climb("b", plain, families, items[s], disjoint=joint["b"], planned=planned)
        b_plain[s] = {
            "status": rung.status,
            "test": len(rung.test),
            "test_families": rung.drawn_test_families,
        }

    test_signatures = {f.signature for f in families.values() if f.split == "test" and f.signature}
    shared = sorted(f.id for f in families.values() if f.split == "dev" and f.signature in test_signatures)
    s4 = {c: [by_id[i] for i in (*rungs[c, "S4"].test, *rungs[c, "S4"].dev)] for c in CATEGORIES}
    touching = {c: sum(e.touches_dev for e in s4[c] if e.split == "test") for c in CATEGORIES}
    printed = {c: sum(e.printed_name for e in s4[c]) for c in CATEGORIES}
    absence = Counter(families[e.family].absence for e in s4["f"] if e.split == "test")
    full_graph = {
        flag: Counter(families[e.family].cq for e in every if e.full_graph == flag and families[e.family].cq)
        for flag in ("equal", "different")
    }
    f_none_links = Counter(e.split for e in every if e.category == "f" and e.tags == {"none"} and e.link_read)
    dropped = Counter(e.category for e in every if e.dropped)

    pack_b: dict[str, Any] = {}
    if inputs.packb is not None:
        pb = inputs.packb
        several = {f"anchor:{a.organisation}" for a in pb.anchors if a.several}
        one = {f"anchor:{a.organisation}" for a in pb.anchors if not a.several}
        b_test = [by_id[i] for i in rungs["b", "S4"].test]
        pack_b = {
            "frame": pb.frame,
            "frame_several": pb.frame_several,
            "drawn": len(pb.anchors),
            "drawn_several": sum(a.several for a in pb.anchors),
            "rows": pb.rows,
            "cut": [a.organisation for a in pb.cut],
            "cut_rows": sum(a.rows for a in pb.cut),
            "b_test_instances_by_stratum": {
                "several": sum(bool(e.items & several) for e in b_test),
                "one": sum(bool(e.items & one) for e in b_test),
            },
            "cut_cost": dict(sorted(inputs.cut_cost.items())),
        }

    reports = {
        "d_sides": sides,
        "d1_alone": d1,
        "b_without_er_verified": b_plain,
        "dev_families_sharing_a_test_signature": shared,
        "test_instances_touching_a_dev_entity": touching,
        "concept_split": {k: dict(sorted(v.items())) for k, v in sorted(inputs.concept_split.items())},
        "pack_b": pack_b,
        "printed_names": printed,
        "slot_instances_lost_to_unmerged": dict(sorted(inputs.lost_to_unmerged.items())),
        "pack_a": PACK_A_NOTE,
        "census_pack": CENSUS_NOTE,
        "f_by_absence": dict(sorted(absence.items())),
        "f_families": {k: dict(v) for k, v in sorted(inputs.f_families.items())},
        "study_country_apart_from_split": {k: dict(v) for k, v in sorted(inputs.late_failures.items())},
        "e_families": {k: dict(v) for k, v in sorted(inputs.e_families.items())},
        "e_replacements": {k: dict(v) for k, v in sorted(inputs.e_replacements.items())},
        "f_audit": dict(inputs.f_audit),
        "full_graph_per_cq": {q: full_graph["equal"][q] for q in inputs.cqs if q not in FIXTURE_ONLY_CQS},
        "full_graph_different_per_cq": {
            q: full_graph["different"][q] for q in inputs.cqs if q not in FIXTURE_ONLY_CQS
        },
        "anchor_discards": {
            c: {k: dict(sorted(w.items())) for k, w in sorted(v.items())}
            for c, v in sorted(inputs.discards.items())
        },
        "anchor_discard_sensitivity": {c: dict(v) for c, v in sorted(inputs.sensitivity.items())},
        "anchors_outside_slots": {c: dict(v) for c, v in sorted(inputs.outside_slots.items())},
        "duplicate_bindings": {c: dict(v) for c, v in sorted(inputs.duplicates.items())},
        "beyond_the_cap": dict(sorted(inputs.beyond_cap.items())),
        "dropped_at_the_whitelist_cap": dict(sorted(dropped.items())),
        "f_none_reading_a_link_predicate": dict(sorted(f_none_links.items())),
        "disjoint": {c: joint[c] for c in CATEGORIES},
        "entities_in_both_splits": list(inputs.in_both_splits),
        "cross_source": dict(inputs.cross),
    }
    return {
        "scenarios": {s: {"packs": list(SCENARIOS[s]), "items": len(items[s])} for s in SCENARIOS},
        "categories": categories,
        "packs": unlocks(every, inputs.packs),
        "reports": reports,
    }


def dump(table: Mapping[str, Any]) -> str:
    return json.dumps(table, indent=2, sort_keys=True) + "\n"


def _cell(counts: Mapping[str, int]) -> str:
    return ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "none"


def _label(c: str, failed: bool) -> str:
    """A category's name in TABLE.md; (f)'s carries the failed audit wherever it is shown (D-027, A2.4)."""
    return f"({c}), {FAILED}" if c == "f" and failed else f"({c})"


def _ladder_rows(categories: Mapping[str, Mapping[str, Any]], failed: bool = False) -> list[str]:
    out = [
        "| Category | Scenario | Ladder (F5) | Test families counted (drawn) | Family status | Test | Dev"
        " | Anchors (test, dev) | Flags |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in CATEGORIES:
        for s in SCENARIOS:
            r = categories[c][s]
            flags = [r["flag"]] if r["flag"] else []
            if r["dev_short"] and ladder.DEV_SHORT not in r["status"]:  # (e): its status is fixed (D-024 Q6)
                flags.append(ladder.DEV_SHORT)
            flags += r["reasons"]
            counted = f"{r['test_families']} ({r['drawn_test_families']})"
            out.append(
                f"| {_label(c, failed)} | {s} | {r['status']} | {counted}"
                f" | {r['family_status']} | {r['test']} of {r['planned_test']} | {r['dev']}"
                f" | {r['anchors_test']}, {r['anchors_dev']} | {'; '.join(flags)} |"
            )
    return out


def _pack_rows(packs: Mapping[str, Mapping[str, Any]]) -> list[str]:
    out = [
        "| Pack | Items | Owner minutes | Alone: families, instances | Last: families, instances"
        " | Alone: instances per minute |",
        "|---|---|---|---|---|---|",
    ]
    for p in PACKS:
        u = packs[p]
        lo, hi = u["minutes"]
        slow, fast = u["alone_instances_per_minute"]
        alone, last = u["alone"], u["last"]
        out.append(
            f"| {p} | {u['items']} | {lo} to {hi} | {alone['families']}, {alone['instances']}"
            f" | {last['families']}, {last['instances']} | {slow} to {fast} |"
        )
    return out


def _report_lines(rep: Mapping[str, Any]) -> list[str]:
    out = []
    for s in SCENARIOS:
        v = rep["d_sides"][s]
        c3 = "assessed" if v["c3_assessed"] else "not assessed"
        out.append(
            f"- (d) test families under {s}: d1 DAC side {v['dac']}, d1 World Bank side {v['worldbank']},"
            f" d2 {v['d2']}; C3 {c3}."
        )
    out.append(
        "- (d1) through the ladder alone: " + "; ".join(f"{s} {rep['d1_alone'][s]}" for s in SCENARIOS) + "."
    )
    plain = [
        f"{s} {v['status']} ({v['test']} test, {v['test_families']} families)"
        for s in SCENARIOS
        for v in [rep["b_without_er_verified"][s]]
    ]
    out.append("- (b) without `er-verified` families: " + "; ".join(plain) + ".")
    shared = rep["dev_families_sharing_a_test_signature"]
    out.append(
        f"- Dev families sharing a test signature: {len(shared)}"
        + (f" ({', '.join(shared)})." if shared else ".")
    )
    touching = _cell(rep["test_instances_touching_a_dev_entity"])
    out.append(f"- Test instances whose answer touches a dev entity, under S4: {touching}.")
    if rep["concept_split"]:
        split = "; ".join(f"{k}: {_cell(v)}" for k, v in rep["concept_split"].items())
        out.append(f"- F2's concept split against D-014's own (65 dev, 158 test): {split}.")
    if pb := rep["pack_b"]:
        out.append(
            f"- Pack B: {pb['drawn_several']} of {pb['drawn']} drawn anchors hold several records, against"
            f" {pb['frame_several']} of {pb['frame']} in the frame; {pb['rows']} rows; the cut takes"
            f" {len(pb['cut'])} anchors ({pb['cut_rows']} rows) and costs {_cell(pb['cut_cost'])}; (b) test"
            f" instances under S4 by stratum: {_cell(pb['b_test_instances_by_stratum'])}."
        )
    out.append(
        "- Instances answered with an unmerged organisation's printed name, under S4:"
        f" {_cell(rep['printed_names'])}."
    )
    out.append(
        f"- Slot instances lost to unmerged organisations: {_cell(rep['slot_instances_lost_to_unmerged'])}."
    )
    out.append(f"- {rep['pack_a']}")
    out.append(f"- {rep['census_pack']}")
    out.append(f"- (f) test instances by absence kind, under S4: {_cell(rep['f_by_absence'])}.")
    out += _f_lines(rep["f_families"])
    out.append(_audit_line(rep["f_audit"]))
    late = "; ".join(
        f"({c}) {v['study-country']}, wrong side {v['split']}"
        for c, v in rep["study_country_apart_from_split"].items()
    )
    out.append(
        f"- Bindings failing `study-country`, apart from the wrong side (D-027, B1): {late or 'none'}."
    )
    out += _e_lines(rep["e_families"], rep["e_replacements"])
    out.append(
        f"- (f) instances tagged `none` whose gold query names a link predicate (R4):"
        f" {_cell(rep['f_none_reading_a_link_predicate'])}."
    )
    out.append(
        "- Full-graph instances per competency question a template carries (the full graph gives the gold"
        f" answer): {_cell(rep['full_graph_per_cq'])}; the full graph gives a different answer:"
        f" {_cell(rep['full_graph_different_per_cq'])}. {', '.join(FIXTURE_ONLY_CQS)} are fixture tests only"
        " (D-027, A3)."
    )
    out += _d026_lines(rep)
    return out


def _f_lines(found: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Per (f) family (D-027, A2.7): kind, the document check's pending, hit and clear, the twins."""
    out = []
    for fid, v in found.items():
        dev = (
            f"; twin family dev, so no test items: {', '.join(v['twin_family_dev'])}"
            if v["twin_family_dev"]
            else ""
        )
        out.append(
            f"- (f) family {fid} ({v['kind']}): bindings pending the document check {v['pending']}, hit"
            f" {v['hit']}, clear {v['clear']}; twin {', '.join(v['twins'])} with {v['twin_instances']}"
            f" instances{dev}; publishers {', '.join(v['publishers']['f']) or 'none'}, the twin's"
            f" {', '.join(v['publishers']['twin']) or 'none'}."
        )
    return out or ["- (f) families: none."]


def _audit_line(audit: Mapping[str, Any]) -> str:
    """The owner's audit of (f) (D-027, A2.4): its status, and its counts once returned."""
    head = "- The owner's audit of (f) (D-027, A2.4):"
    if not audit:
        return f"{head} not drawn; it is drawn after the first counted census."
    tail = (
        f"placed (f) instances outside the pack, not audited, {len(audit['not_audited'])}; stale items"
        f" {len(audit['stale'])}."
    )
    gone = audit["drawn"] - audit["expected"]
    left = f" ({gone} stale before an answer, never asked)" if gone else ""
    if "wilson95" in audit:
        low, high = audit["wilson95"]
        return (
            f"{head} {audit['status']}: {audit['audited']} of {audit['drawn']} audited{left},"
            f" {audit['stated']} stated (share {audit['share']:.1%}, Wilson 95% {low:.1%} to {high:.1%});"
            f" {tail}"
        )
    if audit["status"] == FAILED:  # certain before every answer is in: never scored
        return (
            f"{head} {FAILED}: {audit['stated']} stated in {audit['audited']} of {audit['expected']}"
            f" answered{left}, more than a tenth of {audit['expected']} whatever the rest say; not scored;"
            f" {tail}"
        )
    if audit["audited"]:  # incomplete: never scored
        return f"{head} {audit['status']}{left}, {audit['stated']} stated so far, not scored; {tail}"
    return f"{head} {audit['drawn']} items drawn; {audit['status']}; {tail}"


def _e_lines(found: Mapping[str, Mapping[str, Any]], replaced: Mapping[str, Mapping[str, int]]) -> list[str]:
    """Per (e) family (D-027, A1.5 and A1.6): anchors eligible, drawn and in reserve; replacements; thin."""
    out = [
        f"- (e) family {fid}: {v['eligible']} anchors eligible; as first dealt {v['drawn']} drawn, reserve"
        f" {v['reserve']}; replaced {v['replaced']}" + ("; thin." if v["thin"] else ".")
        for fid, v in found.items()
    ] or ["- (e) families: none."]
    by_kind, by_stratum = replaced.get("by_kind", {}), replaced.get("by_stratum", {})
    out.append(f"- (e) replacements by kind: {_cell(by_kind)}; by stratum: {_cell(by_stratum)}.")
    return out


def _d026_lines(rep: Mapping[str, Any]) -> list[str]:
    """The reports D-026 adds: R1, R3, R8 and its sensitivity, R9, R10 and ``disjoint``."""
    out = []
    discards = "; ".join(
        f"({c}) " + ", ".join(f"{kind} {_cell(why)}" for kind, why in kinds.items())
        for c, kinds in rep["anchor_discards"].items()
    )
    out.append(
        f"- Instances discarded before the deal, their anchor not drawn or cut (R8): {discards or 'none'}."
    )
    outside = "; ".join(
        f"({c}) {v['instances']}, {v['survive']} surviving R8"
        for c, v in rep["anchors_outside_slots"].items()
    )
    out.append(
        f"- Instances that need an anchor for an organisation filling no slot (R1): {outside or 'none'};"
        f" {OUTSIDE_SLOTS_NOTE}."
    )
    dup = "; ".join(
        f"({c}) {v['bindings']}, {v['differing']} with differing answers or tags"
        for c, v in rep["duplicate_bindings"].items()
    )
    out.append(f"- Bindings given by two templates of one family (R9): {dup or 'none'}.")
    out.append(f"- Instances beyond a family's cap of 8, never offered (R3): {_cell(rep['beyond_the_cap'])}.")
    out.append(
        "- Instances dropped at the whitelist cap, available in no scenario (R10):"
        f" {_cell(rep['dropped_at_the_whitelist_cap'])}."
    )
    joint = [c for c, v in rep["disjoint"].items() if not v]
    both = rep["entities_in_both_splits"]
    out.append(
        "- Anchors disjoint between dev and test: "
        + (
            "in every category."
            if not joint
            else f"not in {', '.join(f'({c})' for c in joint)}: {', '.join(both)}."
        )
    )
    if x := rep["cross_source"]:
        out.append(
            f"- Cross-source questions (x), outside every ladder (G-F4): {x['families']['test']} test and"
            f" {x['families']['dev']} dev families; {x['instances']['test']} test and"
            f" {x['instances']['dev']} dev instances; under S4 {x['available_s4']} available, on"
            f" {x['anchors_s4']} anchors and {x['census_pairs_s4']} census pairs; by lane"
            f" {_cell(x['by_lane_s4'])}; Uzbekistan holds {x['uzbekistan_s4']} of {x['available_s4']}."
        )
    return out


def markdown(table: Mapping[str, Any]) -> str:
    """``TABLE.md``: the same numbers, for reading."""
    failed = table["reports"]["f_audit"].get("status") == FAILED
    out = [
        "# The feasibility census table",
        "",
        "Written by `kglab feasibility --write` with `table.json`; `--check` fails on any difference.",
        "Counts and ids only: no answer is written (D-022). The rules are in",
        "[FEASIBILITY.md](../../../docs/FEASIBILITY.md).",
        "",
    ]
    if failed:
        out += [f"**(f): {FAILED} (D-027, A2.4). H-S2 is not assessed; nothing is retuned or rerun.**", ""]
    out += [
        "## Each category under each scenario",
        "",
        *_ladder_rows(table["categories"], failed),
        "",
        "## Test instances by source and by country, under S4",
        "",
        "| Category | By source | By country |",
        "|---|---|---|",
    ]
    for c in CATEGORIES:
        r = table["categories"][c]["S4"]
        out.append(f"| {_label(c, failed)} | {_cell(r['by_source'])} | {_cell(r['by_country'])} |")
    out += ["", "## What each pack unlocks", "", *_pack_rows(table["packs"])]
    out += ["", "## Further reports (D-022 F2 and F5)", "", *_report_lines(table["reports"])]
    if sensitivity := table["reports"]["anchor_discard_sensitivity"]:
        out += [
            "",
            "## R8's sensitivity (D-026)",
            "",
            "Each category's status had the instances R8 discards been dealt and left unavailable.",
            "",
            "| Category | " + " | ".join(SCENARIOS) + " |",
            "|---|" + "---|" * len(SCENARIOS),
            *(
                f"| {_label(c, failed)} | " + " | ".join(by_s[s] for s in SCENARIOS) + " |"
                for c, by_s in sensitivity.items()
            ),
        ]
    return "\n".join(out) + "\n"
