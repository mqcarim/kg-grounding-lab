"""The authoring runner (D-026, G6): what the maintainer may see of the real pool while writing it.

Until the pool-complete marker exists (:func:`kglab.feasibility.templates.counted`), this is the only run of
the templates against the data. Per template it reports exactly :data:`FIELDS`:

* ``passing``: the bindings that pass every check but the split;
* ``failed``: the others, counted by their first failed check;
* ``tags``: the set of tags the passing bindings carry, with no count per tag;
* ``done``: yes if at least one binding passes every check, the split included (D-022 step 4's "done when").

and, for the pool, loader errors, signature clashes (both raised as errors) and the number of families per
category. It computes each family's split to say ``done``, and prints no split, no count by split, country,
lane or source, and nothing of pack B, the whitelist, a scenario or the ladder. A test holds the fields.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, fields

from kglab.feasibility import allocate, instances
from kglab.feasibility.allocate import Family
from kglab.feasibility.instances import Context
from kglab.feasibility.templates import CATEGORIES, Template

# A binding that fails these is a defect, never a property of the data: the two implementations disagree, or
# the twin read less than its query (D-026 G6 lists both as defects to fix).
DEFECTS = frozenset({"agree", "guard"})
DOCUMENT_CATEGORY = "e"  # no census path yet: its dossier is pending (D-026, not ruled)


@dataclass(frozen=True)
class Report:
    template: str
    passing: int
    failed: Mapping[str, int]
    tags: frozenset[str]
    done: bool


FIELDS = tuple(f.name for f in fields(Report))


def report(template: Template, family_side: str, ctx: Context) -> Report:
    """One template's bindings through the checks, on its family's side."""
    passing, done = 0, False
    failed: Counter[str] = Counter()
    tags: set[str] = set()
    for binding in instances.candidates(template, ctx):
        o = instances.evaluate(template, binding, family_side, ctx)  # type: ignore[arg-type]
        if o.failed in (None, "split"):
            passing += 1
            tags.update(o.tags)
            done = done or o.failed is None
        else:
            failed[o.failed] += 1
    return Report(template.id, passing, dict(sorted(failed.items())), frozenset(tags), done)


def line(r: Report) -> str:
    failed = ", ".join(f"{check} {n}" for check, n in r.failed.items()) or "none"
    tags = ", ".join(sorted(r.tags)) or "none"
    return (
        f"{r.template}: passing {r.passing}; failed {failed}; tags {tags}; done {'yes' if r.done else 'no'}"
    )


def families_per_category(found: Iterable[Family]) -> dict[str, int]:
    counts = Counter(f.category for f in found)
    return {c: counts[c] for c in CATEGORIES}


def run(
    pool: Sequence[Template], found: Sequence[Family], ctx: Context, only: Iterable[str] = ()
) -> tuple[list[str], bool]:
    """The runner's lines, and whether every chosen template is done with no defect."""
    side_of = allocate.split_families(found)
    family_of = {t: f.id for f in found for t in f.templates}
    wanted = [t for t in pool if not (keys := list(only)) or any(k in t.id for k in keys)]
    out = [
        "families per category: " + ", ".join(f"({c}) {n}" for c, n in families_per_category(found).items())
    ]
    every = True
    for t in wanted:
        if t.category == DOCUMENT_CATEGORY:
            out.append(f"{t.id}: not run (no census path for (e) yet)")
            every = False
            continue
        r = report(t, side_of[family_of[t.id]], ctx)
        every = every and r.done and not DEFECTS & r.failed.keys()
        out.append(line(r))
    return out, every
