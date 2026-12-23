"""The question set under the scenario in force (D-022 step 7, D-031, D-033 steps 4 and 8).

The frozen census (``data/feasibility/v1``) deals instances; the ladder, under the scenario in force, says
which of them are asked. This module reruns the census in memory with the frozen code, refuses to go on
unless it writes ``instances.jsonl`` byte for byte as committed, climbs the ladder under the scenario, checks
the counts against ``table.json``, and then, per asked instance, renders the question as an arm reads it and
computes its gold answer with both implementations (the SPARQL gold query and the Python twin), which must
agree.

Under S0 every asked (a) to (d) instance is tagged ``none`` or ``registry-exact``, so its gold reads the bare
gold dataset with at most the registry's items stood in. (e)'s gold is drafted later (D-033); (f)'s is
absence.
Nothing here reads a local-use document.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pyoxigraph as ox

from kglab import paths
from kglab.feasibility import (
    FEASIBILITY_DIR,
    allocate,
    answers,
    faudit,
    instances,
    ladder,
    run,
    table,
    templates,
)
from kglab.feasibility.instances import Context, Outcome
from kglab.feasibility.standins import Item
from kglab.feasibility.templates import CROSS_SOURCE, Template

SCENARIO = "S0"  # in force from 2026-12-22 (D-031, confirmed by the owner in D-032)
QUESTIONS_DIR = paths.REPO / "data" / "questions" / "v1"
SPLITS = ("dev", "test")
CATEGORIES = ("a", "b", "c", "d", "e", "f")
ENTITY_DATATYPES = frozenset({"concept", "country", "organisation", "region", "status", "id"})
LABELS = """PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX kgl: <https://w3id.org/kg-grounding-lab/ont#>
SELECT ?e ?l WHERE {
  VALUES ?p {
    skos:prefLabel skos:altLabel skos:notation dcterms:identifier dcterms:title
    kgl:iso3166Alpha2 kgl:iso3166Alpha3
  }
  ?e ?p ?l . FILTER(isLiteral(?l))
}"""


class QuestionError(ValueError):
    """A census, a selection or a gold answer that does not hold."""


@dataclass(frozen=True)
class Selected:
    """The asked instances of one split, in the ladder's order per category."""

    split: str
    by_category: Mapping[str, tuple[run.Placed, ...]]

    def count(self) -> dict[str, int]:
        return {c: len(self.by_category.get(c, ())) for c in CATEGORIES}


def _family_rows(found: run.Census, by_id: Mapping[str, Template]) -> dict[str, ladder.FamilyRow]:
    """The ladder's family rows, built as ``run.census`` builds them."""
    return {
        f.id: ladder.FamilyRow(
            f.id,
            f.category,
            found.family_split[f.id],
            f.id in found.reserve_families,
            f.signature,
            by_id[f.templates[0]].part,
            by_id[f.templates[0]].side,
            by_id[f.templates[0]].absence,
            by_id[f.templates[0]].cq,
        )
        for f in found.families
        if f.category != CROSS_SOURCE
    }


def select(
    found: run.Census, pool: Sequence[Template], world: run.World, scenario: str = SCENARIO
) -> dict[str, Selected]:
    """The ladder's instances under ``scenario``, per split, with the counts ``table.json`` holds checked."""
    by_id = {t.id: t for t in pool}
    rows = _family_rows(found, by_id)
    packs = table.pack_items(
        groups=world.groups,
        anchors=frozenset(a.organisation for a in found.packb.anchors),
        whitelist=found.whitelist.concepts,
        pairs=world.pairs,
    )
    items = table.scenarios(packs)[scenario]
    disjoint, _ = run._disjoint(found.placed, by_id)  # the census's own reading, not a copy
    entries = run._entries(found.placed, by_id, found.whitelist.dropped)
    placed = {p.id: p for p in found.placed if p.category != CROSS_SOURCE}
    out: dict[str, dict[str, tuple[run.Placed, ...]]] = {s: {} for s in SPLITS}
    for c in CATEGORIES:
        rung = ladder.climb(c, entries, rows, items, disjoint=disjoint.get(c, True), planned=world.planned)
        cell = found.table["categories"][c][scenario]
        if (len(rung.test), len(rung.dev)) != (cell["test"], cell["dev"]):
            msg = (
                f"({c}) under {scenario}: the ladder gives {len(rung.test)} test and {len(rung.dev)} dev"
                f" instances, the table {cell['test']} and {cell['dev']}"
            )
            raise QuestionError(msg)
        out["test"][c] = tuple(placed[i] for i in rung.test)
        out["dev"][c] = tuple(placed[i] for i in rung.dev)
    return {s: Selected(s, out[s]) for s in SPLITS}


def _binding(template: Template, slots: tuple[tuple[str, str], ...], ctx: Context) -> dict[str, Any]:
    for b in instances.candidates(template, ctx):
        if tuple((s.name, answers.term(b[s.name])) for s in template.slots) == slots:
            return b
    msg = f"{template.id}: binding {dict(slots)} is no longer a candidate"
    raise QuestionError(msg)


def _labels(ctx: Context, items: frozenset[Item], term: object) -> list[str]:
    if not isinstance(term, ox.NamedNode):
        return []
    rows = ctx.layered.query(LABELS, items, {ox.Variable("e"): term})
    return sorted({r["l"].value for r in rows if isinstance(r["l"], ox.Literal)})


def gold(template: Template, outcome: Outcome, ctx: Context) -> dict[str, Any]:
    """An (a) to (d) or (f) instance's gold answer, from the SPARQL gold query; the Python twin must agree."""
    if template.category == "e":
        return {"type": "narrative", "status": "pending: drafted by a non-evaluated model (D-033)"}
    binding = _binding(template, outcome.slots, ctx)
    bound = {ox.Variable(k): v for k, v in binding.items()}
    stood = frozenset(
        i
        for i in map(Item.parse, outcome.items)
        if instances._stands_in(i, ctx)  # the census's own reading
    )
    rows = list(ctx.layered.query(template.gold, stood, bound))
    values = answers.of_rows(rows)
    twin = ctx.twins[template.python]
    ctx.links.begin()
    python = twin(ctx.links, dict(outcome.slots))
    if values != python.answer:
        msg = f"{template.id} {dict(outcome.slots)}: SPARQL {sorted(values)}, Python {sorted(python.answer)}"
        raise QuestionError(msg)
    if outcome.answer_digest and instances.answer_digest(values) != outcome.answer_digest:
        msg = f"{template.id} {dict(outcome.slots)}: the gold differs from the census's"
        raise QuestionError(msg)
    if template.answer == "absent":
        if values:
            msg = f"{template.id} {dict(outcome.slots)}: an (f) instance with an answer"
            raise QuestionError(msg)
        return {"type": "absent", "kind": template.absence, "twin": template.answerable}
    labels: dict[str, list[str]] = {}
    if template.datatype in ENTITY_DATATYPES and template.answer in ("value", "set"):
        for r in rows:
            t = r["answer"]
            if t is not None:
                labels[answers.term(t)] = _labels(ctx, stood, t)
    out: dict[str, Any] = {"type": template.answer, "datatype": template.datatype, "values": sorted(values)}
    if template.unit:
        out["unit"] = template.unit
    if labels:
        out["labels"] = dict(sorted(labels.items()))
    return out


def row(p: run.Placed, by_id: Mapping[str, Template], ctx: Context) -> dict[str, Any]:
    t = by_id[p.outcome.template]
    slots = dict(p.outcome.slots)
    return {
        "id": p.id,
        "split": p.split,
        "category": p.category,
        "family": p.family,
        "template": t.id,
        "slots": slots,
        "tags": sorted(p.outcome.tags),
        "question": faudit.question(t, slots, ctx.surfaces),
        "gold": gold(t, p.outcome, ctx),
    }


def jsonl(rows: Iterable[Mapping[str, Any]]) -> str:
    return "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def materialise(selected: Selected, pool: Sequence[Template], ctx: Context) -> str:
    """One split's question file: category order, then the ladder's order."""
    by_id = {t.id: t for t in pool}
    return jsonl(row(p, by_id, ctx) for c in CATEGORIES for p in selected.by_category.get(c, ()))


def census(pool: list[Template]) -> tuple[run.Census, Any]:
    """The frozen census, rerun in memory; refused unless ``instances.jsonl`` comes out as committed."""
    from kglab.cli import _signature_of  # noqa: PLC0415 - the census's own signature reader
    from kglab.feasibility import world  # noqa: PLC0415

    families = allocate.families(pool, _signature_of)
    loaded = world.load(pool)
    outcomes = run.evaluate_pool(pool, families, loaded.context)
    found = run.census(
        pool,
        families,
        outcomes,
        lambda t, o: world.facts(t, o, loaded.maps),
        loaded.world,
        rerun=instances.rerunner(loaded.context),
    )
    fresh = run.files(found, dev=loaded.dev, test=loaded.test)
    for name in ("instances.jsonl", "table.json", "families.jsonl"):
        committed = (FEASIBILITY_DIR / name).read_text(encoding="utf-8")
        if fresh[name] != committed:
            msg = f"the census no longer writes {name} as committed; nothing is materialised"
            raise QuestionError(msg)
    return found, loaded


def load_pool() -> list[Template]:
    from kglab.feasibility import marker  # noqa: PLC0415

    return marker.counted(templates.load_pool())


def default_path(split: str) -> Path:
    return QUESTIONS_DIR / f"{split}.jsonl"


BENCH_SIZE = 20  # EVAL_DESIGN section 8: the dev benchmark


def bench_sample(text: str, size: int = BENCH_SIZE) -> str:
    """Every (n/size)-th row of a split's file, so the benchmark spans every category; deterministic."""
    lines = text.splitlines(keepends=True)
    if len(lines) < size:
        msg = f"{len(lines)} rows, fewer than the benchmark's {size}"
        raise QuestionError(msg)
    return "".join(lines[i * len(lines) // size] for i in range(size))


def manifest(split: str, files: Mapping[str, str], counts: Mapping[str, int]) -> str:
    """What was written, with each file's SHA-256: the dev files are committed in full (D-033)."""
    body = {
        "scenario": SCENARIO,
        "split": split,
        "counts": dict(counts),
        "files": {name: sha256(text) for name, text in sorted(files.items())},
        "decision": "D-033",
    }
    return json.dumps(body, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def dev_files(selected: Selected, pool: Sequence[Template], ctx: Context) -> dict[str, str]:
    """``dev.jsonl``, its benchmark sample and the manifest."""
    text = materialise(selected, pool, ctx)
    files = {"dev.jsonl": text, "dev-bench.jsonl": bench_sample(text)}
    return files | {"dev-manifest.json": manifest("dev", files, selected.count())}
