"""``kglab retrieval grid``: the declared grid of retrieval settings tried on dev, measured without a model.

EVAL_DESIGN section 1 ("Tuning on dev") promises that the ``vector`` arm is tuned with the same effort as the
others. Its retrieval settings are tuned here, on the dev questions only, by two measures of what the arm
would show the model; the setting chosen is then run end to end like every other configuration. The grid,
the measures and the rule that chooses were written before the committed grid ran (a scratch prototype had
run first on part of it, and is reported as such).

* **Shown**: the units the arm would show: the reranked units, whole, in rank order, under the shared budget
  (:func:`kglab.eval.vector.fit_blocks`), as :meth:`kglab.eval.vector.Vector.show` shows them.
* **Gold shown**: a gold value, or one of its labels, of 3 characters or more appears, case-folded, in the
  shown text. Counted on the (a) to (d) questions whose gold is not an integer: a count appears in text by
  chance, so the (c) counts are left out.
* **Anchor shown**: the fact sheet of the project the question names (its ``project`` slot), or of the
  project its document belongs to (its ``document`` slot), is among the shown units.

The rule: the most gold shown, then the most anchors shown, then the first in :data:`GRID`'s order, which
starts at the as-built settings. Nothing here prints or records a unit's text.
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from kglab.eval import canonical, sha256_text
from kglab.retrieval import RetrievalError, models
from kglab.retrieval.search import Retriever

FORMAT = "retrieval-grid-1"
CATEGORIES = ("a", "b", "c", "d")
NOT_MEASURED = ("integer",)  # gold datatypes a chance match makes meaningless
MIN_CHARS = 3

# The grid, as built first: each setting's values, the as-built value first. lexical_first and
# factsheet_first move what BM25 matched exactly to the front, and factsheet_all looks for that fact sheet
# among all of them, not only BM25's best units; bm25_b lowers BM25's length penalty, which ranks a long fact
# sheet below a short chunk that names the same identifier; rerank_n is how many units the rerank keeps
# before the budget cuts them. The first grid (data/runs/dev-grid-retrieval-01) had no factsheet_all: its 32
# settings are the second grid's with factsheet_all 0. A combination the config refuses (factsheet_all
# without factsheet_first) is left out.
AXES: Mapping[str, tuple[Any, ...]] = {
    "lexical_first": (0, 1),
    "factsheet_first": (0, 1),
    "factsheet_all": (0, 1),
    "bm25_b": (0.75, 0.5, 0.3, 0.1),
    "rerank_n": (10, 20),
}
GRID: tuple[Mapping[str, Any], ...] = tuple(
    settings
    for values in itertools.product(*AXES.values())
    if (settings := dict(zip(AXES, values, strict=True)))["factsheet_all"] <= settings["factsheet_first"]
)


@dataclass(frozen=True)
class GridQuestion:
    id: str
    category: str
    question: str
    gold: tuple[str, ...]  # case-folded values and labels; empty when the gold is not measured
    anchor: str | None  # the unit id of the anchor's fact sheet


def read_questions(path: Path, document_projects: Mapping[str, str]) -> list[GridQuestion]:
    """The (a) to (d) questions of a questions file, with their gold strings and anchors."""
    out = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            category, gold, slots = row["category"], row["gold"], row.get("slots", {})
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            msg = f"{path.name}:{number}: not a question with a category and a gold ({exc})"
            raise RetrievalError(msg) from exc
        if row.get("split", "dev") != "dev":
            msg = f"{path.name}:{number}: the grid reads dev questions only (D-033), not {row['split']!r}"
            raise RetrievalError(msg)
        if category not in CATEGORIES:
            continue
        strings: list[str] = []
        if gold.get("datatype") not in NOT_MEASURED:
            strings = [str(v) for v in gold.get("values", [])]
            strings += [str(label) for labels in (gold.get("labels") or {}).values() for label in labels]
        project = slots.get("project") or document_projects.get(slots.get("document", ""))
        out.append(
            GridQuestion(
                id=row["id"],
                category=category,
                question=row["question"],
                gold=tuple(dict.fromkeys(s.casefold() for s in strings if len(s) >= MIN_CHARS)),
                anchor=f"factsheet:{project}" if project else None,
            )
        )
    return out


def memo_rerank(rerank: models.Rerank) -> models.Rerank:
    """The reranker, scoring each (query, passage) pair once across the grid (its score does not change)."""
    seen: dict[tuple[str, str], float] = {}

    def scored(query: str, passages: Sequence[str]) -> list[float]:
        new = list(dict.fromkeys(p for p in passages if (query, p) not in seen))
        if new:
            seen.update(((query, p), float(s)) for p, s in zip(new, rerank(query, new), strict=True))
        return [seen[(query, p)] for p in passages]

    return scored


def measure(
    retriever: Retriever,
    questions: Iterable[GridQuestion],
    show: Callable[[Retriever, Sequence[str]], tuple[Sequence[str], str]],
) -> dict[str, Any]:
    """The two measures for one config. ``show`` gives the shown unit ids and text for the kept ids."""
    gold = dict.fromkeys(CATEGORIES, 0)
    measured = dict.fromkeys(CATEGORIES, 0)
    anchors = anchored = 0
    for q in questions:
        kept = [retriever.corpus.units[p].id for p in retriever.stages(q.question)["reranked"].positions]
        ids, text = show(retriever, kept)
        if q.gold:
            measured[q.category] += 1
            folded = text.casefold()
            gold[q.category] += any(s in folded for s in q.gold)
        if q.anchor is not None and q.anchor in retriever.corpus.positions:
            anchors += 1
            anchored += q.anchor in ids
    return {
        "gold_shown": sum(gold.values()),
        "gold_measured": sum(measured.values()),
        "gold_shown_by_category": {c: [gold[c], measured[c]] for c in CATEGORIES},
        "anchor_shown": anchored,
        "anchors": anchors,
    }


def choose(rows: Sequence[Mapping[str, Any]]) -> int:
    """The index of the chosen row: the most gold shown, then the most anchors shown, then the first."""
    if not rows:
        msg = "an empty grid has nothing to choose"
        raise RetrievalError(msg)
    return min(range(len(rows)), key=lambda i: (-rows[i]["gold_shown"], -rows[i]["anchor_shown"], i))


def run(
    retriever: Retriever,
    questions: Sequence[GridQuestion],
    show: Callable[[Retriever, Sequence[str]], tuple[Sequence[str], str]],
    grid: Sequence[Mapping[str, Any]] = GRID,
    say: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Every config of the grid, measured, and the one the rule chooses; ``retriever`` holds the base."""
    base = retriever.config
    rows = []
    for settings in grid:
        config = replace(base, **settings)
        row = {
            "settings": dict(settings),
            "config_sha256": config.sha256,
            **measure(retriever.with_config(config), questions, show),
        }
        rows.append(row)
        say(
            f"{json.dumps(dict(settings), sort_keys=True)}: gold shown {row['gold_shown']} of"
            f" {row['gold_measured']}, anchor shown {row['anchor_shown']} of {row['anchors']}"
        )
    chosen = choose(rows)
    return {
        "format": FORMAT,
        "base_config": base.as_dict(),
        "questions": [q.id for q in questions],
        "questions_sha256": sha256_text(canonical([[q.id, q.question] for q in questions])),
        "rows": rows,
        "chosen": chosen,
        "chosen_settings": rows[chosen]["settings"],
        "chosen_config": replace(base, **rows[chosen]["settings"]).as_dict(),
    }
