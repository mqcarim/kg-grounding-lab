"""``kglab retrieval index``, ``search`` and ``grid``: parsing is in :mod:`kglab.cli`, the work here.

Both read the whole corpus: the committed tables and index, and the local texts and chunk lists
(``--open-only``: the open text slice and the fact sheets alone, which need nothing beyond the repository).
Neither prints or logs any unit's text.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from kglab import documents, paths
from kglab.retrieval import RetrievalError, dense, grid, models, search
from kglab.retrieval.config import RetrievalConfig
from kglab.retrieval.corpus import Corpus, load_corpus


@dataclass(frozen=True)
class Options:
    index_dir: Path = dense.INDEX_DIR
    manifest: Path = dense.MANIFEST
    model_dir: Path | None = None  # the model cache: paths.model_cache() when None
    download: bool = False
    open_only: bool = False
    batch_size: int = 64
    threads: int | None = None  # CPU threads for the models: all when None
    config: Path | None = None  # a JSON file of RetrievalConfig fields; the defaults when None

    def settings(self) -> RetrievalConfig:
        """The config the file names (fields it leaves out keep their defaults), or the defaults."""
        if self.config is None:
            return RetrievalConfig()
        try:
            data = json.loads(self.config.read_text(encoding="utf-8"))
            return RetrievalConfig.from_dict(data)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            msg = f"{self.config.name}: not a retrieval config ({exc})"
            raise RetrievalError(msg) from exc


def _corpus(opts: Options, say: Callable[[str], None]) -> Corpus:
    start = time.perf_counter()
    corpus = load_corpus(local=not opts.open_only)
    counts = ", ".join(f"{k} {v:,}" for k, v in corpus.counts().items())
    say(f"corpus: {counts} ({time.perf_counter() - start:.1f} s); manifest {corpus.manifest_sha256[:16]}")
    return corpus


def index(
    opts: Options,
    *,
    corpus: Corpus | None = None,
    embed: models.Embed | None = None,
    say: Callable[[str], None] = print,
) -> int:
    """Build or resume the dense index, then write the build manifest."""
    corpus = corpus or _corpus(opts, say)
    cache = opts.model_dir or paths.model_cache()
    embed = embed or models.embedder(
        cache, download=opts.download, batch_size=opts.batch_size, threads=opts.threads
    )
    headers = opts.settings().unit_headers

    def progress(done: int, total: int) -> None:
        say(f"  embedded {done:,} of {total:,}")

    result = dense.build(corpus, embed, opts.index_dir, headers=headers, progress=progress)
    vectors = dense.vectors_sha256(dense.load(corpus, opts.index_dir, headers=headers))
    body = dense.manifest(
        corpus,
        result,
        headers=headers,
        batch_size=opts.batch_size,
        previous=dense.read_manifest(opts.manifest),
        vectors=vectors,
    )
    dense.write_manifest(body, opts.manifest)
    rate = f", {result.units_per_second} units/s" if result.units_per_second else ""
    say(
        f"dense index: {result.units:,} units, {result.reused:,} already embedded,"
        f" {result.embedded:,} embedded in {result.seconds:.1f} s{rate}"
    )
    say(f"index: {dense.dense_dir(opts.index_dir)} (local only); manifest: {opts.manifest}")
    return 0


def search_questions(  # noqa: PLR0913 - the injectable parts are keyword-only
    opts: Options,
    questions: Path,
    out: Path,
    *,
    corpus: Corpus | None = None,
    embed: models.Embed | None = None,
    rerank: models.Rerank | None = None,
    config: RetrievalConfig | None = None,
    say: Callable[[str], None] = print,
) -> int:
    """Run files for every question of a questions file, and the run folder's manifest."""
    asked = search.read_questions(questions)
    corpus = corpus or _corpus(opts, say)
    config = config or opts.settings()
    start = time.perf_counter()
    vectors = dense.load(
        corpus, opts.index_dir, headers=config.unit_headers
    )  # before the models: it may refuse
    cache = opts.model_dir or paths.model_cache()
    embed = embed or models.embedder(
        cache, download=opts.download, batch_size=opts.batch_size, threads=opts.threads
    )
    rerank = rerank or models.reranker(cache, download=opts.download)
    out.mkdir(parents=True, exist_ok=True)
    retriever = search.Retriever(corpus, config, vectors, embed, rerank)
    say(
        f"loaded the index and built BM25 in {time.perf_counter() - start:.1f} s; config {config.sha256[:16]}"
    )
    start = time.perf_counter()
    written, kept = search.search_all(retriever, asked, out)
    body = search.search_manifest(retriever, questions, len(asked), dense.read_manifest(opts.manifest))
    (out / "manifest.json").write_text(
        json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    say(
        f"{len(asked)} question(s): {len(written)} run file(s) written, {len(kept)} kept"
        f" in {time.perf_counter() - start:.1f} s; {out}"
    )
    return 0


def _shown(retriever: search.Retriever, ids: Sequence[str]) -> tuple[Sequence[str], str]:
    """The ids and text the ``vector`` arm shows for the kept ids (``Vector.show``)."""
    from kglab.eval import vector  # noqa: PLC0415 - the eval arm imports this package

    corpus = retriever.corpus
    positions = [corpus.positions[i] for i in ids]
    blocks = [vector.source_block(corpus.units[p].id, corpus.texts[p]) for p in positions]
    kept = vector.fit_blocks(blocks)
    return list(ids[: len(kept)]), vector.JOINER.join(kept)


def grid_questions(  # noqa: PLR0913 - the injectable parts are keyword-only
    opts: Options,
    questions: Path,
    out: Path,
    *,
    corpus: Corpus | None = None,
    embed: models.Embed | None = None,
    rerank: models.Rerank | None = None,
    say: Callable[[str], None] = print,
) -> int:
    """Measure every config of :data:`kglab.retrieval.grid.GRID` on a questions file; write ``grid.json``."""
    from kglab.eval import guard  # noqa: PLC0415 - kept out of the index command's imports

    project_of = {
        r.id: r.project if r.project.startswith("wb-") else f"wb-{r.project}" for r in documents.read_index()
    }
    asked = grid.read_questions(questions, project_of)
    corpus = corpus or _corpus(opts, say)
    base = opts.settings()
    vectors = dense.load(corpus, opts.index_dir, headers=base.unit_headers)
    cache = opts.model_dir or paths.model_cache()
    embed = embed or models.embedder(
        cache, download=opts.download, batch_size=opts.batch_size, threads=opts.threads
    )
    rerank = grid.memo_rerank(rerank or models.reranker(cache, download=opts.download))
    # the code that runs, read before the grid: a file changed while it runs does not make it dirty
    git = {"commit": guard.git_head(paths.REPO), "dirty": guard.git_dirty(paths.REPO)}
    start = time.perf_counter()
    body = grid.run(search.Retriever(corpus, base, vectors, embed, rerank), asked, _shown, say=say)
    body |= {
        "questions_file": questions.name,
        "corpus_manifest_sha256": corpus.manifest_sha256,
        "dense_index_sha256": _index_identity(opts.manifest),
        "git": git,
        "seconds": round(time.perf_counter() - start, 1),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "grid.json").write_text(
        json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    say(f"chosen: {json.dumps(body['chosen_settings'], sort_keys=True)}; {out / 'grid.json'}")
    return 0


def _index_identity(manifest: Path) -> str | None:
    body = dense.read_manifest(manifest)
    return dense.identity_sha256(body) if body is not None else None
