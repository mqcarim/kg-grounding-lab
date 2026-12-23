"""The ``hybrid_ppr`` arm (EVAL_DESIGN section 1): personalised PageRank over the knowledge graph, seeded by
the entities a question names, plus the units the ``vector`` arm retrieves, answered in one model call.

*Transparent* means that every step before that call is deterministic and can be inspected: no model links,
ranks or rewrites anything. One question and repeat, in order:

1. **Linking** (:class:`Linker`). The question is matched against the graph's names, as whole words, longest
   match first; a shorter match that overlaps a longer one is dropped. Three rules:

   * ``identifier``: a value of ``dcterms:identifier``, ``skos:notation``, ``kgl:iso3166Alpha2`` or
     ``kgl:iso3166Alpha3``, matched case-sensitively (``IN`` is India's code, ``in`` a word), at least
     :data:`MIN_ID_CHARS` characters, between characters that are not letters, digits, ``-`` or ``_``;
   * ``iri``: the local part of an instance IRI (``wb-P162671``, ``wds-13093989``, ``adb-48424-002``), matched
     as an identifier is;
   * ``label``: a ``skos:prefLabel``, ``skos:altLabel`` or ``dcterms:title`` of at least
     :data:`MIN_LABEL_CHARS` characters, matched case-insensitively between characters that are not letters
     or digits, so that short common words do not link.

   These are the predicates of :data:`kglab.questions.LABELS` (the names a question is written from) and the
   ISO 3166 codes. Both sides are normalised alike: NFKC, then (labels only) casefold, then every run of
   white space one space. A name held by more than :data:`MAX_SENSES` nodes links none of them (a document
   type's title, say), but still takes its span. Every link (its span in the question, its rule, its nodes)
   is in the item record.
2. **Personalised PageRank** (:func:`ppr`) over the instance graph (:class:`Adjacency`): the nodes are IRIs,
   the edges the distinct triples between two IRIs, each used in both directions. Left out: a triple in an
   excluded graph (:data:`EXCLUDED_GRAPHS`: provenance, the ontology), about a named graph, of a predicate in
   :data:`EXCLUDED_NAMESPACES` (``prov:``, ``owl:``) or :data:`EDGE_EXCLUDED_PREDICATES`, or from a node to
   itself. The excluded predicates are, as measured on the store as built (D-033 step 5), those that would
   make a hub of everything: schema-level links (``rdf:type``, ``skos:inScheme``, the top-concept links,
   ``rdfs:isDefinedBy``, a milestone type's ``kgl:shortcutProperty``), bookkeeping (licence, access tier,
   source file, a chunk's document) and the closed code lists a record points to by the hundred (currency,
   flow type, role, milestone type, document type, status, instrument, safeguard category, significance),
   whose values link records that share nothing else. ``skos:broader`` is kept: its
   271 triples reach at most 12 narrower concepts. The seeds are the linked nodes, with equal weight; the
   damping is :data:`DAMPING`; a node with no edge gives its score back to the seeds; power iteration stops
   when the L1 change is below :data:`TOLERANCE`, or after :data:`MAX_ITERATIONS` iterations. The nodes are
   in sorted IRI order, so the vector is the same on every run. The adjacency is built once per run, on
   first use.
3. **Facts**: every triple of the graph that touches one of the :data:`TOP_NODES` best-ranked nodes, as
   subject or as object, with the same graphs and namespaces left out but only the predicates of
   :data:`FACT_EXCLUDED_PREDICATES` (a code-list value is a fact worth showing: a financing's currency);
   ranked by the score of its subject, then of its object (zero for a literal), then by its terms;
   deduplicated; written one per line as the ``kg_sparql`` verbaliser writes a row:
   ``subject [label] | predicate | object [label]``.
4. **Passages**: the units :class:`kglab.retrieval.search.Retriever` reranks for the question, with the
   ``vector`` arm's :class:`~kglab.retrieval.config.RetrievalConfig`, each shown as its id in square brackets
   and its text (:func:`source_blocks`).
5. **One budget**: facts and passages together are held to :data:`kglab.eval.context.SOURCE_CHARS` through
   :func:`kglab.eval.context.fit`. The facts may fill :data:`FACT_SHARE` of it, the passages the rest; what
   one side leaves unused goes to the other. As a rule (:func:`split_budget`): the facts are fitted to their
   share; the passages to everything the kept facts leave; the facts again to everything the kept passages
   leave. A first fact or passage too long for its side is cut (as :func:`~kglab.eval.context.fit` cuts
   it) only when that side has its whole share. With no seed there are no facts, and the passages get the
   whole budget.
6. **The call**: the shared instruction (system), then ``hybrid_ppr.txt`` with the facts, the passages and the
   question; the reply is the one answer schema.

**The cache key** (D-001 item 1) holds the shown units as ``(unit id, text sha256)`` and, in ``params``, the
SHA-256 of the facts block (the graph is open data). The arm's corpus hash is
``sha256(canonical({"graph_store_nquads_sha256": ..., "retrieval_corpus_manifest_sha256": ...}))``
(:func:`corpus_sha`): the graph the facts came from and the corpus the passages came from. **The item record**
holds the links, the seeds, the iterations, the best nodes and their scores, the counts and hashes of what was
shown, and, apart, the steps' times; never a fact, a passage or the question.
"""

from __future__ import annotations

import bisect
import time
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pyoxigraph as ox

from kglab import paths
from kglab.eval import EvalError, canonical, context, kg_schema, kg_sparql, prompts, rankings, sha256_text
from kglab.eval.arms import BASE_STATUSES, Model, Outcome, Question
from kglab.eval.kg import KnowledgeGraph, report_sha
from kglab.namespaces import GRAPH, ID, KGL, ONTOLOGY_GRAPH, PREFIXES, PROV_GRAPH
from kglab.retrieval import dense, models
from kglab.retrieval.config import RetrievalConfig
from kglab.retrieval.corpus import load_corpus
from kglab.retrieval.search import Retriever

NAME = "hybrid_ppr"
TEMPLATE = "hybrid_ppr"
TEMPLATES = (prompts.INSTRUCTION, TEMPLATE)

DAMPING = 0.85
TOLERANCE = 1e-10
# The L1 change shrinks by about the damping each iteration, so 1e-10 needs about 142 iterations; as built
# the cap was 100 and no dev question converged (EVAL_DESIGN section 1, "Tuning on dev").
MAX_ITERATIONS = 200
TOP_NODES = 50  # the fact budget, not this, bounds what is shown; a lower node's facts rank last
FACT_SHARE = 0.5
MIN_LABEL_CHARS = 4
MIN_ID_CHARS = 2
MAX_SENSES = 10
CELL_CHARS = kg_sparql.CELL_CHARS
SCORE_PLACES = 12  # a score in the item record

_RDF, _RDFS, _SKOS, _DCT = (PREFIXES[p] for p in ("rdf", "rdfs", "skos", "dcterms"))
ID_PREDICATES = (_DCT + "identifier", _SKOS + "notation", str(KGL.iso3166Alpha2), str(KGL.iso3166Alpha3))
LABEL_PREDICATES = (_SKOS + "prefLabel", _SKOS + "altLabel", _DCT + "title")
IRI_KINDS = tuple(f"{ID}{k}/" for k in ("project", "source-project", "organisation", "document"))
# Not shown as facts: types (an id's prefix says its kind), schema links, bookkeeping, and a chunk's link to
# its document (the passages carry the text).
FACT_EXCLUDED_PREDICATES = (
    _RDF + "type",
    _RDFS + "isDefinedBy",
    _RDFS + "seeAlso",
    str(KGL.shortcutProperty),
    _DCT + "license",
    _DCT + "source",
    str(KGL.accessTier),
    str(KGL.chunkOf),
    str(KGL.sha256),
    str(KGL.textSha256),
)
# Not edges of the PPR graph (the module docstring says why).
EDGE_EXCLUDED_PREDICATES = (
    *FACT_EXCLUDED_PREDICATES,
    _SKOS + "inScheme",
    _SKOS + "topConceptOf",
    _SKOS + "hasTopConcept",
    *(
        str(KGL[p])
        for p in (
            "currency",
            "flowType",
            "participationRole",
            "milestoneType",
            "documentType",
            "hasStatus",
            "sourceStatus",
            "instrument",
            "hasSafeguardCategory",
            "significance",
        )
    ),
)
EXCLUDED_NAMESPACES = (PREFIXES["prov"], PREFIXES["owl"])
EXCLUDED_GRAPHS = (str(PROV_GRAPH), str(ONTOLOGY_GRAPH))
NONE_SHOWN = "(none)"

Floats = npt.NDArray[np.float64]
Ints = npt.NDArray[np.int64]


# ------------------------------------------------------------------------------------------------- linking


def normalise(text: str, *, fold: bool) -> tuple[str, tuple[int, ...], tuple[int, ...]]:
    """``text`` in NFKC (and casefolded with ``fold``), every run of white space one space, none at either
    end; with, for each character of the result, the start and end in ``text`` of the character (and its
    combining marks) it came from."""
    out: list[str] = []
    starts: list[int] = []
    ends: list[int] = []
    i = 0
    while i < len(text):
        j = i + 1
        while j < len(text) and unicodedata.combining(text[j]):
            j += 1
        piece = unicodedata.normalize("NFKC", text[i:j])
        for ch in piece.casefold() if fold else piece:
            if ch.isspace():
                if not out or out[-1] == " ":
                    continue
                ch = " "  # noqa: PLW2901 - one space for any white space
            out.append(ch)
            starts.append(i)
            ends.append(j)
        i = j
    if out and out[-1] == " ":
        out.pop()
        starts.pop()
        ends.pop()
    return "".join(out), tuple(starts), tuple(ends)


def _id_char(ch: str) -> bool:
    return ch.isalnum() or ch in "-_"


def _label_char(ch: str) -> bool:
    return ch.isalnum()


def _spans(text: str, word: Callable[[str], bool], longest: int) -> Iterable[tuple[int, int]]:
    """Every ``[start, end)`` of ``text`` at most ``longest`` long that cuts no word and has no space at
    either end."""
    n = len(text)

    def cut(i: int) -> bool:  # the boundary before character i splits a word
        return 0 < i < n and word(text[i - 1]) and word(text[i])

    starts = [i for i in range(n) if text[i] != " " and not cut(i)]
    ends = [e for e in range(1, n + 1) if text[e - 1] != " " and not cut(e)]
    for s in starts:
        for e in ends[bisect.bisect_right(ends, s) :]:
            if e - s > longest:
                break
            yield s, e


@dataclass(frozen=True)
class Link:
    """One span of the question and the nodes it names. ``rules`` are the rules that matched it; ``nodes`` is
    empty when more than :data:`MAX_SENSES` nodes hold the name (``senses`` says how many)."""

    start: int
    end: int
    rules: tuple[str, ...]
    nodes: tuple[str, ...]
    senses: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "start": self.start,
            "end": self.end,
            "rules": list(self.rules),
            "nodes": list(self.nodes),
            "senses": self.senses,
        }


@dataclass(frozen=True)
class Linker:
    """The graph's names: identifiers and IRI local parts as written, labels casefolded; each to the
    ``(node, rule)`` pairs that hold it."""

    ids: Mapping[str, frozenset[tuple[str, str]]]
    labels: Mapping[str, frozenset[tuple[str, str]]]
    min_label_chars: int = MIN_LABEL_CHARS
    min_id_chars: int = MIN_ID_CHARS
    max_senses: int = MAX_SENSES

    @classmethod
    def build(
        cls,
        names: Iterable[tuple[str, str, str]],
        iris: Iterable[str],
        *,
        min_label_chars: int = MIN_LABEL_CHARS,
        min_id_chars: int = MIN_ID_CHARS,
        max_senses: int = MAX_SENSES,
    ) -> Linker:
        """From ``(node, predicate, value)`` triples of the identifier and label predicates, and the IRIs
        whose local parts may be named."""
        ids: dict[str, set[tuple[str, str]]] = {}
        labels: dict[str, set[tuple[str, str]]] = {}
        for node, predicate, value in names:
            if predicate in ID_PREDICATES:
                form = normalise(value, fold=False)[0]
                if len(form) >= min_id_chars:
                    ids.setdefault(form, set()).add((node, "identifier"))
            elif predicate in LABEL_PREDICATES:
                form = normalise(value, fold=True)[0]
                if len(form) >= min_label_chars:
                    labels.setdefault(form, set()).add((node, "label"))
        for iri in iris:
            kind = next((k for k in IRI_KINDS if iri.startswith(k)), None)
            if kind is not None:
                form = normalise(iri[len(kind) :], fold=False)[0]
                if len(form) >= min_id_chars:
                    ids.setdefault(form, set()).add((iri, "iri"))
        return cls(
            {k: frozenset(v) for k, v in ids.items()},
            {k: frozenset(v) for k, v in labels.items()},
            min_label_chars,
            min_id_chars,
            max_senses,
        )

    @classmethod
    def from_store(cls, store: ox.Store, iris: Iterable[str], **settings: int) -> Linker:
        """The names in the store, outside the excluded graphs."""
        names = [
            (q.subject.value, p, q.object.value)
            for p in (*ID_PREDICATES, *LABEL_PREDICATES)
            for q in store.quads_for_pattern(None, ox.NamedNode(p), None, None)
            if isinstance(q.subject, ox.NamedNode) and isinstance(q.object, ox.Literal) and _kept_graph(q)
        ]
        return cls.build(names, iris, **settings)

    def link(self, question: str) -> tuple[Link, ...]:
        """The links of ``question``, by start; offsets are the question's own."""
        found: dict[tuple[int, int], set[tuple[str, str]]] = {}
        for table, fold, word in ((self.ids, False, _id_char), (self.labels, True, _label_char)):
            if not table:
                continue
            text, starts, ends = normalise(question, fold=fold)
            longest = max(map(len, table))
            for s, e in _spans(text, word, longest):
                held = table.get(text[s:e])
                if held:
                    found.setdefault((starts[s], ends[e - 1]), set()).update(held)
        taken: list[tuple[int, int]] = []
        links: list[Link] = []
        for (s, e), pairs in sorted(found.items(), key=lambda kv: (kv[0][0] - kv[0][1], kv[0][0])):
            if any(s < te and ts < e for ts, te in taken):
                continue
            taken.append((s, e))
            nodes = sorted({n for n, _ in pairs})
            shown = tuple(nodes) if len(nodes) <= self.max_senses else ()
            links.append(Link(s, e, tuple(sorted({r for _, r in pairs})), shown, len(nodes)))
        return tuple(sorted(links, key=lambda link: link.start))


def seeds_of(links: Iterable[Link]) -> tuple[str, ...]:
    """The linked nodes, each once, sorted."""
    return tuple(sorted({n for link in links for n in link.nodes}))


# ----------------------------------------------------------------------------------------------- the graph


def _kept_graph(quad: ox.Quad) -> bool:
    g = quad.graph_name
    return not (isinstance(g, ox.NamedNode) and g.value in EXCLUDED_GRAPHS)


EDGE_EXCLUDED = frozenset(EDGE_EXCLUDED_PREDICATES)
FACT_EXCLUDED = frozenset(FACT_EXCLUDED_PREDICATES)


def kept(quad: ox.Quad, excluded: frozenset[str]) -> bool:
    """Whether a quad can be an edge (``excluded`` is :data:`EDGE_EXCLUDED`) or a fact
    (:data:`FACT_EXCLUDED`): not in an excluded graph, of an excluded predicate or namespace, or about a
    named graph."""
    p = quad.predicate.value
    s = quad.subject
    return (
        _kept_graph(quad)
        and p not in excluded
        and not p.startswith(EXCLUDED_NAMESPACES)
        and not (isinstance(s, ox.NamedNode) and s.value.startswith(str(GRAPH)))
    )


@dataclass(frozen=True)
class Adjacency:
    """The instance graph in CSR form: node ``i``'s neighbours are ``indices[indptr[i]:indptr[i + 1]]``, one
    entry per distinct triple between the two, either way round. ``nodes`` are sorted IRIs; every node has
    at least one edge."""

    nodes: tuple[str, ...]
    indptr: Ints
    indices: Ints
    triples: int

    @classmethod
    def build(cls, triples: Iterable[tuple[str, str, str]]) -> Adjacency:
        """From ``(subject, predicate, object)`` IRI triples (duplicates and self-loops are dropped)."""
        distinct = {t for t in triples if t[0] != t[2]}
        nodes = tuple(sorted({t[0] for t in distinct} | {t[2] for t in distinct}))
        index = {n: i for i, n in enumerate(nodes)}
        src = np.fromiter((index[s] for s, _, _ in distinct), dtype=np.int64, count=len(distinct))
        dst = np.fromiter((index[o] for _, _, o in distinct), dtype=np.int64, count=len(distinct))
        rows, cols = np.concatenate([src, dst]), np.concatenate([dst, src])
        order = np.lexsort((cols, rows))
        indptr = np.zeros(len(nodes) + 1, dtype=np.int64)
        np.cumsum(np.bincount(rows, minlength=len(nodes)), out=indptr[1:])
        return cls(nodes, indptr, cols[order].astype(np.int64), len(distinct))

    @classmethod
    def from_store(cls, store: ox.Store) -> Adjacency:
        """Every kept triple of the store between two IRIs."""
        return cls.build(
            (q.subject.value, q.predicate.value, q.object.value)
            for q in store.quads_for_pattern(None, None, None, None)
            if isinstance(q.subject, ox.NamedNode)
            and isinstance(q.object, ox.NamedNode)
            and kept(q, EDGE_EXCLUDED)
        )

    def __len__(self) -> int:
        return len(self.nodes)

    @property
    def degree(self) -> Ints:
        return np.diff(self.indptr)

    def position(self, iri: str) -> int | None:
        i = bisect.bisect_left(self.nodes, iri)
        return i if i < len(self.nodes) and self.nodes[i] == iri else None


@dataclass(frozen=True)
class Ranking:
    """A PPR vector: one score per node of the adjacency (``nodes[:graph_nodes]``, sorted), then one per seed
    the adjacency lacks (a node with no edge, sorted)."""

    scores: Floats
    nodes: tuple[str, ...]
    graph_nodes: int
    iterations: int
    delta: float  # the last iteration's L1 change

    def score(self, iri: str) -> float:
        """The node's score; zero for a node the ranking does not hold."""
        i = bisect.bisect_left(self.nodes, iri, hi=self.graph_nodes)
        if i < self.graph_nodes and self.nodes[i] == iri:
            return float(self.scores[i])
        tail = self.nodes[self.graph_nodes :]
        return float(self.scores[self.graph_nodes + tail.index(iri)]) if iri in tail else 0.0

    def top(self, k: int) -> tuple[tuple[str, float], ...]:
        """The ``k`` best nodes with a score above zero, best first, ties by IRI."""
        r = self.scores
        if k < 1 or not len(r):
            return ()
        cut = np.partition(r, len(r) - k)[len(r) - k] if k < len(r) else r.min()
        chosen = np.flatnonzero((r >= cut) & (r > 0))
        keys = [(-float(r[i]), self.nodes[i]) for i in chosen]
        return tuple((n, -s) for s, n in sorted(keys)[:k])


def ppr(
    adjacency: Adjacency,
    seeds: Sequence[str],
    *,
    damping: float = DAMPING,
    tolerance: float = TOLERANCE,
    max_iterations: int = MAX_ITERATIONS,
) -> Ranking:
    """Personalised PageRank from ``seeds`` (equal weight): ``r = (1 - d) p + d (W r + m p)``, where ``W``
    moves a node's score to its neighbours in equal parts, ``p`` is the seed vector and ``m`` the score held
    by nodes with no edge. Power iteration from ``p`` until the L1 change is below ``tolerance``, or
    ``max_iterations``. A seed with no edge is appended after the adjacency's nodes."""
    if not seeds:
        return Ranking(np.zeros(0), (), 0, 0, 0.0)
    n = len(adjacency)
    isolated = sorted({s for s in seeds if adjacency.position(s) is None})
    size = n + len(isolated)
    nodes = (*adjacency.nodes, *isolated)
    p = np.zeros(size)
    for s in sorted(set(seeds)):
        at = adjacency.position(s)
        p[at if at is not None else n + isolated.index(s)] = 1.0
    p /= p.sum()
    degree = np.concatenate([adjacency.degree.astype(np.float64), np.zeros(len(isolated))])
    moving = degree > 0
    share = np.zeros(size)
    r = p.copy()
    iterations, delta = 0, float("inf")
    starts = adjacency.indptr[:-1]
    while iterations < max_iterations and delta >= tolerance:
        share[moving] = r[moving] / degree[moving]
        spread = np.zeros(size)
        if n:
            spread[:n] = np.add.reduceat(share[adjacency.indices], starts)
        held = float(r[~moving].sum())
        new = damping * spread + (damping * held + 1.0 - damping) * p
        delta = float(np.abs(new - r).sum())
        r = new
        iterations += 1
    return Ranking(r, nodes, n, iterations, delta)


# -------------------------------------------------------------------------------------------------- facts


def predicate_name(iri: str) -> str:
    """A predicate as a prefixed name (``kgl:hasDocument``), or the IRI when no prefix covers it."""
    best = max((ns for ns in PREFIXES.values() if iri.startswith(ns)), key=len, default=None)
    if best is None:
        return iri
    prefix = next(k for k, v in PREFIXES.items() if v == best)
    return f"{prefix}:{iri[len(best) :]}"


def _term_key(term: Any) -> str:
    return f"{type(term).__name__}:{term}"


def facts(
    graph: KnowledgeGraph,
    ranking: Ranking,
    top: Sequence[str],
    *,
    cell_chars: int = CELL_CHARS,
    budget: int = context.SOURCE_CHARS,
) -> tuple[tuple[str, ...], int]:
    """The fact lines of the triples that touch a node of ``top``, best first, deduplicated, rendered until
    they pass ``budget`` characters (no more could be shown); and how many triples were candidates."""
    found: dict[tuple[str, str, str], tuple[Any, Any, Any]] = {}
    for iri in top:
        node = ox.NamedNode(iri)
        for quad in (
            *graph.store.quads_for_pattern(node, None, None, None),
            *graph.store.quads_for_pattern(None, None, node, None),
        ):
            if isinstance(quad.subject, ox.NamedNode) and kept(quad, FACT_EXCLUDED):
                triple = (quad.subject, quad.predicate, quad.object)
                found.setdefault((_term_key(triple[0]), triple[1].value, _term_key(triple[2])), triple)

    def rank(item: tuple[tuple[str, str, str], tuple[Any, Any, Any]]) -> tuple[float, float, str, str, str]:
        (s, p, o), (_, _, obj) = item
        score_o = ranking.score(obj.value) if isinstance(obj, ox.NamedNode) else 0.0
        return (-ranking.score(item[1][0].value), -score_o, s, p, o)

    lines: list[str] = []
    seen: set[str] = set()
    used = 0
    for _, (s, p, o) in sorted(found.items(), key=rank):
        line = " | ".join(
            (
                kg_sparql._cell(s, graph, cell_chars),  # the verbaliser's cell, shared
                predicate_name(p.value),
                kg_sparql._cell(o, graph, cell_chars),
            )
        )
        if line in seen:
            continue
        seen.add(line)
        lines.append(line)
        used += len(line) + 1
        if used > budget:
            break
    return tuple(lines), len(found)


# ------------------------------------------------------------------------------------- passages and budget


def source_blocks(units: Iterable[tuple[str, str]]) -> list[str]:
    """``(unit id, text)`` pairs as the model sees them: ``[<unit id>]``, a new line, the text."""
    return [f"[{uid}]\n{text}" for uid, text in units]


BLOCK_JOINER = "\n\n"


def _fit(items: Sequence[str], budget: int, joiner: str, share: int) -> tuple[str, ...]:
    """:func:`kglab.eval.context.fit`, except that a first item is cut only for a side that has at least its
    whole share (``share`` at least 1), so that no side shows a scrap cut to the room the other left."""
    if budget < 1 or not items:
        return ()
    kept = context.fit(items, budget=budget, joiner=joiner)
    return kept if kept[0] == items[0] or 1 <= share <= budget else ()


def split_budget(
    facts_lines: Sequence[str],
    blocks: Sequence[str],
    *,
    fact_share: float = FACT_SHARE,
    budget: int = context.SOURCE_CHARS,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The facts and passages shown (the module docstring's rule): the facts fitted to ``fact_share`` of
    ``budget``; the passages to what the kept facts leave; the facts again to what the kept passages leave.
    A first item longer than its side's room is cut to it only when the side has its whole share."""
    share = int(budget * fact_share)
    first = _fit(facts_lines, share, "\n", share)
    shown_blocks = _fit(blocks, budget - context.size(first, "\n"), BLOCK_JOINER, budget - share)
    shown_facts = _fit(facts_lines, budget - context.size(shown_blocks, BLOCK_JOINER), "\n", share)
    return shown_facts, shown_blocks


def corpus_sha(graph_sha: str, retrieval_sha: str) -> str:
    """The arm's corpus hash: the graph's and the retrieval corpus's, in one canonical object."""
    return sha256_text(
        canonical({"graph_store_nquads_sha256": graph_sha, "retrieval_corpus_manifest_sha256": retrieval_sha})
    )


# --------------------------------------------------------------------------------------------------- the arm


def _retriever() -> Retriever:  # pragma: no cover - the whole corpus, the dense index and the models
    config = RetrievalConfig()
    corpus = load_corpus(local=True)
    vectors = dense.load(corpus, dense.INDEX_DIR, headers=config.unit_headers)
    cache = paths.model_cache()
    return Retriever(corpus, config, vectors, models.embedder(cache), models.reranker(cache))


@dataclass
class HybridPpr:
    """The arm. :meth:`build` opens the store as built and the ``vector`` arm's retrieval; tests pass their
    own graph and retriever."""

    graph_sha: str
    open_graph: Callable[[], KnowledgeGraph]
    open_retriever: Callable[[], Retriever]
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    dense_manifest_sha256: str | None = None  # the dense index's build manifest, as the vector arm records it
    folder: Path | None = None  # the templates' folder; eval/prompts by default
    damping: float = DAMPING
    tolerance: float = TOLERANCE
    max_iterations: int = MAX_ITERATIONS
    top_nodes: int = TOP_NODES
    fact_share: float = FACT_SHARE
    min_label_chars: int = MIN_LABEL_CHARS
    min_id_chars: int = MIN_ID_CHARS
    max_senses: int = MAX_SENSES
    cell_chars: int = CELL_CHARS
    source_chars: int = context.SOURCE_CHARS
    name: str = NAME
    multi_call: bool = True  # one call, but an item record for the links and the ranking
    statuses: tuple[str, ...] = BASE_STATUSES
    _graph: KnowledgeGraph | None = field(default=None, repr=False)
    _retriever: Retriever | None = field(default=None, repr=False)
    _adjacency: Adjacency | None = field(default=None, repr=False)
    _linker: Linker | None = field(default=None, repr=False)
    build_ns: dict[str, int] = field(default_factory=dict, repr=False)
    _files: rankings.RunFiles = field(default_factory=rankings.RunFiles, repr=False)

    def __post_init__(self) -> None:
        if not 0 < self.damping < 1:
            msg = f"the damping is between 0 and 1, not {self.damping}"
            raise EvalError(msg)
        if not 0 <= self.fact_share <= 1:
            msg = f"the facts' share is between 0 and 1, not {self.fact_share}"
            raise EvalError(msg)
        if min(self.max_iterations, self.top_nodes, self.max_senses, self.source_chars) < 1:
            msg = "max_iterations, top_nodes, max_senses and source_chars are at least 1"
            raise EvalError(msg)

    @classmethod
    def build(cls) -> HybridPpr:  # pragma: no cover - the store as built and the real retrieval
        schema = kg_schema.load()
        return cls(
            graph_sha=report_sha(),
            open_graph=lambda: KnowledgeGraph.open(schema),
            open_retriever=_retriever,
            dense_manifest_sha256=rankings.index_manifest_sha256(),
        )

    def begin_run(self, run_dir: Path) -> None:
        """Called by the runner before the run's first question: the run files go under ``run_dir``."""
        self._files.begin(run_dir)

    # ------------------------------------------------------------------------------- opened once per run

    @property
    def graph(self) -> KnowledgeGraph:
        if self._graph is None:
            graph = self.open_graph()
            if graph.sha256 != self.graph_sha:
                msg = f"the graph opened is {graph.sha256[:12]}, the arm was built for {self.graph_sha[:12]}"
                raise EvalError(msg)
            self._graph = graph
        return self._graph

    @property
    def retriever(self) -> Retriever:
        if self._retriever is None:
            retriever = self.open_retriever()
            if retriever.config != self.retrieval:
                msg = "the retriever's config is not the arm's"
                raise EvalError(msg)
            self._retriever = retriever
        return self._retriever

    @property
    def adjacency(self) -> Adjacency:
        """The instance graph, built on first use; its time is in :attr:`build_ns`."""
        if self._adjacency is None:
            began = time.perf_counter_ns()
            self._adjacency = Adjacency.from_store(self.graph.store)
            self.build_ns["adjacency_build_ns"] = time.perf_counter_ns() - began
        return self._adjacency

    @property
    def linker(self) -> Linker:
        if self._linker is None:
            began = time.perf_counter_ns()
            self._linker = Linker.from_store(
                self.graph.store,
                self.adjacency.nodes,
                min_label_chars=self.min_label_chars,
                min_id_chars=self.min_id_chars,
                max_senses=self.max_senses,
            )
            self.build_ns["linker_build_ns"] = time.perf_counter_ns() - began
        return self._linker

    @property
    def corpus_manifest_sha(self) -> str:
        return corpus_sha(self.graph_sha, self.retriever.corpus.manifest_sha256)

    def template_shas(self) -> Mapping[str, str]:
        return {n: prompts.template_sha(n, self.folder) for n in TEMPLATES}

    @property
    def config(self) -> Mapping[str, Any]:
        return {
            "linker": {
                "rules": {
                    "identifier": {"predicates": list(ID_PREDICATES), "case": "kept"},
                    "iri": {"kinds": list(IRI_KINDS), "case": "kept"},
                    "label": {"predicates": list(LABEL_PREDICATES), "case": "folded"},
                },
                "normalisation": "NFKC; labels casefolded; white space collapsed",
                "words": {"identifier": "letters, digits, - and _", "label": "letters and digits"},
                "min_label_chars": self.min_label_chars,
                "min_id_chars": self.min_id_chars,
                "max_senses": self.max_senses,
                "overlaps": "longest first, then leftmost; an overlapping shorter match is dropped",
            },
            "ppr": {
                "damping": self.damping,
                "tolerance": self.tolerance,
                "max_iterations": self.max_iterations,
                "seeds": "the linked nodes, equal weight",
                "edges": "distinct IRI-to-IRI triples, both directions, no self-loops",
                "excluded_predicates": sorted(EDGE_EXCLUDED),
                "excluded_namespaces": sorted(EXCLUDED_NAMESPACES),
                "excluded_graphs": sorted(EXCLUDED_GRAPHS),
                "excluded_subjects": str(GRAPH),
                "dangling": "to the seeds",
            },
            "facts": {
                "top_nodes": self.top_nodes,
                "excluded_predicates": sorted(FACT_EXCLUDED),
                "rank": "subject score, object score, then terms; deduplicated",
                "cell_chars": self.cell_chars,
            },
            "fact_share": self.fact_share,
            "source_chars": self.source_chars,
            "retrieval_config_sha256": self.retrieval.sha256,
            "dense_index_manifest_sha256": self.dense_manifest_sha256,
            "templates": dict(self.template_shas()),
        }

    # --------------------------------------------------------------------------------------- one question

    def sources(self, question: Question) -> tuple[dict[str, Any], dict[str, Any], dict[str, int]]:
        """What the model is shown, and the record of how it was chosen: ``(shown, steps, timings)``, where
        ``shown`` holds the facts and passages (text, for the prompt only)."""
        clock = time.perf_counter_ns
        t0 = clock()
        links = self.linker.link(question.question)
        seeds = seeds_of(links)
        t1 = clock()
        ranking = ppr(
            self.adjacency,
            seeds,
            damping=self.damping,
            tolerance=self.tolerance,
            max_iterations=self.max_iterations,
        )
        top = ranking.top(self.top_nodes)
        t2 = clock()
        fact_lines, candidates = facts(
            self.graph, ranking, [n for n, _ in top], cell_chars=self.cell_chars, budget=self.source_chars
        )
        t3 = clock()
        corpus = self.retriever.corpus
        path, body, _ = self._files.ranking(
            question,
            lambda: self.retriever,
            config_sha=self.retrieval.sha256,
            corpus_sha=corpus.manifest_sha256,
        )
        try:
            positions = [corpus.positions[i] for i in rankings.reranked_ids(body)]
        except KeyError as exc:
            msg = f"the run file names a unit the corpus does not hold: {exc.args[0]}"
            raise EvalError(msg) from None
        units = [(corpus.units[p].id, corpus.texts[p], corpus.units[p].text_sha256) for p in positions]
        t4 = clock()
        blocks = source_blocks((u, t) for u, t, _ in units)
        shown_facts, shown_blocks = split_budget(
            fact_lines, blocks, fact_share=self.fact_share, budget=self.source_chars
        )
        cut = bool(shown_blocks) and shown_blocks[-1] != blocks[len(shown_blocks) - 1]  # a first block cut
        facts_text = "\n".join(shown_facts)
        chunks = tuple((u, sha) for u, _, sha in units[: len(shown_blocks)])
        steps = {
            "link": {
                "links": [link.as_dict() for link in links],
                "seeds": list(seeds),
            },
            "ppr": {
                "isolated_seeds": [s for s in seeds if self.adjacency.position(s) is None],
                "iterations": ranking.iterations,
                "converged": ranking.delta < self.tolerance,
                "top": [[n, round(s, SCORE_PLACES)] for n, s in top],
            },
            "facts": {
                "candidates": candidates,
                "shown": len(shown_facts),
                "chars": len(facts_text),
                "sha256": sha256_text(facts_text),
            },
            "passages": {
                "run_file": f"{rankings.RUN_FOLDER}/{path.name}",
                "run_sha256": sha256_text(canonical(body)),
                "retrieved": [[u, sha] for u, _, sha in units],
                "shown": len(shown_blocks),
                "chars": context.size(shown_blocks, BLOCK_JOINER),
                "cut": cut,
            },
        }
        local = BLOCK_JOINER.join(  # the local-use passages: what the screen checks (kglab.eval.vector.Shown)
            b for b, p in zip(shown_blocks, positions, strict=False) if corpus.units[p].kind == "local"
        )
        shown = {
            "facts": facts_text,
            "sources": BLOCK_JOINER.join(shown_blocks),
            "chunks": chunks,
            "local": local,
        }
        timings = {"link_ns": t1 - t0, "ppr_ns": t2 - t1, "facts_ns": t3 - t2, "retrieve_ns": t4 - t3}
        return shown, steps, timings

    def prompt(self, question: Question, shown: Mapping[str, Any]) -> list[Mapping[str, str]]:
        user = prompts.fill_slots(
            prompts.template_text(TEMPLATE, self.folder),
            {
                "facts": shown["facts"] or NONE_SHOWN,
                "sources": shown["sources"] or NONE_SHOWN,
                "question": question.question,
            },
        )
        return prompts.messages(prompts.template_text(prompts.INSTRUCTION, self.folder), user)

    def answer(self, question: Question, model: Model) -> Outcome:
        shown, steps, timings = self.sources(question)
        record = model(
            self.prompt(question, shown),
            schema=prompts.ANSWER_SCHEMA,
            template_sha=prompts.combined_sha(TEMPLATES, self.folder),
            chunks=shown["chunks"],
            local=shown["local"],
            extra={"facts_sha256": steps["facts"]["sha256"], "passages_cut": steps["passages"]["cut"]},
        )
        ordered = [{"stage": k, **v} for k, v in steps.items()]
        ordered.append({"stage": "answer", "address": record.key, "status": record.status})
        return Outcome(record.status, record.answer, tuple(ordered), None, timings | dict(self.build_ns))
