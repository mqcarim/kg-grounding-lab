"""The ``dev-freeze`` record (D-033 step 6, D-034): what each arm ran with in its final dev run, and a check
that the code still gives it.

``eval/dev-freeze.json`` names, for each arm, its final dev run and the values of that run's manifest that a
test run must share: the arm's configuration hash, the prompt templates' hashes, the answer schema's hash,
the screen, the corpus manifest, the model and the options (``runner.FROZEN_SETTINGS`` less the repeat
count, which the test sets to 1). ``kglab eval freeze --write`` writes it, and refuses unless each final run
finished, ran from a clean tree, and the code as it is now gives the same values. ``kglab eval freeze`` (no
flag) names every value the code no longer gives, and exits 1 if there is one. Nothing changes after
``dev-freeze`` unless marked post hoc (EVAL_DESIGN section 1): the check makes a change visible, it does not
forbid one.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from kglab import paths
from kglab.eval import EvalError, arms, prompts
from kglab.eval.screen import Screen

FREEZE_FILE = paths.REPO / "eval" / "dev-freeze.json"
FORMAT = "dev-freeze-1"
#: Each arm's final dev configuration: its last run kept by EVAL_DESIGN section 1's rules (D-033, D-034).
FINAL_RUNS = {
    "closed_book": "dev-tune-closed-book-qwen3-8b-06",
    "kg_sparql": "dev-tune-kg-sparql-qwen3-8b-07",
    "vector": "dev-tune-vector-qwen3-8b-07",
    "hybrid_ppr": "dev-tune-hybrid-ppr-qwen3-8b-07",
}
#: How a retrieval setting added in tuning enters the arm's hash (``RetrievalConfig.sha256``).
RETRIEVAL_HASH_RULE = (
    "a retrieval setting added in dev tuning (retrieval.config.ADDED_IN_TUNING) is hashed only when"
    " it is not 0, so the as-built config keeps the hash its committed run files record"
)
CODE_FIELDS = (
    "arm_config_sha256",
    "prompt_templates",
    "answer_schema_sha256",
    "screen",
    "corpus_manifest_sha",
)


def from_code(arm: arms.Arm, screen: Screen) -> dict[str, Any]:
    """The values the code as it is gives an arm."""
    return {
        "arm_config_sha256": arms.config_sha(arm),
        "prompt_templates": dict(arm.template_shas()),
        "answer_schema_sha256": prompts.SCHEMA_SHA,
        "screen": screen.settings,
        "corpus_manifest_sha": arm.corpus_manifest_sha,
    }


def from_manifest(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """The same values, with the model and the options, as a run's manifest records them."""
    return {
        "arm_config_sha256": manifest["arm"]["config_sha256"],
        "prompt_templates": manifest["prompt_templates"],
        "answer_schema_sha256": manifest["answer_schema_sha256"],
        "screen": manifest["screen"],
        "corpus_manifest_sha": manifest.get("corpus_manifest_sha"),
        "model": manifest["model"],
        "options": manifest["options"],
    }


def _differing(frozen: Mapping[str, Any], now: Mapping[str, Any], fields: tuple[str, ...]) -> list[str]:
    return [f for f in fields if frozen.get(f) != now.get(f)]


def record(
    runs_root: Path,
    final_runs: Mapping[str, str],
    *,
    get_arm: Callable[[str], arms.Arm] = arms.get,
    screen: Screen | None = None,
) -> dict[str, Any]:
    """The body of ``eval/dev-freeze.json``. :class:`EvalError` names every final run that did not finish,
    ran from a tree with changes, or whose values the code no longer gives, and a model or options that
    differ between the final runs."""
    screen = screen or Screen.load()
    entries: dict[str, Any] = {}
    problems: list[str] = []
    for name, run_id in final_runs.items():
        path = runs_root / run_id / "manifest.json"
        if not path.is_file():
            problems.append(f"{name}: {run_id} has no manifest")
            continue
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("status") != "complete":
            problems.append(f"{name}: {run_id} is {manifest.get('status')}, not complete")
        if manifest["git"]["dirty"]:
            problems.append(f"{name}: {run_id} ran from a tree with changes")
        ran = from_manifest(manifest)
        if diff := _differing(ran, from_code(get_arm(name), screen), CODE_FIELDS):
            problems.append(f"{name}: the code no longer gives {run_id}'s {', '.join(diff)}")
        entries[name] = {
            "run": run_id,
            "commit": manifest["git"]["commit"],
            "server_version": manifest.get("server_version"),
            **ran,
        }
    shared = {json.dumps([e["model"], e["options"]], sort_keys=True) for e in entries.values()}
    if len(shared) > 1:
        problems.append("the final runs differ in their model or options")
    if problems:
        raise EvalError("; ".join(problems))
    return {
        "format": FORMAT,
        "retrieval_hash_rule": RETRIEVAL_HASH_RULE,
        "arms": dict(sorted(entries.items())),
    }


def check(
    frozen: Mapping[str, Any],
    *,
    get_arm: Callable[[str], arms.Arm] = arms.get,
    screen: Screen | None = None,
) -> list[str]:
    """Every value of ``frozen`` (a ``dev-freeze.json`` body) the code no longer gives, one line an arm."""
    screen = screen or Screen.load()
    out = []
    for name, entry in frozen["arms"].items():
        if diff := _differing(entry, from_code(get_arm(name), screen), CODE_FIELDS):
            out.append(f"{name}: {', '.join(diff)} differ from dev-freeze ({entry['run']})")
    return out


def dumps(body: Mapping[str, Any]) -> str:
    """The file's text: sorted keys, two-space indent, one newline at the end."""
    return json.dumps(body, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def load(path: Path = FREEZE_FILE) -> dict[str, Any]:
    """The committed record; :class:`EvalError` if there is none or it is of another format."""
    if not path.is_file():
        raise EvalError(f"no {path.name}: `kglab eval freeze --write` writes it from the final runs")
    body: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if body.get("format") != FORMAT:
        raise EvalError(f"{path.name} is of format {body.get('format')!r}, not {FORMAT}")
    return body
