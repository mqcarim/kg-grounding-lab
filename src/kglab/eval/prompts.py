"""Prompt templates (``eval/prompts/*.txt``) and the one answer schema every arm is held to.

``instruction.txt`` is the one instruction EVAL_DESIGN section 1 gives every arm with every question: answer
from your sources, and abstain when they do not state the answer. Each arm adds its own template, which
places the question (and, for the retrieval arms, the sources); ``closed_book.txt`` adds no sources. The
``kg_sparql`` arm has three: ``kg_sparql_generate.txt`` (the schema, the examples and the question),
``kg_sparql_retry.txt`` (a failed check's message) and ``kg_sparql_verbalise.txt`` (the query's result and the
question); its generation calls reply in :data:`SPARQL_SCHEMA`, its last call in the one answer schema. The
``vector`` arm has one, ``vector.txt`` (the retrieved sources and the question).

A template is read once per process (a run's prompts cannot change part way through) and identified by the
SHA-256 of its bytes. The files are checked out with LF endings
(``.gitattributes``), and a template holding a carriage return is refused, so the hash is the same on every
platform.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from kglab import paths
from kglab.eval import EvalError, canonical, sha256_text

PROMPTS_DIR = paths.REPO / "eval" / "prompts"
INSTRUCTION = "instruction"
QUESTION_SLOT = "{question}"

# The server holds the reply to the schema while it is written (a grammar), so these caps cannot be
# broken, only reached: a string at its cap is cut. Each is in characters, the grammar's unit, and set so
# that the word caps (D-001 item 4 and the write-time screen: 25 words a string, 50 words of quotes in all)
# are rarely reached first; those are still checked when a record is written. A gold set holds at most 10
# values (kglab.feasibility.templates.MAX_SET), so the answer's cap never cuts a correct set. Set on dev
# (EVAL_DESIGN section 1, "Tuning on dev"): the as-built schema had none, 16 of the vector arm's 66 answers
# broke the quote caps, and a reply that kept repeating itself stopped a hybrid_ppr run. At 150 characters
# seven quotes of 26 to 29 words still fitted, so a quote's cap is 125: 25 words fit in it only when they
# average under four letters. At 125, with the instruction's 25 words, about a quarter of the quotes
# reached the cap and were cut (step 5's second review), so the instruction asks for 20 words, and the
# record still checks 25. That changed nothing measurable: 30% of quotes were still cut in the three-repeat
# runs (vector 72 of 241, hybrid_ppr 72 of 230). It is kept, as it changes no score (a cut quote is still a
# verbatim prefix, and quotes are not scored) and the instruction is every arm's. A cited id is written
# alone: hybrid_ppr's facts write a resource as "id [label]", and 8 to 10 such citations a run were cut at
# 100 characters, so the arms whose sources carry labels are told to cite the id without it; none was cut
# in the three-repeat runs.
ANSWER_ITEMS, ANSWER_CHARS = 20, 200
CITATION_ITEMS, CITATION_CHARS = 10, 100
QUOTE_ITEMS, QUOTE_CHARS = 2, 125


def _capped(items: int, chars: int) -> dict[str, Any]:
    return {"type": "array", "maxItems": items, "items": {"type": "string", "maxLength": chars}}


ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answer": _capped(ANSWER_ITEMS, ANSWER_CHARS),
        "abstain": {"type": "boolean"},
        "citations": _capped(CITATION_ITEMS, CITATION_CHARS),
        "quotes": _capped(QUOTE_ITEMS, QUOTE_CHARS),
    },
    "required": ["answer", "abstain", "citations", "quotes"],
    "additionalProperties": False,
}
SCHEMA_SHA = sha256_text(canonical(ANSWER_SCHEMA))


class MalformedAnswerError(EvalError):
    """The model's output is not an answer of :data:`ANSWER_SCHEMA`."""


def template_path(name: str, folder: Path | None = None) -> Path:
    return (folder or PROMPTS_DIR) / f"{name.removesuffix('.txt')}.txt"


_READ: dict[Path, bytes] = {}


def template_bytes(name: str, folder: Path | None = None) -> bytes:
    """The template file's bytes, read once per process: a run uses the templates as they were at its first
    call, so a template edited while a run is going cannot change the run part way through."""
    path = template_path(name, folder).resolve()
    if path not in _READ:
        _READ[path] = path.read_bytes()
    data = _READ[path]
    if b"\r" in data:
        msg = f"prompt template {name} holds a carriage return; templates are LF only"
        raise EvalError(msg)
    return data


def template_sha(name: str, folder: Path | None = None) -> str:
    """The SHA-256 of a template file's bytes."""
    return hashlib.sha256(template_bytes(name, folder)).hexdigest()


def template_text(name: str, folder: Path | None = None) -> str:
    return template_bytes(name, folder).decode("utf-8")


def combined_sha(names: Sequence[str], folder: Path | None = None) -> str:
    """One hash for the templates a prompt is built from: the SHA-256 of the canonical JSON of
    ``[[name, template_sha], ...]`` in the order given."""
    return sha256_text(canonical([[n, template_sha(n, folder)] for n in names]))


def fill(template: str, question: str) -> str:
    """The template with the question in its one ``{question}`` slot (no other formatting is applied, so a
    brace in a question is kept as it is)."""
    if template.count(QUESTION_SLOT) != 1:
        msg = f"a template must hold {QUESTION_SLOT} exactly once"
        raise EvalError(msg)
    return template.replace(QUESTION_SLOT, question)


def fill_slots(template: str, values: Mapping[str, str]) -> str:
    """The template with each ``{name}`` of ``values`` filled. Each slot must appear exactly once; the
    filling is one pass, so a brace in a filled value (a query, a question) is never read as a slot, and any
    other brace in the template is kept as it is."""
    for name in values:
        if template.count("{" + name + "}") != 1:
            msg = f"a template must hold {{{name}}} exactly once"
            raise EvalError(msg)
    pattern = re.compile("|".join(re.escape("{" + n + "}") for n in values))
    return pattern.sub(lambda m: values[m.group(0)[1:-1]], template)


def _strings(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def parse_answer(content: str) -> dict[str, Any]:
    """The answer in the model's output, checked against :data:`ANSWER_SCHEMA`. Raises
    :class:`MalformedAnswerError` with a reason that quotes none of the output."""
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        msg = f"not JSON ({exc.msg} at character {exc.pos})"
        raise MalformedAnswerError(msg) from None
    if not isinstance(data, dict):
        msg = f"not a JSON object but a {type(data).__name__}"
        raise MalformedAnswerError(msg)
    required = ANSWER_SCHEMA["required"]
    if missing := [k for k in required if k not in data]:
        msg = f"missing field(s): {', '.join(missing)}"
        raise MalformedAnswerError(msg)
    if extra := sorted(k for k in data if k not in required):
        msg = f"{len(extra)} field(s) the schema does not allow"
        raise MalformedAnswerError(msg)
    if not isinstance(data["abstain"], bool):
        msg = "abstain is not a boolean"
        raise MalformedAnswerError(msg)
    if bad := [k for k in ("answer", "citations", "quotes") if not _strings(data[k])]:
        msg = f"not a list of strings: {', '.join(bad)}"
        raise MalformedAnswerError(msg)
    return {k: data[k] for k in required}


SPARQL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"sparql": {"type": "string"}},
    "required": ["sparql"],
    "additionalProperties": False,
}
SPARQL_SCHEMA_SHA = sha256_text(canonical(SPARQL_SCHEMA))


def parse_sparql(content: str) -> dict[str, Any]:
    """The query in a ``kg_sparql`` generation reply, checked against :data:`SPARQL_SCHEMA` (one non-empty
    ``sparql`` string). Raises :class:`MalformedAnswerError` with a reason that quotes none of the output."""
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        msg = f"not JSON ({exc.msg} at character {exc.pos})"
        raise MalformedAnswerError(msg) from None
    if not isinstance(data, dict):
        msg = f"not a JSON object but a {type(data).__name__}"
        raise MalformedAnswerError(msg)
    if set(data) != {"sparql"}:
        msg = "not exactly one field, sparql"
        raise MalformedAnswerError(msg)
    if not isinstance(data["sparql"], str) or not data["sparql"].strip():
        msg = "sparql is not a non-empty string"
        raise MalformedAnswerError(msg)
    return {"sparql": data["sparql"]}


def messages(system: str, user: str) -> list[Mapping[str, str]]:
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
