"""The ``dev-freeze`` record (D-033 step 6, D-034): what each arm ran with in its final dev run, and a check
that the code still gives it.

``eval/dev-freeze.json`` holds, for each arm, its final dev run, the run's commit and server version, and the
values of its manifest that a test run must share: the arm's configuration hash, the prompt templates'
hashes, the answer schema's hash, the screen, the corpus manifest, the model and the options
(``runner.FROZEN_SETTINGS``), with the settings hash a test run at one repeat will record
(``test_frozen_sha256``). Beside them: the test's repeat count and each call's parameters at that count
(thinking off among them), and the SHA-256 of every source file on the arms' path (:data:`SOURCES`), so that
a change in code that no arm's configuration names is seen too. The corpus and the graph enter through the
corpus manifest's hash, which is a hash of their content.

``kglab eval freeze --write`` writes it, and refuses unless each final run finished, ran from a clean tree on
dev, on the whole questions file, and the code as it is now gives the same values; the final runs must share
one questions file, repeat count, model, options and server version. ``kglab eval freeze`` (no flag) names
every recorded value the code no longer gives (a source file changed or gone, an arm's value, the model's pin,
the options' defaults, the call parameters, an arm or a final run missing or different), and exits 1 if there
is one. A file added after the freeze is not named. Nothing changes after ``dev-freeze`` unless marked post
hoc (EVAL_DESIGN section 1): the check makes a change visible, it does not forbid one.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from kglab import paths
from kglab.eval import EvalError, arms, models, prompts, runner
from kglab.eval.ollama import ChatOptions
from kglab.eval.screen import Screen

FREEZE_FILE = paths.REPO / "eval" / "dev-freeze.json"
FORMAT = "dev-freeze-1"
TEST_REPEAT = 1  # D-034: the test runs once a question; repeats are replays
#: Each arm's final dev configuration: its last run kept by EVAL_DESIGN section 1's rules (D-033, D-034).
FINAL_RUNS = {
    "closed_book": "dev-tune-closed-book-qwen3-8b-06",
    "kg_sparql": "dev-tune-kg-sparql-qwen3-8b-07",
    "vector": "dev-tune-vector-qwen3-8b-07",
    "hybrid_ppr": "dev-tune-hybrid-ppr-qwen3-8b-07",
}
#: The source files on the arms' path, relative to the repository: the harness, the arms, retrieval, the
#: modules they call for each question (the screen's overlap rule and its chunker, the result cells' format,
#: the store, the graph's names, the paths, the embedding model's pin), the question builder, the prompts,
#: every question template and the model pins. The modules that build the corpus and the graph are left to
#: the corpus manifest's content hash, and this module too: it checks the freeze and is on no arm's path.
SOURCES = (
    "src/kglab/eval/*.py",
    "src/kglab/retrieval/*.py",
    "src/kglab/overlap.py",
    "src/kglab/chunks.py",
    "src/kglab/feasibility/answers.py",
    "src/kglab/store.py",
    "src/kglab/namespaces.py",
    "src/kglab/paths.py",
    "src/kglab/enrich.py",
    "src/kglab/questions.py",
    "eval/prompts/*",
    "eval/templates/**/*",
    "eval/models.json",
)
NOT_HASHED = ("src/kglab/eval/freeze.py",)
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
    """The same values, with the model, the options and the test's settings hash, as a run's manifest
    records them."""
    return {
        "arm_config_sha256": manifest["arm"]["config_sha256"],
        "prompt_templates": manifest["prompt_templates"],
        "answer_schema_sha256": manifest["answer_schema_sha256"],
        "screen": manifest["screen"],
        "corpus_manifest_sha": manifest.get("corpus_manifest_sha"),
        "model": manifest["model"],
        "options": manifest["options"],
        "test_frozen_sha256": runner.frozen_sha256({**manifest, "repeat": TEST_REPEAT}),
    }


def call_params(options: Mapping[str, Any]) -> dict[str, Any]:
    """Each answer call's parameters at the test's repeat count (``runner.params``): the options, thinking
    off, the answer schema's hash."""
    chat = ChatOptions(seed=options["seed"], num_ctx=options["num_ctx"], num_predict=options["num_predict"])
    return runner.params(chat, TEST_REPEAT)


def source_hashes(root: Path = paths.REPO, patterns: Iterable[str] = SOURCES) -> dict[str, str]:
    """The SHA-256 of each source file, by its path from ``root``; line endings read as LF, so that a
    checkout's own line endings change nothing."""
    out: dict[str, str] = {}
    for pattern in patterns:
        for path in sorted(root.glob(pattern)):
            name = path.relative_to(root).as_posix()
            if path.is_file() and name not in NOT_HASHED:
                out[name] = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return out


def _differing(frozen: Mapping[str, Any], now: Mapping[str, Any], fields: tuple[str, ...]) -> list[str]:
    return [f for f in fields if frozen.get(f) != now.get(f)]


def _shared(manifests: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """The problems of final runs that do not share one questions file, repeat count, model, options and
    server version."""
    keys: dict[str, Callable[[Mapping[str, Any]], Any]] = {
        "questions file": lambda m: m["questions"]["sha256"],
        "repeat count": lambda m: m["repeat"],
        "model or options": lambda m: [m["model"], m["options"]],
        "server version": lambda m: m.get("server_version"),
    }
    return [
        f"the final runs differ in their {what}"
        for what, get in keys.items()
        if len({json.dumps(get(m), sort_keys=True) for m in manifests.values()}) > 1
    ]


def record(
    runs_root: Path,
    final_runs: Mapping[str, str],
    *,
    get_arm: Callable[[str], arms.Arm] = arms.get,
    screen: Screen | None = None,
    root: Path = paths.REPO,
) -> dict[str, Any]:
    """The body of ``eval/dev-freeze.json``. :class:`EvalError` names every final run that did not finish,
    ran from a tree with changes, ran on another split or part of the questions file, or whose values the
    code no longer gives, and what the final runs do not share."""
    screen = screen or Screen.load()
    entries: dict[str, Any] = {}
    manifests: dict[str, dict[str, Any]] = {}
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
        if manifest.get("split") != "dev" or manifest.get("limit") is not None:
            problems.append(f"{name}: {run_id} is not a run of the whole dev file")
        ran = from_manifest(manifest)
        if diff := _differing(ran, from_code(get_arm(name), screen), CODE_FIELDS):
            problems.append(f"{name}: the code no longer gives {run_id}'s {', '.join(diff)}")
        manifests[name] = manifest
        entries[name] = {
            "run": run_id,
            "commit": manifest["git"]["commit"],
            "server_version": manifest.get("server_version"),
            **ran,
        }
    problems += _shared(manifests)
    if problems:
        raise EvalError("; ".join(problems))
    options = next(iter(entries.values()))["options"] if entries else {}
    return {
        "format": FORMAT,
        "retrieval_hash_rule": RETRIEVAL_HASH_RULE,
        "test": {"repeat": TEST_REPEAT, "call_params": call_params(options) if options else {}},
        "sources": source_hashes(root),
        "arms": dict(sorted(entries.items())),
    }


def check(  # noqa: PLR0913 - keyword-only; tests replace the code's side
    frozen: Mapping[str, Any],
    *,
    get_arm: Callable[[str], arms.Arm] = arms.get,
    screen: Screen | None = None,
    pins: models.Pins | None = None,
    options: Mapping[str, Any] | None = None,
    root: Path = paths.REPO,
    final_runs: Mapping[str, str] = FINAL_RUNS,
) -> list[str]:
    """Every value of ``frozen`` (a ``dev-freeze.json`` body) the code no longer gives, one line each.
    ``options`` are the run command's defaults; without them the options are not compared."""
    screen = screen or Screen.load()
    pins = pins or models.load()
    out = []
    now = source_hashes(root, SOURCES)
    for name, sha in sorted(frozen["sources"].items()):
        if name not in now:
            out.append(f"{name}: gone since dev-freeze")
        elif now[name] != sha:
            out.append(f"{name}: changed since dev-freeze")
    if sorted(frozen["arms"]) != sorted(arms.ARMS):
        out.append(f"the record's arms {sorted(frozen['arms'])} are not {sorted(arms.ARMS)}")
    for name, entry in frozen["arms"].items():
        if final_runs.get(name) != entry["run"]:
            out.append(f"{name}: the record's run {entry['run']} is not the final run {final_runs.get(name)}")
        if diff := _differing(entry, from_code(get_arm(name), screen), CODE_FIELDS):
            out.append(f"{name}: {', '.join(diff)} differ from dev-freeze ({entry['run']})")
        model = entry["model"]
        if pins.get(model["name"]).digest != model["digest"]:
            out.append(f"{name}: eval/models.json no longer pins {model['name']} at the recorded digest")
        if options is not None and dict(options) != entry["options"]:
            out.append(f"{name}: the run command's default options differ from dev-freeze")
        if call_params(entry["options"]) != frozen["test"]["call_params"]:
            out.append(f"{name}: a call's parameters differ from dev-freeze")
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
