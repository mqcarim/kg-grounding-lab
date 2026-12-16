"""Semantic enrichment: World Bank sectors and themes linked to OECD DAC purpose codes (decision D-014).

The World Bank classifies a project by its own sectors and themes; the IATI publishers (ADB, AfDB, EBRD, GCF)
use the OECD DAC purpose codes. Linking the two lets one question reach every source ("which projects, in any
source, are about electricity grids?"). Each World Bank concept in scope gets at most one link:

- ``dac5:<code>`` (``skos:closeMatch``) when one DAC 5-digit purpose code covers it;
- ``dac3:<code>`` (``skos:broadMatch``) when it covers several codes of one DAC 3-digit category;
- ``none`` when no single DAC code covers it (a cross-cutting theme such as gender, or one that spans
  categories).

The matcher compares names only (the IATI code list's names, CC BY 4.0; the OECD long descriptions are never
used, RESEARCH_NOTES O2) with a small local embedding model passed in as a function, so everything here but
:func:`fastembed_model` is plain Python and the tests never load a model. The concepts are split once, by a
seeded hash, into a development third, on which the method and its thresholds are chosen, and a test
two-thirds, labelled only after the predictions are frozen.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from kglab import paths

ENRICH_DIR = paths.REPO / "data" / "enrich"
CODELISTS_DIR = paths.REPO / "data" / "raw" / "iati" / "codelists"  # the cached IATI code lists (local)
SEED = 20261216
DEV_SHARE = 1 / 3
DEV, TEST = "dev", "test"
SPLITS = (DEV, TEST)
NONE = "none"
UNSURE = "unsure"
GUIDE_VERSION = 2
GRAB_BAGS = frozenset({"430", "910", "930", "998"})  # categories of unrelated codes: never a cover
MODEL = "BAAI/bge-small-en-v1.5"  # MIT licence; fastembed's quantised ONNX build, run on the CPU
# The exact build: the Hugging Face repository fastembed 0.10.0 takes MODEL from, the commit of it that the
# frozen baseline was embedded with, and the SHA-256 of every file fastembed reads from it. A model whose
# files differ is refused (ModelMismatchError), so only the model that made the baseline can regenerate it.
MODEL_SOURCE = "Qdrant/bge-small-en-v1.5-onnx-Q"
MODEL_REVISION = "aa8f8b060edb00e03bfdd08813a2949946c8ba55"
MODEL_SHA256 = (  # (SHA-256, file), as sha256sum prints them
    ("13582bcf2effc85b7bf3d3f5532e686bc1c9ce86bb009d10f0ec33cbe92299dd", "config.json"),
    ("51f1bd0addd6e859e42c2c8021a5e5461385bb676a649f4b269aa445449f2431", "model_optimized.onnx"),
    ("5d5b662e421ea9fac075174bb0688ee0d9431699900b90662acd44b2a350503a", "special_tokens_map.json"),
    ("d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66", "tokenizer.json"),
    ("0b29c7bfc889e53b36d9dd3e686dd4300f6525110eaa98c76a5dafceb2029f53", "tokenizer_config.json"),
)
MODEL_FILES = {name: digest for digest, name in MODEL_SHA256}
CONCEPTS = "concepts.jsonl"
TARGETS = "targets.jsonl"
PREDICTIONS = "baseline.jsonl"  # the automatic matcher's links, frozen before the test labels (the baseline)
LINKS = "links.jsonl"  # the published links: what both labelling rounds agree on
LABELS = "labels.jsonl"
REPORT = "evaluation.json"
Embed = Callable[[Sequence[str]], list[list[float]]]


@dataclass(frozen=True)
class Concept:
    """A World Bank sector or theme used by a project in scope."""

    id: str  # the concept's local name in the graph: wb-sector-<code> or wb-theme-<code>
    kind: str  # sector or theme
    code: str
    name: str  # the name most projects give it
    path: tuple[str, ...]  # the names of its broader themes, outermost first (none for a sector)
    projects: tuple[str, ...]  # up to three project titles that use it, as context for labelling
    uses: int  # how many projects in scope use it
    split: str = ""


@dataclass(frozen=True)
class Target:
    """An active DAC purpose code (level 5) or category (level 3), by its IATI name."""

    id: str  # dac5-<code> or dac3-<code>, as in the graph
    level: int
    code: str
    name: str
    category: str  # the DAC 3-digit category (itself, for a category)
    category_name: str


# ----------------------------------------------------------------------------------------------- the concepts


def concepts(projects: Iterable[Mapping[str, Any]]) -> list[Concept]:
    """Every sector and theme (all three theme levels) the normalised World Bank projects use, by id."""
    names: dict[str, Counter[str]] = defaultdict(Counter)
    parents: dict[str, str | None] = {}
    titles: dict[str, list[str]] = defaultdict(list)
    uses: Counter[str] = Counter()

    def seen(cid: str, name: str | None, title: str) -> None:
        if name:
            names[cid][name] += 1
        if title not in titles[cid]:
            titles[cid].append(title)
            uses[cid] += 1

    for p in projects:
        title = str(p.get("title") or "")
        for s in (p.get("sectors") or {}).get("shares", []):
            if s.get("code"):
                seen(f"wb-sector-{s['code']}", s.get("name"), title)
        for t in p.get("themes") or []:
            levels = (
                (t.get("level1_code"), t.get("level1_name")),
                (t.get("level2_code"), t.get("level2_name")),
            )
            chain = [(c, n) for c, n in levels if c] + [(t["code"], t.get("name"))]
            for i, (code, name) in enumerate(chain):
                cid = f"wb-theme-{code}"
                seen(cid, name, title)
                parents.setdefault(cid, f"wb-theme-{chain[i - 1][0]}" if i else None)
    out = []
    for cid in sorted(names):
        name = sorted(names[cid].items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        path: list[str] = []
        parent = parents.get(cid)
        while parent is not None and parent in names:
            path.insert(0, sorted(names[parent].items(), key=lambda kv: (-kv[1], kv[0]))[0][0])
            parent = parents.get(parent)
        kind, code = cid.split("-", 2)[1:]
        out.append(Concept(cid, kind, code, name, tuple(path), tuple(sorted(titles[cid])[:3]), uses[cid]))
    return out


def split_of(concept_id: str, seed: int = SEED) -> str:
    """Development or test, by a seeded hash: stable whatever else is in the frame."""
    h = int(hashlib.sha256(f"{seed}|{concept_id}".encode()).hexdigest()[:12], 16) / 16**12
    return DEV if h < DEV_SHARE else TEST


def with_splits(items: Iterable[Concept], seed: int = SEED) -> list[Concept]:
    return [Concept(**{**asdict(c), "split": split_of(c.id, seed)}) for c in items]


# ------------------------------------------------------------------------------------------------ the targets


def targets(
    sector_rows: Iterable[Mapping[str, Any]], category_rows: Iterable[Mapping[str, Any]]
) -> list[Target]:
    """The active DAC categories and purpose codes of the IATI code lists, categories first."""
    cats = {str(r["code"]): str(r["name"]) for r in category_rows if r.get("status", "active") == "active"}
    out = [Target(f"dac3-{c}", 3, c, n, c, n) for c, n in sorted(cats.items())]
    for r in sorted(sector_rows, key=lambda r: str(r["code"])):
        cat = str(r.get("category") or "")
        if r.get("status", "active") == "active" and cat in cats and len(str(r["code"])) == 5:  # not 7-digit
            out.append(Target(f"dac5-{r['code']}", 5, str(r["code"]), str(r["name"]), cat, cats[cat]))
    return out


def _plain(name: str) -> str:
    """A DAC category name without its outline number ("I.1.c. Upper secondary education")."""
    head, _, rest = name.partition(" ")
    return rest if rest and head.rstrip(".").replace(".", "").isalnum() and "." in head else name


def concept_text(c: Concept) -> str:
    return ": ".join([*c.path, c.name])


def target_text(t: Target) -> str:
    return _plain(t.name) if t.level == 3 else f"{_plain(t.category_name)}: {t.name}"


# ------------------------------------------------------------------------------------------------ the matcher


def _unit(v: Sequence[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


QUERY_PREFIX = "Represent this sentence for searching relevant passages: "  # bge's prompt for short queries
CONCEPT_TEXTS: dict[str, Callable[[Concept], str]] = {"path": concept_text, "leaf": lambda c: c.name}
TARGET_TEXTS: dict[str, Callable[[Target], str]] = {"scoped": target_text, "name": lambda t: _plain(t.name)}


def similarities(
    embed: Embed, items: Sequence[Concept], tgts: Sequence[Target], method: Method
) -> list[list[float]]:
    """Cosine similarity of every concept (rows) with every target (columns), averaged over the method's ways
    of writing each side."""
    prefix = QUERY_PREFIX if method.query_prefix else ""
    sides_a = [
        [_unit(v) for v in embed([prefix + CONCEPT_TEXTS[k](c) for c in items])] for k in method.concept_texts
    ]
    sides_b = [[_unit(v) for v in embed([TARGET_TEXTS[k](t) for t in tgts])] for k in method.target_texts]
    pairs = [(a, b) for a in sides_a for b in sides_b]
    return [
        [
            sum(sum(x * y for x, y in zip(a[i], b[j], strict=True)) for a, b in pairs) / len(pairs)
            for j in range(len(tgts))
        ]
        for i in range(len(items))
    ]


@dataclass(frozen=True)
class Thresholds:
    dac5: float  # the best purpose code is taken at or above this similarity
    dac3: float  # otherwise the best category, at or above this


@dataclass(frozen=True)
class Method:
    """Everything that decides the links, chosen on the development split and then frozen (D-014)."""

    concept_texts: tuple[str, ...]
    target_texts: tuple[str, ...]
    query_prefix: bool
    thresholds: Thresholds
    model: str = MODEL

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> Method:
        return cls(
            tuple(data["concept_texts"]), tuple(data["target_texts"]), bool(data["query_prefix"]),
            Thresholds(**data["thresholds"]), str(data["model"]),
        )  # fmt: skip


@dataclass(frozen=True)
class Prediction:
    concept: str
    label: str  # dac5:<code>, dac3:<code> or none
    score: float  # the similarity behind the label (the best purpose code's, for none)
    best5: str
    best5_score: float
    best3: str
    best3_score: float


def predict(row: Sequence[float], tgts: Sequence[Target], th: Thresholds, concept_id: str) -> Prediction:
    """One concept's link: the best purpose code if close enough, else the best category, else none."""
    i5 = max((i for i, t in enumerate(tgts) if t.level == 5), key=lambda i: row[i])
    i3 = max(
        (i for i, t in enumerate(tgts) if t.level == 3 and t.code not in GRAB_BAGS), key=lambda i: row[i]
    )
    t5, t3 = tgts[i5], tgts[i3]
    if row[i5] >= th.dac5:
        label, score = f"dac5:{t5.code}", row[i5]
    elif row[i3] >= th.dac3:
        label, score = f"dac3:{t3.code}", row[i3]
    else:
        label, score = NONE, row[i5]
    return Prediction(concept_id, label, round(score, 6), t5.id, round(row[i5], 6), t3.id, round(row[i3], 6))


class ModelMismatchError(Exception):
    """The embedding model's files are not the pinned ones."""


def model_snapshot(cache_dir: Path) -> Path:
    """Where the pinned revision's files are in the model cache (the Hugging Face cache layout)."""
    return cache_dir / f"models--{MODEL_SOURCE.replace('/', '--')}" / "snapshots" / MODEL_REVISION


def check_model_files(folder: Path, expected: Mapping[str, str] = MODEL_FILES) -> None:
    """Refuse a model folder unless every pinned file is there with its pinned SHA-256."""
    wrong = []
    for name, pinned in sorted(expected.items()):
        path = folder / name
        if not path.is_file():
            wrong.append(f"{name}: expected sha256 {pinned}, found no file")
            continue
        with path.open("rb") as fh:
            digest = hashlib.file_digest(fh, "sha256").hexdigest()
        if digest != pinned:
            wrong.append(f"{name}: expected sha256 {pinned}, found {digest}")
    if wrong:
        msg = f"{folder} is not {MODEL_SOURCE} at revision {MODEL_REVISION}: " + "; ".join(wrong)
        raise ModelMismatchError(msg)


def fastembed_model(cache_dir: Path) -> Embed:  # pragma: no cover - needs the enrich group and the model
    """The local embedding model at its pinned revision, its files checked, loaded once (the ``enrich``
    dependency group). Downloads that revision's files into ``cache_dir`` only when they are not there."""
    from fastembed import TextEmbedding  # noqa: PLC0415 - optional dependency

    folder = model_snapshot(cache_dir)
    if not folder.is_dir():
        from huggingface_hub import snapshot_download  # noqa: PLC0415 - fastembed's own downloader

        snapshot_download(
            MODEL_SOURCE,
            revision=MODEL_REVISION,
            cache_dir=str(cache_dir),
            allow_patterns=sorted(MODEL_FILES),
        )
    check_model_files(folder)
    model = TextEmbedding(MODEL, cache_dir=str(cache_dir), specific_model_path=str(folder))
    return lambda texts: [list(map(float, v)) for v in model.embed(list(texts))]


# ----------------------------------------------------------------------------------------------------- labels


def category(label: str, tgts: Mapping[str, Target]) -> str:
    """The DAC category a label falls in (``none`` and ``unsure`` stay as they are)."""
    if label in (NONE, UNSURE):
        return label
    level, _, code = label.partition(":")
    t = tgts.get(f"{level}-{code}")
    if t is None or (t.level == 3 and t.code in GRAB_BAGS):
        msg = f"not an active DAC code that can cover a concept: {label!r}"
        raise ValueError(msg)
    return t.category


def check_label(label: str, tgts: Mapping[str, Target]) -> None:
    """Refuse a label that is not none, unsure or an active DAC code."""
    category(label, tgts)


def group(cat: str, tgts: Mapping[str, Target]) -> str:
    """The DAC group a category belongs to: 121 to 120 Health, 236 to 230 Energy. A category that is not in
    a group (140 Water supply and sanitation) is its own group; ``none`` and ``unsure`` stay as they are."""
    if cat in (NONE, UNSURE):
        return cat
    head = f"{cat[:2]}0"
    parent = tgts.get(f"dac3-{head}")
    is_group = parent is not None and not any(t.level == 5 and t.category == head for t in tgts.values())
    return head if is_group else cat


def consensus(first: str, second: str, tgts: Mapping[str, Target]) -> tuple[str, str]:
    """The key's exact label and its category, from two raters: what they agree on, else unsure.

    Two raters who name different codes of one category agree on the category: the exact label is unsure, the
    category is kept for the category-level score."""
    exact = first if first == second else UNSURE
    c1, c2 = category(first, tgts), category(second, tgts)
    return exact, (c1 if c1 == c2 else UNSURE)


AGREED, CATEGORY, GROUP, SPLIT, NO_LINK = "agreed", "category", "group", "split", "no-link"


def published(first: str, second: str, tgts: Mapping[str, Target]) -> tuple[str, str]:
    """The link the graph gets from two rounds' labels, and its basis (decision D-014).

    The narrowest DAC concept that holds both labels: the label itself when both rounds agree on it, else the
    category both labels fall in, else the group, as a broad match. A grab-bag category (430, 910, 930, 998)
    holds unrelated codes, so it is never the link. Rounds that agree on none publish none; rounds that split
    between a code and none or unsure publish nothing either (basis split), and the concept goes unlinked."""
    if first == second:
        return (first, AGREED) if first != UNSURE else (NONE, NO_LINK)
    c1, c2 = category(first, tgts), category(second, tgts)  # a none or unsure is its own category and group
    if c1 == c2 and c1 not in GRAB_BAGS:
        return f"dac3:{c1}", CATEGORY
    if c1 != c2 and group(c1, tgts) == group(c2, tgts):  # two categories of one group (121 and 122)
        return f"dac3:{group(c1, tgts)}", GROUP
    return NONE, SPLIT


def links_from_keys(keys: Iterable[Mapping[str, Any]], tgts: Mapping[str, Target]) -> list[dict[str, Any]]:
    """The published links of every labelled concept, by id."""
    out = []
    for k in keys:
        label, basis = published(k["round_1"], k["round_2"], tgts)
        out.append({"concept": k["concept"], "label": label, "basis": basis,
                    "round_1": k["round_1"], "round_2": k["round_2"]})  # fmt: skip
    return sorted(out, key=lambda r: r["concept"])


# ----------------------------------------------------------------------------------------------------- scores


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float] | None:
    """The Wilson score 95% interval of k successes in n trials."""
    if n == 0:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def _rate(k: int, n: int) -> dict[str, Any]:
    return {"k": k, "n": n, "rate": k / n if n else None, "ci95": wilson(k, n)}


def evaluate(
    predictions: Iterable[Mapping[str, Any]], key: Iterable[Mapping[str, Any]], tgts: Mapping[str, Target]
) -> dict[str, Any]:
    """Accuracy of the frozen links against the key, exact and by DAC category, with Wilson intervals.

    - exact: the link is the key's label (pairs whose key is unsure are left out);
    - category: the link falls in the key's DAC category, or both say none;
    - group: the same, one level up (121 and 120 are both Health), to show near misses;
    - precision: of the links written to the graph (not none), how many fall in the key's category;
    - coverage: of the concepts the key links to a category, how many get a link in that category."""
    pred = {p["concept"]: p["label"] for p in predictions}
    exact = cat = grp = written = written_ok = linkable = found = 0
    n_exact = n_cat = 0
    errors = []
    for k in key:
        cid = k["concept"]
        if cid not in pred:
            msg = f"no prediction for {cid}"
            raise ValueError(msg)
        p, pc = pred[cid], category(pred[cid], tgts)
        if k["label"] != UNSURE:
            n_exact += 1
            exact += p == k["label"]
        if k["category"] != UNSURE:
            n_cat += 1
            ok = pc == k["category"]
            cat += ok
            grp += group(pc, tgts) == group(k["category"], tgts)
            if p != NONE:
                written += 1
                written_ok += ok
            if k["category"] != NONE:
                linkable += 1
                found += ok
            if not ok:
                errors.append(
                    {"concept": cid, "predicted": p, "key": k["label"], "key_category": k["category"]}
                )
    return {
        "concepts": len(pred),
        "exact": _rate(exact, n_exact),
        "category": _rate(cat, n_cat),
        "group": _rate(grp, n_cat),
        "precision": _rate(written_ok, written),
        "coverage": _rate(found, linkable),
        "errors": sorted(errors, key=lambda e: e["concept"]),
    }


def usage_coverage(items: Iterable[Concept], links: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Coverage by use, not by concept (D-016 audit, finding 4).

    Of the projects' uses of each sector and theme, how many fall on a concept the graph links to a DAC code.
    A concept with no link, or with ``none``, counts as not linked."""
    linked = {str(r["concept"]) for r in links if r["label"] != NONE}
    out: dict[str, Any] = {}
    for kind in ("sector", "theme", "all"):
        mine = [c for c in items if kind in ("all", c.kind)]
        uses = sum(c.uses for c in mine)
        hit = sum(c.uses for c in mine if c.id in linked)
        out[kind] = {"uses": uses, "linked": hit, "share": round(hit / uses, 4) if uses else None}
    return out


# ------------------------------------------------------------------------------------------------------ files


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def as_row(obj: Concept | Target | Prediction) -> dict[str, Any]:
    return {k: list(v) if isinstance(v, tuple) else v for k, v in asdict(obj).items()}


def read_concepts(path: Path) -> list[Concept]:
    return [
        Concept(**{**r, "path": tuple(r["path"]), "projects": tuple(r["projects"])}) for r in read_jsonl(path)
    ]


def read_targets(path: Path) -> dict[str, Target]:
    return {r["id"]: Target(**r) for r in read_jsonl(path)}


def frozen_links(folder: Path) -> tuple[dict[str, str], dict[str, Target] | None]:
    """The published links (concept id to label) and the targets they name, or nothing before any key."""
    if not (folder / LINKS).is_file():
        return {}, None
    links = {r["concept"]: r["label"] for r in read_jsonl(folder / LINKS)}
    tgts = read_targets(folder / TARGETS)
    for label in links.values():
        check_label(label, tgts)
    return links, tgts


def dac_list(tgts: Mapping[str, Target]) -> str:
    """The labellers' list of DAC codes: each category under its group, each code under its category."""
    lines = ["DAC purpose codes (IATI Sector code list, CC BY 4.0, IATI Standard), by group and category"]
    cats = sorted((t for t in tgts.values() if t.level == 3), key=lambda t: t.code)
    for t in cats:
        is_group = group(t.code, tgts) == t.code and not any(
            u.level == 5 and u.category == t.code for u in tgts.values()
        )
        kind = "GROUP" if is_group else "CATEGORY"
        head = group(t.code, tgts)
        under = f" (in group {head})" if head != t.code else ""
        bag = "  [grab-bag: never a cover, rule 8]" if t.code in GRAB_BAGS else ""
        lines += ["", f"{kind} dac3:{t.code}  {t.name}{under}{bag}"]
        lines += [f"    dac5:{u.code}  {u.name}" for u in sorted(tgts.values(), key=lambda u: u.code)
                  if u.level == 5 and u.category == t.code]  # fmt: skip
    return "\n".join(lines) + "\n"


def labelling_items(items: Iterable[Concept]) -> list[dict[str, Any]]:
    """What a labeller sees of each concept: no score, no prediction."""
    return [
        {"concept": c.id, "kind": c.kind, "name": c.name, "broader": list(c.path),
         "projects_using_it": c.uses, "example_projects": list(c.projects)}
        for c in items
    ]  # fmt: skip


# ------------------------------------------------------------------------------------------------ the runs

METHOD = "method.json"
ROUNDS = ("ai-round-1.jsonl", "ai-round-2.jsonl")


class LabelError(ValueError):
    """Labels that do not fit their split: a missing, extra or repeated concept, or a code not in the list."""


def gold_dir(split: str, folder: Path = ENRICH_DIR) -> Path:
    return folder / f"gold-{split}"


def key_from_rounds(
    first: Sequence[Mapping[str, Any]], second: Sequence[Mapping[str, Any]], items: Sequence[Concept],
    tgts: Mapping[str, Target],
) -> list[dict[str, Any]]:  # fmt: skip
    """The answer key of one split, by the rule fixed before any score: what both rounds say, else unsure."""
    want = [c.id for c in items]
    for name, rows in (("round 1", first), ("round 2", second)):
        got = [r["concept"] for r in rows]
        if got != want:
            msg = f"{name} does not label exactly the split's {len(want)} concepts in order"
            raise LabelError(msg)
        for r in rows:
            try:
                check_label(r["label"], tgts)
            except ValueError as exc:
                raise LabelError(f"{name}, {r['concept']}: {exc}") from exc
    key = []
    for a, b in zip(first, second, strict=True):
        exact, cat = consensus(a["label"], b["label"], tgts)
        key.append({"concept": a["concept"], "label": exact, "category": cat, "round_1": a["label"],
                    "round_2": b["label"]})  # fmt: skip
    return key


def agreement(key: Sequence[Mapping[str, Any]], tgts: Mapping[str, Target]) -> dict[str, Any]:
    """How often the two rounds agree: on the exact label, the category and the group."""
    n = len(key)
    groups = sum(
        group(category(k["round_1"], tgts), tgts) == group(category(k["round_2"], tgts), tgts) for k in key
    )
    return {
        "items": n,
        "exact": sum(k["label"] != UNSURE for k in key),
        "category": sum(k["category"] != UNSURE for k in key),
        "group": groups,
        "kappa_exact": _kappa([(k["round_1"], k["round_2"]) for k in key]),
    }


# ----------------------------------------------------------------------------------------- the owner's check

SPOT_DIR = "spot-check"
SPOT_SAMPLE = "sample.jsonl"
SPOT_CHECKS = "checks.jsonl"
SPOT_SIZE = 30
VERDICTS = ("correct", "wrong", "unsure")


def links_id(links: Iterable[Mapping[str, Any]]) -> str:
    """A short fingerprint of the published links: a spot-check holds only for the links it was drawn from."""
    body = json.dumps(sorted((r["concept"], r["label"]) for r in links), separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()[:12]


def spot_sample(
    links: Sequence[Mapping[str, Any]], items: Mapping[str, Concept], tgts: Mapping[str, Target],
    n: int = SPOT_SIZE, seed: int = SEED,
) -> list[dict[str, Any]]:  # fmt: skip
    """A seeded random draw of the links written to the graph, for the owner to judge one by one.

    The page shows the concept as the labellers saw it and the link as a reader of the graph would meet it;
    not how the link was reached (agreed, category or group), so the owner's verdict is not led."""
    sample_id = f"enrich-spot-{links_id(links)}"
    written = [r for r in links if r["label"] != NONE]
    drawn = sorted(written, key=lambda r: hashlib.sha256(f"{seed}|spot|{r['concept']}".encode()).hexdigest())
    out = []
    for r in drawn[:n]:
        c = items[r["concept"]]
        level, _, code = r["label"].partition(":")
        t = tgts[f"{level}-{code}"]
        under = [
            u for u in sorted(tgts.values(), key=lambda u: u.code)
            if u.level == 5 and t.code in (u.category, group(u.category, tgts))  # none for a code
        ]  # fmt: skip
        out.append({
            "sample_id": sample_id, "concept": c.id, "kind": c.kind, "name": c.name, "broader": list(c.path),
            "projects_using_it": c.uses, "example_projects": list(c.projects), "link": r["label"],
            "relation": "close match" if t.level == 5 else "broad match", "target_name": t.name,
            "target_category": "" if t.level == 3 else t.category_name,
            "codes_under": [f"{u.code} {u.name}" for u in under],
        })  # fmt: skip
    return sorted(out, key=lambda r: r["concept"])


def spot_score(checks: Sequence[Mapping[str, Any]], sample: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The owner's verdicts on the drawn links: the share correct of those judged correct or wrong.

    Refused (LabelError) if a verdict is for another draw, a link not drawn, or a link that has since
    changed; a check of fewer than every drawn link is reported as partial."""
    drawn = {r["concept"]: r for r in sample}
    seen: set[str] = set()
    tally: Counter[str] = Counter()
    for i, c in enumerate(checks, 1):
        where = f"spot-check line {i}"
        d = drawn.get(c.get("concept", ""))
        if d is None or c.get("sample_id") != d["sample_id"]:
            msg = f"{where}: not a link of this draw ({c.get('concept')!r}, {c.get('sample_id')!r})"
            raise LabelError(msg)
        if c.get("link") != d["link"]:
            raise LabelError(f"{where}: {d['concept']} was checked as {c.get('link')!r}, now {d['link']!r}")
        if c.get("verdict") not in VERDICTS:
            raise LabelError(f"{where}: unknown verdict {c.get('verdict')!r}")
        if d["concept"] in seen:
            raise LabelError(f"{where}: {d['concept']} checked twice")
        seen.add(d["concept"])
        tally[c["verdict"]] += 1
    return {
        "drawn": len(drawn),
        "checked": len(seen),
        "complete": len(seen) == len(drawn),
        **{v: tally[v] for v in VERDICTS},
        "precision": _rate(tally["correct"], tally["correct"] + tally["wrong"]),
        "wrong_links": sorted(c["concept"] for c in checks if c["verdict"] == "wrong"),
    }


def _kappa(pairs: Sequence[tuple[str, str]]) -> float | None:
    """Cohen's kappa of two raters over the same items."""
    n = len(pairs)
    if n == 0:
        return None
    observed = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(ca[k] * cb[k] for k in ca) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)
