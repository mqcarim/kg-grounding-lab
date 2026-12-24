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
| 1 | Ontology, SHACL shapes, rules, regression suite | Done: ontology 0.5.2, [docs/ONTOLOGY.md](docs/ONTOLOGY.md) |
| 2 | Ingestion, entity resolution, SKOS enrichment, document chunks, store | In progress: fetch, normalise, graph build, validation, store and SPARQL endpoint done ([D-009](docs/DECISIONS.md)); entity resolution: version 2 on a fresh holdout, precision 1.000, recall 0.855 among scored and similar-name pairs and 0.73 over the frame (version 1: 0.23), the recall target met on the point estimate but not established at 95% by D-013's sample; a post-hoc addendum puts frame-wide recall at 0.73 and at least 0.62 at 95% ([D-010, D-012, D-013, D-019](docs/DECISIONS.md)); enrichment done: 167 World Bank sectors and themes linked to DAC codes, covering 67% of the projects' uses, both AI labellers agreeing; AI-rated, not independently verified, as the owner's packs closed unsat on 2026-12-22 ([D-014, D-020, D-031](docs/DECISIONS.md)); documents done: 1,512 World Bank project documents indexed and chunked locally, and the open text of 1,983 records in the graph ([D-015](docs/DECISIONS.md)) |
| 3 | Pre-registered question set and acceptance criteria | In progress: the feasibility census is run and frozen ([D-022 to D-027](docs/DECISIONS.md), [docs/FEASIBILITY.md](docs/FEASIBILITY.md), tags `pool-complete` and `feasibility-v1`): 122 templates in 107 families; (a) to (e) reach their test targets under every scenario, (f) is short as ruled before the marker ([TABLE.md](data/feasibility/v1/TABLE.md)). The owner's verification packs were built ([docs/PACKS.md](docs/PACKS.md), D-028) and closed unsat on 2026-12-22 (D-031, confirmed by the owner in D-032): the declined scenario is in force, so gold reads only questions tagged `none` or `registry-exact`, the D-002 trigger fires without widening, and (f) is not audited by the owner. The plan for the pre-registration step is adopted ([D-033](docs/DECISIONS.md)): the arms are frozen on dev (tag `dev-freeze`), the SPARQL floor is measured once (0.78), and the test file is sealed (264 base questions, 528 items, D-035) with its hashes in [acceptance.yaml](acceptance.yaml); the (e) gold, an independent audit and the owner's yes come before `prereg-v1`; draft design in [docs/EVAL_DESIGN.md](docs/EVAL_DESIGN.md) |
| 4 | The three arms, across local and API models | Not started |
| 5 | Metrics, scorecard, methodology | Not started |

No results are reported yet. Every number in this repository so far describes the data, the schema or the tests,
not the comparison.

## The explorer

**[mqcarim.github.io/kg-grounding-lab](https://mqcarim.github.io/kg-grounding-lab/)**: the whole store, 206,740
quads (the built graph, the 37,222 quads the rules infer, and the ontology) in a 2.2 MB download, loaded into your
browser tab. A WebAssembly build of Oxigraph, the same engine the
Python pipeline uses, answers SPARQL there, so no server answers your questions.

[![The explorer: a question answered in the browser, with one row traced to the file it came from, its licence and its SHA-256](docs/img/explorer-trace.png)](https://mqcarim.github.io/kg-grounding-lab/)

- **Eleven questions, each checked against the build.** For every answer the page computes a SHA-256 over
  its rows, in a fixed canonical form. It then compares that digest with the one the Python build stored, and
  shows "Same answer as the Python build" only when they match. Four of them are the lab's competency
  questions that answer on the full graph (the table below maps all seventeen). In CI the page's own engine
  files also answer the seventeen on the test fixture, and each digest must equal pyoxigraph's.
- **Every row traces to its source.** Click a row to see the file the row's facts came from: where it was
  published, its licence, SHA-256, size and retrieval time, and everything that file says about the resource.
  The trace also lists the graphs the question reads for names and codes (a code list, the lab's geography
  vocabulary). The build proves that list complete: it gets the same answer with only the row's graphs and
  those in view, and each listed graph changes the answer when it is taken away.
- **Your own SPARQL.** The explorer runs SELECT, ASK, CONSTRUCT and DESCRIBE. It refuses updates and `SERVICE`
  before the engine sees them, so the page never writes and never reaches the network. A prefix the page prints
  (`kgl:`, `dct:`, `prov:` …) is declared for you if the query leaves it out, and the page says so. The query is
  kept in the address (`#own=…`), so it can be sent or bookmarked, and "Download CSV" saves every row, not only
  the 500 on screen, as the same bytes `kglab query` writes. The build refuses a stored value a spreadsheet would
  run as a formula; the CSV of your own query holds what the engine returns.
- **The resolver's merges, with their evidence.** [A page](https://mqcarim.github.io/kg-grounding-lab/er/)
  lists the 115 groups of organisation names the resolver merges. Each group shows the names as written and
  the evidence that joined them: registry labels, exact names or the model's score. Version 2's clusters are
  applied in `graph:er`, each link with its method and probability ([D-017](docs/DECISIONS.md)); no link is
  verified by hand, and the gold answers never read them.
- **Answers without the engine.** With no WebAssembly, or with `?precomputed` in the address (useful on a phone
  short of memory or data), the page shows the answers the build stored, pinned by SHA-256 in the manifest. It
  still hashes each one against the build's digest and still traces every row to its file.
- **Rows first, on any screen.** The stored answer shows while the engine loads. On a phone each row is a card
  with its column names, and the trace is a sheet that Back closes. The table is one tab stop with arrow keys
  inside it. The ontology and merges pages have a find box, and the chosen theme follows to every page.
- **Every IRI of the graph resolves.** The IRIs live under `https://w3id.org/kg-grounding-lab/`, which redirects
  to this site ([D-017](docs/DECISIONS.md)): `/id/...` and `/vocab/...` open the explorer's description of that
  resource, and `ont#Term` opens [the ontology page](https://mqcarim.github.io/kg-grounding-lab/ont/), with one anchor per
  class and property and its count in the graph.

**The seventeen competency questions on the full graph.** The seventeen in [`tests/cq/`](tests/cq/) are written
against the test fixture, with its record identifiers, so they are the parity test, not the page's questions.
CQ13 to CQ17 each test one graph convention of [D-017](docs/DECISIONS.md). Rows on the full store, counted with
`uv run kglab query --file tests/cq/<file>` on 2026-12-17:

| CQ | Asks | Rows on the full graph | On the page |
|---|---|---|---|
| 01 | the status of one project | 0: names fixture project P000001 | any project's description (click its id) |
| 02 | co-financiers in Eastern Africa that also lend there | 2 (inferred, through the resolver's links) | question I lists the co-financiers as written |
| 03 | commitments by currency in one country | 2 (Kenya) | question VII, split as question II is |
| 04 | projects under a climate theme | 219 | question VIII, read from the source classifications |
| 05 | text chunks with their source | 0: names a fixture project (the graph holds 2,305 open-text chunks) | not yet |
| 06 | the file and licence behind one fact | 0: names a fixture project | the trace on every row |
| 07 | the names the World Bank goes by, with match scores | 9 mentions | question IX, counted per name (2 names) |
| 08 | records from other sources that match one record | 0: names a fixture record | not until the labels |
| 09 | an amount no source reports | 0, by design (unanswerable) | not yet |
| 10 | Eastern Africa projects that ended before 2019, against their planned end | 68 | question X, read from the source milestones |
| 11 | an approval date IATI does not report | 0, by design (false premise; names a fixture record) | not yet |
| 12 | what a property means | 1 | [the ontology page](https://mqcarim.github.io/kg-grounding-lab/ont/) |
| 13 | organisations named by more than one publisher, with how many publishers and names | 66 (through the resolver's links) | not yet |
| 14 | ADB projects, and the ADB records that report them | 1: 388 projects, 557 records | not yet |
| 15 | records each group lends to: the World Bank (IBRD and IDA) and the AfDB Group | 2: World Bank 452, AfDB Group 134 (asked without `org:subOrganizationOf*`, none) | not yet |
| 16 | the World Bank's total commitment in US dollars to Uganda alone | 1: 4,881,170,000 over 46 records (every source's US-dollar commitments would give 10,619,319,637.05; no World Bank record in Uganda names a second country) | not yet |
| 17 | records that include each Eastern Africa country | 5: ETH 87, KEN 98, RWA 65, TZA 86, UGA 97 (they add up to 433; the region holds 404 records) | not yet |

CI tests the explorer in three browser engines. Chrome (headless, desktop and an emulated phone profile) gets the
full check. Firefox (desktop) and WebKit, Safari's engine, emulating an iPhone with touch, get the core check
through Playwright: every answer, a trace with licence and SHA-256, Back on the trace sheet, the refusals, a query
of one's own and a clean console. WebKit on Linux is close to Safari, not Safari; no real iPhone is in the loop.
The page needs module workers and `DecompressionStream`. Measured in headless Chrome on
2026-12-14: on a 1440x900 desktop the page is ready in 0.88 s and the engine holds 313 MB of WebAssembly
memory; the page's own tab uses more (one 124,237-row answer added 131 MB of JavaScript heap). On the phone
profile (390x844, CPU slowed 4x, 20 Mbit/s) it was ready in 1.04 s, but that is not a phone measurement: the
CPU slow-down may not apply to the engine's worker. On a real phone short of memory, `?precomputed` is the
safe path.

```mermaid
flowchart LR
    subgraph build["kglab site (Python, at build time)"]
        G["graph checked against<br/>the build report's SHA-256"] --> Z["graph.nq.gz<br/>sorted; the unpacked bytes are pinned"]
        G --> D["each question answered<br/>by pyoxigraph, digest stored"]
    end
    subgraph tab["Your browser tab"]
        F["fetch and decompress"] --> H{"SHA-256<br/>matches?"}
        H -->|yes| W["Oxigraph (WebAssembly)<br/>in a Web Worker"]
        W --> A["answer, digest<br/>recomputed"]
        A --> T["row: named graph,<br/>prov:wasDerivedFrom file:<br/>URL, licence, SHA-256"]
    end
    Z --> F
    D -.->|"same digest?"| A
```

Build and check it locally (Node 22 and Chrome for the check):

```bash
uv run kglab all --offline                      # the graph
(cd site && npm ci --ignore-scripts)            # the pinned engine; its two files are checked by SHA-256
uv run kglab site                               # writes _site/ (two builds are byte-identical)
uv run kglab preview                            # http://127.0.0.1:8000/, served as GitHub Pages serves it
node site/tests/browser.mjs --dir _site --phone # headless Chrome: every answer, trace, refusal and route
node site/tests/engines.mjs --dir _site         # Firefox and WebKit (npx playwright install firefox webkit)
```

**Limits.** The page is a snapshot of the committed build, not a live view. Co-financier, borrower and most
implementer names appear as each source writes them; the resolver's links to one organisation are in `graph:er`,
measured on pairs labelled by two AI models, not verified by hand ([D-013, D-017](docs/DECISIONS.md)). GitHub Pages cannot rewrite paths, so an IRI reaches its
description through `404.html`. A linked-data client that asks for RDF by content negotiation therefore gets a 404;
the RDF is in `graph.nq.gz` and [`ontology/`](ontology/). The decision record is
[D-011](docs/DECISIONS.md).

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

From the committed tables, `kglab all --offline` builds **1,404 projects** (World Bank 515, ADB 557 activities
of 388 projects, AfDB 158, EBRD 134, GCF 40) into 168,245 quads in 522 named graphs, with 0 SHACL violations and
0 warnings. Every graph is described in `graph:prov` with its source URL, licence and SHA-256, so any answer
can be traced to the file it came from. The [build report](data/build/build-report.json) records the N-Quads hash and every value the
builder did not store; CI rebuilds the graph on Ubuntu and Windows and fails if anything differs.

## Entity resolution

The publishers name the same organisation in many ways, and different organisations alike. `kglab er` decides
which of the 953 distinct names left after the exact rules belong together, and two gold sets measure how well
it does ([D-010](docs/DECISIONS.md), [D-013](docs/DECISIONS.md)).

```mermaid
flowchart LR
    M["953 name records<br/>(2,080 mentions)"]
    N["Canonical names<br/>state · legal form · spelling"]
    X["Rules<br/>265 exact + 233 canonical,<br/>short-form, portfolio pairs"]
    S["Splink model<br/>2,289 scored pairs<br/>check_model"]
    C{"Clusters at p ≥ 0.95<br/>registry · cannot-link ·<br/>lists · siblings"}
    F["Frame: 71,771 pairs<br/>in 9 strata"]
    G["Holdout<br/>413 pairs + 30 repeats<br/>never seen in development"]
    L["Two AI labellers<br/>agree: label · differ: unsure"]
    E["kglab er --evaluate<br/>weighted P · R · F1<br/>bootstrap CIs · kappa"]

    M --> N --> X --> C
    N --> S --> C
    C -->|"688 clusters"| F
    F -->|"stratified, seeded,<br/>frozen"| G
    G --> L --> E
    C -.->|"prediction frozen<br/>at draw time"| E
```

- **Names first.** Each name is reduced to a canonical form: the state behind "Government of Uzbekistan", "The
  Republic of Uzbekistan" and "UZBEKISTAN SOVEREIGN" is one; legal forms and a "formerly …" aside are dropped, and short
  spellings ("Govt.", "Co.") written out. Rules join names whose canonical forms are equal, a declared short form and its
  name ("Nepal Electricity Authority (NEA)"), and a ministry renamed within one country whose portfolio
  nests in the other's ("Ministry of Water" and "Ministry of Water and Irrigation"); the model scores the rest.
- **Model.** Fellegi-Sunter (Splink 5) on the canonical name, whether every word of the shorter name is in the
  longer, short forms, IATI references and country. EM runs only on blocks where true matches are common, and
  the run fails if the fitted Bayes factors are not ranked.
- **Rules no score can break.** Two registry organisations, domestic public bodies of two countries, or sibling
  names ("NUR Sherabad Solar PV" and "NUR Samarkand Solar PV") never share a cluster; a name that lists several
  bodies joins only its canonical twins.
- **Measurement, not tuning.** Version 1 found only 23% of the true matches ([D-012](docs/DECISIONS.md)), so
  version 2 was built against version 1's 360 labelled pairs, and then frozen, with its targets fixed in
  writing (precision at least 0.95, recall at least 0.60), before a fresh holdout of 413 pairs was drawn
  (fresh pairs over the same 953 name records; [D-013](docs/DECISIONS.md)). Two AI models (Claude Sonnet 5.5 and Opus 5.5) labelled it, not a person, each
  blind to the other and to every score, following the [labelling guide](docs/LABELLING_GUIDE.md); where they
  differ the pair counts as unsure. They agree on 404 of 413 pairs (kappa 0.95). Each label is weighted by its
  stratum, so the estimates cover the 71,411 pairs of the frame outside the development sample, with the
  exact-name pairs left out of the headline.
- **Result: precision met; recall met on the point estimate, not established at 95%.** On the holdout no
  merge the resolver proposes was labelled wrong (precision 1.000; a heuristic floor of 0.905 by the rule of three, which allows 3 errors even in strata
  labelled in full).
  **Recall among scored and similar-name pairs is 0.855.** Over the whole frame the point estimate is 0.728, up
  from 0.23 and above the 0.60 target, but its 67,534 never-scored pairs rest on 30 labels, so the
  heuristic rule-of-three floor is 0.031 and the target is not established at 95% ([D-016](docs/DECISIONS.md)). The
  post-hoc addendum ([D-019](docs/DECISIONS.md)) had the same two models label 3,500 of those pairs and all
  1,113 cannot-link pairs: one match among the 3,500, already merged, and 7 cannot-link matches the resolver
  misses, mostly renamed ministries. Frame-wide recall is then 0.729 (0.604 to 0.885 by a bootstrap over
  entities), and at least 0.620 at 95%, since no miss turned up among the 3,500; counted as matches, the 7
  pairs the models split on would bring it to 0.578. Counted against it, the 9 pairs the models disagreed on
  would bring frame-wide recall to 0.58. Most of the 15 labelled misses are ministries renamed over the years (8 of them Ethiopia's finance ministry). Version 2,
  frozen as it is, is [applied](https://mqcarim.github.io/kg-grounding-lab/er/) in `graph:er`
  ([D-017](docs/DECISIONS.md)): each of the 2,080 mentions links to its cluster's organisation (a registry
  organisation, or one named after the cluster's most-mentioned record) with the method and probability of its
  strongest pair, and a name merged with no other is marked `er-unmerged-2`. The 15 known misses are not patched.

## Cross-source project census

How many projects do two of the five sources both describe? D-002 widens the scope if fewer than 40 such
matches are confirmed, so the count was fixed in advance ([D-018](docs/DECISIONS.md)): 2,494 candidate pairs
from three tiers (shared identifiers, named co-financiers, shared country, years and title words), plus 300
pairs drawn at random from those the title filter drops, each rated by two AI models, blind, on the
[project match guide](docs/PROJECT_MATCH_GUIDE.md) (kappa 0.77; every one of the 112 sessions audited,
[`data/census/`](data/census/)). Both models call **34 pairs the same operation, forming 17 operations**, and
split on 24; none of the 300 random pairs is a match, so the title filter misses at most 71.5 at 95%. These
are the AI key's counts, not the census count: that is the number the owner confirms (D-020), and with 34 the
widening trigger fires unless the 24 split pairs bring it to 40.

## Enrichment: World Bank sectors to DAC codes

The World Bank tags projects with its own sectors and themes; ADB, AfDB, EBRD and GCF use the OECD DAC purpose
codes. `kglab enrich` links the two, so one question reaches every source ([D-014](docs/DECISIONS.md)).

```mermaid
flowchart LR
    C["223 World Bank concepts<br/>62 sectors · 161 themes"]
    T["345 DAC targets<br/>codes · categories · groups<br/>(names only)"]
    S{"Seeded split<br/>65 development<br/>158 test"}
    R1["Round 1<br/>Claude Sonnet 5.5"]
    R2["Round 2<br/>Claude Opus 5.5"]
    P["Published link<br/>narrowest DAC concept<br/>holding both labels"]
    B["Baseline: embedding matcher<br/>frozen before test labels"]
    O["Owner pack (D-020)<br/>whitelist · random 40 · decoys"]
    G[("graph:enrich<br/>closeMatch · broadMatch")]

    C --> S
    T --> R1 & R2
    S --> R1 & R2
    R1 & R2 --> P --> G
    P --> O
    S --> B
    R1 & R2 -.->|"key"| B
```

- **Two blind labellers, one guide.** Each concept gets one answer: a DAC 5-digit code (`skos:closeMatch`),
  the narrowest DAC category or group (`skos:broadMatch`), or none, by the rules of the
  [enrichment guide](docs/ENRICHMENT_GUIDE.md). Two AI models label every concept without seeing each other's
  answers. They agree on 179 of 223 exact labels (kappa 0.85 on development, 0.77 on test) and almost always
  where both are confident (151 of 169).
- **What the graph gets.** The label both rounds gave; else the category or group both labels fall in; else
  nothing. That is 167 links: 113 close and 54 broad matches. 56 concepts stay unlinked: 31 that both rounds
  call cross-cutting (gender, fragility) and 25 they split on.
- **A baseline, honestly scored.** A small local embedding model (bge-small, names only) was tuned on the
  development split, frozen, and then scored on the test split. It puts a concept in the right DAC category
  71% of the time (95% interval 62% to 78%), not enough to publish, so the matcher stays a baseline.
- **What it changes.** "Where are the renewable-energy projects?" now counts World Bank projects too: Kenya
  has 30, where the IATI sources alone show 19.
- **Coverage by use, not only by concept.** The linked concepts carry 5,016 of the projects' 7,516 uses of a
  sector or theme (67%; sectors 87%, themes 61%), recomputed by `kglab enrich --evaluate`. The gaps matter: three
  energy sectors the labellers left unlinked (LZ, LP and LC) carry 162 of the energy sectors' 434 uses.
- **Not measured by a person.** The links' accuracy rests on two models of one family agreeing. The owner's
  enrichment pack ([D-020](docs/DECISIONS.md)), which replaced the first 30-link spot-check, was closed unsat on
  2026-12-22 ([D-031](docs/DECISIONS.md)). Gold answers read only links the owner has verified, so none reads
  these links. An AI rater's answers on the packs are reported apart and count for nothing
  ([D-029](docs/reviews/2026-12-20-packs-ai-rater/README.md)).

## Project documents

Phase 4's arms read project documents, so the lab needs a fixed corpus of them, cut into fixed chunks, without
redistributing text it may not share ([D-015](docs/DECISIONS.md), [D-001](docs/DECISIONS.md)).

| | Documents | Chunks | Where the text is |
|---|---|---|---|
| World Bank project documents (appraisal, information, completion reports and reviews, project papers, program documents) | 1,512 for 484 projects (39 serve more than one) | 214,752, median 1,015 characters | This machine only: the World Bank's terms allow no redistribution |
| Open text: World Bank abstracts and development objectives, IATI descriptions | 1,983 | 2,305 | In the graph, under CC BY 4.0 or the publisher's IATI licence |

- **One rule, fixed before any text was read.** Per project and core document type: the English document with a
  text version, the latest by date. `kglab documents` lists each project's documents from the Documents &
  Reports API (named fields only, never authors), selects by that rule and fetches the 1,512 texts (212 MB) into
  the local cache. Every selected text was served; four hold no text (a password-protected PDF, scans), and are
  indexed with no chunks.
- **What is committed is enough to check, not to read.** The [document index](data/documents/worldbank.jsonl)
  gives each document's type, title, date, URLs, the SHA-256 and size of its text, its number of chunks and a
  digest of its chunk list. Anyone who fetches the same bytes rebuilds the same chunks, and the digest shows it.
  A document whose bytes changed upstream stops the run instead of being re-indexed.
- **Chunks a reader can cite.** Paragraphs are packed into chunks of about 1,200 characters, never under 200,
  cut at sentence ends and at headings; each chunk keeps its page and section (98% name a section, 94% a page)
  and an id that hashes the document, the normaliser and chunker versions and the offsets.
- **A leak check guards the rule.** `kglab overlap` fails a commit if any file shares 12 words in a row with a
  cached document, however it is escaped, encoded or cased; it reports file and line, never the words. Its
  first run found the lab's own definitions of the environmental assessment categories quoting the safeguard
  policy, which appraisal documents quote too; they were rewritten.
- **In the graph**, each World Bank document is metadata only (type, title, date, link, terms, checksum), and
  the explorer's eleventh question shows each Kenyan project's objective, in the World Bank's open words, beside
  the number of its documents.

## Quick start

Requires [uv](https://docs.astral.sh/uv/); uv installs Python 3.12 and the locked dependencies.

```bash
uv sync --locked
uv run pytest -n auto                           # ontology, SHACL cases, rules, builder, endpoint, normalisers
uv run kglab all --offline                      # tables -> graph -> SHACL -> store (about 2 minutes)
uv run kglab query "SELECT (COUNT(*) AS ?n) WHERE { ?p a <https://w3id.org/kg-grounding-lab/ont#Project> }"
uv run kglab serve                              # read-only SPARQL endpoint at http://127.0.0.1:7878/sparql
uv sync --locked --group er && uv run kglab er  # entity resolution: model, pairs and clusters (data/er/)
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
- **From the deposit, without the sources.** Each GitHub release from 0.5.1 carries the source files, with
  personal data removed (D-021). `uv run kglab fetch --from-archive <unpacked folder>` restores the raw cache,
  checking every file against the committed [`data/manifests/archive.jsonl`](data/manifests/archive.jsonl);
  `kglab normalise` then gives the committed tables byte for byte, and CI checks that from the release asset.
- **Data figures.** Every number the documents cite about the source data (record counts, format quirks, the
  in-scope counts) is reproduced from the cache by `uv run python scripts/profile_worldbank.py` and
  `scripts/profile_iati.py`.
- **The graph.** `uv run kglab normalise` rebuilds the committed tables from the cache; `uv run kglab all
  --offline` rebuilds the graph from the tables and must reproduce the committed build report exactly.
- **Project documents.** `uv run kglab documents` fetches the World Bank project documents of the projects in
  scope into the local cache, checks each against [`data/manifests/documents.jsonl`](data/manifests/documents.jsonl),
  and rebuilds the committed [index](data/documents/worldbank.jsonl): a document whose bytes have changed
  upstream stops the run, and the index's chunk digests show whether your chunks are the lab's. The texts are
  used locally only and never redistributed
  ([DATA_SOURCES.md §2a](DATA_SOURCES.md#2a-non-redistribution-policy-for-local-use-documents)).
- **The leak check is local-only.** `uv run kglab overlap`, run by the pre-commit and pre-push hooks, fails if
  any file git would commit shares 12 words in a row with a cached document. CI has no documents, so it cannot
  run this check; it runs on the machine that holds them.

## Quality gates

Every pull request and every push to `main` runs these in CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):

| Gate | What it checks |
|---|---|
| Lint and types | ruff, and mypy in strict mode over source, tests and scripts |
| Tests | Ubuntu and Windows; branch coverage of at least 95% |
| Graph | `kglab all --offline` on Ubuntu and Windows: the full graph passes SHACL, and its N-Quads hash and counts match the committed build report |
| Ontology | OWL 2 DL profile and the ROBOT quality report |
| Shape mutation | Every SHACL constraint, deleted, weakened or inverted, is caught by a test case |
| Logic mutation | 1120 hand-written mutants of the validator, materialiser, store, command line, fetcher, raw cache, normalisers, privacy filter, organisation registry, graph builder, pipeline, SPARQL endpoint, entity resolution, its evaluator, recall addendum draw, key and estimates, the census summary, the applied clusters, the enrichment (published links, baseline scores, coverage by use, spot-check draw and page), the merges page's recall statement, the document fetcher, corpus run, chunker and leak check, the open deposit's redaction, restore and chunk list, the gold dataset's isolation, query guard and dropped DAC concepts, the dev-country draw, the split of each entity, a template's signature and the template loader, (d)'s computed part and side, (f)'s fields, answerable twins and two document checks, (e)'s pairs, strata, heading check and drop list, the pool-complete marker (its hashed files, its log and its refusals), the twins' reading of the records, the authoring runner, (e)'s frame kinds and their strata, the stand-ins for the unverified layers, the Links accessor and the tags it derives, the one store for every scenario, the instance checks, printed surfaces and answer normalisation, the family split and instance draw, pack B's anchor draw, the enrichment whitelist, its cap and its tie-break, the ladder and its counted families, the census table, its D-026 reports and its (f), (e) and study-country blocks with (e)'s replacements, the owner's (f) audit (its draw, pack, verdicts, Wilson interval, threshold and local read), the steps that join them (the anchor discard, the duplicate choice, disjointness and the negation rerun) and the census's world, the owner's verification packs (their blinding, decoy rules, ingest refusals, three states, cross-checks and trigger counts), the SPARQL endpoint's Host check, the explorer's build, its SPARQL guard, term writer and digest, and the distribution check are all caught |
| Package | The wheel carries the ontology and validates without a checkout; the source distribution holds nothing private |
| Explorer | `kglab site`, then headless Chrome on a desktop and a phone profile, then Firefox and WebKit (iPhone): every answer matches the build's digest, a trace shows source, licence and SHA-256, updates and `SERVICE` are refused, IRIs resolve, the console stays clean |
| Secrets | gitleaks over the full history |

## Repository map

| Path | Contents |
|---|---|
| [`ontology/`](ontology/) | The OWL ontology, SKOS vocabularies, SHACL shapes and materialisation rules |
| [`src/kglab/`](src/kglab/) | The `kglab` package: fetcher, normalisers, graph builder, validator, store, materialiser, SPARQL endpoint, entity resolution and its evaluator, enrichment, document corpus and chunker, leak check, command line |
| [`tools/labelling/`](tools/labelling/) | The offline labelling tool for the entity-resolution gold set, and the first enrichment spot-check page |
| [`site/`](site/) | The explorer: its page, questions, pinned engine and the headless-Chrome check |
| [`tests/`](tests/) | The test suite; [`tests/cq/`](tests/cq/) holds the competency questions |
| [`scripts/`](scripts/) | Mutation checks, the distribution check and the data profiles |
| [`config/`](config/) | The study scope (regions, countries, sectors, sources) and the organisation registry |
| [`data/`](data/) | The fetch manifests, the normalised tables, the build report, the document index (no text), and the entity-resolution and enrichment outputs and gold labels (raw data, document text, chunk lists and the store stay local) |
| [`docs/`](docs/) | Decision log, ontology, research notes, evaluation design, labelling and enrichment guides |

## How this was built

The code, ontology and documents were written with an AI coding assistant (Claude), directed and reviewed by the
author. Design decisions were also reviewed adversarially by separate AI model instances, each given one lens
([DECISIONS.md](docs/DECISIONS.md)). Claims from the input research were checked against their primary sources
before use ([RESEARCH_NOTES.md](docs/RESEARCH_NOTES.md)). The entity-resolution and enrichment gold sets were
labelled by two AI models, each blind to the other, at the author's choice ([D-012](docs/DECISIONS.md),
[D-014](docs/DECISIONS.md)); where a later answer key depends on them, the links it uses are verified by the
author, and the record says which is which.

## Licence

Code: [Apache-2.0](LICENSE). The ontology, shapes and vocabularies ([`ontology/`](ontology/)), the lab's own
labels and its data products are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (D-016, D-017;
attribution: "kg-grounding-lab (Qasim Carim), https://github.com/mqcarim/kg-grounding-lab, CC BY 4.0").
Neither licence grants rights in any source data or document: source data stays under its original licences;
see [DATA_SOURCES.md](DATA_SOURCES.md) and [data/README.md](data/README.md).

This is a non-commercial research project. World Bank project documents are used under the World Bank's
non-commercial terms. They are fetched by script, indexed locally and **never redistributed**.

To cite this work, see [CITATION.cff](CITATION.cff). Zenodo archives each release: the DOI
[10.5281/zenodo.25520727](https://doi.org/10.5281/zenodo.25520727) resolves to the latest version, and
[10.5281/zenodo.25520728](https://doi.org/10.5281/zenodo.25520728) is v0.5.2.
