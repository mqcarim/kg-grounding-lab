"""The sealed test split (D-033 step 8, ruled in ``docs/reviews/2026-12-24-step8/ruling.md``).

The test questions are materialised after ``dev-freeze`` into a git-ignored folder,
``data/questions/v1/sealed/``, and the maintainer sees only counts and hashes; what is committed is
``data/questions/v1/test-manifest.json``.
The folder holds layers, each hashed into the manifest when it lands:

- ``salt``: 32 random bytes in hex, drawn once and never again; published with the files after the run.
- ``test-canonical.jsonl``: the census's 264 test rows, as dev's (gold included), each with ``surfaces``, the
  printed surface of every slot (a row's ``slots`` hold ids, not what the question prints). Reproducible:
  ``--check`` reruns the census and compares.
- ``paraphrase-input-<n>.jsonl``: what the drafting session of draft ``n`` reads: an opaque key, the question
  and its surfaces, in key order; no id, category, template, gold or tags.
- ``drafts-<n>.jsonl`` (the drafter's output: key, paraphrase) and ``verdicts-<n>.jsonl`` (the verifier's:
  key, verdict, reason), taken into ``paraphrases.jsonl`` and ``paraphrase-verdicts.jsonl`` by
  :func:`take_drafts` and :func:`take_verdicts`, each paraphrase with the SHA-256 of the question it was
  written for and the reason codes of the deterministic checks (:func:`checks`).
- ``test-questions.jsonl`` (the runner's six fields, ``base_id`` and ``variant``) and ``test-gold.jsonl``
  (``id``, ``base_id``, ``variant``, ``gold``, ``tags``, ``slots``; on a flagged paraphrase also
  ``unverified`` and ``verifier_reason``): built by :func:`build` from the canonical layer and one chosen
  paraphrase per base question: 528 rows or nothing.

A paraphrase is chosen by :func:`choose` (EVAL_DESIGN section 2, D-035): the first draft that passes every
deterministic check and the verifier; once all three drafts are written, else the last draft that passes the
deterministic checks, flagged ``unverified`` with the verifier's reason code; else none, and the build
refuses. A draft that fails a deterministic check is never used.

This module edits nothing the ``dev-freeze`` record hashes: it calls :mod:`kglab.questions` and
:mod:`kglab.eval.score` as they are. On the test split no error message is printed (it may hold an
instance): the exception's class is printed and its text written to ``errors.log`` in the sealed folder.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import shutil
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kglab import paths
from kglab.eval import canonical
from kglab.eval.runner import QUESTION_FIELDS

QUESTIONS_DIR = paths.REPO / "data" / "questions" / "v1"
SEALED_DIR = QUESTIONS_DIR / "sealed"
REHEARSAL_DIR = QUESTIONS_DIR / "rehearsal"
SALT = "salt"
PARAPHRASES = "paraphrases.jsonl"
VERDICTS = "paraphrase-verdicts.jsonl"
ERRORS = "errors.log"
E_STATE = "e-state.txt"  # D-035: written only by `kglab seal close-e --default`
VERIFIER_REASONS = (  # eval/drafting/paraphrase-verify.md
    "meaning",
    "answer-changed",
    "presupposition",
    "added-information",
    "removed-information",
    "ungrammatical",
    "other",
)
DRAFTING_DIR = paths.REPO / "eval" / "drafting"
PROMPTS = ("paraphrase-draft.md", "paraphrase-redraft.md", "paraphrase-minimal.md", "paraphrase-verify.md")
MAX_DRAFTS = 3
MAX_UNVERIFIED = 10  # the ruling: more than 10 of 264 flagged stops step 8 for a council
OWNER_SEED = "kg-grounding owner paraphrase check, D-033 step 8"
OWNER_N = 40
OWNER_RULE = "the n base ids with the lowest SHA-256(seed, id), over the final base questions"
PARAPHRASE_SUFFIX = "~p"
DISCLOSURE = (
    "AI-drafted, Claude family, the maintainer's family; drafter and verifier were subagents launched by the"
    " maintainer's session, each on another model than the maintainer's, with a committed prompt"
)
#: Names of the lab and its corpus a paraphrase must not add (EVAL_DESIGN section 2), lower case.
LAB_NAMES = (
    "kg-grounding",
    "kg grounding",
    "kglab",
    "grounding lab",
    "knowledge graph",
    "the lab",
    "corpus",
    "dataset",
    "sparql",
    "fact sheet",
)
#: Hedges that cancel a presupposition ("an (f) presupposition kept"), lower case; checked on every item.
HEDGES = (
    "if any",
    "if there is",
    "if there are",
    "if it has",
    "if one exists",
    "if applicable",
    "if available",
    "if ever",
    "whether",
    "assuming",
    "supposedly",
    "allegedly",
    "is there",
    "are there",
    "does it have",
)
CHECK_CODES = ("empty", "unchanged", "surface-missing", "gold-added", "lab-name", "hedge")


class SealError(ValueError):
    """A layer, a draft or a build that does not hold."""


@dataclass(frozen=True)
class Layout:
    """Where a split's layers live: test in the git-ignored sealed folder, with its manifest and drafting log
    committed beside it; dev, the pipeline's rehearsal, all in a committed folder (never run through an
    arm)."""

    split: str
    folder: Path
    manifest: Path
    log: Path

    @property
    def canonical(self) -> Path:
        return self.folder / f"{self.split}-canonical.jsonl"

    @property
    def questions(self) -> Path:
        return self.folder / f"{self.split}-questions.jsonl"

    @property
    def gold(self) -> Path:
        return self.folder / f"{self.split}-gold.jsonl"

    @property
    def paraphrases(self) -> Path:
        return self.folder / PARAPHRASES

    @property
    def verdicts(self) -> Path:
        return self.folder / VERDICTS

    def input(self, draft: int) -> Path:
        return self.folder / f"paraphrase-input-{draft}.jsonl"


def layout(split: str, root: Path | None = None) -> Layout:
    root = QUESTIONS_DIR if root is None else root  # read at call time, so a test can point it elsewhere
    if split == "test":
        return Layout("test", root / "sealed", root / "test-manifest.json", root / "test-drafting-log.jsonl")
    if split == "dev":
        folder = root / "rehearsal"
        return Layout("dev", folder, folder / "rehearsal-manifest.json", folder / "drafting-log.jsonl")
    raise SealError(f"no split {split!r}")


# --- small helpers -----------------------------------------------------------------------------------


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(rows: Iterable[Mapping[str, Any]]) -> str:
    return "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def norm(text: str) -> str:
    """Case-folded, punctuation as space, single spaces: for "unchanged" and the name and hedge lists."""
    return " ".join(re.sub(r"[^\w\s-]", " ", text.casefold()).split())


_GROUPED = re.compile(r"(?<=\d)[,\u202f\u00a0](?=\d{3}(?!\d))")


def _found(haystack: str, needle: str) -> bool:
    n = norm(needle)
    return bool(n) and re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", norm(haystack)) is not None


def contains(haystack: str, needle: str) -> bool:
    """``needle`` in ``haystack`` on word boundaries, case folded, as written or with a number's group
    separators ("1,234") dropped on both sides: either form found counts, so no form is missed."""
    return _found(haystack, needle) or _found(_GROUPED.sub("", haystack), _GROUPED.sub("", needle))


def key_of(salt: str, item_id: str) -> str:
    """An item's opaque key: no id, category or template can be read from it. Sixteen decimal digits, not
    hex: a hex string under a field named ``key`` reads to gitleaks as a secret about one time in thirty, and
    the rehearsal's files are committed."""
    return f"{int(sha256_text(f'{salt}\0{item_id}'), 16) % 10**16:016d}"


def read_salt(folder: Path, *, draw: bool = False) -> str:
    path = folder / SALT
    if path.is_file():
        return path.read_text(encoding="utf-8").strip()
    if not draw:
        raise SealError(f"no {SALT} in the folder: materialise first")
    salt = secrets.token_hex(32)
    write_text(path, salt + "\n")
    return salt


# --- the canonical layer -------------------------------------------------------------------------------


def surfaces_of(template: Any, slots: Mapping[str, str], surfaces: Any) -> dict[str, str]:
    """Each slot's printed surface, as the question prints it (``faudit.question``'s reading)."""
    out: dict[str, str] = {}
    for s in template.slots:
        value = surfaces.printed(s.type, s.surface, slots[s.name])
        if value is None:
            raise SealError(f"{template.id}: a slot has no single printed surface")
        out[s.name] = value
    return out


def canonical_rows(split: str) -> list[dict[str, Any]]:
    """The split's rows from the frozen census (about 11 minutes), as ``kglab questions`` writes dev's, with
    ``surfaces``. Refused, by :func:`kglab.questions.census`, unless the census writes its committed files."""
    from kglab import questions  # noqa: PLC0415 - loads the census machinery

    pool = questions.load_pool()
    found, loaded = questions.census(pool)
    selected = questions.select(found, pool, loaded.world)[split]
    by_id = {t.id: t for t in pool}
    rows = []
    for c in questions.CATEGORIES:
        for p in selected.by_category.get(c, ()):
            row = questions.row(p, by_id, loaded.context)
            row["surfaces"] = surfaces_of(by_id[p.outcome.template], row["slots"], loaded.context.surfaces)
            rows.append(row)
    return rows


def drafting_input(rows: Sequence[Mapping[str, Any]], salt: str, keys: Iterable[str] | None = None) -> str:
    """The drafting session's input: key, question and surfaces, in key order; only ``keys`` if given."""
    wanted = set(keys) if keys is not None else None
    items = [
        {"key": key_of(salt, r["id"]), "question": r["question"], "surfaces": sorted(r["surfaces"].values())}
        for r in rows
    ]
    return jsonl(sorted((i for i in items if wanted is None or i["key"] in wanted), key=lambda i: i["key"]))


# --- the deterministic checks --------------------------------------------------------------------------


def gold_strings(gold: Mapping[str, Any]) -> list[str]:
    """Every value and label of a gold answer, as strings."""
    out = [str(v) for v in gold.get("values", ())]
    for labels in (gold.get("labels") or {}).values():
        out += [str(x) for x in labels]
    if "value" in gold:
        out.append(str(gold["value"]))
    return [s for s in out if s.strip()]


def checks(row: Mapping[str, Any], paraphrase: str) -> list[str]:
    """The reason codes a paraphrase fails (:data:`CHECK_CODES`); none means it passes."""
    question = row["question"]
    found = []
    if not paraphrase.strip():
        return ["empty"]
    if norm(paraphrase) == norm(question):
        found.append("unchanged")
    if any(s not in paraphrase for s in row["surfaces"].values()):
        found.append("surface-missing")
    golds = gold_strings(row.get("gold") or {})
    if any(contains(paraphrase, g) and not contains(question, g) for g in golds):
        found.append("gold-added")
    if any(contains(paraphrase, n) and not contains(question, n) for n in LAB_NAMES):
        found.append("lab-name")
    if any(contains(paraphrase, h) and not contains(question, h) for h in HEDGES):
        found.append("hedge")
    return found


def lexical_summary(rows: Sequence[Mapping[str, Any]], questions_text: str) -> dict[str, Any]:
    """The distribution of :func:`lexical_change` over the final paraphrases, with the count that reuse only
    the question's words (change 0) and below 0.10: descriptive, a weak paraphrase shrinks H-S5's drop."""
    q = {r["id"]: r["question"] for r in rows}
    finals = (json.loads(x) for x in questions_text.splitlines() if x.strip())
    change = sorted(
        lexical_change(q[f["base_id"]], f["question"]) for f in finals if f["variant"] == "paraphrase"
    )
    if not change:
        return {}
    return {
        "min": change[0],
        "median": change[len(change) // 2],
        "max": change[-1],
        "zero": sum(c == 0 for c in change),
        "below_0_10": sum(c < 0.1 for c in change),
    }


def lexical_change(question: str, paraphrase: str) -> float:
    """The share of the paraphrase's words not in the question (reported as a distribution, not a gate)."""
    q, p = set(norm(question).split()), norm(paraphrase).split()
    return round(sum(w not in q for w in p) / len(p), 3) if p else 0.0


# --- taking drafts and verdicts ------------------------------------------------------------------------


def by_key(rows: Sequence[Mapping[str, Any]], salt: str) -> dict[str, Mapping[str, Any]]:
    out = {key_of(salt, r["id"]): r for r in rows}
    if len(out) != len(rows):
        raise SealError("two base questions share a key: draw a new salt")
    return out


def take_drafts(lay: Layout, drafts: Path, draft: int) -> Counter[str]:
    """Append a drafting session's output to the paraphrase layer, each row with its base id, the hash of
    the question it was written for and its check codes. Refused: an unknown or repeated key, a key that does
    not need this draft (:func:`choose`: a later draft only after the earlier one failed), a draft number out
    of range."""
    if not 1 <= draft <= MAX_DRAFTS:
        raise SealError(f"draft {draft} is not 1 to {MAX_DRAFTS}")
    salt = read_salt(lay.folder)
    base_rows = read_jsonl(lay.canonical)
    rows = by_key(base_rows, salt)
    layer = read_jsonl(lay.paraphrases) if lay.paraphrases.is_file() else []
    verdicts = read_jsonl(lay.verdicts) if lay.verdicts.is_file() else []
    needs = choose(base_rows, layer, verdicts)[1]
    new, seen, counts = [], set(), Counter[str]()
    for d in read_jsonl(drafts):
        k, text = d.get("key"), d.get("paraphrase")
        if k not in rows or not isinstance(text, str) or k in seen:
            raise SealError(f"{drafts.name}: a row with an unknown or repeated key")
        if needs.get(rows[k]["id"]) != f"draft {draft}":
            raise SealError(f"{drafts.name}: a row whose base question does not need draft {draft}")
        seen.add(k)
        base = rows[k]
        codes = checks(base, text)
        counts.update(codes or ["pass"])
        new.append(
            {
                "key": k,
                "base_id": base["id"],
                "question_sha256": sha256_text(base["question"]),
                "draft": draft,
                "paraphrase": text,
                "checks": codes,
            }
        )
    write_text(lay.paraphrases, jsonl([*layer, *new]))
    counts["rows"] = len(new)
    return counts


def take_verdicts(lay: Layout, verdicts: Path, draft: int) -> Counter[str]:
    """Append a verifying session's verdicts on draft ``draft``: each key must hold a paraphrase of that draft
    that passed the deterministic checks, once."""
    layer = {(r["key"], r["draft"]): r for r in read_jsonl(lay.paraphrases)}
    old = read_jsonl(lay.verdicts) if lay.verdicts.is_file() else []
    done = {(r["key"], r["draft"]) for r in old}
    new, counts = [], Counter[str]()
    for v in read_jsonl(verdicts):
        k, verdict = v.get("key"), v.get("verdict")
        p = layer.get((k, draft))
        if p is None or p["checks"] or verdict not in ("pass", "fail") or (k, draft) in done:
            raise SealError(f"{verdicts.name}: a verdict on no checked draft {draft}, or given twice")
        done.add((k, draft))
        reason = str(v.get("reason") or "")
        if (verdict == "pass" and reason) or (verdict == "fail" and reason not in VERIFIER_REASONS):
            raise SealError(f"{verdicts.name}: a reason that is not one of the prompt's codes")
        new.append({"key": k, "draft": draft, "verdict": verdict, "reason": reason})
        counts[verdict] += 1
    write_text(lay.verdicts, jsonl([*old, *new]))
    return counts


# --- choosing and building -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Chosen:
    paraphrase: str
    draft: int
    unverified: bool
    reason: str = ""  # the verifier's reason code, for a flagged draft
    owner: bool = False  # the owner's wording, after a "different" verdict (D-035)


def choose(
    rows: Sequence[Mapping[str, Any]],
    layer: Sequence[Mapping[str, Any]],
    verdicts: Sequence[Mapping[str, Any]],
) -> tuple[dict[str, Chosen], dict[str, str]]:
    """Per base id, the chosen paraphrase, and per base id without one, what it needs next ("draft <n>",
    "verdict <n>" or "stop"). Only drafts written for the base's current question count."""
    verdict = {(v["key"], v["draft"]): v["verdict"] for v in verdicts}
    reason = {(v["key"], v["draft"]): str(v.get("reason") or "") for v in verdicts}
    current = {r["id"]: sha256_text(r["question"]) for r in rows}
    drafts: dict[str, list[Mapping[str, Any]]] = {}
    for p in layer:
        if current.get(p["base_id"]) == p["question_sha256"]:
            drafts.setdefault(p["base_id"], []).append(p)
    chosen: dict[str, Chosen] = {}
    needs: dict[str, str] = {}
    for r in rows:
        ds = sorted(drafts.get(r["id"], ()), key=lambda p: p["draft"])
        passed = [p for p in ds if not p["checks"]]
        pick = next((p for p in passed if verdict.get((p["key"], p["draft"])) == "pass"), None)
        if pick is not None:
            chosen[r["id"]] = Chosen(pick["paraphrase"], pick["draft"], unverified=False)
            continue
        if waiting := [p for p in passed if (p["key"], p["draft"]) not in verdict]:
            needs[r["id"]] = f"verdict {waiting[0]['draft']}"
            continue
        last = ds[-1]["draft"] if ds else 0
        if last < MAX_DRAFTS:
            needs[r["id"]] = f"draft {last + 1}"
        elif passed:  # D-035: the last draft that passes the deterministic checks, flagged
            p = passed[-1]
            chosen[r["id"]] = Chosen(p["paraphrase"], p["draft"], True, reason[(p["key"], p["draft"])])
        else:
            needs[r["id"]] = "stop"
    return chosen, needs


def final_pair(rows: Sequence[Mapping[str, Any]], chosen: Mapping[str, Chosen]) -> tuple[str, str]:
    """``test-questions.jsonl`` and ``test-gold.jsonl``: each base, then its paraphrase. Refused unless every
    base has a paraphrase."""
    if missing := [r["id"] for r in rows if r["id"] not in chosen]:
        raise SealError(f"{len(missing)} of {len(rows)} base questions have no chosen paraphrase")
    questions, gold = [], []
    for r in rows:
        for variant, item_id, text in (
            ("canonical", r["id"], r["question"]),
            ("paraphrase", r["id"] + PARAPHRASE_SUFFIX, chosen[r["id"]].paraphrase),
        ):
            q = {f: r[f] for f in QUESTION_FIELDS if f not in ("id", "question")}
            questions.append(q | {"id": item_id, "question": text, "base_id": r["id"], "variant": variant})
            g = {"id": item_id, "base_id": r["id"], "variant": variant}
            gold.append(g | {"gold": r["gold"], "tags": r["tags"], "slots": r["slots"]})
            if variant == "paraphrase" and chosen[r["id"]].unverified:
                gold[-1] |= {"unverified": True, "verifier_reason": chosen[r["id"]].reason}
            if variant == "paraphrase" and chosen[r["id"]].owner:
                gold[-1]["owner_written"] = True
    return jsonl(questions), jsonl(gold)


def salted(salt: str, questions_text: str, gold_text: str) -> list[str]:
    """The salted per-item hash list: SHA-256(salt, id, question row, gold row), sorted, without ids."""
    gold = {g["id"]: g for g in (json.loads(x) for x in gold_text.splitlines() if x.strip())}
    out = []
    for line in questions_text.splitlines():
        if line.strip():
            q = json.loads(line)
            body = f"{salt}\0{q['id']}\0{canonical(q)}\0{canonical(gold[q['id']])}"
            out.append(sha256_text(body))
    return sorted(out)


def owner_draw(base_ids: Iterable[str], n: int = OWNER_N, seed: str = OWNER_SEED) -> list[str]:
    """The owner's check: the ``n`` base ids with the lowest SHA-256(seed, id), committed before any test
    paraphrase existed."""
    return sorted(base_ids, key=lambda i: sha256_text(f"{seed}\0{i}"))[:n]


OWNER_PACK = "owner-paraphrase-check.md"
OWNER_VERDICTS = "owner-paraphrase-verdicts.jsonl"
OWNER_LIMIT = 4  # EVAL_DESIGN section 9: more than 4 of 40 rejected heads every paraphrase result
_VERDICT_LINE = "Verdict (same / different):"
_KEY_LINE = re.compile(r"^## (\d+)\. key (\d{16})$")


def owner_pack(lay: Layout) -> str:
    """The owner's paraphrase check (EVAL_DESIGN section 9, D-035): the drawn base questions, each with its
    chosen paraphrase and a verdict line to fill in. Written into the git-ignored folder, for the owner
    only."""
    rows = {r["id"]: r for r in read_jsonl(lay.canonical)}
    finals = {q["id"]: q for q in read_jsonl(lay.questions)}
    salt = read_salt(lay.folder)
    ids = owner_draw(rows)
    out = [
        "# Paraphrase check (EVAL_DESIGN section 9, D-035): for the owner only",
        "",
        f"{len(ids)} test questions drawn by the committed rule, each with the paraphrase that will be",
        "run beside it. For each, write `same` after the verdict line if the paraphrase asks the same",
        "thing and has the same answer for any reader, else `different`, why on the Note line, and your",
        "own paraphrase on the Replacement line: it replaces the drafted one before the tag, recorded as",
        "owner-written (D-035). Judge meaning, not style. Then run `kglab seal owner-take`. Keep this",
        "file to yourself: it holds test questions.",
        "",
    ]
    for n, item in enumerate(ids, 1):
        out += [
            f"## {n}. key {key_of(salt, item)}",
            "",
            f"Question:   {rows[item]['question']}",
            f"Paraphrase: {finals[item + PARAPHRASE_SUFFIX]['question']}",
            "",
            f"{_VERDICT_LINE} ",
            "Note: ",
            "Replacement: ",
            "",
        ]
    return "\n".join(out)


def owner_verdicts(text: str, n: int = OWNER_N) -> list[dict[str, str]]:
    """The owner's filled pack read back: one verdict per drawn item, ``same`` or ``different``."""
    found: list[dict[str, str]] = []
    for line in text.splitlines():
        if m := _KEY_LINE.match(line.strip()):
            found.append(
                {"item": m.group(1), "key": m.group(2), "verdict": "", "note": "", "replacement": ""}
            )
        elif found and line.startswith(_VERDICT_LINE):
            found[-1]["verdict"] = line[len(_VERDICT_LINE) :].strip().casefold()
        elif found and line.startswith("Note:"):
            found[-1]["note"] = line[len("Note:") :].strip()
        elif found and line.startswith("Replacement:"):
            found[-1]["replacement"] = line[len("Replacement:") :].strip()
    if len(found) != n:
        raise SealError(f"the pack holds {len(found)} items, not {n}")
    if bad := [v["key"] for v in found if v["verdict"] not in ("same", "different")]:
        raise SealError(f"{len(bad)} item(s) have no verdict 'same' or 'different'")
    if bare := [v["key"] for v in found if v["verdict"] == "different" and not v["replacement"]]:
        raise SealError(f"{len(bare)} 'different' item(s) have no wording on the Replacement line")
    if extra := [v["key"] for v in found if v["verdict"] == "same" and v["replacement"]]:
        raise SealError(f"{len(extra)} 'same' item(s) have a replacement: leave it empty or say 'different'")
    return found


def owner_replacements(lay: Layout) -> dict[str, str]:
    """Per base id, the owner's wording for a paraphrase they judged ``different`` (EVAL_DESIGN section 9)."""
    path = lay.folder / OWNER_VERDICTS
    if not path.is_file():
        return {}
    rows = by_key(read_jsonl(lay.canonical), read_salt(lay.folder))
    return {rows[v["key"]]["id"]: v["replacement"] for v in read_jsonl(path) if v["verdict"] == "different"}


# --- the manifest --------------------------------------------------------------------------------------


def counts(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        "by_category": dict(sorted(Counter(r["category"] for r in rows).items())),
        "by_family": dict(sorted(Counter(r["family"] for r in rows).items())),
        "rows": len(rows),
    }


def prompt_hashes(folder: Path = DRAFTING_DIR) -> dict[str, str]:
    return {name: sha256_file(folder / name) for name in PROMPTS if (folder / name).is_file()}


def layer_entry(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    return {"sha256": sha256_text(text), "rows": sum(1 for x in text.splitlines() if x.strip())}


def draft_counts(lay: Layout) -> dict[str, Any]:
    """Per draft number, the rows taken, their check codes ("pass" when none) and the verifier's verdicts
    ("pass", or "fail: <reason>"): counts only (the ruling, section 2 item 3)."""
    layer = read_jsonl(lay.paraphrases) if lay.paraphrases.is_file() else []
    verdicts = read_jsonl(lay.verdicts) if lay.verdicts.is_file() else []
    out: dict[str, Any] = {}
    for n in sorted({p["draft"] for p in layer}):
        ps = [p for p in layer if p["draft"] == n]
        vs = [v for v in verdicts if v["draft"] == n]
        out[str(n)] = {
            "rows": len(ps),
            "checks": dict(sorted(Counter(c for p in ps for c in (p["checks"] or ["pass"])).items())),
            "verdicts": dict(
                sorted(
                    Counter(v["verdict"] + (f": {v['reason']}" if v["reason"] else "") for v in vs).items()
                )
            ),
        }
    return out


def manifest_body(lay: Layout, status: str) -> dict[str, Any]:
    """The committed record: counts, each layer's hash, the prompts', the owner's draw rule, the drafting log
    (no item text) and, once built, the final pair's hashes and the salted list."""
    rows = read_jsonl(lay.canonical)
    final = (lay.questions.name, lay.gold.name)
    layers = {
        name: layer_entry(lay.folder / name)
        for name in sorted(p.name for p in lay.folder.glob("*.jsonl"))
        if name not in final
    }
    log = read_jsonl(lay.log) if lay.log.is_file() else []
    body: dict[str, Any] = {
        "decision": "D-033 step 8 (docs/reviews/2026-12-24-step8/)",
        "split": lay.split,
        "status": status,
        "disclosure": DISCLOSURE,
        "counts": counts(rows),
        "layers": layers,
        "reproducible": [lay.canonical.name],
        "prompts": prompt_hashes(),
        "owner_check": {"seed": OWNER_SEED, "n": OWNER_N, "rule": OWNER_RULE} | _owner_result(lay),
        "drafting_log": list(log),
        "drafts": draft_counts(lay),
    }
    if lay.questions.is_file() and lay.gold.is_file():
        q_text = lay.questions.read_text(encoding="utf-8")
        g_text = lay.gold.read_text(encoding="utf-8")
        gold = [json.loads(x) for x in g_text.splitlines() if x.strip()]
        body["final"] = {
            lay.questions.name: sha256_text(q_text),
            lay.gold.name: sha256_text(g_text),
            "items": len(gold),
            "unverified": sum(1 for g in gold if g.get("unverified")),
            "unverified_reasons": dict(
                sorted(Counter(g["verifier_reason"] for g in gold if g.get("unverified")).items())
            ),
            "salted_sha256": salted(read_salt(lay.folder), q_text, g_text),
            "lexical_change": lexical_summary(read_jsonl(lay.canonical), q_text),
        }
    return body


def dumps(body: Mapping[str, Any]) -> str:
    return json.dumps(body, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


# --- the second copy ---------------------------------------------------------------------------------------

SYNCED = re.compile(r"onedrive|dropbox|google ?drive|icloud|box sync|^mega(sync)?$")


def copy_problem(target: Path, repo: Path = paths.REPO) -> str | None:
    """Why ``target`` cannot hold the second copy: inside the working tree, or in a cloud-synced folder."""
    resolved = target.resolve()
    if resolved == repo.resolve() or repo.resolve() in resolved.parents:
        return "the copy must be outside the working tree"
    if any(SYNCED.search(part.casefold()) for part in resolved.parts):
        return "the copy must not be in a cloud-synced folder"
    return None


def copy_sealed(folder: Path, target: Path) -> dict[str, str]:
    """Copy every file of the sealed folder to ``target`` and return each copy's SHA-256, read back."""
    if problem := copy_problem(target):
        raise SealError(problem)
    target.mkdir(parents=True, exist_ok=True)
    out = {}
    for path in sorted(p for p in folder.iterdir() if p.is_file()):
        shutil.copy2(path, target / path.name)
        out[path.name] = sha256_file(target / path.name)
        if out[path.name] != sha256_file(path):
            raise SealError(f"{path.name}: the copy does not read back as the original")
    return out


# --- commands (``kglab seal ...``) --------------------------------------------------------------------------

CORPUS_TEXT = paths.REPO / "data" / "raw" / "worldbank" / "documents" / "text"
ACCEPTANCE = paths.REPO / "acceptance.yaml"


def _status(lay: Layout) -> str:
    if lay.questions.is_file():
        state = "built"
    elif lay.paraphrases.is_file():
        state = "drafting"
    else:
        state = "canonical"
    if lay.split != "test":
        return f"{state}; rehearsal, never run"
    e_state = lay.folder / E_STATE
    return f"{state}; " + (
        e_state.read_text(encoding="utf-8").strip() if e_state.is_file() else "(e) gold provisional"
    )


def _owner_result(lay: Layout) -> dict[str, Any]:
    path = lay.folder / OWNER_VERDICTS
    if not path.is_file():
        return {}
    told = Counter(v["verdict"] for v in read_jsonl(path))
    return {
        "result": dict(sorted(told.items())),
        "failed": told["different"] > OWNER_LIMIT,
        "owner_written": told["different"],
    }


def write_manifest(lay: Layout) -> str:
    text = dumps(manifest_body(lay, _status(lay)))
    write_text(lay.manifest, text)
    return sha256_text(text)


def _print_counts(rows: Sequence[Mapping[str, Any]]) -> None:
    c = counts(rows)
    print(f"{c['rows']} rows; by category {c['by_category']}; {len(c['by_family'])} families")


def only_e_changed(old: Sequence[Mapping[str, Any]], new: Sequence[Mapping[str, Any]]) -> bool:
    """Whether every row outside (e) is byte-identical (the ruling, F2: only an (e) replacement may move
    it)."""

    def keep(rows: Sequence[Mapping[str, Any]]) -> list[str]:
        return [canonical(r) for r in rows if r["category"] != "e"]

    return keep(old) == keep(new)


def cmd_materialise(args: Any) -> int:
    """The canonical layer from the frozen census; ``--check`` compares with the manifest's hash."""
    lay = layout(args.split)
    rows = canonical_rows(lay.split)
    text = jsonl(rows)
    if lay.split == "dev":
        committed = read_jsonl(QUESTIONS_DIR / "dev.jsonl")
        if [canonical({k: v for k, v in r.items() if k != "surfaces"}) for r in rows] != [
            canonical(r) for r in committed
        ]:
            raise SealError("the dev rows are not the committed dev.jsonl")
    if args.check:
        body = json.loads(lay.manifest.read_text(encoding="utf-8")) if lay.manifest.is_file() else {}
        recorded = body.get("layers", {}).get(lay.canonical.name, {}).get("sha256")
        same = recorded == sha256_text(text)
        print(
            f"{lay.canonical.name}: {sha256_text(text)} "
            + ("as recorded" if same else "differs from the manifest")
        )
        _print_counts(rows)
        return 0 if same else 1
    if lay.canonical.is_file():
        old = read_jsonl(lay.canonical)
        if not only_e_changed(old, rows):
            raise SealError("rows outside (e) changed: the canonical layer is not rewritten")
        print(f"{sum(1 for a, b in zip(old, rows, strict=False) if a != b)} (e) row(s) changed")
    salt = read_salt(lay.folder, draw=True)
    write_text(lay.canonical, text)
    if not lay.input(1).is_file():
        write_text(lay.input(1), drafting_input(rows, salt))
    _print_counts(rows)
    print(f"{lay.canonical.name}: {sha256_text(text)}; manifest {write_manifest(lay)}")
    return 0


def _state(lay: Layout) -> tuple[list[dict[str, Any]], dict[str, Chosen], dict[str, str]]:
    rows = read_jsonl(lay.canonical)
    layer = read_jsonl(lay.paraphrases) if lay.paraphrases.is_file() else []
    verdicts = read_jsonl(lay.verdicts) if lay.verdicts.is_file() else []
    chosen, needs = choose(rows, layer, verdicts)
    for base_id, text in owner_replacements(lay).items():
        chosen[base_id] = Chosen(text, 0, unverified=False, owner=True)
    return rows, chosen, needs


def reasons(lay: Layout) -> dict[str, list[str]]:
    """Per key, the reason codes of its latest draft: its check codes, or the verifier's reason."""
    verdicts = {
        (v["key"], v["draft"]): v for v in (read_jsonl(lay.verdicts) if lay.verdicts.is_file() else [])
    }
    out: dict[str, list[str]] = {}
    for p in read_jsonl(lay.paraphrases) if lay.paraphrases.is_file() else []:
        v = verdicts.get((p["key"], p["draft"]))
        out[p["key"]] = p["checks"] or ([f"verifier: {v['reason']}"] if v and v["verdict"] == "fail" else [])
    return out


def cmd_input(args: Any) -> int:
    """The drafting input of draft ``n``: the items that need it, with the last draft's reason codes."""
    lay = layout(args.split)
    rows, _, needs = _state(lay)
    salt = read_salt(lay.folder)
    keys = {key_of(salt, i) for i, need in needs.items() if need == f"draft {args.draft}"}
    text = drafting_input(rows, salt, keys)
    why = reasons(lay)
    if args.draft > 1:
        text = jsonl(
            {**json.loads(x), "reasons": why.get(json.loads(x)["key"], [])} for x in text.splitlines()
        )
    write_text(lay.input(args.draft), text)
    print(f"{lay.input(args.draft).name}: {len(keys)} item(s); {sha256_text(text)}")
    return 0


def verify_input(lay: Layout, draft: int) -> str:
    """The verifying session's input for draft ``draft``: key, question, surfaces and paraphrase of each
    draft that passed the deterministic checks and has no verdict, in key order. No gold, id or category."""
    rows = by_key(read_jsonl(lay.canonical), read_salt(lay.folder))
    done = {(v["key"], v["draft"]) for v in (read_jsonl(lay.verdicts) if lay.verdicts.is_file() else [])}
    items = [
        {
            "key": p["key"],
            "question": rows[p["key"]]["question"],
            "surfaces": sorted(rows[p["key"]]["surfaces"].values()),
            "paraphrase": p["paraphrase"],
        }
        for p in read_jsonl(lay.paraphrases)
        if p["draft"] == draft and not p["checks"] and (p["key"], draft) not in done
    ]
    return jsonl(sorted(items, key=lambda i: i["key"]))


def cmd_verify_input(args: Any) -> int:
    lay = layout(args.split)
    text = verify_input(lay, args.draft)
    path = lay.folder / f"verify-input-{args.draft}.jsonl"
    write_text(path, text)
    print(f"{path.name}: {len(text.splitlines())} item(s); {sha256_text(text)}")
    return 0


def cmd_take(args: Any) -> int:
    lay = layout(args.split)
    found = (
        take_drafts(lay, args.file, args.draft)
        if args.what == "drafts"
        else take_verdicts(lay, args.file, args.draft)
    )
    print(f"{args.what} {args.draft}: {dict(sorted(found.items()))}; manifest {write_manifest(lay)}")
    return 0


def cmd_status(args: Any) -> int:
    lay = layout(args.split)
    rows, chosen, needs = _state(lay)
    flagged = sum(c.unverified for c in chosen.values())
    print(f"{len(rows)} base questions: {len(chosen)} with a paraphrase ({flagged} unverified)")
    print(f"still needed: {dict(sorted(Counter(needs.values()).items()))}")
    layer = read_jsonl(lay.paraphrases) if lay.paraphrases.is_file() else []
    print(
        "check codes over every draft: "
        + str(dict(sorted(Counter(c for p in layer for c in p["checks"]).items())))
    )
    q = {r["id"]: r["question"] for r in rows}
    change = sorted(lexical_change(q[i], c.paraphrase) for i, c in chosen.items())
    if change:
        print(
            f"lexical change of the chosen: min {change[0]}, "
            f"median {change[len(change) // 2]}, max {change[-1]}"
        )
    return 0


def cmd_build(args: Any) -> int:
    """The final pair, 528 rows or nothing; refused past the ruling's stop rules."""
    lay = layout(args.split)
    rows, chosen, needs = _state(lay)
    if stop := [i for i, n in needs.items() if n == "stop"]:
        raise SealError(
            f"{len(stop)} base question(s) have no draft that passes the checks: stop for a council"
        )
    if (flagged := sum(c.unverified for c in chosen.values())) > MAX_UNVERIFIED:
        raise SealError(f"{flagged} paraphrases unverified, more than {MAX_UNVERIFIED}: stop for a council")
    questions_text, gold_text = final_pair(rows, chosen)
    write_text(lay.questions, questions_text)
    write_text(lay.gold, gold_text)
    print(f"{lay.questions.name}: {sha256_text(questions_text)}; {lay.gold.name}: {sha256_text(gold_text)}")
    print(f"{2 * len(rows)} items, {flagged} paraphrase(s) unverified; manifest {write_manifest(lay)}")
    return 0


def cmd_log(args: Any) -> int:
    """One drafting session in the committed log: no item text."""
    lay = layout(args.split)
    entry = {
        "time": args.time,
        "role": args.role,
        "draft": args.draft,
        "model_as_reported": args.model,
        "prompt": args.prompt,
        "prompt_sha256": sha256_file(DRAFTING_DIR / args.prompt),
        "input_sha256": sha256_file(args.input),
        "output_sha256": sha256_file(args.output),
        "output_rows": len(read_jsonl(args.output)),
        "note": args.note,
    }
    old = read_jsonl(lay.log) if lay.log.is_file() else []
    write_text(lay.log, jsonl([*old, entry]))
    print(f"logged {args.role} {args.draft}; manifest {write_manifest(lay)}")
    return 0


def cmd_scan(args: Any) -> int:
    """The 12-word overlap check and the person-name scan on every layer, printing counts only (F4)."""
    from kglab import overlap  # noqa: PLC0415
    from kglab.eval import names  # noqa: PLC0415

    lay = layout(args.split)
    files = {p.name: p.read_text(encoding="utf-8") for p in sorted(lay.folder.glob("*.jsonl"))}
    corpus = list(overlap.local_corpus(CORPUS_TEXT)) if CORPUS_TEXT.is_dir() else []
    if not corpus:
        raise SealError("no local corpus: the overlap scan needs it")
    from kglab import tables  # noqa: PLC0415

    found = overlap.check(files, corpus, overlap.open_strings(tables.TABLES_DIR))
    known = names.known_names()
    texts = [r["question"] for r in read_jsonl(lay.canonical)]
    texts += [p["paraphrase"] for p in (read_jsonl(lay.paraphrases) if lay.paraphrases.is_file() else [])]
    hits = Counter(rule for t in texts for rule in names.rules_hit(t, known))
    print(f"{len(files)} layer file(s) against {len(corpus)} documents: {len(found)} overlap(s)")
    print(f"{len(texts)} question and paraphrase texts: person-name rule hits {dict(sorted(hits.items()))}")
    return 1 if found or hits else 0


def cmd_owner_pack(args: Any) -> int:
    lay = layout("test")
    if not (lay.questions.is_file() and lay.gold.is_file()):
        raise SealError("build the final pair first")
    path = lay.folder / OWNER_PACK
    if path.exists():
        raise SealError(f"{OWNER_PACK} exists: the pack is offered once (EVAL_DESIGN section 9)")
    write_text(path, owner_pack(lay) + "\n")
    print(f"{OWNER_N} items written to {path}, for the owner only")
    return 0


def cmd_owner_take(args: Any) -> int:
    lay = layout("test")
    if (lay.folder / OWNER_VERDICTS).exists():
        raise SealError(f"{OWNER_VERDICTS} exists: the check is taken once (EVAL_DESIGN section 9)")
    verdicts = owner_verdicts((lay.folder / OWNER_PACK).read_text(encoding="utf-8"))
    salt = read_salt(lay.folder)
    drawn = {key_of(salt, i) for i in owner_draw(r["id"] for r in read_jsonl(lay.canonical))}
    if {v["key"] for v in verdicts} != drawn:
        raise SealError("the pack's keys are not the drawn items")
    rows = by_key(read_jsonl(lay.canonical), salt)
    failing = {
        v["item"]: codes
        for v in verdicts
        if v["replacement"] and (codes := checks(rows[v["key"]], v["replacement"]))
    }
    if failing:  # item numbers of the pack and check codes only: no text is printed
        raise SealError(f"replacements that fail the deterministic checks, by item: {failing}; reword them")
    write_text(lay.folder / OWNER_VERDICTS, jsonl(verdicts))
    told = Counter(v["verdict"] for v in verdicts)
    head = "paraphrase check failed" if told["different"] > OWNER_LIMIT else "paraphrase check passed"
    print(f"owner's verdicts: {dict(sorted(told.items()))}; {head}; manifest {write_manifest(lay)}")
    if told["different"]:
        print("then: kglab seal build, check, copy; acceptance.yaml's sealed hashes before the tag")
    return 0


E_DEFAULT = "(e) anchors final, gold not drafted (D-035: no confirmation that local-use text may be sent)"


def cmd_close_e(args: Any) -> int:
    """Step 8 part B under D-035's default: the (e) anchors are final and no gold is drafted. Run once, at
    the tag's yes, if the owner has not confirmed that "Help improve Claude" is off."""
    lay = layout("test")
    if not args.default:
        raise SealError("only --default is built: the (e) gold loop for an 'off' answer is not")
    if not (lay.questions.is_file() and lay.gold.is_file()):
        raise SealError("build the final pair first")
    if (lay.folder / E_STATE).exists():
        raise SealError(f"{E_STATE} exists: part B is closed")
    write_text(lay.folder / E_STATE, E_DEFAULT + "\n")
    print(f"status: {_status(lay)}; manifest {write_manifest(lay)}")
    print("then: kglab seal copy and check --copy; acceptance.yaml's sealed.status before the tag")
    return 0


def check_sealed(lay: Layout, copy: Path | None = None) -> dict[str, int]:
    """Every layer, the final pair and the salted list against the committed manifest, the pair rebuilt from
    the layers; with ``copy``, the copy's files against the folder's. Returns counts of what disagrees."""
    m = json.loads(lay.manifest.read_text(encoding="utf-8"))
    out = Counter[str]()
    for name, entry in m["layers"].items():
        path = lay.folder / name
        out["layer differs"] += not path.is_file() or layer_entry(path) != entry
    final = (lay.questions.name, lay.gold.name)
    listed = {*m["layers"], *final}
    out["layer not in the manifest"] += sum(p.name not in listed for p in lay.folder.glob("*.jsonl"))
    if "final" in m:
        rows, chosen, _ = _state(lay)
        q_text, g_text = final_pair(rows, chosen)
        on_disk = [(lay.folder / n).read_text(encoding="utf-8") for n in final]
        out["final file differs"] += sum(
            sha256_text(t) != m["final"][n] for n, t in zip(final, on_disk, strict=True)
        )
        out["final not rebuilt from the layers"] += (q_text, g_text) != tuple(on_disk)
        out["salted list differs"] += (
            salted(read_salt(lay.folder), q_text, g_text) != m["final"]["salted_sha256"]
        )
    if copy is not None:
        names = sorted(p.name for p in lay.folder.iterdir() if p.is_file() and p.name != ERRORS)
        out["copy differs"] += sum(
            not (copy / n).is_file() or sha256_file(copy / n) != sha256_file(lay.folder / n) for n in names
        )
        out["copy has an extra file"] += sum(
            p.name not in names and p.name != ERRORS for p in copy.iterdir() if p.is_file()
        )
    return {k: v for k, v in sorted(out.items()) if v}


def cmd_check(args: Any) -> int:
    lay = layout(args.split)
    if problems := check_sealed(lay, args.copy):
        print(f"does not match the manifest: {problems}")
        return 1
    what = "every layer, the final pair (rebuilt from the layers) and the salted list"
    print(f"{what} match the manifest" + ("; the copy matches the folder" if args.copy else ""))
    return 0


def cmd_copy(args: Any) -> int:
    lay = layout("test")
    copied = copy_sealed(lay.folder, args.to)
    print(f"{len(copied)} file(s) copied and read back; plain, same machine, not yet in the owner's backup")
    return 0


def score_with_gold(run_dir: Path, questions_path: Path, gold_path: Path) -> dict[str, Any]:
    """Score a run whose gold is in a file of its own: the questions checked as the scorer checks them, the
    gold joined by id in memory, :mod:`kglab.eval.score` unchanged. On test, ``acceptance.yaml`` names the
    gold file's SHA-256 (``sealed.test_gold_sha256``) and the file must have it."""
    from kglab.eval import guard, score  # noqa: PLC0415

    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("split") == "test":
        keys = guard.flat_keys(ACCEPTANCE.read_text(encoding="utf-8")) if ACCEPTANCE.is_file() else {}
        if keys.get("sealed.test_gold_sha256") != sha256_file(gold_path):
            raise SealError("the gold file is not the one acceptance.yaml names (sealed.test_gold_sha256)")
    rows = score.checked_questions(run_dir, questions_path)
    gold = {g["id"]: g for g in read_jsonl(gold_path)}
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids) or set(ids) != set(gold) or len(gold) != len(read_jsonl(gold_path)):
        raise SealError("the questions and gold files do not hold the same ids, each once")
    joined = [r | {"gold": gold[r["id"]]["gold"]} for r in rows]
    scored = score.score_run(run_dir, joined, repeat=int(manifest["repeat"]))
    variant = {r["id"]: (r.get("base_id", r["id"]), r.get("variant", "canonical")) for r in rows}
    return {
        "run_id": run_dir.name,
        "questions_sha256": sha256_file(questions_path),
        "gold_sha256": sha256_file(gold_path),
        "summary": score.summary(scored),
        "items": [
            {
                "question_id": s.question_id,
                "base_id": variant[s.question_id][0],
                "variant": variant[s.question_id][1],
                "repeat": s.repeat,
                "outcome": s.outcome,
                "set_f1": s.f1,
            }
            for s in scored
        ],
    }


def cmd_score(args: Any) -> int:
    body = score_with_gold(args.root / args.run_id, args.questions, args.gold)
    (args.root / args.run_id / "score.json").write_text(
        json.dumps(body, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for cat, row in body["summary"].items():
        print(f"({cat}) {row['items']} items: correct {row['correct']}, wrong {row['wrong']}")
    return 0


def run_command(args: Any) -> int:
    """Run a ``kglab seal`` command. On test, an error's text is written to the sealed folder's log, never
    printed: it may hold an instance (the ruling, point 1)."""
    try:
        result: int = args.seal_func(args)
    except Exception as exc:
        split = getattr(args, "split", "test")
        if split == "test":
            lay = layout("test")
            lay.folder.mkdir(parents=True, exist_ok=True)
            with (lay.folder / ERRORS).open("a", encoding="utf-8") as fh:
                fh.write(f"{type(exc).__name__}: {exc}\n")
            print(f"error: {type(exc).__name__} (its text is in the sealed folder's {ERRORS}, not printed)")
        else:
            print(f"error: {type(exc).__name__}: {exc}")
        return 1
    return result


def add_parser(sub: Any, runs_root: Path) -> None:  # noqa: PLR0915 - one parser per command
    sp = sub.add_parser("seal", help="the sealed test split (D-033 step 8): prints counts and hashes only")
    sp.set_defaults(func=run_command)
    ss = sp.add_subparsers(dest="seal_command", required=True)

    def split_arg(p: Any) -> None:
        p.add_argument("--split", required=True, choices=("test", "dev"), help="dev is the rehearsal")

    m = ss.add_parser("materialise", help="the canonical layer from the frozen census (about 11 minutes)")
    split_arg(m)
    m.add_argument("--check", action="store_true", help="compare with the manifest; write nothing")
    m.set_defaults(seal_func=cmd_materialise)
    i = ss.add_parser("input", help="the drafting input of a later draft")
    split_arg(i)
    i.add_argument("--draft", type=int, required=True, choices=range(2, MAX_DRAFTS + 1))
    i.set_defaults(seal_func=cmd_input)
    for what in ("drafts", "verdicts"):
        t = ss.add_parser(f"take-{what}", help=f"take a session's {what} into the layer")
        split_arg(t)
        t.add_argument("--file", type=Path, required=True)
        t.add_argument("--draft", type=int, required=True, choices=range(1, MAX_DRAFTS + 1))
        t.set_defaults(seal_func=cmd_take, what=what)
    vi = ss.add_parser("verify-input", help="the verifying session's input for a draft")
    split_arg(vi)
    vi.add_argument("--draft", type=int, required=True, choices=range(1, MAX_DRAFTS + 1))
    vi.set_defaults(seal_func=cmd_verify_input)
    st = ss.add_parser("status", help="counts: paraphrases chosen, still needed, check codes")
    split_arg(st)
    st.set_defaults(seal_func=cmd_status)
    b = ss.add_parser("build", help="the final pair: 528 rows or nothing")
    split_arg(b)
    b.set_defaults(seal_func=cmd_build)
    lg = ss.add_parser("log", help="one drafting session in the committed log (no item text)")
    split_arg(lg)
    lg.add_argument("--role", required=True, choices=("drafter", "verifier"))
    lg.add_argument("--draft", type=int, required=True)
    lg.add_argument("--model", required=True, help="the model id as the session reported it")
    lg.add_argument("--prompt", required=True, choices=PROMPTS)
    lg.add_argument("--input", type=Path, required=True)
    lg.add_argument("--output", type=Path, required=True)
    lg.add_argument("--time", required=True, help="UTC, ISO 8601")
    lg.add_argument("--note", default="")
    lg.set_defaults(seal_func=cmd_log)
    sc = ss.add_parser("scan", help="the overlap and person-name scans of every layer, counts only")
    split_arg(sc)
    sc.set_defaults(seal_func=cmd_scan)
    cp = ss.add_parser("copy", help="the second copy of the sealed folder, outside the tree, read back")
    cp.add_argument("--to", type=Path, required=True)
    cp.set_defaults(seal_func=cmd_copy, split="test")
    ce = ss.add_parser("close-e", help="step 8 part B under D-035's default: (e) gold not drafted (test)")
    ce.add_argument("--default", action="store_true", required=True)
    ce.set_defaults(seal_func=cmd_close_e, split="test")
    ck = ss.add_parser("check", help="every layer, the pair and a copy against the manifest: counts only")
    split_arg(ck)
    ck.add_argument("--copy", type=Path, default=None, help="a copy of the sealed folder to check too")
    ck.set_defaults(seal_func=cmd_check)
    op = ss.add_parser("owner-pack", help="the owner's 40 paraphrases to check, in the sealed folder (test)")
    op.set_defaults(seal_func=cmd_owner_pack, split="test")
    ot = ss.add_parser("owner-take", help="the owner's filled pack read back: counts only (test)")
    ot.set_defaults(seal_func=cmd_owner_take, split="test")
    sco = ss.add_parser("score", help="score a run with its gold in a file of its own")
    sco.add_argument("--run-id", required=True)
    sco.add_argument("--questions", type=Path, required=True)
    sco.add_argument("--gold", type=Path, required=True)
    sco.add_argument("--root", type=Path, default=runs_root)
    sco.set_defaults(seal_func=cmd_score, split="test")
