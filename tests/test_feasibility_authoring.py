"""The authoring runner prints only what D-026 G6 allows while the pool is written."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from kglab.feasibility import allocate, authoring, signature, templates
from kglab.feasibility import headings as hd
from kglab.feasibility.answers import TwinAnswer
from kglab.feasibility.links import Links
from tests import test_feasibility_instances as world

P1_ONLY = world.HEAD + (
    "SELECT ?project WHERE { ?project a kgl:Project FILTER"
    " (?project = <https://w3id.org/kg-grounding-lab/id/project/wb-P1>) }"
)


def test_a_report_holds_exactly_the_fields_g6_allows() -> None:
    assert authoring.FIELDS == ("template", "passing", "failed", "tags", "done")


def test_a_line_names_only_those_fields() -> None:
    r = authoring.Report("a-x", 3, {"answer": 2, "agree": 1}, frozenset({"none", "registry-exact"}), True)
    text = authoring.line(r)
    assert text == "a-x: passing 3; failed answer 2, agree 1; tags none, registry-exact; done yes"
    labels = re.findall(r"(?:^|; )([a-z]+) ", text.split(": ", 1)[1])
    assert labels == ["passing", "failed", "tags", "done"]
    empty = authoring.line(authoring.Report("a-y", 0, {}, frozenset(), False))
    assert empty == "a-y: passing 0; failed none; tags none; done no"


def _families(pool: list) -> list:  # type: ignore[type-arg]
    return allocate.families(
        pool,
        lambda t: (
            signature.signature(
                t.gold, category=t.category, slot_types=[s.type for s in t.slots], answer=t.answer
            ).text
        ),
    )


def test_a_report_counts_passing_bindings_before_the_split_and_says_done_only_with_it(tmp_path: Path) -> None:
    ctx = world._context({"cofinanciers": world.cofinanciers})
    t = world.template(tmp_path, "b-cofinanciers")
    r = authoring.report(t, "dev", ctx)
    # wb-P1 passes on the dev side, wb-P2 every check but the split, wb-P3 has no co-financier
    assert (r.passing, dict(r.failed), r.tags, r.done) == (2, {"answer": 1}, frozenset({"er-verified"}), True)
    only = world.template(tmp_path, "b-cofinanciers-p1", candidates=P1_ONLY)
    r = authoring.report(only, "test", ctx)
    assert (r.passing, r.done) == (1, False)  # passes every check but the split


def test_the_runner_fails_on_a_disagreement_even_when_a_binding_passes(tmp_path: Path) -> None:
    def half(links: Links, slots: Mapping[str, str]) -> TwinAnswer:
        found = world.cofinanciers(links, slots)
        return TwinAnswer(frozenset()) if slots["project"] == "wb-P2" else found

    ctx = world._context({"cofinanciers": half})
    pool = [world.template(tmp_path, "b-cofinanciers")]
    lines, ok = authoring.run(pool, _families(pool), ctx)
    assert lines[0].startswith("families per category: (a) 0, (b) 1")
    assert not ok
    ctx = world._context({"cofinanciers": world.cofinanciers})
    assert authoring.run(pool, _families(pool), ctx)[1] is True


def test_the_runner_reports_an_e_template_by_its_own_checks() -> None:
    """D-027, A1.5: four fields, as every template; ``failed`` may hold ``heading``; done once one passes."""
    found = {"wds-1": frozenset({"context-problem"})}
    stubs: dict[str, object] = {"layered": world._Documents(), "surfaces": world._Printed()}
    sides = replace(world.SIDES, documents={"wds-1": "dev", "wds-2": "dev"})
    ctx = replace(world._context({}), sides=sides, kinds=hd.Kinds(world.STRATA, found), **stubs)  # type: ignore[arg-type]
    pool = [world.E]
    families = allocate.families(pool, templates.signature_text)
    lines, ok = authoring.run(pool, families, ctx)
    assert lines == [
        "families per category: (a) 0, (b) 0, (c) 0, (d) 0, (e) 1, (f) 0",
        "e-pid-x: passing 1; failed heading 1; tags none; done yes",
    ]
    assert ok
