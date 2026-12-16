# Changelog

All notable changes to the ontology, shapes and code. The ontology follows semantic versioning:
- **major:** a change that can break existing data or queries (a removed or renamed term, or a tightened
  cardinality);
- **minor:** a backwards-compatible addition (a new class, property or optional constraint);
- **patch:** documentation, labels or comments only.

Before 1.0.0 a breaking change is released as a minor version (Semantic Versioning, item 4) and is listed under
**Breaking** in its entry.

The ontology version (`owl:versionInfo`, `owl:versionIRI`), the shapes, vocabulary and package versions are kept
equal by a test, which also requires a CHANGELOG entry.

## [Unreleased]

## [0.5.1] - 2026-12-16

The open deposit of the source data, the rated census and recall addendum, and the council's rules for the
feasibility census (D-022). The ontology, the graph and every count are unchanged; only the version triples
move the store hash.

### Added
- **The cross-source project census, rated (D-018).** Both AI rounds of all 2,794 pairs (112 audited
  sessions), the key and its summary: 34 pairs accepted, forming 17 operations, 24 in review; the title filter
  misses at most 71.5 matches at 95%. `census.summarise` now reports decisions by pair of publishers, the
  operations of the accepted pairs and the miss bound. Pending the owner (D-020); below 40, so the widening
  trigger fires unless the owner's confirmations reach it.
- **The recall addendum, labelled (D-019, post hoc).** Both AI rounds of all 4,613 pairs (94 audited
  sessions), `kglab addendum --key` and `src/kglab/er_addendum.py`: frame-wide recall 0.729 (clustered 95%
  0.604 to 0.885; Jeffreys by stratum and sub-stratum; exact floor 0.620), 0.578 with the 7 split pairs
  counted as matches. D-013's verdict stands. The exact bound is taken on *missed* matches, a marked
  post-hoc reading of D-019 (one caught match was seen in the draw).
- 21 logic mutants for the addendum's key and estimates and the census summary (509 in all), all killed.
- **The open deposit (D-021).** `kglab archive --out DIR [--tarball FILE]` writes the 39 open source files
  with personal data removed (5,860 IATI `contact-info` elements; 5 sentences naming staff in 3 World Bank
  pages), the public chunk list of the World Bank documents (214,752 rows, no text, no headings), a manifest,
  a README with the sources' licences and `SHA256SUMS`, and packs it reproducibly.
  `kglab fetch --from-archive DIR` restores the raw cache, checking each file against the committed
  `data/manifests/archive.jsonl`; the cache accepts a deposited copy only under its recorded SHA-256. A cache
  restored this way normalises to `data/normalised` byte for byte. 15 more logic mutants (524 in all), all
  killed.
- **Dataset metadata.** `docs/DATASHEET.md` (Gebru et al.'s questions), `croissant.json` (Croissant 1.0, every
  file pinned to the release tag with its SHA-256, now written by `scripts/make_croissant.py`) and `.zenodo.json`
  for the Zenodo record. The published graph (`graph-X.Y.Z.nq.gz`) and the deposit are release assets, so their
  URLs and hashes never change. `tests/test_release_metadata.py` checks that CITATION.cff, `.zenodo.json` and
  `croissant.json` name the version and pin every link to the tag; release step 14 says how.
- `data/README.md`: known data issues found by the addendum labellers (a name's country follows its projects;
  IATI organisation references shared by distinct bodies).

### Changed
- **The w3id redirect is proposed** ([perma-id/w3id.org#7558](https://github.com/perma-id/w3id.org/pull/7558)),
  with D-017's table and a marked clarification for the shapes (`…/shapes`, `…/shapes/<version>`), which the
  website does not carry. ONTOLOGY.md no longer calls the redirect future work.
- **D-020 amended before any pack:** ER pack A also shows the addendum's 7 split pairs and 7 misses; packs
  expire at day 30 (D-022).
- **D-022, the feasibility census (council, under the owner's delegation).** The rules for `kglab
  feasibility`, the isolated gold dataset, the country split, pack B and the whitelist, the D-002 trigger
  table and the shortfall ladder, fixed before any template exists. EVAL_DESIGN: the Anthropic family is
  excluded from the evaluated tiers, gold reads owner-verified AI proposals, disjointness covers concepts and
  countries, and section 9 names the packs; each change is logged there.

## [0.5.0] - 2026-12-16

Closing Phase 2 after two independent audits (data and method; engineering and longevity), both "not yet".
Every IRI the lab mints moves to w3id.org, and resolver version 2 is applied in `graph:er`.

### Breaking
- **Every IRI moves to `https://w3id.org/kg-grounding-lab/` (D-017).** Terms (`…/ont#`), concepts
  (`…/vocab/`), shapes (`…/shapes#`) and instances (`…/id/…`) leave
  `https://mqcarim.github.io/kg-grounding-lab/`; a query, a stored IRI or a SPARQL prefix written for 0.4.0
  matches nothing. The website stays on GitHub Pages:
  w3id redirects `…/ont` to the Turtle file or the ontology page, `…/ont/<version>` to that release's
  `ontology/kgl.ttl`, and `…/id/…` and `…/vocab/…` to the explorer, whose `#describe=` now also takes a path
  relative to the base (`#describe=id/organisation/world-bank`). The base is one constant,
  `kglab.namespaces.BASE`; a test fails if the ontology, rules, queries, fixture, explorer or code still mint
  under the old base.
- **`BUILDER_VERSION` is `build-2`** (was `build-1`): every IRI changed, and `graph:er` applies resolver
  version 2.

### Added
- **Resolved organisations in `graph:er` (D-017).** Resolver version 2's committed clusters are applied, read
  only: each of the 2,080 mentions no exact crosswalk resolves gets `kgl:resolvedTo` its cluster's organisation,
  with the method and probability of the strongest pair joining it to another member (1,037 links), or
  `er-unmerged-2` and probability 1 when its cluster holds no other record (1,043). A cluster that reaches a
  registry record resolves to that organisation; the other 682 become `kgl:Organisation`s
  `id/organisation/er/<record>`, named after the representative record (most mentions, then lowest record id),
  with the other members' names as `skos:altLabel` (language `und`). `data/er` and `data/enrich` are
  byte-identical after `kglab er`; the build grows to 168,245 quads, 37,222 inferred. The merges page and the
  explorer's notes now say the merges are applied and not verified by hand.
- **The recall addendum's draw (D-019), frozen before any label.** `kglab addendum --draw` draws 3,500 of the
  67,504 never-scored pairs of resolver version 2's frame that D-013 did not draw (proportional to six
  sub-strata: same country or not, by three bands of core-name similarity; seed 20261216), takes all 1,113
  cannot-link pairs, and writes `data/er/gold-v2-addendum/` (design, counts, 47 rater sheets of at most 100
  pairs). `--check` reproduces it in CI; the first answer file freezes it. Tagged `er-addendum-v1`.
- **The cross-source project census, drawn and frozen (D-018).** `kglab census --draw` pairs the 1,235 units
  (World Bank projects, ADB projects, AfDB, EBRD and GCF activities) of different publishers by exact
  reference, co-financing evidence or a shared title word inside a country and three-year block: 2,494
  candidates, and 300 audit pairs drawn from the block to measure what the title filter misses. What raters
  see is open-tier text only, shuffled and side-swapped by the seed, in 19 batches, with the rating guide
  (`docs/PROJECT_MATCH_GUIDE.md`) and the prompt (`data/census/PROMPT.md`). `--check` (in CI) proves the draw
  reproduces; `--key` builds the AI key from two blind rounds. The draw is refused once any answer exists.
  *Amended before any valid rating:* each batch is read as sheets of at most 50 pairs, one field per line,
  under prompt version 2 (no programs, reasons written pair by pair, tool calls audited); the first 450
  answers, read through scripts, are discarded and kept in `data/census/discarded/`.
- **`kglab doctor`**: fails where the local documents exist and the pre-commit or pre-push hook is not
  installed (the only guard against committing licence-restricted text), and checks gitleaks and `uv.lock`.
- **The leak check reads what will be committed.** The pre-commit hook runs `kglab overlap --staged` over the
  staged blobs, not the working tree; the pre-push hook still sweeps everything git would track.
- **The embedding model is pinned** by repository revision and the SHA-256 of each file fastembed reads;
  a different file is refused (`ModelMismatchError`), and `enrich --predict` reproduces the baseline byte for
  byte.
- **The sdist's tests pass from the sdist**: it carries the committed data and documents the tests read
  (census included), every include is anchored, and `check_dist.py` forbids raw caches, document text,
  `labels/` and `.100x/`.
- `docs/MAINTAINING.md` (setup, environment variables, release checklist, mutants, source changes, upkeep),
  `data/README.md` (licence and attribution per folder), and a monthly workflow: dependency audit of both
  lock files, link check, and a source canary that makes one polite request per source; a failure opens an
  issue. Python 3.13 is allowed after a trial gave identical hashes; 3.12 stays the reference.
- The IATI tables keep each activity's `other-identifier` (reference, type, owner reference; tables version 4).
- Decisions D-018 (census), D-019 (recall addendum) and D-020 (owner packs), pushed before any label.
- CI: the graph job re-runs entity resolution and both evaluations on Linux and Windows and fails if
  `data/er` or `data/enrich` differ from what is committed.
- `docs/PROPERTIES.md`: each stated property of the lab tied to the tests that check it. `verify/` (a ledger
  of a tool outside the repository, not reproducible from it) is removed (D-016).
- Decisions D-016 (closing Phase 2: audits, council, approved resolution) and D-017 (graph conventions for
  0.5.0), with the audit and council papers in `docs/reviews/2026-12-16-phase2-close/`.
- New logic mutants, 488 in all, for the fetch guards, the CLI, the registry's windows and groups, the
  builder's ADB projects and applied clusters, the resolver's guards, the census, the staged leak check,
  `kglab doctor`, the model pin, the explorer's `#describe=` paths and the distribution check (all killed).

### Changed
- **Lending windows and groups (D-017).** IBRD and IDA are organisations `org:subOrganizationOf` the World Bank,
  and the African Development Bank and the African Development Fund of the new African Development Bank Group.
  A World Bank financing line or an IATI reference that names a window resolves to the window; a query for
  "the World Bank" follows `kgl:financedBy/org:subOrganizationOf*`. The windows and the group add no records
  for entity resolution, so version 2's records, pairs and clusters are byte-identical.
- **ADB projects (D-017).** Each ADB activity is `kgl:partOfSourceProject` of a `kgl:SourceProject` that carries
  ADB's project number (557 activities, 388 projects), with SHACL shapes for both.
- Entity resolution reads a mention as settled only when an exact crosswalk resolved it, so links written by
  applying clusters can never feed back into the clusters.
- `er.py` is now the package `kglab.er` (names, records, rules, model, cluster, sample); every output is
  byte-identical and all 53 of its mutants are still killed.
- **Licences (D-016, D-017).** The ontology, shapes and vocabularies (`dcterms:license` in each file's
  header), the lab's labels and its data products are CC BY 4.0; the code stays Apache-2.0. CITATION.cff
  lists both.
- Version 0.5.0: package, ontology (`owl:versionIRI <https://w3id.org/kg-grounding-lab/ont/0.5.0>`,
  `owl:priorVersion` 0.4.0), shapes, vocabularies and CITATION.cff.

### Fixed
- **The fetcher never caches an error page.** Any final HTTP status other than 200 is a `FetchError`
  (a 400, 204 or unfollowed 3xx was returned as data before). Every response is parsed or checked before it is
  cached: a Projects API page, the IATI bulk index, an IATI activity file (well-formed, root
  `iati-activities`), each code list, the country list, and a document's text (never an HTML page).
- **A source that changed upstream is refused, for every source.** The cache compares a re-fetched file with
  its recorded SHA-256 and keeps the record (`UpstreamChangedError`); before, only documents were checked.
  `kglab fetch` and `kglab documents` take `--accept-changed "<reason>"` to accept new bytes, and log each
  change with the reason in `data/manifests/changes.jsonl`. A documents run now reports every changed file, not
  the first.
- **No traceback for a user's mistake.** A file that cannot be read or parsed ends with one `error:` line and
  exit 2; a source or cache failure with one line and exit 1. `kglab fetch` reports a failed request, a corrupt
  cache file or a refused licence per item and goes on. `--port` takes a TCP port only; `enrich --pack` takes
  `dev` or `test` only. `kglab query` reads its query before it looks for the store.
- README: 115 merge groups (not 107), 522 named graphs (not 523), 39 documents serve more than one project (not
  "48 serve two"), the weighted estimates cover 71,411 pairs (not 71,771); the false statement that the gold
  labels would be the author's own is replaced with what D-012 and D-014 say. D-015's count of shared documents
  is corrected in place, marked.
- `kglab all --normalise` before any fetch ends with one `error:` line and exit 2, not a traceback.
- README and CITATION.cff: the build's figures and the package version are tied to `build-report.json` and
  `pyproject.toml` by a test (CITATION.cff said 0.2.0).

## [0.4.0] - 2026-12-16

### Added
- Project documents, `kglab documents` (`kglab.fetch.documents`, `kglab.documents`, decision D-015): the
  document lists of the 515 World Bank projects in scope from the Documents & Reports API, named fields only,
  and one document per project and core type by a fixed rule (English, with text, the latest), 1,512
  documents for 484 projects. The texts stay in the local cache (local-use tier, D-001); the committed index
  (`data/documents/worldbank.jsonl`) holds each document's metadata, SHA-256, size, number of chunks and a
  digest of its chunk list. A document list or text whose bytes changed upstream stops the run, a malformed
  list is refused before it is cached, an offline run rebuilds the same index, and a run with a file missing or
  failed never rewrites it. What the source refuses or lacks is recorded with the reason
  (`data/documents/unavailable.jsonl`: nothing, this time).
- The chunker (`kglab.chunks`, `norm-1` and `chunk-1`): canonical text, then paragraphs packed into chunks of
  up to 1,200 characters, cut at sentence ends and headings, never under 200, each with its page and the
  heading over most of its text. 214,752 chunks of the World Bank documents, kept locally.
- Documents in the graph: each World Bank document as local-use metadata in the graph of its project's
  document list; each World Bank abstract and development objective and each IATI description (1,983) as an
  open-tier document with its 2,305 chunks and their text. The build report counts documents and chunks.
- Ontology 0.4.0: the document-type scheme `kgv:doctype`. A minor version: an addition.
- The leak check, `kglab overlap`, in the pre-commit and pre-push hooks (DATA_SOURCES §2a): no file git would
  commit may share 12 words in a row with a local document, whatever its encoding, escapes, normal form or
  case; a hit is reported as file, line and document id, never the words. Local-only, as CI has no documents.
- The explorer's eleventh question, "What do Kenya's World Bank projects set out to do?": each objective in the
  World Bank's words, beside the number of the project's documents.
- 64 logic mutants of the chunker, document fetcher, corpus run, graph, pipeline and leak check
  (371 in all).

### Changed
- The environmental assessment category definitions (`ontology/vocab/schemes.ttl`) are now the lab's own
  summaries: the leak check found they quoted the safeguard policy's wording, which appraisal documents also
  quote.
- The explorer check accepts a graph download in megabytes (it is now 2.1 MB with the open text).

### Fixed
- DATA_SOURCES §1 said the IATI normaliser was "not yet built"; it is, and it never reads contact details.

## [0.3.0] - 2026-12-15

### Added
- Semantic enrichment, `kglab enrich` (`kglab.enrich`, decision D-014): the 223 World Bank sectors and themes in
  scope linked to DAC purpose codes (`skos:closeMatch`) or categories and groups (`skos:broadMatch`) in a new
  derived graph, `graph:enrich`. The links are what two blind AI labelling rounds agree on, under a new guide
  (`docs/ENRICHMENT_GUIDE.md`, version 2): 167 links, 56 concepts left unlinked. `--evaluate` builds each
  split's key, publishes `data/enrich/links.jsonl`, scores the frozen embedding baseline (fastembed with
  bge-small-en-v1.5, the optional `enrich` dependency group) on the held-out test split, and draws and scores
  the owner's spot-check.
- Ontology 0.3.0: `kgl:EnrichmentActivity`; the derived-graph shape accepts it. A minor version: an addition.
- `tools/labelling/spot-check.html`: an offline page for the owner to judge 30 random enrichment links, with
  its import, export and refusals tested under Node against what the evaluator reads.
- 43 logic mutants of the enrichment, its graph links, command and spot-check page (307 in all, with the one for the U+FFFE fix below); the harness
  now copies single files into folders it has not made. The pipeline tests read their own enrichment folder,
  never the repository's.
- The build report counts the enrichment links by kind; the explorer's renewable-energy question counts World
  Bank projects through them (Kenya: 30 projects, where the IATI sources alone show 19).
- World Bank normaliser (`kglab.normalise.worldbank`): typed project records from the cached API pages, with
  every format rule measured on the data and pinned by a test (RESEARCH_NOTES F3, F5). Sector shares follow a
  fixed precedence (decision D-008). All 2,909 cached projects normalise without error.
- `scripts/profile_worldbank.py`: reproduces every number the documents cite about the World Bank data.
- IATI normaliser (`kglab.normalise.iati`): typed activity records from the cached XML of ADB, AfDB, EBRD and
  GCF, streamed element by element, with a DOCTYPE refused before parsing. It decodes text escaped twice, adds
  the shares of a repeated DAC5 code, keeps the ADB project number, and never reads contact details
  (RESEARCH_NOTES F6). All 5,562 cached activities normalise without error; 889 are in scope.
- `scripts/profile_iati.py`: reproduces every number the documents cite about the IATI data.
- `kglab.normalise.privacy`: sentences of free text that name people are dropped before anything is stored
  (four World Bank development objectives name the co-task leader; one EBRD description names a sponsor).
- `kglab fetch --sources codelists`: the IATI code lists the sources use (DAC 5- and 3-digit sectors, countries,
  regions, currencies, policy markers; CC BY 4.0) and the World Bank API country list, for ISO alpha-3 codes.
  Only codes and names are kept, never the OECD-sourced descriptions.
- `kglab normalise` and the committed normalised tables (`data/normalised/`, decision D-002): every in-scope
  record, typed, as JSON Lines, with the raw file it came from, plus the codes those records use. CI can build
  the full-scope graph from them without the raw cache. 515 World Bank projects and 889 IATI activities; every
  row round-trips exactly through the codec.
- Organisation registry (`config/organisations.toml`, `kglab.organisations`, decision D-009): the six reporting
  institutions and funds, their IATI references, and the rules that sort World Bank financing lines into the
  Bank's own windows, generic categories and co-financiers.
- Graph builder (`kglab.build`): the normalised tables as RDF, one named graph per raw file, with PROV-O for
  each graph (source URL, licence, SHA-256, size, retrieval time), qualified participations, classifications,
  financing and milestones, code-list concepts, and exact organisation matches in `graph:er`. Every mapping
  rule is in D-009; every value it does not store is counted in the build report. Output is sorted N-Quads, so
  the same tables give byte-identical output on every OS.
- `kglab all --offline`: normalised tables → graph → SHACL validation → on-disk Oxigraph store with
  materialised inferences, writing `data/build/build-report.json` (committed: CI rebuilds on Ubuntu and
  Windows and fails if the N-Quads hash or any count differs). Full scope: 1,404 projects, 102,081 quads in 38
  graphs, 0 violations, 0 warnings.
- `kglab query` (SPARQL to CSV) and `kglab serve`: a read-only SPARQL 1.1 Protocol endpoint on localhost. The
  store is opened read-only, the update operation is refused (403), and so is any query that uses `SERVICE`
  (pyoxigraph would otherwise make outbound HTTP requests), including keywords spelt with `\u` escapes.
- IATI commitment providers: ADB names no funding organisation, only the provider of each commitment, so where
  an activity names no funder its commitment providers stand in (530 of 557 in-scope ADB activities; D-009).
- SHACL cases: one generated per property, from the ontology's `rdfs:domain`, so every domain-shape target is
  tested on its own; cases for the provenance nodes the store and rules engine write; datatype cases.
- Organisation entity resolution, `kglab er` (`kglab.er`, Splink 5 in the optional `er` dependency group;
  decision D-010): name records from the unresolved mentions, exact-name pairs, a Splink model refused unless
  its Bayes factors are ranked (`check_model`), and clusters under rules no score can break (registry
  organisations, the cannot-link rule, names that list several bodies). Outputs in `data/er/` are byte-stable
  and committed.
- The entity-resolution gold sample: a frame of 71,757 pairs in nine strata, 225 pairs drawn without
  replacement with 30 blind repeats, frozen once drawn (`--sample`, `--resample`, `--topup`).
- `kglab er --evaluate` (`kglab.er_eval`): design-weighted precision, recall and F1 of the clusters against the
  owner's labels, with stratified bootstrap intervals, a rule-of-three recall floor, unsure-as-same and
  unsure-as-different bounds, intra-rater kappa, a precision-recall curve and the top-up rule, all fixed before
  any label.
- The labelling guide (`docs/LABELLING_GUIDE.md`, version 2) and an offline labelling tool
  (`tools/labelling/label.html`): no network by its content security policy, no score shown, notes kept as
  typed, all-or-nothing import, an export reminder every 50 labels, dates without times. Its pure functions are
  tested under Node, and its export is tested against the evaluator.
- The graph explorer, `kglab site` (`kglab.site`, `site/`; decision D-011): the whole store, compressed to 792 kB,
  runs in the browser on Oxigraph's WebAssembly build. Six competency questions are each answered in the page and
  checked against the digest the Python build stored. Every row traces to its source file, licence and SHA-256.
  The page also runs your own read-only SPARQL, with `SERVICE` and updates refused. It is published as static
  files; two builds are byte-identical. The engine files are pinned by SHA-256.
- Resolvable IRIs: `404.html` forwards `/id/...` and `/vocab/...` to the explorer's description of the resource,
  and `ont/` (`kglab.ontology_page`) gives every `kgl:` class and property an anchor, with its count in the graph.
- The proposed-merges page, `er/` (`kglab.er_page`): the resolver's 107 groups of organisation names (115 since entity resolution version 2). Each
  group shows the names as written and the evidence (registry labels, exact names, model scores at 0.95 or
  more), under a banner that none is applied.
- Stored answers (`answers.json`, pinned in the manifest): the explorer answers its questions and traces their
  rows without WebAssembly, when the engine fails, or on request (`?precomputed`).
- `kglab preview`: serves the built explorer on localhost as GitHub Pages does, `404.html` included.
- Explorer trace, "Check it yourself": for a fixed file, the command that fetches it from its publisher and
  hashes it, with a copy button. A live API response gets a note instead: it changes, so a fresh fetch
  rarely hashes the same. Commands for macOS/Linux and Windows PowerShell. Until a reader opens a trace once,
  the answer says that a row opens its source.
- CI job "explorer": builds the site and checks it in headless Chrome (`site/tests/browser.mjs`) on a desktop and
  a phone profile. Each answer, trace, refusal and route, and the console, are checked.
- CI job "pages": on a push to `main`, once every other job has passed, it publishes the site the explorer job
  checked to GitHub Pages.

- `tests/test_trace_truth.py`: for every row of every published question, the trace's file, SHA-256, size,
  licence and retrieval time are checked against the downloaded bytes; each cited graph is bound to its file
  by content (every project it holds is a record in that file); and every text fact the trace shows about a
  project appears in that project's own record. Local only: `data/raw` is not in the repository.

### Fixed
- The explorer wrote the noncharacters U+FFFE and U+FFFF as themselves where Oxigraph escapes them, so an answer
  holding one would not have matched the build's digest. Found by a property test; a new test now checks every
  code point Oxigraph escapes (37 of the 1,112,064), and a mutant pins it.
- The shape mutation check silently skipped every mutant that touched a blank node (every `sh:in` list, `sh:or`
  member and qualified value shape): each worker re-parsed the shapes, and rdflib gives blank nodes new
  identifiers on every parse. Workers now share one parse, and a mutant that does not apply is an error, never a
  survivor. Deleting a qualified value shape now deletes its counts too, so the mutant stays well-formed.
- Logic mutation check: mutants run in parallel, each in its own copy; a boundary case for the `Retry-After`
  cap; mutants for the distribution check.
- Private working inputs moved under `docs/_input/` (ignored); the distribution check allows in `docs/` only the
  documents `pyproject.toml` lists.
- `kglab fetch --sources` accepted any name and fetched nothing for an unknown one, exiting 0; names are now
  checked against the known sources.
- The first entity-resolution model was degenerate (exact names counted for less than shared words; one level
  had m = 3.8e-17) and its sample could not support the stated estimates. Both were found by review and replaced
  before any label (D-010, "History").
- CI's lint job installs every dependency group, so mypy checks the Splink calls against Splink itself.
- The explorer's browser check failed on a cold CI runner: Chrome took more than 10 s to open its DevTools
  port. The check now reads the port from Chrome's own start-up line, waits up to 30 s, and prints what Chrome
  said when it never opens.
- Explorer craft: one easing and two durations for all motion (none under reduced motion); a failed query
  shows the engine's message as an error, not as an empty answer; on phones the row of questions fades at
  the edge while more lies past it, the theme button is 44px tall, and the keyboard hint is hidden.
- Explorer, after an external review (round 1):
  - The build compared kg.nq and the store's quad count, but published the store's dump: a store with one quad
    changed and the same count passed. The build report now pins the dump's SHA-256
    (`store_nquads_sha256`, from `kglab.store.canonical_nquads`) and `kglab site` refuses any other.
  - The page says the graph is a slice (1,404 projects since 2000, 13 countries, three groups of sectors),
    read from the scope file at build time; totals are over that slice.
  - Question II no longer adds Bangladesh-only commitments to commitments that also cover other countries
    (the whole amount, not a Bangladesh share); question III gives one row per project with its countries.
  - Question III listed its countries in hash order, so the browser and the Python build could give two
    digests for one answer. The order is now fixed, and a test refuses `GROUP_CONCAT(DISTINCT ...)` outside
    the sorted graphs column.
  - A running query can be stopped, and stops itself after 30 s; the engine restarts and answers the next.
  - "First 500 rows" now says when there are more; a malformed address or manifest shows an error, not a
    blank page; a trace on a non-IRI cell is refused; numbers of 2^53 or more keep their digits.
  - The update check names the update forms instead of the read forms, so text that is not SPARQL reaches
    the parser and gets its message.
  - A note for browsers without JavaScript, with links to the plain files.
- Explorer, after an external review (round 2):
  - Question IV counted 80 countries outside the scope, through multi-country projects; it now counts only
    the 13 countries of the scope.
  - Four competency questions that answer on the full graph are on the page (VII to X: CQ03, CQ04, CQ07,
    CQ10). CQ04 and CQ10 read the source classifications and milestones that the rules turn into shortcuts,
    so their rows trace to the source files, with the same projects as the test versions (219 and 68).
  - A question names the graphs it reads for names and codes (`# reads:`), and the trace shows them. The
    build refuses a question whose answer changes with only its cited and declared graphs in view, and one
    that declares a graph it does not need. A schema graph links its file in the repository at the build's
    commit.
  - The manifest and the page foot name the commit the site was built from.
  - A double click no longer restarts the engine: a new pick stops only a query older than 300 ms. A restart
    reuses the compiled engine, the graph's gzip bytes and a spare worker loaded in advance, so it needs no
    network.
  - A prefixed name with an escaped quote (`ex:a\'`) hid a `SERVICE` keyword from the refusal, in the page and
    in `kglab serve`; the escapes of prefixed names are now read as code.
  - Decimals show their own digits, cut at six places, never rounded (0.005 no longer reads 0.01).
  - The title "Your own query, edited from …" no longer sticks to later queries; an empty box and a syntax
    error are said in words; a derived graph's trace says "graph", not "file", and shortens its activity.
- Explorer, after an external review (round 3, interface):
  - On a phone each answer row is a card, its column names beside its values, so no column hides off the side;
    25 cards show before a "Show all N rows" button. The merges table does the same. Touch targets are 44 px,
    measured in the browser check with touch emulated.
  - The stored answers show while the engine loads, so a slow phone sees rows at once; they become
    interactive when the engine is ready. The engine and the graph download in parallel.
  - The three pages share a navigation bar; the ontology and merges pages get a find box; the chosen theme
    follows to every page, and a light system with nothing saved opens Paper.
  - The answer table is one tab stop with arrow keys inside it, and each row says what choosing it does. On a
    phone the trace is a sheet that Back closes, keeping the question in the address.
  - The faint text colour passes 4.5:1 in both themes; the trace header stays in view as the trace scrolls;
    the 404 page matches the site.
  - After the judge's look: on a phone the source line of each card wrote one letter per line, and the button
    listing every question never showed (two CSS rules overridden by later ones); both are fixed and checked
    in the browser. The table's source header no longer shares a class with the trace panel's header.
  - A traced row has its own address (`#question/row=N`), which opens that row's trace on load; an address
    that names no question says so. The download line counts the 4.4 MB engine as well as the graph.
  - The theme switch names the theme in use and sits beside the page links on every page; the find boxes
    match merge groups by name only, narrow the ontology's contents and headings, and say when nothing
    matches. Question notes are two plain sentences each. Picking a question closes the box that "Write your
    own" opened; the editor fits its query.
- Explorer, after an external review (round 4, interface):
  - On a phone the first answer card is on the first screen: the questions are a row of numerals (all titles
    one tap away), the masthead keeps its essentials and the query box follows the rows. A tap beside a
    card's link opens the trace instead of another page.
  - On a desktop the page scrolls, not a box inside it, and the table's header row sticks to the window.
    Beside an open trace on a laptop the question rail gives way to the table.
  - Rows shown while the engine loads open their trace from the build's stored provenance, and the trace
    stays open when the engine arrives. Arrow keys step through rows from inside the trace.
  - The explorer, ontology and merges pages share one frame; their find boxes stay in view; on a phone the
    merge groups open on a tap (the page is 17,938 px tall, from 70,102).
- Explorer, after an external review (round 5, ship test):
  - On a phone nothing is wider than the screen (hidden labels had widened the page to 530 px). Each card
    starts with its source line, a tap anywhere on it opens the trace, and the first card's source line is on
    the first 375x667 screen. On a short landscape screen the questions are a row of numerals too.
  - A row address (`#q/row=40`) opens the trace and scrolls to the row, even past the first 25; a row the
    answer does not have is named in a notice instead of being dropped. "↑ Questions" shows only while
    scrolling up, so it no longer covers a card.
  - Everything the graph says about a project or organisation comes 500 rows at a time with "Next 500 rows"
    and a count ("rows 1–500 of 2,030"). The trace links to the project's full description.
  - A query with `FROM` says that FROM is not applied, on the page and in `kglab query` (which reads the union
    of all graphs, as the page does); a test checks that both find the same FROM clauses.
  - A "Stored answers only" link opens the page without the query engine, for a browser that cannot run it.
  - The ontology term an address names lands below the sticky find box, not under it.
  - The merges page counts records and distinct names apart ("3 records · 2 distinct names"); a record is one
    name as one publisher writes it.
  - The README's picture is retaken from the current build.
- Explorer, after an external review (round 6, ship test):
  - On a phone "Write your own SPARQL" puts the editor above the answer and brings it to the top; a failed
    query off the screen scrolls into view.
  - A row address typed into a tab that already has the page open keeps its row. The browser fires popstate
    before hashchange, and the trace's close had stripped the row first; Back on the phone's sheet still drops it.
  - Short screens: at 320x568, 640x360, 667x375 and 844x390 the first row's source line is on the first
    screen, and landscape phones up to 48rem wide show cards. At 1280x720 the masthead is 247 px and two rows
    show.
  - A chosen row lands clear of the table's sticky header on a tablet and a small laptop.
  - Prefixes the page prints are declared for a query that leaves them out, and the page says which; an
    undeclared prefix it does not know is named, not reported as a syntax error.
  - A query of one's own is kept in the address (`#own=…`); "Download CSV" saves every row. `SELECT *`
    columns follow the order the pattern names them, not the engine's sort.
  - An edited question takes the own-query note and address; World Bank source labels name the country;
    `ont/#NoSuchTerm` says that nothing has that name; the trace sheet's head has a rule under it.
  - Question VII's note said "per institution"; CQ03 sums per currency over every institution.
  - The merges page counts registry labels apart from publisher records ("1 record · 5 registry labels").
- The entity-resolution gold set is labelled and scored (D-012, a post-hoc change to D-007 and D-010): two AI
  models (Claude Sonnet 5.5 and Opus 5.5) labelled every pair blind to each other and to every score; where they
  agree the label stands, where they differ the pair is unsure. They agree on 355 of 360 pairs (kappa 0.97). The
  first 225 pairs held too few matches, so the top-up D-010 fixed drew 135 more. Headline: precision 1.000 (at
  least 0.893 by the rule of three), recall 0.227 (95% interval 0.151 to 0.372). Both rounds, the key and the
  report are in `data/er/gold/`.
  - `er_eval.precision_floor`: a rule-of-three lower bound for precision, added after the first scores because
    the bootstrap has nothing to resample when no false merge is seen.
  - The merges page states the measured figures and that the pairs were labelled by AI models, not by hand; it
    refuses a report that scores another sample than the one on disk. "Hand-checked" is gone from the explorer,
    the question notes, the README and the guide.
- Entity resolution version 2 (D-013), built because version 1 found only 23% of true matches, and measured on
  a fresh holdout it never saw. Version 1's sample, labels and scores stay as its record.
  - Canonical names (`er.canonical_name`): one key per state however it is written, legal forms, asides and
    spellings dropped, a name inverted around its state put back. Rules join canonical twins, declared short
    forms, and a ministry renamed within one country whose portfolio nests in the other's (`exact-name-2`, `canonical-name-2`, `short-form-2`,
    `portfolio-2`); the model adds a word-subset level and the country, and sibling names never share a cluster.
  - Pre-registered before the draw: precision at least 0.95 and recall at least 0.60 on the holdout's headline.
    Holdout of 413 pairs plus 30 repeats (`data/er/gold-v2/`), labelled by Claude Sonnet 5.5 and Opus 5.5 as in
    D-012; they agree on 404 of 413 pairs (kappa 0.95). Headline: precision 1.000 (at least 0.905 by the rule
    of three), recall 0.728 (95% interval 0.628 to 0.842). Both targets met. With the 9 unsure pairs counted
    as same, recall is 0.577; the D-013 entry and the merges page say so.
  - `kglab er --evaluate` scores every sample with labels; each section of the report gives its own unsure
    bounds (added after the first holdout score, descriptive only), and the command prints the headline's.
    An unknown unsure mode is refused.
  - The merges page states the holdout figures beside version 1's, the recall if every disputed pair is a
    match, and each rule in words.
- Explorer, after an external review (round 7, ship test):
  - Question V asked which projects "closed" in 2022 or later, over five the World Bank lists as Active (one
    closes in 2027). It now asks which have a closing date in 2022 or later, and the note says a date after today
    is a plan.
  - On a touch tablet the table shows each row's file name until a trace opens, and a tap on a link inside a
    row opens the row's trace, as on a phone; the trace links the project.
  - "Download CSV" and `kglab query` write the same bytes: both sort the items of a `graphs` cell by code point
    (`toCsv` in `canon.js`, `serve.answer_csv`), and a test compares them for every question.
  - The build refuses a stored text value that begins with `=`, `+`, `-`, `@`, a tab or a carriage return, so no
    cell of a published question's CSV runs as a spreadsheet formula. Today's graph holds none.
  - On a landscape phone the headline gives way to the answer. On a phone "Proposed merges" reads "Merges" and
    the page links never wrap, in a wide font such as Linux's DejaVu Sans too (checked at 280, 320, 360 and
    390 px). The download button looks like the page's other buttons; the text grows on screens 2,400 px wide
    and up.
  - The logic mutation harness: a mutant whose snippet now occurs twice in `canon.js` errored; it is split in
    two, and the CSV sort and the formula refusal have mutants of their own.
- `kglab query` writes the answer's CSV bytes as they are: on Windows it had re-encoded them to cp1252,
  doubled each row end and failed on text outside cp1252.
- The explorer is tested in Firefox (desktop) and in WebKit, Safari's engine, as an iPhone with touch
  (`site/tests/engines.mjs`, Playwright 1.66.0 pinned by the site's lockfile, run in CI). Both give every
  stored answer, a trace with licence and SHA-256, the refusals and a clean console. The test passes
  functions, never strings, because the page's Content-Security-Policy refuses `eval`.
- A mutant that dropped the sorting and de-duplication of SHACL results survived about one harness run in
  three, because pySHACL's order follows hashing. A test now feeds the validator a fixed results graph with a
  repeat and a reverse order, so the mutant dies on every run.
- The preview's content-type test now holds on every host: Ubuntu's tables agree with the site's own, so a
  mutant that dropped the site's table survived there.

## [0.2.0] - 2026-12-14

A rework after an adversarial review of 0.1.0 by separate AI model instances (see docs/DECISIONS.md). The ontology is now in the OWL 2 DL profile (checked with ROBOT 1.9.8;
0.1.0 had 41 profile violations), every instance-level fact is reified once and shortcut properties are derived
from it by rule, and the shapes are checked by a mutation suite.

### Breaking
- Removed properties `kgl:participant`, `kgl:role`, `kgl:mention`, `kgl:date`, `kgl:text`, `kgl:byteLength` and
  `kgl:retrievedAt`. They are replaced by `kgl:orgMention` and `kgl:participationRole`, `kgl:milestoneDate` and
  `kgl:valueDate`, `kgl:chunkText`, `dcat:byteSize` and `prov:generatedAtTime`.
- Removed the `reporting` organisation role: the reporting organisation is `kgl:reportedBy`, a fact about the
  record, not a role in the project.
- All 0.1.0 materialisation rules were replaced (see Added).
- Instance IRIs use flat, prefix-friendly namespaces (`project:`, `organisation:`, `mention:`, `node:`,
  `document:`, `chunk:`, `match:`, `srcfile:`, `graph:`, `activity:`).
- Byte sizes are `xsd:integer` with a lower bound of 0, not `xsd:nonNegativeInteger`: Oxigraph stores derived
  integer types as `xsd:integer`, so the stricter datatype failed after a store round trip
  (docs/RESEARCH_NOTES.md).

### Added
- Ontology: 34 classes and 62 properties (35 object, 26 datatype, 1 annotation). New:
  - `kgl:OrgMention` with `kgl:resolvedTo`: a source's mention of an organisation stays separate from the
    resolved organisation, so entity-resolution decisions are auditable and reversible;
  - `kgl:ProjectMatch` with probability, method and decision; `kgl:correspondsTo` (symmetric, irreflexive)
    is derived only from accepted matches. `owl:sameAs` is never used;
  - `kgl:Classification` (share percent, policy significance) and `kgl:Milestone` (typed dates);
  - the annotation `kgl:shortcutProperty` on roles and milestone types, which drives one generic rule each
    instead of one rule per property;
  - provenance classes `kgl:AssertionGraph`, `kgl:DerivedGraph`, `kgl:SchemaGraph`, `kgl:RuleActivity` and
    `kgl:EntityResolutionActivity`.
- Vocabularies: 64 concepts in 14 schemes, each concept typed `skos:Concept`. New: `vocab/geography.ttl` (the
  study regions and 13 countries, matched to the EU country authority by ISO 3166 alpha-3) and
  `vocab/mappings.ttl` (IATI policy markers to World Bank themes, `skos:closeMatch`). The IATI codelist concepts
  carry their source and licence (CC BY 4.0, IATI Secretariat).
- Shapes: 37 node shapes, 99 property shapes and 8 SHACL-SPARQL constraints, each with a message:
  - domain shapes (`sh:targetSubjectsOf`) catch facts whose subject has no type;
  - warnings for source-data inconsistency: sector shares above 100.5%, dates out of order;
  - dataset integrity checks outside SHACL: the default graph must be empty and every named graph must be
    described in the provenance graph.
- Rules: 7 SPARQL CONSTRUCT rules (`ontology/rules/`). The inferred graph is rebuilt on every run, and each run is
  recorded as a `kgl:RuleActivity` identified by the SHA-256 of the rule set.
- Regression suite:
  - 287 SHACL cases, including generated date and pointer cases and boundary cases on both sides;
  - 12 competency questions, each with its exact answer;
  - a logic mutation check (`scripts/logic_mutation.py`, 38 mutants);
  - a distribution check (`scripts/check_dist.py`).
- The package ships the ontology inside the wheel (`kglab/ontology`) and a `py.typed` marker, so an installed
  `kglab validate` works without a checkout.
- `kglab validate --report-json` writes a canonical JSON report.
- `kglab fetch [--sources …] [--offline]`: a polite fetcher (robots.txt, at most one request per second per host,
  `Retry-After`, blocks recorded and never retried) with a checksummed raw cache and a committed manifest
  (`data/manifests/raw.jsonl`). The scope is defined in `config/scope.toml`.
- CI: lint and strict types; tests on Ubuntu and Windows with branch coverage of at least 95%; OWL 2 DL profile
  and ROBOT report; mutation checks; distribution checks; gitleaks over the full history. Also added
  `CITATION.cff` and a pre-commit configuration.

### Changed
- `ValidationReport` is immutable and totally ordered, its summary and JSON are deterministic, and validation
  never modifies its input graph.
- `kglab validate` exits 2 on a missing file or a negative threshold, and fails on an empty dataset.

## [0.1.0] - 2026-12-14

### Added
- Ontology `ontology/kgl.ttl`: 26 classes and 55 properties (33 object, 22 datatype) for projects, organisations and roles, financing,
  geography, sector and theme classification, safeguard categories, documents, chunks and provenance. It reuses
  SKOS, W3C ORG, PROV-O, DCTERMS and DCAT.
- Controlled vocabularies `ontology/vocab/schemes.ttl`:
  - organisation roles;
  - harmonised status (IATI ActivityStatus), with the World Bank statuses mapped to it;
  - flow types and milestone types;
  - World Bank safeguard categories and ESF risk ratings;
  - access tiers and the simulated visibility labels.
- SHACL shapes `ontology/shapes.ttl`, with a severity convention: a violation is a pipeline bug; a warning is a
  source-data inconsistency.
- Materialisation rules `ontology/rules/*.rq` for the shortcut properties, run to a fixpoint into an
  `inferred` graph.
- Regression suite:
  - a SHACL case table, in which each mutation of the fixture names exactly the constraints that must fire;
  - property-based tests;
  - competency questions (`tests/cq`);
  - a shape mutation check (`scripts/shape_mutation.py`).
