"""The ``kg_sparql`` arm (EVAL_DESIGN sections 1 and 5): LLM-written SPARQL over the knowledge graph as built.

One question and repeat, in order:

1. **generate**: the shared instruction (system), then ``kg_sparql_generate.txt`` with the schema text
   (:mod:`kglab.eval.kg_schema`), :data:`~kglab.eval.fewshot.K` examples (:mod:`kglab.eval.fewshot`) and the
   question. The reply is held to :data:`~kglab.eval.prompts.SPARQL_SCHEMA`, ``{"sparql": "..."}``.
2. The validator (:mod:`kglab.eval.sparql_check`): format, syntax, form, terms, domain and range, ``LIMIT``;
   then the query runs on the graph (10 s); an empty result must pass the admissibility check.
3. **retry**, only if a check failed: the same messages, the reply (unless it did not parse) and
   ``kg_sparql_retry.txt`` with the failed checks' messages and, from the schema alone (:func:`hints`), the
   nearest classes or properties to a term misused or unknown as one, and the domain and range of a property
   a failed check names; at most one. Its query goes through step 2.
4. The final query is **valid** if it passed every check (EVAL_DESIGN section 5). If it is not, the outcome is
   ``invalid`` (a pipeline failure: scored 0, no abstention credit). If it is valid and its result is empty,
   the outcome is an abstention, with no verbaliser call (the step records why). Otherwise:
5. **verbalise**: the shared instruction, then ``kg_sparql_verbalise.txt`` with the result (at most
   :data:`ROWS_SHOWN` rows as a table of normalised values, each resource followed by its ``skos:prefLabel``
   or ``rdfs:label``) and the question; the reply is the one answer schema, and the arm's answer.

Each call is cached under the D-001 key with its ``stage`` in ``params``; the corpus hash is the store's
(``store_nquads_sha256``). The retry's key adds the generation's key and the SHA-256 of the message it was
shown; the verbaliser's adds the SHA-256 of the query and of the table. The item record holds, per attempt,
the query's SHA-256 and length, its form, every failed check, the row count and whether the result was empty
(its execution time apart, under ``timings``), never the prompt.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pyoxigraph as ox
from rdflib.term import URIRef

from kglab.eval import canonical, context, fewshot, kg_schema, prompts, sha256_text
from kglab.eval.arms import BASE_STATUSES, Messages, Model, Outcome, Question
from kglab.eval.cache import Record
from kglab.eval.kg import ROW_CAP, Execution, KnowledgeGraph, report_sha
from kglab.eval.kg_schema import RDF_TYPE, XSD, Schema, compact
from kglab.eval.sparql_check import (
    MAX_LIMIT,
    Analysis,
    Failure,
    Terms,
    UnreadableQueryError,
    admissibility_failures,
    analyse,
    parse_failure,
    show,
    static_failures,
)
from kglab.feasibility import answers
from kglab.namespaces import PREFIXES

NAME = "kg_sparql"
GENERATE, RETRY, VERBALISE = "kg_sparql_generate", "kg_sparql_retry", "kg_sparql_verbalise"
TEMPLATES = (prompts.INSTRUCTION, GENERATE, RETRY, VERBALISE)
TIMEOUT_S = 10.0  # EVAL_DESIGN section 5
RETRIES = 1
ROWS_SHOWN = 50  # rows of the result the verbaliser sees
CELL_CHARS = 200  # characters of one value the verbaliser sees
# Raise when a check of kglab.eval.sparql_check changes what it accepts. 2: a node's type is judged by its
# most specific types (kg_schema.Schema.compatible). 3: LIMIT 0 refused; a required FILTER's equality
# constants checked as pattern constants are.
VALIDATOR_VERSION = 3
# Raise when the retry message changes. 2 (D-034, round 6): hints from the schema after the checks' messages.
FEEDBACK_VERSION = 2
NEAREST = 3  # schema terms suggested for one misused or unknown term
MESSAGE_CHARS = 600  # the retry message's length with its hints; the checks' messages are never cut
ABSTAIN: dict[str, Any] = {"answer": [], "abstain": True, "citations": [], "quotes": []}
FORMAT_MESSAGE = 'the reply was not one JSON object with a non-empty "sparql" string'


@dataclass(frozen=True)
class Attempt:
    """One query through the validator and, if it got that far, the graph."""

    record: Record
    query: str | None
    failures: tuple[Failure, ...]
    analysis: Analysis | None = None
    execution: Execution | None = None

    @property
    def valid(self) -> bool:
        return not self.failures

    def step(self, stage: str) -> dict[str, Any]:
        ex = self.execution
        rows = None if ex is None or ex.timed_out or ex.error else len(ex.rows)
        return {
            "stage": stage,
            "address": self.record.key,
            "status": self.record.status,
            "query_sha256": None if self.query is None else sha256_text(self.query),
            "query_chars": None if self.query is None else len(self.query),
            "form": None if self.analysis is None else self.analysis.form,
            "valid": self.valid,
            "failed": [f.as_dict() for f in self.failures],
            "ran": ex is not None,
            "rows": rows,
            "truncated": None if ex is None else ex.truncated,
            "empty": None if rows is None else ex is not None and ex.empty,
        }


def feedback(failures: tuple[Failure, ...], hinted: Sequence[str] = ()) -> str:
    """The message the retry is shown: each failed check, by name, then the hints, one a line, as many whole
    lines as keep the message within :data:`MESSAGE_CHARS` (the checks' messages are kept whole)."""
    lines = ["; ".join(f"[{f.check}] {f.message}" for f in failures)]
    for line in dict.fromkeys(hinted):
        if sum(len(x) + 1 for x in lines) + len(line) > MESSAGE_CHARS:
            break
        lines.append(line)
    return "\n".join(lines)


def shown_terms(text: str) -> frozenset[str]:
    """The terms a schema text writes, in their compact forms (``kgl:Project``, ``<...>``)."""
    return frozenset(re.findall(r"<[^>\s]+>|[A-Za-z][\w-]*:[A-Za-z_][\w-]*", text))


def similarity(a: str, b: str) -> float:
    """How alike two terms are: the Ratcliff-Obershelp ratio (:class:`difflib.SequenceMatcher`) of their
    local names, case-folded, from 0 to 1."""
    return difflib.SequenceMatcher(None, _local(a), _local(b), autojunk=False).ratio()


def _local(shown: str) -> str:
    return shown.rsplit(":", 1)[-1].casefold()


def nearest(term: str, candidates: Iterable[str], n: int = NEAREST) -> list[str]:
    """The ``n`` candidates most like ``term`` by :func:`similarity` of their compact forms (as the schema
    text writes them), ties in the order of those forms."""
    shown = compact(term)
    return sorted((compact(c) for c in candidates), key=lambda c: (-similarity(shown, c), c))[:n]


def hints(
    failures: tuple[Failure, ...],
    analysis: Analysis | None,
    schema: Schema,
    terms: Terms,
    shown: frozenset[str],
) -> list[str]:
    """What the retry is told beyond the checks' messages (D-034, item 1), from the schema alone, never a
    literal or an instance from the graph: for a term used as a property or a class that the graph does not
    hold as one, the :data:`NEAREST` properties or classes of the schema text (``shown``, its terms); for a
    property a failed check names, each pattern of the query that uses it, with the property's domain and
    range. :func:`feedback` keeps the message to :data:`MESSAGE_CHARS`."""
    if analysis is None or not failures:
        return []
    out: list[str] = []
    used_as_property = {str(p.p) for p in analysis.patterns if isinstance(p.p, URIRef)}
    used_as_class = {str(p.o) for p in analysis.patterns if str(p.p) == RDF_TYPE and isinstance(p.o, URIRef)}
    properties = [c for c in schema.properties if compact(c) in shown]
    classes = [c for c in schema.classes if compact(c) in shown]
    for iri in sorted(used_as_property - terms.predicates):
        out.append(
            f"{compact(iri)} is not a property; the nearest are " + ", ".join(nearest(iri, properties))
        )
    for iri in sorted(used_as_class - terms.classes):
        out.append(f"{compact(iri)} is not a class; the nearest are " + ", ".join(nearest(iri, classes)))
    named = " ".join(f.message for f in failures if f.check in ("admissibility", "domain-range"))
    for prop in sorted(used_as_property & set(schema.properties)):
        if f" {compact(prop)} " not in f" {named} ".replace(",", " ").replace(";", " "):
            continue
        for p in analysis.patterns:
            if str(p.p) == prop:
                out.append(f"in {show(p.s)} {compact(prop)} {show(p.o)}: {_ends(schema.properties[prop])}")
    return list(dict.fromkeys(out))


def _ends(declared: kg_schema.Property) -> str:
    domain = compact(declared.domain) if declared.domain else "any"
    if declared.range is None:
        target = "any"
    elif declared.range.startswith(XSD):
        target = f"a literal ({compact(declared.range)})"
    else:
        target = compact(declared.range)
    return f"{compact(declared.iri)} goes from {domain} to {target}"


def _cell(term: Any, graph: KnowledgeGraph, chars: int) -> str:
    if term is None:
        return "-"
    if isinstance(term, ox.BlankNode):
        return "[blank node]"
    try:
        text = answers.term(term)
    except answers.AnswerError:
        text = str(term)
    if isinstance(term, ox.NamedNode) and (label := graph.label(term.value)):
        text = f"{text} [{label}]"
    text = " ".join(text.split())
    return text if len(text) <= chars else text[: chars - 1] + "…"


def table(
    ex: Execution,
    graph: KnowledgeGraph,
    *,
    rows_shown: int,
    cell_chars: int,
    budget: int = context.SOURCE_CHARS,
) -> str:
    """The result as the verbaliser sees it: a header of variables, one line per row, values separated by
    `` | ``, and a last line with the count. At most ``rows_shown`` rows, and only as many as fit the shared
    context budget (:mod:`kglab.eval.context`) with the header and the count line."""
    if ex.boolean is not None:
        return f"ASK result: {'true' if ex.boolean else 'false'}"
    header = " | ".join(f"?{v}" for v in ex.variables)
    rows = [" | ".join(_cell(t, graph, cell_chars) for t in row) for row in ex.rows[:rows_shown]]
    count = f"{len(ex.rows)}{'+' if ex.truncated else ''} row(s)"
    room = budget - len(header) - len(f"({count}, the first {len(rows)} shown)") - 2
    shown = context.fit(rows, budget=room) if rows and room > 0 else ()
    if len(ex.rows) > len(shown):
        count += f", the first {len(shown)} shown"
    return "\n".join([header, *shown, f"({count})"])


@dataclass
class KgSparql:
    """The arm. :meth:`build` reads the repository's files; tests pass their own schema, pool and graph."""

    schema: kg_schema.Schema
    pool: fewshot.Pool
    corpus_manifest_sha: str
    open_graph: Callable[[], KnowledgeGraph]
    folder: Path | None = None  # the templates' folder; eval/prompts by default
    k: int = fewshot.K
    rows_shown: int = ROWS_SHOWN
    cell_chars: int = CELL_CHARS
    timeout_s: float = TIMEOUT_S
    name: str = NAME
    multi_call: bool = True
    statuses: tuple[str, ...] = (*BASE_STATUSES, "invalid")
    _graph: KnowledgeGraph | None = field(default=None, repr=False)

    @classmethod
    def build(cls) -> KgSparql:
        schema = kg_schema.load()
        return cls(
            schema=schema,
            pool=fewshot.load_pool(),
            corpus_manifest_sha=report_sha(),
            open_graph=lambda: KnowledgeGraph.open(schema),
        )

    @property
    def graph(self) -> KnowledgeGraph:
        """The graph, opened on first use (once per run)."""
        if self._graph is None:
            self._graph = self.open_graph()
        return self._graph

    @property
    def schema_text(self) -> str:
        return kg_schema.schema_text(self.schema)

    @property
    def shown_terms(self) -> frozenset[str]:
        """The terms the schema text writes: the only ones a retry hint suggests."""
        return shown_terms(self.schema_text)

    def template_shas(self) -> Mapping[str, str]:
        return {name: prompts.template_sha(name, self.folder) for name in TEMPLATES}

    @property
    def config(self) -> Mapping[str, Any]:
        return {
            "few_shot": {
                "k": self.k,
                "rule": "sha256(question_id + newline + example_id) order; one per family; not the question's"
                " family nor its (f)/(a) twin's",
                "pool_sha256": self.pool.sha256,
                "pool_size": len(self.pool.examples),
                "example_limit": fewshot.EXAMPLE_LIMIT,
            },
            "schema_text_sha256": sha256_text(self.schema_text),
            "schema_files": list(self.schema.files),
            "prefixes_sha256": sha256_text(canonical(PREFIXES)),
            "templates": dict(self.template_shas()),
            "sparql_schema_sha256": prompts.SPARQL_SCHEMA_SHA,
            "retries": RETRIES,
            "limit": {"max": MAX_LIMIT, "required_for": "SELECT without aggregates at the top level"},
            "timeout_s": self.timeout_s,
            "row_cap": ROW_CAP,
            "verbaliser": {
                "rows_shown": self.rows_shown,
                "cell_chars": self.cell_chars,
                "source_chars": context.SOURCE_CHARS,
            },
            "empty_and_admissible": "abstain without the verbaliser",
            "validator_version": VALIDATOR_VERSION,
            "retry_feedback": {
                "version": FEEDBACK_VERSION,
                "nearest": NEAREST,
                "message_chars": MESSAGE_CHARS,
            },
        }

    # ---------------------------------------------------------------------------------------------- prompts

    def _instruction(self) -> str:
        return prompts.template_text(prompts.INSTRUCTION, self.folder)

    def generation(self, question: Question) -> tuple[Messages, str, tuple[str, ...]]:
        """The generation messages, their template hash (templates, schema text, examples) and example ids."""
        examples = self.pool.choose(question.id, question.family, self.k)
        shown = fewshot.render(examples)
        user = prompts.fill_slots(
            prompts.template_text(GENERATE, self.folder),
            {"schema": self.schema_text, "examples": shown, "question": question.question},
        )
        sha = sha256_text(
            canonical(
                {
                    "templates": [
                        [n, prompts.template_sha(n, self.folder)] for n in (prompts.INSTRUCTION, GENERATE)
                    ],
                    "schema_text_sha256": sha256_text(self.schema_text),
                    "examples_sha256": sha256_text(shown),
                }
            )
        )
        return prompts.messages(self._instruction(), user), sha, tuple(e.id for e in examples)

    # ------------------------------------------------------------------------------------------- validation

    def attempt(self, record: Record) -> Attempt:
        """Run the checks on the query of ``record``; execute it if they pass."""
        if record.answer is None:
            return Attempt(record, None, (Failure("format", FORMAT_MESSAGE),))
        query = str(record.answer["sparql"])
        if failure := parse_failure(query):
            return Attempt(record, query, (failure,))
        try:
            analysis = analyse(query)
        except UnreadableQueryError as exc:
            message = f"the validator cannot read this query ({exc}); write it in plain SPARQL 1.1"
            return Attempt(record, query, (Failure("syntax", message),))
        found = static_failures(analysis, self.schema, self.graph.terms)
        if found:
            return Attempt(record, query, tuple(found), analysis)
        return self._run(record, query, analysis)

    def _run(self, record: Record, query: str, analysis: Analysis) -> Attempt:
        """Execute a query that passed the static checks; an empty result must be admissible."""
        graph = self.graph
        ex = graph.execute(query, timeout_s=self.timeout_s)
        found: list[Failure] = []
        if ex.timed_out:
            message = f"the query did not finish within {self.timeout_s:g} s; make it more selective"
            found.append(Failure("timeout", message))
        elif ex.error is not None:
            found.append(Failure("execution", f"the query failed while it ran: {ex.error}"))
        elif ex.empty:
            found = admissibility_failures(analysis, self.schema, graph.terms, graph)
        return Attempt(record, query, tuple(found), analysis, ex)

    # ------------------------------------------------------------------------------------------------ answer

    def answer(self, question: Question, model: Model) -> Outcome:
        messages, gen_sha, example_ids = self.generation(question)
        extra = {"examples": list(example_ids)}
        first = self.attempt(
            model(
                messages,
                schema=prompts.SPARQL_SCHEMA,
                parse=prompts.parse_sparql,
                template_sha=gen_sha,
                stage="generate",
                extra=extra,
            )
        )
        attempts = [("generate", first)]
        final = first
        if not first.valid:
            shown = feedback(
                first.failures,
                hints(first.failures, first.analysis, self.schema, self.graph.terms, self.shown_terms),
            )
            retry_messages: Messages = list(messages)
            if first.record.answer is not None:
                retry_messages.append({"role": "assistant", "content": canonical(dict(first.record.answer))})
            retry_messages.append(
                {
                    "role": "user",
                    "content": prompts.fill_slots(
                        prompts.template_text(RETRY, self.folder), {"error": shown}
                    ),
                }
            )
            retry_sha = sha256_text(
                canonical({"generate": gen_sha, RETRY: prompts.template_sha(RETRY, self.folder)})
            )
            final = self.attempt(
                model(
                    retry_messages,
                    schema=prompts.SPARQL_SCHEMA,
                    parse=prompts.parse_sparql,
                    template_sha=retry_sha,
                    stage="retry",
                    extra={**extra, "previous": first.record.key, "feedback_sha256": sha256_text(shown)},
                )
            )
            attempts.append(("retry", final))
        steps: list[dict[str, Any]] = [a.step(stage) for stage, a in attempts]
        timings = {
            "execution_ns": [None if a.execution is None else a.execution.elapsed_ns for _, a in attempts]
        }
        validity = {
            "valid": final.valid,
            "retried": len(attempts) > 1,
            "first_failed": sorted({f.check for f in first.failures}),
            "failed": sorted({f.check for f in final.failures}),
            "empty": bool(final.valid and final.execution is not None and final.execution.empty),
        }
        if not final.valid:
            return Outcome("invalid", None, tuple(steps), validity, timings)
        assert final.execution is not None and final.query is not None
        if final.execution.empty:
            steps.append(
                {
                    "stage": "verbalise",
                    "called": False,
                    "why": "the query is valid, its result empty and admissible: an abstention",
                }
            )
            return Outcome("ok", dict(ABSTAIN), tuple(steps), validity, timings)
        rows = table(final.execution, self.graph, rows_shown=self.rows_shown, cell_chars=self.cell_chars)
        user = prompts.fill_slots(
            prompts.template_text(VERBALISE, self.folder), {"rows": rows, "question": question.question}
        )
        record = model(
            prompts.messages(self._instruction(), user),
            schema=prompts.ANSWER_SCHEMA,
            template_sha=prompts.combined_sha([prompts.INSTRUCTION, VERBALISE], self.folder),
            stage="verbalise",
            extra={"query_sha256": sha256_text(final.query), "rows_sha256": sha256_text(rows)},
        )
        steps.append(
            {
                "stage": "verbalise",
                "called": True,
                "address": record.key,
                "status": record.status,
                # the rows the table holds, after the row cap and the shared budget (header and count apart)
                "rows_shown": 0 if final.execution.boolean is not None else len(rows.splitlines()) - 2,
                "rows_sha256": sha256_text(rows),
            }
        )
        return Outcome(record.status, record.answer, tuple(steps), validity, timings)
