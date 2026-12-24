"""BM25 and dense rankings, reciprocal-rank fusion, the cross-encoder rerank, and the run files.

For one question the four stages are (every count from :class:`~kglab.retrieval.config.RetrievalConfig`):

1. ``bm25``: the ``bm25_top_k`` best units by BM25 over their indexed text (a unit with no query term is not
   ranked);
2. ``dense``: the ``dense_top_k`` best by cosine similarity between the query (with bge's query prefix) and
   each unit's vector;
3. ``fused``: reciprocal-rank fusion of the two, ``score(u) = sum over the stages that rank u of
   1 / (rrf_k + rank)`` with ranks from 1, kept to ``fused_top_k``;
4. ``reranked``: first BM25's best fact sheet when ``factsheet_first`` is 1 (of BM25's ``bm25_top_k``, or of
   all fact sheets when ``factsheet_all`` is 1), then the ``lexical_first`` best BM25 units, in BM25 order,
   then the other fused units by the cross-encoder's logit for (question, indexed text), best first, to
   ``rerank_n`` in all. Each unit's score is its logit; a kept unit that fusion left out is read by the
   cross-encoder too. Under the defaults (``factsheet_first`` 1, ``lexical_first`` 0) the first unit is that
   fact sheet.

Ties always go to the unit with the smaller id (the corpus order), then, in the rerank, to the better fused
rank, so a stage is a function of its inputs.

**A run file** (D-001 item 3, DATA_SOURCES section 2a) holds, for one question, each stage's ordered unit ids
and scores (rounded to 6 decimal places), the reranked units' text SHA-256 (the cache key's
``(chunk_id, chunk_text_sha256)``, D-001 item 1), the config's and the corpus manifest's SHA-256 and the
question's SHA-256: no text and no vector.
"""

from __future__ import annotations

import copy
import functools
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

import numpy as np

from kglab.eval import canonical, sha256_text
from kglab.retrieval import RetrievalError, models
from kglab.retrieval.bm25 import BM25, Floats, Ints, top_k
from kglab.retrieval.config import RetrievalConfig
from kglab.retrieval.corpus import Corpus

if TYPE_CHECKING:
    from kglab.retrieval.models import Vectors

# ``reranked`` lists the units kept: BM25's best fact sheet first when the config's ``factsheet_first`` is 1,
# then the best BM25 units when its ``lexical_first`` is above 0 (these not sorted by score, and possibly
# units fusion left out), the rest by the rerank. The config's hash, in every run file, tells the readings
# apart.
RUN_FORMAT = "retrieval-run-1"
STAGES = ("bm25", "dense", "fused", "reranked")
PLACES = 6


def rrf(rankings: Iterable[Sequence[int]], k: int) -> list[tuple[int, float]]:
    """Reciprocal-rank fusion of rankings of corpus positions, best first, ties by position."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, pos in enumerate(ranking, 1):
            scores[pos] = scores.get(pos, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))


@dataclass(frozen=True)
class Stage:
    positions: tuple[int, ...]
    scores: tuple[float, ...]


class Retriever:
    """The ``vector`` arm's retrieval over one corpus, with one config."""

    def __init__(
        self,
        corpus: Corpus,
        config: RetrievalConfig,
        vectors: Vectors,
        embed: models.Embed,
        rerank: models.Rerank,
    ) -> None:
        if vectors.shape[0] != len(corpus):
            msg = f"{vectors.shape[0]} vectors for {len(corpus)} units"
            raise RetrievalError(msg)
        self.corpus, self.config, self.vectors = corpus, config, vectors
        self.embed, self.rerank = embed, rerank
        self.texts = [corpus.indexed_text(i, headers=config.unit_headers) for i in range(len(corpus))]
        self.bm25 = BM25(self.texts, k1=config.bm25_k1, b=config.bm25_b)

    def with_config(self, config: RetrievalConfig) -> Retriever:
        """This retriever under another config, sharing the corpus, the vectors and the models; BM25 is built
        again only when its settings differ. The query embedding's settings must be the same."""
        same_query = ("query_prefix", "embedding_model", "embedding_revision", "reranker_model")
        if any(getattr(config, n) != getattr(self.config, n) for n in (*same_query, "reranker_revision")):
            msg = "another config may change retrieval settings, not the models or the query prefix"
            raise RetrievalError(msg)
        other = copy.copy(self)
        other.config = config
        if (config.unit_headers, config.header_version) != (
            self.config.unit_headers,
            self.config.header_version,
        ):
            other.texts = [
                self.corpus.indexed_text(i, headers=config.unit_headers) for i in range(len(self.corpus))
            ]
        if (config.tokeniser, config.bm25_k1, config.bm25_b, config.unit_headers) != (
            self.config.tokeniser,
            self.config.bm25_k1,
            self.config.bm25_b,
            self.config.unit_headers,
        ):
            other.bm25 = BM25(other.texts, k1=config.bm25_k1, b=config.bm25_b)
        return other

    @functools.cached_property
    def factsheet_positions(self) -> Ints:
        """The corpus positions of the fact sheets, in corpus order."""
        units = self.corpus.units
        return np.array([p for p in range(len(units)) if units[p].kind == "factsheet"], dtype=np.int64)

    def _best_factsheet(self, scores: Floats) -> int | None:
        """The fact sheet with the best BM25 score of all (ties to the smaller position), if one scores."""
        best = top_k(scores[self.factsheet_positions], 1, positive_only=True)
        return int(self.factsheet_positions[best[0][0]]) if best else None

    def stages(self, query: str) -> dict[str, Stage]:
        c = self.config
        scores = self.bm25.scores(query)
        lexical = top_k(scores, c.bm25_top_k, positive_only=True)
        q = self.embed([c.query_prefix + query])
        semantic = top_k((self.vectors @ q[0]).astype(np.float64), c.dense_top_k)
        fused = rrf([[p for p, _ in lexical], [p for p, _ in semantic]], c.rrf_k)[: c.fused_top_k]
        first = [p for p, _ in lexical[: c.lexical_first]]  # fewer when BM25 found fewer
        if c.factsheet_first:  # BM25's best fact sheet, next, when it is not kept already
            sheet = (
                self._best_factsheet(scores)
                if c.factsheet_all
                else next((p for p, _ in lexical if self.corpus.units[p].kind == "factsheet"), None)
            )
            if sheet is not None and sheet not in first:
                first.append(sheet)
        in_fused = {p for p, _ in fused}
        read = [p for p, _ in fused] + [p for p in first if p not in in_fused]
        logits = self.rerank(query, [self.texts[p] for p in read]) if read else []
        if len(logits) != len(read):
            msg = f"the reranker returned {len(logits)} scores for {len(read)} passages"
            raise RetrievalError(msg)
        score = dict(zip(read, (float(x) for x in logits), strict=True))
        rest = sorted((i for i, p in enumerate(read) if p not in first), key=lambda i: (-logits[i], i))
        reranked = [(p, score[p]) for p in first]
        reranked += [(read[i], score[read[i]]) for i in rest[: c.rerank_n - len(first)]]
        return {
            name: Stage(tuple(p for p, _ in ranked), tuple(s for _, s in ranked))
            for name, ranked in zip(STAGES, (lexical, semantic, fused, reranked), strict=True)
        }

    def run(self, question_id: str, query: str) -> dict[str, Any]:
        """The run file of one question."""
        stages = self.stages(query)
        units = self.corpus.units

        def entries(stage: Stage, *, with_sha: bool = False) -> list[dict[str, Any]]:
            out = []
            for p, s in zip(stage.positions, stage.scores, strict=True):
                entry: dict[str, Any] = {"id": units[p].id, "score": round(s, PLACES)}
                if with_sha:
                    entry["text_sha256"] = units[p].text_sha256
                out.append(entry)
            return out

        return {
            "format": RUN_FORMAT,
            "question_id": question_id,
            "question_sha256": sha256_text(query),
            "config_sha256": self.config.sha256,
            "corpus_manifest_sha256": self.corpus.manifest_sha256,
            "stages": {name: entries(stages[name], with_sha=name == "reranked") for name in STAGES},
        }


def run_path(out: Path, question_id: str) -> Path:
    """A question's run file: its id with every character but ``A-Za-z0-9-._~`` percent-encoded."""
    return out / f"{quote(question_id, safe='-._~')}.json"


def write_run(path: Path, body: Mapping[str, Any]) -> None:
    """One run file, its stages one entry per line so a diff shows what moved."""
    head = {k: v for k, v in body.items() if k != "stages"}
    lines = ["{"]
    lines += [f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}," for k, v in sorted(head.items())]
    lines.append('  "stages": {')
    names = list(body["stages"])
    for n, name in enumerate(names):
        entries = body["stages"][name]
        lines.append(f"    {json.dumps(name)}: [")
        lines += [
            f"      {canonical(e)}" + ("," if i < len(entries) - 1 else "") for i, e in enumerate(entries)
        ]
        lines.append("    ]" + ("," if n < len(names) - 1 else ""))
    lines += ["  }", "}"]
    text = "\n".join(lines) + "\n"
    json.loads(text)  # the hand-laid file is JSON
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    tmp.replace(path)


def read_questions(path: Path) -> list[tuple[str, str]]:
    """``(id, question)`` of each line of a questions JSONL file, in file order; an id appears once."""
    out: list[tuple[str, str]] = []
    with path.open(encoding="utf-8") as fh:
        for number, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                qid, text = row["id"], row["question"]
            except (json.JSONDecodeError, KeyError, TypeError) as exc:
                msg = f"{path.name}:{number}: not a question with an id and a question ({exc})"
                raise RetrievalError(msg) from exc
            if not isinstance(qid, str) or not isinstance(text, str):
                msg = f"{path.name}:{number}: id and question must be strings"
                raise RetrievalError(msg)
            out.append((qid, text))
    ids = [q for q, _ in out]
    if len(set(ids)) != len(ids):
        msg = f"{path.name}: a question id appears more than once"
        raise RetrievalError(msg)
    return out


def search_all(
    retriever: Retriever, questions: Sequence[tuple[str, str]], out: Path
) -> tuple[list[Path], list[Path]]:
    """Run files for every question into ``out``: (written, kept). A run file already there for the same
    question text, config and corpus is kept, so an interrupted search resumes."""
    written, kept = [], []
    for qid, text in questions:
        path = run_path(out, qid)
        if path.is_file():
            old = json.loads(path.read_text(encoding="utf-8"))
            if (
                old.get("question_id") == qid
                and old.get("question_sha256") == sha256_text(text)
                and old.get("config_sha256") == retriever.config.sha256
                and old.get("corpus_manifest_sha256") == retriever.corpus.manifest_sha256
            ):
                kept.append(path)
                continue
        write_run(path, retriever.run(qid, text))
        written.append(path)
    return written, kept


def search_manifest(
    retriever: Retriever, questions_file: Path, count: int, index_manifest: Mapping[str, Any] | None
) -> dict[str, Any]:
    """The run folder's manifest: everything that decided the rankings, by value and by hash."""
    return {
        "format": RUN_FORMAT,
        "questions_file": questions_file.name,
        "questions_sha256": sha256_text(questions_file.read_text(encoding="utf-8")),
        "questions": count,
        "config": retriever.config.as_dict(),
        "config_sha256": retriever.config.sha256,
        "corpus_manifest_sha256": retriever.corpus.manifest_sha256,
        "units": retriever.corpus.counts(),
        "embedding_model": models.EMBEDDING.as_dict(),
        "reranker": models.RERANKER.as_dict(),
        "index_manifest_corpus_sha256": (index_manifest or {}).get("corpus_manifest_sha256"),
    }
