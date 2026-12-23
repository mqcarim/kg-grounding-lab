"""The few-shot examples of the ``kg_sparql`` arm: questions with their gold SPARQL.

**The pool.** Every dev question whose template has a gold query (categories a to d and f; (e) has none),
with the template's gold query bound to the question's slots by a ``VALUES`` row placed first in its
``WHERE``; and every competency-question fixture (``tests/cq/*.rq``), its question taken from the header
comment. ``PREFIX`` lines that the arm predeclares are dropped, and a ``SELECT`` without aggregates that has
no ``LIMIT`` gets ``LIMIT 100``, so each example meets the rules the prompt states. An example's family is its
question's family; a fixture is a family of its own (``cq:<file stem>``).

**The choice** (EVAL_DESIGN section 5, D-033: no example from the asked question's family). For a question,
the candidates are the pool's examples whose family is neither the question's nor, for an (f) family and the
(a) family of its answerable twin, the twin's (the two ask the same thing of the graph and share a gold
query), nor the competency-question fixture the question's template was written from (its ``cq``, as
``CQ01`` names ``tests/cq/cq01-*.rq``: the fixture asks the template's question of the graph). They are taken
in the order of ``sha256(question_id + "\\n" + example_id)``, at most one per family,
until there are :data:`K`. The order is fixed by the ids, so the same question always gets the same examples,
and different questions get different ones.
"""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from kglab import paths
from kglab.eval import EvalError, canonical, sha256_text
from kglab.eval.sparql_check import analyse
from kglab.namespaces import DOCUMENT, KGV, ORGANISATION, PREFIXES, PROJECT, SOURCE_PROJECT

K = 4
EXAMPLE_LIMIT = 100
DEV_QUESTIONS = paths.REPO / "data" / "questions" / "v1" / "dev.jsonl"
TEMPLATES_DIR = paths.REPO / "eval" / "templates"
CQ_DIR = paths.REPO / "tests" / "cq"
# A slot's value is the local part of an IRI (or a literal); its type says which namespace.
SLOT_NAMESPACES = {
    "project": str(PROJECT),
    "adb-activity": str(PROJECT),
    "document": str(DOCUMENT),
    "adb-project": str(SOURCE_PROJECT),
    "registry-organisation": str(ORGANISATION),
    "publisher": str(ORGANISATION),
    "country": str(KGV),
    "currency": str(KGV),
    "concept": str(KGV),  # concept:dac, concept:sector, concept:theme, concept:policy-marker
}
_WHERE = re.compile(r"\bWHERE\s*\{", re.IGNORECASE)
_PREFIX_LINE = re.compile(r"^\s*PREFIX\s+(\w*):\s*<([^>]*)>\s*$", re.IGNORECASE)
_PLAIN = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*[A-Za-z0-9_-]|[A-Za-z0-9_]")


class ExampleError(EvalError):
    """A dev question or fixture that cannot be made into an example."""


@dataclass(frozen=True)
class Example:
    id: str  # a dev question's id, or cq:<file stem>
    family: str
    question: str
    sparql: str

    def as_list(self) -> list[str]:
        return [self.id, self.family, self.question, self.sparql]


@dataclass(frozen=True)
class Template:
    id: str
    family: str
    category: str
    slots: tuple[tuple[str, str], ...]  # (name, type)
    gold: str
    answerable: str | None  # an (f) template's answerable twin
    cq: str | None = None  # the competency question it was written from ("CQ01"), if any


def read_templates(folder: Path = TEMPLATES_DIR) -> dict[str, Template]:
    """Each template's id, family, slots, gold query and twin (``eval/templates``, read only)."""
    found = {}
    for path in sorted(folder.glob("*/*.toml")):
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        found[data["id"]] = Template(
            id=data["id"],
            family=data["family"],
            category=data["category"],
            slots=tuple((s["name"], s["type"]) for s in data.get("slots", [])),
            gold=str(data.get("sparql", {}).get("gold", "")),
            answerable=data.get("answerable"),
            cq=data.get("cq"),
        )
    return found


def twins(templates: Mapping[str, Template], fixtures: Iterable[str] = ()) -> dict[str, frozenset[str]]:
    """Each family to the families never shown with it: its answerable twins, both ways ((f) to (a) and (a)
    to (f)), and the fixture family (``cq:<stem>``, of the ``fixtures`` stems) of the competency question its
    template was written from."""
    out: dict[str, set[str]] = {}
    stems = sorted(fixtures)
    for t in templates.values():
        if t.answerable and t.answerable in templates:
            other = templates[t.answerable].family
            out.setdefault(t.family, set()).add(other)
            out.setdefault(other, set()).add(t.family)
        if t.cq:
            prefix = t.cq.lower() + "-"
            for stem in stems:
                if stem.startswith(prefix):
                    out.setdefault(t.family, set()).add(f"cq:{stem}")
    return {k: frozenset(v) for k, v in out.items()}


def slot_term(kind: str, value: str) -> str:
    """A slot's value as a SPARQL term: a prefixed name where it reads as one, else a full IRI."""
    namespace = SLOT_NAMESPACES.get(kind.split(":", maxsplit=1)[0])
    if namespace is None:
        msg = f"slot type {kind!r} has no namespace for examples"
        raise ExampleError(msg)
    for name, ns in PREFIXES.items():
        if ns == namespace and _PLAIN.fullmatch(value):
            return f"{name}:{value}"
    return f"<{namespace}{value}>"


def strip_prefixes(text: str, prefixes: Mapping[str, str] = PREFIXES) -> str:
    """The query without the ``PREFIX`` lines that ``prefixes`` predeclares (with the same IRI)."""
    kept = []
    for line in text.splitlines():
        m = _PREFIX_LINE.match(line)
        if m and prefixes.get(m.group(1)) == m.group(2):
            continue
        kept.append(line.rstrip())
    return "\n".join(kept).strip()


def with_limit(text: str) -> str:
    """``text`` with ``LIMIT 100`` added if it is a SELECT without aggregates and without a LIMIT."""
    a = analyse(text)
    if a.form == "SELECT" and not a.aggregate and a.limit is None:
        return f"{text}\nLIMIT {EXAMPLE_LIMIT}"
    return text


def bind(template: Template, slots: Mapping[str, str]) -> str:
    """The template's gold query with its slots bound by a ``VALUES`` row placed first in its ``WHERE``."""
    if not template.gold:
        msg = f"template {template.id} has no gold query"
        raise ExampleError(msg)
    names = [n for n, _ in template.slots]
    if sorted(names) != sorted(slots):
        msg = f"template {template.id} has slots {names}, the question {sorted(slots)}"
        raise ExampleError(msg)
    terms = [slot_term(kind, slots[name]) for name, kind in template.slots]
    if len(names) == 1:
        values = f"VALUES ?{names[0]} {{ {terms[0]} }}"
    else:
        values = "VALUES (" + " ".join(f"?{n}" for n in names) + ") { (" + " ".join(terms) + ") }"
    m = _WHERE.search(template.gold)
    if m is None:
        msg = f"template {template.id}: no WHERE in its gold query"
        raise ExampleError(msg)
    return template.gold[: m.end()] + f" {values} " + template.gold[m.end() :].lstrip()


def dev_examples(
    questions: Path = DEV_QUESTIONS, templates: Mapping[str, Template] | None = None
) -> list[Example]:
    """An example per dev question whose template has a gold query, in file order."""
    templates = templates if templates is not None else read_templates()
    out = []
    for line in questions.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        t = templates.get(row["template"])
        if t is None:
            msg = f"question {row['id']}: unknown template {row['template']}"
            raise ExampleError(msg)
        if not t.gold:
            continue
        sparql = with_limit(strip_prefixes(bind(t, row["slots"])))
        out.append(Example(row["id"], row["family"], row["question"], sparql))
    return out


def cq_example(path: Path) -> Example:
    """A competency-question fixture: the question from its header comment, the query below it."""
    header: list[str] = []
    body: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#@"):
            continue
        if line.startswith("#"):
            if not body:
                header.append(line.lstrip("#").strip())
            continue
        body.append(line)
    text = " ".join(header)
    _, sep, question = text.partition("): ")
    if not sep or not question:
        msg = f"{path.name}: no question in its header"
        raise ExampleError(msg)
    return Example(
        f"cq:{path.stem}", f"cq:{path.stem}", question, with_limit(strip_prefixes("\n".join(body)))
    )


def cq_examples(folder: Path = CQ_DIR) -> list[Example]:
    return [cq_example(p) for p in sorted(folder.glob("cq*.rq"))]


@dataclass(frozen=True)
class Pool:
    examples: tuple[Example, ...]
    twins: Mapping[str, frozenset[str]]

    @property
    def sha256(self) -> str:
        """The SHA-256 of the canonical JSON of every example (id, family, question, query) and the twins."""
        twins = {k: sorted(v) for k, v in sorted(self.twins.items())}
        return sha256_text(canonical({"examples": [e.as_list() for e in self.examples], "twins": twins}))

    def excluded(self, family: str) -> frozenset[str]:
        return frozenset({family, *self.twins.get(family, ())})

    def choose(self, question_id: str, family: str, k: int = K) -> tuple[Example, ...]:
        """The ``k`` examples for one question (see the module docstring)."""
        excluded = self.excluded(family)

        def rank(e: Example) -> str:
            return hashlib.sha256(f"{question_id}\n{e.id}".encode()).hexdigest()

        chosen: list[Example] = []
        families: set[str] = set()
        for e in sorted(self.examples, key=rank):
            if e.family in excluded or e.family in families:
                continue
            chosen.append(e)
            families.add(e.family)
            if len(chosen) == k:
                break
        return tuple(chosen)


def load_pool(
    questions: Path = DEV_QUESTIONS, templates_dir: Path = TEMPLATES_DIR, cq_dir: Path = CQ_DIR
) -> Pool:
    templates = read_templates(templates_dir)
    examples = [*dev_examples(questions, templates), *cq_examples(cq_dir)]
    if len({e.id for e in examples}) != len(examples):
        msg = "two examples share an id"
        raise ExampleError(msg)
    fixtures = [e.id.removeprefix("cq:") for e in examples if e.id.startswith("cq:")]
    return Pool(tuple(examples), twins(templates, fixtures))


def render(examples: Sequence[Example] | Iterable[Example]) -> str:
    """The examples as the prompt shows them."""
    return "\n\n".join(f"Question: {e.question}\nQuery:\n{e.sparql}" for e in examples)
