"""Shape mutation check: is every SHACL constraint actually tested, and tested at its boundary?

Three kinds of mutant are generated from ontology/shapes.ttl:

* **delete**: remove one constraint (a cardinality, datatype, class, pattern, range, sh:in, sh:or,
  qualified value shape, target, SPARQL constraint, ...), including those on blank-node shapes nested in
  sh:or lists and qualified value shapes;
* **weaken**: loosen one numeric bound by one (minCount 1 -> 0, maxInclusive 1 -> 2, ...), so a test that only
  probes far from the boundary does not count;
* **flip**: change one operator in a SPARQL constraint (> to >=, < to <=, != to =, NOT EXISTS to EXISTS).

A mutant is run against the fixture, every positive case, and the regression cases that expect a constraint
of the shape it belongs to. It is *killed* if any of them no longer produces exactly its expected results.
Only well-formed mutants are generated (the only count of a qualified value shape is not deleted on its own:
deleting the whole qualified constraint covers it). A mutant that pySHACL still refuses to load is reported
as an ERROR, never as a kill. Exit status 1 if any mutant survives or errs.

The shapes are parsed once and the same triples are sent to every worker: rdflib gives blank nodes new
identifiers on every parse, so a worker that re-parsed the file could not find a mutant's blank-node triple
and would silently test the unmutated shapes. Each worker also checks that its mutant's triple is present
before removing it, so a mutant that does not apply is an ERROR, never a survivor.

Usage: uv run python scripts/shape_mutation.py [--jobs N]
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import warnings
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import rdflib
from rdflib.namespace import RDF, SH

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # the case table lives in tests/, which is not an installed package
    sys.path.insert(0, str(ROOT))

from kglab import paths, shacl  # noqa: E402
from kglab.namespaces import KGS  # noqa: E402
from tests._paths import FIXTURE  # noqa: E402
from tests.shacl_cases import CASES, PREFIXES, Case  # noqa: E402

Triple = tuple[rdflib.term.Node, rdflib.term.Node, rdflib.term.Node]

DELETABLE = {
    SH.minCount,
    SH.maxCount,
    SH["class"],
    SH.datatype,
    SH.pattern,
    SH["in"],
    SH.minInclusive,
    SH.maxInclusive,
    SH.lessThan,
    SH.lessThanOrEquals,
    SH.uniqueLang,
    SH.nodeKind,
    SH.minLength,
    SH.disjoint,
    SH["or"],
    SH.sparql,
    SH.hasValue,
    SH.qualifiedValueShape,
    SH.qualifiedMinCount,
    SH.qualifiedMaxCount,
    SH.targetClass,
    SH.targetSubjectsOf,
}
# Loosening direction for each numeric bound.
WEAKEN = {
    SH.minCount: -1,
    SH.minLength: -1,
    SH.qualifiedMinCount: -1,
    SH.minInclusive: -1,
    SH.maxCount: +1,
    SH.qualifiedMaxCount: +1,
    SH.maxInclusive: +1,
}
FLIPS = [(r"(?<![<>!=])>(?!=)", ">="), (r"(?<![<>!=])<(?!=)", "<="), (r"!=", "="), (r"NOT EXISTS", "EXISTS")]


@dataclass(frozen=True)
class Mutant:
    label: str
    owner: str
    remove: Triple
    add: Triple | None = None
    also_remove: tuple[Triple, ...] = ()  # triples that cannot stand without `remove` (kept well-formed)


def _local(node: rdflib.term.Node) -> str:
    if isinstance(node, rdflib.BNode):
        return "[...]"
    return str(node).rsplit("#", 1)[-1]


def _owner(g: rdflib.Graph, node: rdflib.term.Node) -> rdflib.term.Node:
    """The named shape (or SPARQL constraint) a possibly nested blank node belongs to."""
    seen = set()
    while isinstance(node, rdflib.BNode) and node not in seen:
        seen.add(node)
        parent = next(iter(g.subjects(None, node)), None)
        if parent is None:
            break
        node = parent
    return node


def _node_shape_of(g: rdflib.Graph, owner: rdflib.term.Node) -> rdflib.term.Node:
    """The node shape whose property shape (or SPARQL constraint) this is; the owner itself otherwise."""
    for p in (SH.property, SH.sparql):
        parent = next(iter(g.subjects(p, owner)), None)
        if parent is not None:
            return parent
    return owner


QUALIFIED_COUNTS = (SH.qualifiedMinCount, SH.qualifiedMaxCount)
QUALIFIED_PARTS = (*QUALIFIED_COUNTS, SH.qualifiedValueShapesDisjoint)


def _well_formed_without(g: rdflib.Graph, s: rdflib.term.Node, p: rdflib.term.Node) -> bool:
    """False if deleting (s, p, ...) would leave a qualified value shape with no count (ill-formed SHACL)."""
    if p not in QUALIFIED_COUNTS:
        return True
    return any((s, other, None) in g for other in QUALIFIED_COUNTS if other != p)


def mutants(g: rdflib.Graph) -> Iterator[Mutant]:
    for s, p, o in sorted(g, key=lambda t: (str(t[0]), str(t[1]), str(t[2]))):
        owner = _local(_owner(g, s))
        if p in DELETABLE and _well_formed_without(g, s, p):
            # Deleting a qualified value shape deletes the whole qualified constraint, counts included.
            dependents = (
                tuple(t for q in QUALIFIED_PARTS for t in g.triples((s, q, None)))
                if (p == SH.qualifiedValueShape)
                else ()
            )
            yield Mutant(f"delete {owner} {_local(p)} {_local(o)[:30]}", owner, (s, p, o), None, dependents)
        if isinstance(p, rdflib.URIRef) and p in WEAKEN and isinstance(o, rdflib.Literal):
            value = Decimal(str(o)) + WEAKEN[p]
            if value >= 0 or p in (SH.minInclusive, SH.maxInclusive):
                literal = rdflib.Literal(
                    value if o.datatype == rdflib.XSD.decimal else int(value), datatype=o.datatype
                )
                yield Mutant(f"weaken {owner} {_local(p)} {o}->{literal}", owner, (s, p, o), (s, p, literal))
        if p == SH.select and isinstance(o, rdflib.Literal):
            text = str(o)
            for pattern, replacement in FLIPS:
                for m in re.finditer(pattern, text):
                    mutated = text[: m.start()] + replacement + text[m.end() :]
                    flipped = rdflib.Literal(mutated)
                    yield Mutant(
                        f"flip {owner} {m.group(0)}->{replacement} at {m.start()}",
                        owner,
                        (s, p, o),
                        (s, p, flipped),
                    )


def _check(mutant_shapes: rdflib.Graph, case: Case | None) -> bool:
    """True if the case (or, for None, the unmodified fixture) still gives exactly its expected result."""
    ds = rdflib.Dataset()
    ds.parse(FIXTURE, format="trig")
    if case is not None:
        ds.update(PREFIXES + case.update)
    report = shacl.validate_dataset(ds, shapes=mutant_shapes)
    got = (frozenset(r.key for r in report.violations), frozenset(r.key for r in report.warnings))
    expected = (frozenset(), frozenset()) if case is None else (case.violations, case.warnings)
    return got == expected


SURVIVED = "SURVIVED"
_BASE: tuple[Triple, ...] = ()


def _init_worker(base: tuple[Triple, ...]) -> None:
    global _BASE  # noqa: PLW0603 - one read-only copy per worker process, set once by the pool initializer
    _BASE = base


def _run(job: tuple[Mutant, list[str]]) -> tuple[Mutant, str]:
    """Run one mutant: "killed by <case>", SURVIVED, or "ERROR: ..." if it does not apply or cannot load."""
    warnings.simplefilter("ignore")
    mutant, owned = job
    g = rdflib.Graph()
    for t in _BASE:
        g.add(t)
    if mutant.remove not in g:
        return mutant, "ERROR: the mutated triple is not in the shapes graph (the mutant would be a no-op)"
    g.remove(mutant.remove)
    for t in mutant.also_remove:
        g.remove(t)
    if mutant.add is not None:
        g.add(mutant.add)
    targeted = [c for c in CASES if (c.violations | c.warnings) & set(owned)]
    positives = [c for c in CASES if not c.violations and not c.warnings]
    try:
        for case in [None, *targeted, *positives]:
            if not _check(g, case):
                return mutant, "killed by " + ("fixture" if case is None else case.id)
    except Exception as e:  # an ill-formed mutant is a generator bug, reported, never counted as a kill
        return mutant, f"ERROR: {type(e).__name__}: {str(e).splitlines()[0]}"
    return mutant, SURVIVED


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    args = parser.parse_args()
    g = rdflib.Graph()
    g.parse(paths.SHAPES_FILE)
    all_mutants = list(mutants(g))
    jobs = []
    for m in all_mutants:
        owner_node = KGS[m.owner]
        node_shape = _node_shape_of(g, owner_node)
        # A mutant of a node shape's target may silence any of its property shapes and constraints.
        owned = {m.owner, _local(node_shape)}
        owned |= {_local(ps) for ps in g.objects(node_shape, SH.property)}
        owned |= {_local(c) for c in g.objects(node_shape, SH.sparql)}
        if (owner_node, RDF.type, SH.NodeShape) in g:
            owned |= {_local(ps) for ps in g.objects(owner_node, SH.property)}
            owned |= {_local(c) for c in g.objects(owner_node, SH.sparql)}
        jobs.append((m, sorted(owned)))
    base = tuple(g)
    with ProcessPoolExecutor(max_workers=args.jobs, initializer=_init_worker, initargs=(base,)) as pool:
        results = list(pool.map(_run, jobs, chunksize=4))
    for m, outcome in results:
        print(f"{outcome:<52} {m.label}")
    bad = [(m, outcome) for m, outcome in results if not outcome.startswith("killed")]
    kinds = {k: sum(1 for m, _ in results if m.label.startswith(k)) for k in ("delete", "weaken", "flip")}
    print(f"\n{len(results)} mutants {kinds}: {len(results) - len(bad)} killed, {len(bad)} not killed")
    for m, outcome in bad:
        print(f"  {outcome.split(':')[0]}: {m.label}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
