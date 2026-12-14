# kg-grounding-lab

**When does vector retrieval, knowledge-graph querying or a hybrid best ground an LLM's answers about an
institution's own records?** This lab answers that on open development-finance data, under a pre-registered
protocol.

It builds an **institutional knowledge graph** from public project records: the World Bank's own, and those of
the Asian Development Bank, the African Development Bank, the European Bank for Reconstruction and Development
(EBRD) and the Green Climate Fund, published through IATI (the International Aid Transparency Initiative). It adds
the project documents behind those records, and the code lists and definitions they share. It then compares three
ways of grounding an LLM:

- **Vector RAG:** hybrid dense and BM25 retrieval, with reranking, over document chunks and entity descriptions;
- **Knowledge-graph QA:** LLM-written SPARQL over an OWL ontology, validated before it runs;
- **Hybrid (GraphRAG-style):** routing and graph-expanded retrieval that combines both.

A closed-book run (no retrieval) is the control. Each approach will be scored on correctness, wrong answers,
refusal, traceability and access-control leakage, broken down by question type, with latency and cost logged and
a model scorecard. The evaluation design will be fixed and tagged (`prereg-v1`) before any system is run on the
test questions; until then it is a proposal ([docs/EVAL_DESIGN.md](docs/EVAL_DESIGN.md)).

## Status

| Phase | What | State |
|---|---|---|
| 0 | Sources, licences, data policy | Done: [DATA_SOURCES.md](DATA_SOURCES.md), [decisions D-001 to D-005](docs/DECISIONS.md) |
| 1 | Ontology, SHACL shapes, rules, regression suite | Done: ontology 0.2.0, [docs/ONTOLOGY.md](docs/ONTOLOGY.md) |
| 2 | Ingestion, entity resolution, SKOS enrichment, document chunks, store | In progress: fetch, normalise, graph build, validation, store and SPARQL endpoint done ([D-009](docs/DECISIONS.md)); entity resolution, enrichment and chunks next |
| 3 | Pre-registered question set and acceptance criteria | Not started; draft design in [docs/EVAL_DESIGN.md](docs/EVAL_DESIGN.md) |
| 4 | The three arms, across local and API models | Not started |
| 5 | Metrics, scorecard, methodology | Not started |

No results are reported yet. Every number in this repository so far describes the data, the schema or the tests,
not the comparison.

## The graph so far

```mermaid
flowchart LR
    subgraph sources["Open sources (fetched once, checksummed)"]
        WB["World Bank<br/>Projects API"]
        IATI["IATI files<br/>ADB · AfDB · EBRD · GCF"]
        CL["Code lists<br/>IATI · World Bank"]
    end
    RAW[("data/raw/<br/>local cache<br/>+ manifest")]
    NORM["data/normalised/<br/>typed tables<br/>(committed)"]
    KG["kg.nq<br/>one named graph<br/>per source file"]
    SHACL{"SHACL<br/>0 violations"}
    STORE[("Oxigraph store<br/>+ inferred graph")]
    Q["kglab query<br/>kglab serve<br/>(read-only SPARQL)"]

    WB --> RAW
    IATI --> RAW
    CL --> RAW
    RAW -->|"kglab normalise<br/>privacy filter"| NORM
    NORM -->|"kglab all --offline<br/>D-009 rules"| KG
    KG --> SHACL
    SHACL -->|pass| STORE
    STORE --> Q
```

From the committed tables, `kglab all --offline` builds **1,404 projects** (World Bank 515, ADB 557 activities,
AfDB 158, EBRD 134, GCF 40) into 102,081 quads in 38 named graphs, with 0 SHACL violations and 0 warnings. Every
graph is described in `graph:prov` with its source URL, licence and SHA-256, so any answer can be traced to the
file it came from. The [build report](data/build/build-report.json) records the N-Quads hash and every value the
builder did not store; CI rebuilds the graph on Ubuntu and Windows and fails if anything differs.

## Quick start

Requires [uv](https://docs.astral.sh/uv/); uv installs Python 3.12 and the locked dependencies.

```bash
uv sync --locked
uv run pytest -n auto                           # ontology, SHACL cases, rules, builder, endpoint, normalisers
uv run kglab all --offline                      # tables -> graph -> SHACL -> store (about 2 minutes)
uv run kglab query "SELECT (COUNT(*) AS ?n) WHERE { ?p a <https://mqcarim.github.io/kg-grounding-lab/ont#Project> }"
uv run kglab serve                              # read-only SPARQL endpoint at http://127.0.0.1:7878/sparql
```

The endpoint refuses updates and federated (`SERVICE`) queries, so it never writes to the store or reaches the
network.

## Reproducing

- **Offline (the default for every check).** Tests, validation and the mutation checks need no network and no
  keys: they run on a synthetic fixture (`tests/fixtures/mini.trig`).
- **Fetching the sources.** `uv run kglab fetch` downloads the open project data (about 427 MB) into
  `data/raw/` (gitignored). The fetcher identifies itself honestly, obeys robots.txt and rate limits, and records
  a source that refuses access as not fetched; it never works around a block (D-005). Each file's URL, licence,
  size and SHA-256 are recorded in [`data/manifests/raw.jsonl`](data/manifests/raw.jsonl), so a later fetch can be
  checked against the one used here. `uv run kglab fetch --offline` replays from the cache and fails on anything
  missing.
- **Data figures.** Every number the documents cite about the source data (record counts, format quirks, the
  in-scope counts) is reproduced from the cache by `uv run python scripts/profile_worldbank.py` and
  `scripts/profile_iati.py`.
- **The graph.** `uv run kglab normalise` rebuilds the committed tables from the cache; `uv run kglab all
  --offline` rebuilds the graph from the tables and must reproduce the committed build report exactly.
- **Project documents** (Phase 2, not yet fetched) will be used locally only and never redistributed: the
  repository will hold only their metadata, checksums and offsets
  ([DATA_SOURCES.md §2a](DATA_SOURCES.md#2a-non-redistribution-policy-for-local-use-documents)). A planned local
  check will compare tracked files with the local document corpus; CI has no corpus, so that check will be
  local-only.

## Quality gates

Every pull request and every push to `main` runs these in CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):

| Gate | What it checks |
|---|---|
| Lint and types | ruff, and mypy in strict mode over source, tests and scripts |
| Tests | Ubuntu and Windows; branch coverage of at least 95% |
| Graph | `kglab all --offline` on Ubuntu and Windows: the full graph passes SHACL, and its N-Quads hash and counts match the committed build report |
| Ontology | OWL 2 DL profile and the ROBOT quality report |
| Shape mutation | Every SHACL constraint, deleted, weakened or inverted, is caught by a test case |
| Logic mutation | 104 hand-written mutants of the validator, materialiser, store, command line, fetcher, raw cache, normalisers, privacy filter, organisation registry, graph builder, pipeline, SPARQL endpoint and distribution check are all caught |
| Package | The wheel carries the ontology and validates without a checkout; the source distribution holds nothing private |
| Secrets | gitleaks over the full history |

## Repository map

| Path | Contents |
|---|---|
| [`ontology/`](ontology/) | The OWL ontology, SKOS vocabularies, SHACL shapes and materialisation rules |
| [`src/kglab/`](src/kglab/) | The `kglab` package: fetcher, normalisers, graph builder, validator, store, materialiser, SPARQL endpoint, command line |
| [`tests/`](tests/) | The test suite; [`tests/cq/`](tests/cq/) holds the competency questions |
| [`scripts/`](scripts/) | Mutation checks, the distribution check and the data profiles |
| [`config/`](config/) | The study scope (regions, countries, sectors, sources) and the organisation registry |
| [`data/`](data/) | The fetch manifest, the normalised tables and the build report (raw data and the store stay local) |
| [`docs/`](docs/) | Decision log, ontology, research notes, evaluation design |

## How this was built

The code, ontology and documents were written with an AI coding assistant (Claude), directed and reviewed by the
author. Design decisions were also reviewed adversarially by separate AI model instances, each given one lens
([DECISIONS.md](docs/DECISIONS.md)). Claims from the input research were checked against their primary sources
before use ([RESEARCH_NOTES.md](docs/RESEARCH_NOTES.md)). Human labels (the entity-resolution gold set and the
judge-validation sample) will be the author's own, never model-generated.

## Licence

Code: [Apache-2.0](LICENSE). The licence covers the code only and grants no rights in any source data or document.
Data stays under its original licences; see [DATA_SOURCES.md](DATA_SOURCES.md).

This is a non-commercial research project. World Bank project documents are used under the World Bank's
non-commercial terms. They are fetched by script, indexed locally and **never redistributed**.

To cite this work, see [CITATION.cff](CITATION.cff).
