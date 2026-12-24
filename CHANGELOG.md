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

### Added
- **The step 10 audit's fixes (`docs/reviews/2026-12-24-step10/`).** EVAL_DESIGN gives the embargo seed and its
  draws (section 6), the judge's selection and substitute rules and the 160-item sample's draw and seed
  (section 7), H-S5 beside the paraphrases' wording change, the model alias instead of "a named snapshot", and
  the path to the tag under each answer on the setting; `acceptance.yaml` holds them, the four `qwen2.5:3b`
  hashes and a note on the API tiers, and its test reads every value and sequence from its source. `kglab seal`
  gains `close-e --default` (D-035's state for the tag), `check [--copy]` (every layer, the pair rebuilt and a
  copy against the manifest), `owner-pack` and `owner-take` (the owner's 40 paraphrases, a "different" verdict
  with the owner's wording), per-draft counts in the manifest, verifier reasons limited to the prompt's codes,
  drafts only where a question needs them, and numbers matched with or without group separators.
- **The sealed test split (D-033 step 8, part A).** 264 base questions ((a) to (f) 40, 60, 40, 60, 40 and 24,
  71 families) materialised twice to the same bytes, then one paraphrase each under the committed prompts: the
  drafter (a Sonnet 5.5 subagent) passed the deterministic checks on 261 and failed 3 on `hedge`; the redraft
  passed them on 3 of 3; the verifier (a Haiku 5.5 subagent) passed 261 of 261 and 3 of 3. 528 items, none
  flagged (D-035's limit is 10). The overlap scan found no 12 words in a row of a local-use document and the
  person-name rule nothing. Wording change of the paraphrases: median 0.28, 3 add no word the question lacks,
  7 are below 0.10 (descriptive: a weak paraphrase shrinks H-S5's drop). The files stay in the
  git-ignored sealed folder, with a second copy outside the tree (plain, same machine, not yet in the owner's
  backup); `data/questions/v1/test-manifest.json` holds the counts, hashes, the 528 salted hashes and the
  drafting log, which holds no text. The maintainer saw counts and hashes only. The (e) gold (part B) waits for
  the owner (D-035).
- **`acceptance.yaml` (D-033 step 9).** What the test run is held to: the design by its hash, the S0 counts, the
  primary model and its digest, the five confirmatory tests, the intervals, the judge's bar, the floor as
  measured, the `dev-freeze` record and each arm's frozen settings hash, and the sealed files' hashes, read by
  the runner's guard. `tests/test_acceptance.py` reads every value from its source (EVAL_DESIGN, `table.json`,
  `eval/dev-freeze.json`, the test manifest), so a later change to the design fails until it is re-hashed and,
  after the tag, listed as post hoc. Final under D-035's default only: under an "off" answer the (e) gold
  changes the sealed hashes before the tag, and steps 9 and 10 are repeated.
- **The seal tooling and its dev rehearsal (D-033 step 8, D-035).** `kglab seal` (`src/kglab/seal.py`, outside
  the `dev-freeze` record, which it does not change) materialises a split's canonical layer from the census,
  writes the drafter's and verifier's inputs under opaque salted keys, takes their outputs with deterministic
  checks (empty, unchanged, surface-missing, gold-added, lab-name, hedge), chooses one paraphrase per base
  question by D-035's rule, builds the question and gold files (528 rows on test, or nothing), scans them for
  overlap with local-use text and person names, and copies the sealed files outside the tree. On the test split
  it prints only counts and hashes. The committed prompts are in `eval/drafting/`. Rehearsed twice on the 66
  dev questions: rehearsal 1 verified 61 on the first draft and 5 on the redraft, and was not committed (its
  hex keys tripped gitleaks; keys are now 16 decimal digits); rehearsal 2 (`data/questions/v1/rehearsal/`,
  labelled, never run through an arm) verified 66 of 66 on the first draft. 132 items, none flagged.
- **D-035, step 8's three defaults (EVAL_DESIGN sections 2, 4, 7 and 9).** A paraphrase that fails (at most
  three drafts; the last draft passing the checks is used, flagged; more than 10 of 264 flagged stops for a
  council), (e) gold that fails verification (4 of 40), and (e) if the owner does not confirm that "Help improve
  Claude" is off (gold not drafted, (e) not assessed, no judge run). Papers in `docs/reviews/2026-12-24-step8/`.
- **The SPARQL floor, measured once (D-033 step 7).** From the `dev-freeze` commit, `kg_sparql`'s frozen
  configuration wrote a valid final query for 39 of the 50 (a)–(d) dev questions (0.78, rule 0.50): qwen3:8b
  stays the query writer, with no coder trial and no API fallback (`data/runs/dev-floor-kg-sparql-qwen3-8b`,
  EVAL_DESIGN section 5).
- **The `dev-freeze` record (D-033 step 6).** `eval/dev-freeze.json` names each arm's final dev run
  (`closed_book` 06, `kg_sparql` 07, `vector` 07, `hybrid_ppr` 07), its commit and server version, and the
  values a test run must share with it: the arm's configuration hash, the prompt templates', the answer
  schema's, the screen, the corpus manifest, the model and the options. `kglab eval freeze --write`
  (`src/kglab/eval/freeze.py`) writes it only if every final run finished from a clean tree and the code still
  gives those values, and holds the test's repeat count (1), each test run's settings hash at it, the call
  parameters and the SHA-256 of every source file on the arms' path; `kglab eval freeze` names any recorded
  value that changed, the source files, the model pin and the default options included (after the freeze
  audit, `docs/reviews/2026-12-24-freeze-council/`). `eval/models.json` now records Ollama
  0.40.25, the final runs' version (0.40.22 when the digests were recorded); the digests are unchanged.
- **Dev tuning (D-033 step 5).** Every configuration tried on dev is committed under `data/runs/dev-tune-*`
  and listed in EVAL_DESIGN section 1: `kg_sparql` 8, `closed_book` 6, `vector` 8, `hybrid_ppr` 8, the final
  round at three repeats (replays of identical requests: they differ by at most 2 of 50, `kg_sparql` 08; the others by 1 at most). Final, on the 50 dev questions of (a) to (d): `hybrid_ppr`
  35, `vector` 29 to 30, `kg_sparql` 17 to 18 (38 valid), `closed_book` 0. Added for it: the retrieval grid
  (`kglab retrieval grid`, two committed grids under `data/runs/dev-grid-retrieval-*`), fact sheet template 4,
  the `lexical_first`, `factsheet_first` and `factsheet_all` settings, and the reviews and the adviser's reading
  in `docs/reviews/2026-12-23-step5-review/`.
- **The KG arm and the retrieval library (D-033 step 5, before tuning).** `kg_sparql`
  (`src/kglab/eval/kg_sparql.py` and its validator `sparql_check.py`): a generated schema text, four few-shot
  examples never from the asked question's family, a validator (syntax, allowed terms, domain and range,
  `LIMIT`, empty-result admissibility, a 10 s limit), one retry shown the error, then a verbaliser; the runner now
  caches each model call of a multi-call arm apart, and closed-book's committed records are still found.
  `kglab retrieval index | search` (`src/kglab/retrieval/`): BM25, bge-small, reciprocal-rank fusion, a pinned
  cross-encoder, one fact sheet per project; the dense index stays local (`data/index/`, git-ignored), and run
  files hold ids and scores only. EVAL_DESIGN section 1 records the values as built.
- **The dev question set (D-033 step 4).** `kglab questions --split dev` reruns the frozen census in memory,
  refuses unless it writes `instances.jsonl`, `table.json` and `families.jsonl` as committed, climbs the ladder
  under S0 (its counts checked against `table.json`), and writes [data/questions/v1](data/questions/v1):
  66 questions, each rendered as an arm reads it, with gold from the SPARQL query and the Python twin, which
  agree on all 56 (a) to (d) and (f) questions; (e)'s gold is pending. Two runs give the same bytes. The test
  split is refused until `dev-freeze`.
- **The evaluation harness (D-033 step 3).** `kglab eval check | run | bench` (`src/kglab/eval/`): an Ollama
  client that can only read the server and chat (no pull, delete or create); D-001's cache key; quote caps
  checked when a record is written; atomic, resumable runs; a test-split guard (the `prereg-v1` tag, the
  sealed file's hash, a run-once ledger per arm and model); the closed-book arm; the benchmark.
- **The first dev benchmark.** qwen3:8b closed book on 20 dev questions, twice: all answers parsed, median 3.0
  s an answer, 11 output tokens/s, the model 37% on the CPU; 2 of 20 answers differed on the repeat, so results
  are replayed from cache (EVAL_DESIGN section 8).
- **The plan for the pre-registration step (D-033).** A council (methodology Opus 5.5, reviewer Sonnet 5.5,
  delivery Fable 5.2; chair Fable 5.2; [papers](docs/reviews/2026-12-22-prereg-plan/README.md)) adopted twelve
  steps: dev only until the arms are frozen at a `dev-freeze` commit, the SPARQL floor once, then the test file
  materialised and sealed, `acceptance.yaml`, an audit and the owner's yes; leakage under a second tag. The
  owner answered three closed questions: a non-evaluated Claude model drafts (e) gold and paraphrases; the
  session is on a Max plan with the model-improvement setting reported off (to be confirmed before any chunk
  is sent); qwen2.5-coder:7b is not pulled.
- **Anthropic's terms recorded (DATA_SOURCES, post hoc).** The channel that drafts (e) gold, with the earlier
  Claude processing of document text disclosed. EVAL_DESIGN open items 7 (in part) and 8 closed.
- **The owner confirms D-031 (D-032).** The owner confirmed in writing that the packs stay closed as declined,
  so the reversal window is closed and the pre-registration step starts. Nothing is signed for the owner: the
  (f) audit, the trigger line and the gate's signature stay as D-031 left them.
- **A DOI (D-016 item 7).** Zenodo archived v0.5.2 on 2026-12-22 as
  [10.5281/zenodo.25520728](https://doi.org/10.5281/zenodo.25520728); the concept DOI
  [10.5281/zenodo.25520727](https://doi.org/10.5281/zenodo.25520727) resolves to the latest version and is now
  in CITATION.cff. README and [DATASHEET.md](docs/DATASHEET.md) cite both. The record holds the source tree; no
  separate Zenodo dataset record exists yet.
- **The scenario in force (D-022, D-031).** [SCENARIO_IN_FORCE.md](docs/SCENARIO_IN_FORCE.md): no owner export
  came back, so S0 applies. (a) to (e) reach their test targets, (f) is short as before, gold reads only
  questions tagged `none` or `registry-exact`, and the D-002 trigger fires without widening.
  `kglab feasibility --check --census` reports every file unchanged.

### Changed
- **Round 6 before `dev-freeze`, declared (D-034).** Review 3 left two decisions that cannot follow the freeze;
  a council (Opus 5.5, Sonnet 5.5, Fable 5.2; chair Fable 5.2) ruled 3 to 0: one sentence stating the screen's
  12-word rule in the `vector` and `hybrid_ppr` prompts, and one round for `kg_sparql` from a fixed list, each
  run once at three repeats and kept only by a rule committed first. The test runs once a question; the
  server version is not frozen, the model's digest is. Papers in `docs/reviews/2026-12-24-freeze-council/`.
- **Round 6's prompt sentence dropped by its rule (D-034).** `vector` 08 and `hybrid_ppr` 08 withheld 6 and 8
  of their 30 (e) items, above the limits of 3 and 5 (all for the 12-word rule); their medians on (a)–(d), 27
  and 35, passed. `eval/prompts/vector.txt` and `hybrid_ppr.txt` are back at 07's bytes, and the 07 runs are
  those arms' final configurations; the 08 runs are committed as tried.
- **`kg_sparql`'s round 6 bundle (D-034 B), before its run.** The retry message now adds, within 600
  characters and after the checks' own messages, the 3 nearest terms of an unknown class or property from the
  schema text (difflib ratio on local names, ties sorted) and, for an admissibility or domain and range
  failure, the pattern with the property's domain and range (`FEEDBACK_VERSION` 2, in the arm's config); two
  general lines in `kg_sparql_generate.txt`. No check changed: all 283 queries of 07 replay to the same
  verdict. An independent reader mapped every hunk to the admissible list (note in
  `docs/reviews/2026-12-24-freeze-council/`).
- **`kg_sparql`'s round 6 dropped by its rule (D-034).** Configuration 08 answered 19, 17 and 17 of 50 (the
  rule asked at least 20 on every repeat), with 38 valid and 4 of 6 (f) abstained as in 07. `kg_sparql.py`,
  its test and `kg_sparql_generate.txt` are back at 07's bytes; 07 is final and 08 is committed as tried.
  EVAL_DESIGN gains the registered text D-034 asked for with the results: withheld items in section 3, the
  lines without them and the KG arm's tuning under C5 in section 4; section 8's runtime is now measured. (The
  message of commit `105d71f` says "below 20 on two repeats": it was all three, 19, 17 and 17.)
- **EVAL_DESIGN before the tag (D-033).** The counted totals under S0 (264 base, 528 items, 66 dev); arm
  settings named and frozen at `dev-freeze`, with a tuning protocol; who drafts and verifies; the S0 population
  and C3 within a scheme; how the floor will run (coder trial skipped, marked); leakage registered in two
  steps; the judge-unlabelled rule; defaults for the owner's paraphrase and (e) checks.
- **The packs closed as declined, on the council's reading (D-031, post hoc).** After the owner's "just do it
  all yourself.. finish up now", a council (Opus 5.5, Sonnet 5.5, Fable 5.2; chair Fable 5.2) ruled 3 to 0
  that AI answers do not stand in for the owner's verification, and set D-022's expiry to 2026-12-22. The
  declined scenario is in force; the (f) audit is "not audited by the owner", the trigger line "not ratified by
  the owner", and nothing is widened. The owner's written word before `prereg-v1` restores 2027-01-18. The
  papers are in `docs/reviews/2026-12-22-owner-items/`; PACKS_DELIVERY, EVAL_DESIGN and the README say so.

## [0.5.2] - 2026-12-22

The feasibility census and its pool (D-022 to D-027), the gold dataset, the owner's verification packs
(`packs-v1`, D-028) and an AI rater on them recorded apart (D-029). The ontology's terms, the graph
(`kg_nquads_sha256`) and every count are unchanged; only the version metadata moves the store and gold hashes.

### Added
- **A release's version triples in the frozen gold dataset (D-030).** The gold dataset holds the ontology, so
  the bump moves `gold-dataset.json`'s hash, which the pool-complete marker pins. Both it and `design.json`
  are logged in `POOL-log.jsonl` under D-030; the census, rerun, writes every table byte for byte as before.
  MAINTAINING's step 11 now says how to do this at each release.
- **Software Heritage holds the repository (D-016 item 7).** Saved 2026-12-18; a new save, requested
  2026-12-21, takes in `packs-v1`. [DATASHEET.md](docs/DATASHEET.md) links the origin.
- **An AI rater on the packs, recorded apart (D-029, post hoc).** Claude Sonnet 5.5 answered the four packs
  at the owner's request; [the paper](docs/reviews/2026-12-20-packs-ai-rater/README.md) compares its answers
  with the packs' AI labels (every decoy caught; 11 of 338 compared items disagree). It is not the owner's
  verification and is partly the labellers' own model, so nothing is ingested and no gold or trigger figure
  uses it. `scripts/packs_ai_rater.py` checks each answer file against its pack and measures it with
  `kglab.packs.summary`; `tests/test_packs_ai_rater.py` (14 tests) covers it.
- **The packs delivered (D-022, plan step 7).** Tag `packs-v1` on `cdfc8d3` (CI green), protected like
  `pool-complete` and `feasibility-v1`. [PACKS_DELIVERY.md](docs/PACKS_DELIVERY.md): delivered 2026-12-19,
  reminder 2027-01-09 (day 21), expiry 2027-01-18 (day 30); the sitting order, what to return, the disclosure,
  and the owner's other items by the same date.
- **The gold dataset (D-022, step 2).** `src/kglab/gold_dataset.py` and `kglab gold-dataset --write | --check`:
  the build's source, code-list, schema and provenance graphs without `graph:er`, `graph:enrich` and
  `graph:inferred` (or their provenance); `graph:gold-links-exact`, the registry and the exact crosswalk links
  regenerated by the builder's exact rules and checked against `graph:er` (1,426 + 530 = 1,956 links, 4
  sub-organisation triples); and `graph:gold-inferred`, the rules' inferences over those graphs only (33,807
  quads, against 37,222 in the store). Gold SPARQL runs through `gold_dataset.query`, which refuses a query
  that names an excluded graph (in full, by any declared prefix or through `BASE`), a `SERVICE` or an update.
  The summary is `data/feasibility/v1/gold-dataset.json`, checked in CI's graph job. A test plants a resolver
  link and a `skos:broader` triple and shows the full store turns the link into a role shortcut while the gold
  dataset holds neither. `materialise` can infer into a named graph other than `graph:inferred`. 14 more
  logic mutants (538 in all), all killed.

- **The dev countries, drawn (D-022 step 3, first part; D-023).** `kglab feasibility --write | --check` and
  `src/kglab/feasibility/`: the draw device (SHA-256 of `20261216|<purpose>|<id>`), F2's three rules over the
  80 combinations, and `data/feasibility/v1/countries.json`. 45 combinations qualify, as the chair counted; dev
  is Rwanda, Pakistan and Kazakhstan, test the other ten. Rule 2 removes 21 combinations, not the 20 the
  resolution says (Tanzania, Pakistan and Tajikistan is touched by 5 operations); reported in D-023, not
  adjusted. Committed before any template. 13 more logic mutants (551 in all), all killed.

- **The local models are pinned** in `eval/models.json`: `qwen3:8b` (primary) and `qwen2.5:3b` (continuity),
  each with its Ollama digest, size and quantisation (`Q4_K_M`), read from the local server's model list
  without pulling or changing anything. EVAL_DESIGN section 1 links it.

- **The split of each entity (D-022 F2).** `src/kglab/feasibility/split.py`: records, ADB source projects (an
  activity follows its project), documents (unusable if their projects lie on both sides), organisations (dev,
  test or both, by the records that mention them) and lone concepts (one in five dev, by digest). On the real
  data: 299 dev and 1,105 test records, 94 and 294 ADB projects, 287 and 1,225 documents with none on both sides
  (K's claim, asserted), 182 dev, 487 test and 21 spanning organisations. 10 more logic mutants (561), all
  killed.

- **The feasibility tool's design and its open questions (D-024).**
  - `docs/FEASIBILITY.md` describes the tool. Fable 5.2 reviewed the first design, and the six questions the
    resolution left open went to a council (papers in `docs/reviews/2026-12-16-feasibility-tool/`).
  - D-024 amends D-022 where marked: signature classes; pack A for registry organisations' clusters; (e)'s
    signature and source flag; (f)'s full-graph check. It also records an erratum to pack B's strata: 58 and
    89, not 93 and 55.
- **A template's signature (D-022 F1, D-024 Q1).** `src/kglab/feasibility/signature.py` computes a family's
  signature from rdflib's algebra by its own extraction:
  - Sequence paths are expanded into triples. `class:role` and `class:date` stand for the shortcuts that
    `kgl:shortcutProperty` builds, and for the rule bodies they come from. A test holds the map equal to
    `ontology/vocab/schemes.ttl`.
  - Predicates and constants are multisets. Aggregates keep their subquery depth.
  - ORDER BY with LIMIT 1 is MAX or MIN; a longer LIMIT or an OFFSET is its own shape.
- **The template loader (D-022 F1).** `src/kglab/feasibility/templates.py` reads
  `eval/templates/<category>/<id>.toml` and refuses:
  - a template whose frame and slots differ;
  - a publisher or registry slot without a country slot;
  - a template with no entity anchor;
  - an ADB activity printed by title;
  - a d2 theme set or count;
  - a gold query that does not project every slot or writes a literal into a pattern;
  - a file whose id or folder disagrees with it;
  - a pool with two templates of one id.
- 27 more logic mutants (588), all killed.
- **Enrichment coverage by use** (D-016 audit, finding 4). `kglab enrich --evaluate` reports, beside the concept
  count, how many of the projects' uses of a sector or theme fall on a linked concept:
  - 5,016 of 7,516 overall (67%);
  - sectors 87%, themes 61%.
  The figure is in `data/enrich/evaluation.json` (`usage`), and CI's `git diff` gate holds it.
- **CI runs Python 3.13 beside 3.12** in the tests and graph jobs, on both operating systems, and the graph job
  requires the same bytes under each (D-016, D10). CI also runs once a month on an unchanged `main`.
- **The labelling prompts and reports of D-012, D-013 and D-014** (D-016 audit, finding 7).
  - Committed under each gold folder's `rounds/`: the second round and top-ups of the first ER sample, the ER
    holdout, and the enrichment development (both guide versions) and test splits.
  - Recovered from the maintainer's session transcript with the model id of every run, and unedited except
    for local paths.
  - The first ER round was run in a separate session, and its prompt was not kept; its notes are committed.
  - Each folder says that these files were committed after the labels.
- 4 more logic mutants for the merges page, 3 for coverage by use and 5 for the endpoint's Host check (600 in
  all), all killed.
- **The build report counts named graphs** (`named_graphs`, 522), and a test holds it equal to the graph names in
  `kg.nq`. `tests/test_doc_numbers.py` now also checks the README's document, chunk and named-graph figures
  against the documents index and the build report (D-016 audit, Eng 4). One more logic mutant (601), killed.
- **The stand-ins for the unverified layers (D-022 F1, step 3).** `kglab.feasibility.standins` cuts the AI
  proposals into the items a pack verifies: the resolver's links by organisation (687; 114 in merge groups),
  the 223 D-014 decisions by concept (167 links, 56 non-links with no quad, never the 13 `skos:broader`), and
  the 34 AI-accepted census pairs as matches between every record of the two units. `store_for` gives the gold
  dataset with a set of items added and the rules rerun, cached (the full set takes under 2 s). A quad no item
  accounts for is refused. 4 more logic mutants (617), all killed.
- **The `Links` accessor and the tags it derives (D-022 F1; D-024 Q3 to Q5).** The Python twin of a gold
  query reads every link layer through `kglab.feasibility.links`, which logs each lookup and keeps no cache:
  a mention's exact or resolver link, an organisation's mention set, a registry parent, a D-014 decision (a
  non-link too) and an accepted census pair. A mention carries only what the record prints, so a twin cannot
  read a link past the log. The mentions come from the builder's own rules (`build.mention_rows`; the graph's
  bytes are unchanged), and on the real data the accessor gives the same 4,036 `resolvedTo` links and 167
  enrichment links as the build. `kglab.feasibility.tags` turns a log into tags and required items, with a
  pack B anchor as its own item, and checks statically that the twin looked up every link layer its query's
  predicates read (inside paths, `EXISTS` and subqueries too). One reading is the tool's, awaiting
  confirmation: a single answer read through `resolvedTo` that lands on an unmerged organisation needs that
  organisation's pack B anchor. 23 more logic mutants (640), all killed.
- **One store for every scenario (`kglab.feasibility.layered`).** The per-instance guard reruns a gold query on
  the gold dataset with only the instance's required items stood in. Instead of materialising a store per item
  set (about 2 s each), one store holds the gold dataset, each item's quads in a graph of its own and what the
  rules infer from each item in another, and a query names the graphs it may read. The build fails unless
  every inferred triple has exactly one owning item, no rule stops holding when an item is added, and the union
  equals the materialised store of every item; a test holds it equal to `store_for` for every subset of a
  fixture, and on the real data it was equal for subsets of 0, 1, 5, 40 and 300 items. It builds in about 5 s
  and answers a bound query in under 0.1 ms with no items stood in. So a gold query may not use `GRAPH`, and
  the template loader now refuses one that does, or that names an excluded graph. 11 more logic mutants (651),
  all killed.
- **The instance checks (FEASIBILITY.md section 4).** `kglab.feasibility.instances` takes every binding a
  template's candidates query gives over S4 and records the first check it fails, never the answer: the
  printed surface (`kglab.feasibility.surfaces`), the answer and its cap ((f) inverted, on the bare gold
  dataset and on S4, for both implementations, through `Links.only`), a tie or a mixed sum, the whole
  population, agreement, the two guards, the split, and (f)'s full-graph flag. Both sides' answers go through
  one normalisation (`kglab.feasibility.answers`). A fixture world of three projects tests each check by a
  binding or a twin built to fail it. 30 more logic mutants (681), all killed.
- **The family split, the instance draw and pack B's anchors (FEASIBILITY.md sections 3 and 7).**
  `kglab.feasibility.allocate` forms families by signature (refusing a signature under two names, or a family
  with two signatures or categories), splits each category's families by digest (the first max(2, ceil(F/5))
  dev), queues a family's instances by digest in passes over the countries, and deals one per family per turn
  to the planned counts, at most 8 per family. `kglab.feasibility.packb` draws pack B in the three rounds of F2,
  passing a turn to the other stratum where a country has none left, and cuts from the end above 600 rows. On
  the committed clusters its frame is the chair's 147 (58 with several records, 89 with one); with every frame
  cluster eligible it draws 30 anchors, 17 and 13, 24 test and 6 dev, in 318 rows. 21 more logic mutants (702),
  all killed.
- **The enrichment whitelist (D-022 F3; FEASIBILITY.md section 7).** `kglab.feasibility.whitelist` takes the
  closure of the D-014 decisions the instances cross (dev and test, reserves and non-links included), adds all
  62 sector decisions once a cross-taxonomy template has an instance and the 19 fallback links (basis category
  or group) always, and above 110 drops theme-crossing templates, highest family digest first (ties by template
  id), retaking the closure each time. 7 more logic mutants (709), all killed.
- **The ladder (D-022 F5; FEASIBILITY.md section 8).** `kglab.feasibility.ladder.climb` places a category under
  a scenario: feasible; filled from available reserve instances, then from reserve families that need no item;
  reduced at two thirds of the planned test count; or not assessed. It reports the family status (with margin
  at 12, no margin at 8 to 11, short), "source-dominated" above 60% from one source, (e) as "anchors eligible,
  gold pending" and "source-dominated (by construction)", counts by source and country, and "dev short".
  Readings R6 and R7 are listed in FEASIBILITY.md for the council. 21 more logic mutants, all killed.
- **The census table (D-022's outputs; FEASIBILITY.md sections 1 and 8).** `kglab.feasibility.table` builds
  `table.json` and `TABLE.md`: each category's rung under S0 to S4 with its anchors, test instances by source
  and country, what each pack unlocks alone and last (and alone per estimated owner minute), and the further
  reports of F2 and F5 ((d)'s sides and C3, (d1) alone, (b) without `er-verified`, shared signatures, answers
  touching a dev entity, the concept split, pack B against its frame and its cut's cost, unmerged
  organisations, pack A's scope, (f) by absence kind, full-graph instances per competency question). The page
  renders in a fixed order, so it is the same from the JSON and from the build. 12 more logic mutants (743),
  all killed.
- **The census after the checks (FEASIBILITY.md section 7).** `kglab.feasibility.run.census` takes every
  checked binding and does the rest in order: pack B's eligibility and draw, the discard of instances whose
  anchor was not drawn (with what the cut costs), the deal per category and split (reserve families dealt
  whole to the reserve), the whitelist closure, the drawn anchors left with nothing available, and the table
  under the packs. `run.files` writes `families.jsonl`, `instances.jsonl` (every binding, with its failed
  check or why it was not placed), `anchors.json`, `whitelist.json`, `table.json` and `TABLE.md`. Readings
  R8 to R10 are listed for the council. 11 more logic mutants (754), all killed.
- **`kglab feasibility --census` (FEASIBILITY.md section 1).** The command now loads the world from the build
  and the committed data (`kglab.feasibility.world`: the gold dataset, the stand-ins and the layered store,
  the `Links` accessor, the surfaces, each entity's side, the twins of `kglab.feasibility.goldpy`, the full
  graph's separate path, pack B's clusters, the merge groups, the accepted pairs and the D-014 decisions),
  checks every template's candidates and writes the census files; CI's graph job runs `--check --census`.
  `design.json` gains the planned counts, the rules as constants and the SHA-256 of every input; its (e)
  frame kinds are unchanged, and `--check` reports a change to them as D-025's deviation apart from any other
  difference. `--write` refuses to redraw the countries or change the frame kinds. Each instance now records
  whether a test answer touches a dev entity and whether a competency question's instance answers on the full
  graph; the table crosses F2's concept split with D-014's own (65 and 158). With no template yet, the census
  is empty but whole: 147 clusters in pack B's frame, the 19 fallback links on the whitelist. Reading R11 is
  listed for the council. 17 more logic mutants (771), all killed; two older ones, stranded by the rewrite of
  the command, are repointed.
- **(e)'s frame kinds (D-025).** `kglab.feasibility.frame_kinds` holds the chair's list: 25 pairs over 14
  kinds, by stratum, with strata read only from a document's type and date and its project's
  `instrument_code`. Components and policy actions are not kinds, because the open text slice holds them.
  `kglab feasibility` writes and checks `data/feasibility/v1/design.json`, whose hashes cover the patterns, the
  heading rule, the stratum function and both inputs; CI fails if it changes. `scripts/frame_kind_census.py`
  (local only) gives the section census on the final strata as a check, and the precision audit's draw and
  verdict counts: 125 of 125 matched items were the kind's section; the bare "rationale" pattern failed 3 of 5
  and was removed. The evidence, votes and ruling are in `docs/reviews/2026-12-16-feasibility-tool/`. 12 more
  logic mutants (613), all killed.
- **Five competency questions for D-017's conventions** (D-016 audit, data findings 6 and 9). CQ13 to CQ17 ask
  about resolved organisations, ADB source projects, lending windows, sums in one currency and multi-country
  records, and each states its convention in the question. The fixture now holds the data that tells each
  right answer from the answer a query that ignores the convention gives: an organisation the resolver built
  from three names, three ADB records in two projects, IBRD, IDA and the AfDB under their groups, and a
  two-country World Bank record. The README and ONTOLOGY give the full-graph answers. All 17 CQs pass, in
  pyoxigraph and in the explorer's engine.
- **EVAL_DESIGN lists what is open before `prereg-v1`** (D-016 data audit, finding 6): eight items, each closed
  by a commit or by the owner's word.
- **The feasibility tool's readings, ruled (D-026).** A council ruled on the eleven readings and one tie-break
  the tool needed (R1 to R11, W) and on the gaps its members found, before any template was counted. Five
  amendments, marked in D-022 and D-024: absence-of-match templates are refused, the reserve shares the cap of
  8, undrawn-anchor instances are discarded before the deal, every unmerged organisation's lookup needs its
  anchor, and a two-stage procedure for authoring and counting the pool. The papers are in
  `docs/reviews/2026-12-17-tool-readings/`.
- **D-026 in the tool, first part, and the first templates (D-022 step 4).**
  - *G-org:* every resolver lookup that lands on an unmerged organisation needs its anchor, whatever the answer
    type. A fixture test recorded first that a set or count through `resolvedTo` with an unmerged member had
    failed the per-instance guard, as the chair predicted, so D-024 Q3's "unmerged members need nothing" had
    never taken effect.
  - *R2:* `Links.matches` logs every pair the census pack shows that touches a record; review pairs and near
    misses stand in as no match. The census pack's items are its 88 pairs (34 accepted, 24 review, 30 near
    misses), and the table says what it verifies. The loader refuses an absence of a census match and a census
    match read inside NOT EXISTS, MINUS or OPTIONAL, and puts every template that reads one in category `x`.
  - *G6:* `eval/templates/POOL.json`, the pool-complete marker (`kglab feasibility --complete-pool`); the census
    counts no template until it exists. `kglab feasibility --authoring` prints only the fields G6 allows and
    fails on a template with no instance or with any `agree` or `guard` failure; CI's graph job runs it.
  - `kglab.feasibility.facts`, the twins' own reading of the tables and the document index, and 19 (a)
    templates in 15 families with their twins. Every binding's two answers agree.
  - With every item stood in, the layered store reads the materialised store of every item: a constant in
    object position over some 2,000 named graphs took 2.8 s a query, now 5 ms.
  - 22 more logic mutants (793).

- **D-026 in the tool, second part: the census and the ladder.**
  - *R8 and R1:* the anchor discard is counted by kind (organisation slot or other) and cause (not drawn or
    cut), with a sensitivity block that deals the discarded instances as unavailable instead; the instances
    needing an anchor for an organisation that fills no slot are counted with how many survive. Under G-org
    the "slot instances lost to unmerged organisations" are R8's organisation-slot discards, now computed.
  - *R9:* after the discard, the template with the smallest per-binding digest
    (`20261216|duplicate|<family>|<slot values>|<template id>`) keeps a shared binding, not the first by id;
    bindings whose templates answer or tag differently are counted, compared by digest in memory.
  - *R6, R7, R11:* a family counts toward the floor when it is a main family with a selected instance after the
    fill; the table keeps the drawn count beside it. A dev-short category's status says so ("feasible, dev
    short"). An instance carries the set of its records' publishers, and a category is source-dominated when one
    publisher is among the publishers of more than 60% of its test instances.
  - *W and reviewer G4:* whitelist ties within a family go by template digest, and a closure that cannot be cut
    to 110 stops the census.
  - *R10, R11 full graph, R3, R4, G5, G7, G-F4:* the layered store refuses any predicate but the two matches
    between the taxonomies; the full-graph path gives `nothing`, `equal` or `different`, and only `equal` makes
    a full-graph instance; the table counts instances beyond the cap, dropped at the whitelist cap, and (f)
    instances tagged `none` that read a link predicate; `disjoint` is computed over the placed instances;
    placed instances with NOT EXISTS, MINUS or OPTIONAL are rerun under every preset scenario; category x is
    dealt on its own and given its own block. (f)'s answerable twins print "not computed".
  - FEASIBILITY.md states each ruling as implemented and carries the council's errata (section 9). 32 more
    logic mutants (825), 17 stale ones repointed, all killed.

- **The (b) templates (D-022 step 4).** 23 templates in 15 families, each a two-hop question: a World Bank
  document's project's country, region, status, approval or closing date, lender, implementing agency,
  borrower or sector; a project's study region; an ADB project's country, sector, implementing agency,
  accountable organisation, planned start or end, and its activities' siblings; the projects an organisation
  implements, co-finances or borrows for in a country; the other projects that share a project's implementing
  agency or borrower; and the co-financiers in a country that also lend there (CQ02). Each has a twin, and
  `kglab feasibility --authoring` finds every binding's two answers equal and every template done. The twins'
  reading gains the study regions, World Bank sector labels (the builder's rule: the most common name, ties by
  name), a record's `hasSector` concepts and the role each shortcut property reads, the last two checked
  against the vocabulary by a test. Document slots take local-use World Bank documents only, as (a)'s do: an
  open-text document (an abstract) names its project in its id. 6 more logic mutants (831), all killed.

- **The (c), (d), (f) and x templates, and the competency questions they carry (D-022 step 4).** 95 templates in
  all: (a) 19 in 15 families, (b) 24 in 16, (c) 21 in 21, (d) 18 in 18 (12 within a taxonomy, 6 across; 10 on
  the DAC side, 8 on the World Bank side), (f) 8 in 6 and x 5. Every template has a twin, and
  `kglab feasibility --authoring` finds every binding's two answers equal and every template done.
  - *(c):* counts, sums in one currency and one measure (CQ03, and CQ16's records in one country alone),
    superlatives (a tie fails check 3, and a superlative over one candidate fails check 4), and CQ10's actual
    end dates. Each count and set names the population it is drawn from.
  - *(d):* the World Bank's theme tree, the DAC codes and categories, and D-014's links between them. The DAC
    questions ask about codes that records are classified under: the builder also defines, in the code list's
    graph, every DAC concept an enrichment link reaches, so the gold dataset holds 42 DAC purpose codes only
    because of unverified links, and a question about which codes exist would rest on them. The finding goes to
    the council with the pool.
  - *(f):* two absence kinds, `not-published` (the publisher never reports the field: the World Bank's
    disbursement, CQ09, start dates, DAC codes and accountable organisation; an IATI publisher's safeguard
    rating) and `false-premise` (an IATI record's board approval, CQ11; the actual end of a project still in
    implementation). Each names an answerable twin among the (a) templates where one reads the same field. Two
    candidates were dropped: GCF does report DAC codes (check 2 rejected every binding), and the World Bank's
    climate theme closely matches the mitigation marker, so a question about its marker had two fair readings.
  - *x:* CQ08 and four questions read through an accepted census match.
  - CQ07 (an organisation's printed names) and CQ16 have templates; every competency question but CQ05, CQ06
    and CQ12 is now carried by one (CQ05 and CQ06 go to the council with (e) and (f); CQ12 has no anchor).
  - FEASIBILITY.md section 2 says that (d)'s side is the taxonomy of the answer.
- **D-027: what the pool needs before its pool-complete commit.** A council (methodology, Opus 5.5; sceptical
  reviewer, Sonnet 5.5; chair, Fable 5.2) ruled on (e)'s path through the census, (f)'s document check and
  answerable twins, CQ05, CQ06 and CQ12, and what was set while the pool was written. (f) is short by
  construction (5 families, at most 3 test families) and H-S2 is not assessed; (f) anchors with a local document
  are "document check pending"; the gold dataset drops DAC concepts no record uses; (d)'s part and side are
  computed. The papers, with the output of `scripts/pool_document_counts.py`, are in
  `docs/reviews/2026-12-17-pool-rulings/`; DECISIONS.md records D-027 and marks D-022, D-024, D-025 and D-026.
  The counts made while writing the pool are recorded as a departure from the letter of D-026 G6.
- **(d)'s part and side are computed (D-027, B3).** The loader makes a (d) template d2 if its gold query reads
  `skos:closeMatch` or `skos:broadMatch`, else d1; a d2 template's side is `cross`, and a d1 template's side
  comes from its concept slot types, the scheme constants its gold query names and `kgl:hasTheme`, exactly one
  or a load error. A typed part or side must equal the computed one, and only (d) may type either. The six d2
  templates now say `cross` (their signatures change with it; no split has been computed). The pool holds 6
  d1 families on each side and 6 d2, as the ruling counted, and a test holds it. `tags.iris` reads every IRI
  a query names, through any prefix, in paths, VALUES, filters and EXISTS. The census table counts d1
  families per side for C3's condition and prints the d2 count beside them. FEASIBILITY.md section 2 and the
  table's report are amended (marked). 15 more logic mutants (862), all killed.
- **(f)'s kinds, patterns and answerable twins (D-027, A2 and B5).** An (f) template is now `false-premise`
  (`f-active-actual-end`) or `absent-from-corpus` (the rest); `not-published` goes. The loader requires, for (f)
  only, `document_patterns`, `answerable` (or `"none"` with `answerable_reason`) and the fair-reader fields
  `neighbour` and `neighbour_reason`, and checks each twin: in (a) to (d), equal slots and frame, equal signature
  but for category, kind and answer type. `f-wb-accountable` is deleted (A2.5). Three (a) twins are added:
  `a-actual-start-date` (in `a-project-date`), `a-disbursed-amount` (with a currency slot, as
  `a-commitment-amount` has, so `f-wb-disbursement` takes one too) and `a-dac-code` (records with one DAC
  purpose code). Every (f) frame is its twin's, publisher-neutral; `a-approval-date` and `a-safeguard-category`
  are reworded so, and `f-active-actual-end` no longer says the project is still being implemented. The twins
  share their Python functions (`a_date_start_actual`, `a_disbursed_amount`, `a_dac_code`); the `f_*` twins go.
  `eval/templates/f/patterns-first.json` holds the first pattern lists, from `scripts/pool_document_counts.py`
  as committed in add9ccb, and `f-active-actual-end`'s from the field (closing, closed, completed, completion
  report); a test holds each template's list to contain its first list. 97 templates: (a) 17 families, (f) 7
  templates in 5. The authoring runner shows all ten touched templates done, with no agree or guard failure. 13
  more logic mutants (876), all killed; one on the replaced kind check is rewritten.
- **The documents follow D-027 (M6, M8, A3, B5), in one logged change.** EVAL_DESIGN section 1 states the one
  instruction every arm gets (answer from your sources, abstain when they do not state the answer; no question
  names the lab or its corpus); section 2 gives (f)'s gold as absent by rule and by committed patterns with the
  owner's audit, (f) short by construction, (d) as "taxonomy and code lists", the three (a) twins and the
  no-value question in the owner's (e) checks; section 3 scores (f) on the structured answer field with its twins
  as descriptive controls; section 4 adds C3's condition, C4 and C5 also over (a) to (d), H-S2 not assessed and
  the wording of claims for `prereg-v1`; section 9 gives the audit's 1.5 hours; the change log records it.
  ONTOLOGY's CQ11 row is `absent-from-corpus` (B5) and CQ12 a schema fixture carried by no template. The loader
  refuses a template naming CQ05, CQ06 or CQ12, which stay fixture tests (A3), and the census table counts
  full-graph instances over the 14 competency questions a template carries, naming the three; the empty pool's
  table is regenerated for that line. RESEARCH_NOTES marks (d)'s label post hoc. 3 more logic mutants (998),
  all killed.
- **The owner's verification packs (D-020; D-022, plan step 6; D-028).** `src/kglab/packs.py` and `kglab packs
  --write | --check | --ingest FILE [--allow-drop]` build `data/packs/v1/` from the frozen inputs: pack A (154
  items, the 14 D-019 pairs first), the enrichment pack (131: the whitelist sitting with 10 decoys, then the
  random 40), pack B (30 anchors, 302 rows, no cut) and the census pack (98), with `key.json`, which the page
  never reads. One offline page, `tools/labelling/pack.html`, opens any pack: keyboard verdicts, seconds on
  screen, export reminders, import and resume; its Content-Security-Policy forbids every request. No pack shows a
  record id, a cluster, a score or a rater's field, and ids are opaque. Decoys follow D-020, two rules narrowed by
  the council (sector decoys with a code of another family by a stated rule; census decoys more than ten
  calendar years apart on every date shown). The ingest refuses a bad export whole, refuses one that drops
  earlier verdicts unless told, writes the verdicts, `verified.jsonl` (verified, refuted or unverified, with a
  cross-check over the owner's own statements) and the verification log D-020 asks for. The design went to a
  chair (Fable 5.2) and a reviewer (Sonnet 5.5) before the build; their papers are in
  `docs/reviews/2026-12-18-packs-design/` and every ruling is applied ([PACKS.md](docs/PACKS.md)). The owner's
  time is corrected to about 4.5 hours. Tests: 59 in `tests/test_packs.py`, and
  `tools/labelling/tests/pack-browser.mjs`, which in Chrome opens each committed pack from the file system,
  answers part of it by keyboard, exports, reloads, resumes and exports again, the exports then ingested (CI's
  explorer job). `kglab packs --check` runs in CI on every system; the sdist carries `data/packs`. 40 more
  logic mutants (1120), all killed.
  - *After the pre-tag audit* (Fable 5.2, `docs/reviews/2026-12-18-packs-design/audit.md`; the first build was
    not tagged). On a pack B anchor the page named N to move on, and N marks a row *is not*: it now names Enter,
    and the browser test presses the key the status line names and compares the exported rows with the keys
    pressed. An unfinished *not one* no longer refuses the whole export: it is kept and counted unfinished.
    D-022's trigger counts are recomputed from every pack at each ingest and count only verified items, with
    the operations the census pairs form. The cross-check now covers the whole of the chair's B3: unsure and
    unanswered pack A items, unsettled groups, unsure rows, an anchor taking another's cluster, and a
    several-record anchor rejecting its own cluster or with its group called *not one*. A double key press
    answers nothing unseen; a second tab stops rather than overwrite; exports carry the date and count in
    their name; the enrichment items the frozen guide names are reported apart. No pack file changed.
    `scripts/logic_mutation.py` now gives each mutant five times the baseline's time (at least two minutes)
    and kills its whole process tree when that runs out, counting the hang as killed: the union-find mutant
    loops forever, and on the first build it would have held each mutation shard to CI's 45-minute limit.
  - *After the re-audit* (Fable 5.2, `docs/reviews/2026-12-18-packs-design/reaudit.md`: ready to tag, with
    conditions). On a fully marked anchor no key changes a row until J, K or a click selects one, and a changed
    row is named; the 0.4-second guard covers clicks as well as keys; a stale tab neither exports nor imports,
    and opening the pack again clears it. A census pair called *different* whose projects the owner's *same*
    pairs join stays unverified, with every *same* pair of that operation (the committed pack holds one such
    triangle). PACKS.md's 575 is 574 and its 5 is the chair's 13.
- **The pool-complete marker and the first counted census (D-026, G6; D-027, step 15; D-022, plan step 5).**
  `kglab feasibility --complete-pool` on `a0cb25e` (CI green, after four rounds of audits) wrote
  `eval/templates/POOL.json` (122 templates and the files of D-027 M1, hashed), committed alone as `4bfc459`
  with the authoring lines in its message and pushed to the tag `pool-complete` before any census ran. The
  first counted census (`f77864c`), committed as written: 122 templates in 107 families, 825 instances drawn or
  in reserve, pack B 30 anchors, whitelist 81. Under every scenario (a) 40 of 40, (b) 60 of 60, (c) 40 of 40,
  (d) 60 of 60 and (e) 40 of 40 test instances (anchors eligible, gold pending); (f) is short (3 test
  families, 24 of 40), so H-S2 is not assessed, as D-027 ruled before the marker. `--check --census` with
  another hash seed and under Python 3.13 reported every file unchanged, and CI is green on both systems. The
  owner's (f) audit pack (30 items, ids only) was drawn after it (`d9a36e9`), with `design.json` logged under
  D-027, A2.4. The tag `feasibility-v1` freezes the pool, the tool, the anchors and the whitelist; a remote
  ruleset refuses moving or deleting either tag.
- **Fixes after the fourth audit (D-027, A1.6, A2.2; D-026, G6).** A fourth audit found the third round's
  fixes closed and the build safe to write the marker. Before the marker: `run.e_selected` passes the ladder
  only the (e) instances, so a replacement line no longer re-parses every gold query (same result); (f)'s
  patterns gain a bare "rating" (E&S risk) and "from ... to" and a range of years (both starts and the actual
  end), with sentences in the test; the sitting prints "k of n answered, m not asked". A tag ruleset on the
  remote refuses moving or deleting `pool-complete` and `feasibility-v1`. The report is in
  `docs/reviews/2026-12-17-build-audits/fourth.md`.
- **Fixes after the third audits of the build (D-027, A1.6, A2.2, A2.4, A2.7; D-026, G6).** Both audits were
  run a third time. (e): a replacement line rejects exactly an anchor the ladder selects, with the lines
  before it applied (a drawn one, or a reserve one the fill took, which may be the second of its family); any
  other is refused. (f): the patterns of four templates gain the stems' inflections (begins, beginning), a
  risk rating (risk, rated, Cat. B, Category 1), closure and expiry, and the words of a date range (since,
  period, duration), with the audit's sentences in the test. The audit: an item whose question cannot be
  printed is not asked and the census counts it stale, where it had been forced to "unsure"; the sitting
  says so. The marker reads the log's drops without the marker, so a mutation copy, which keeps the log and
  drops `POOL.json`, judges a frozen module by its tests after a drop; the pinned first-pattern test excuses a
  logged (f) drop. The census's hashes refuse a file holding a carriage return, the rules refuse a line that
  is not an object, and a missing DECISIONS.md, a POOL.json that is not UTF-8, a template that is not a
  string and a census `ValueError` give one error line with its kind. FEASIBILITY section 1: the marker
  commit is pushed to a tag before the first census; every census that writes is committed before a fix; a
  rescan that changes candidates and a formatter's rewrite are not defect fixes; a twin's drop leaves its (f)
  template with `answerable = "none"`; a drop can turn a pass into a fail. The reports are in
  `docs/reviews/2026-12-17-build-audits/`. 5 more logic mutants (1,080; the stale ones are rewritten), all
  killed.
- **Fixes after the re-audits of the build (D-027, A1.6, A2.2, A2.4, M1; D-026, G6).** Both audits were run
  again on the fixed build. (e): a replacement line may now reject its family's next reserve instance (the
  ladder's fill may have taken it for a thin family): it leaves the deal and nothing is promoted; one further
  back is still refused. "Thin" has one meaning (fewer drawn than dealt), and the table prints drawn and
  reserve "as first dealt"; two placed (e) instances of one kind on one document stop the census. (f): the
  patterns of five templates gain each field's bare stems (start, begin, commence, launch, effective; end,
  finish, cancel, ran until; categorised, Category FI or I-n, classified; board, endorsed), with the audit's
  sentences in the test. The audit: a stale item never answered leaves the count expected, the failure is
  reported as soon as it is certain, an item whose question cannot be printed is offered only "unsure", and a
  stated item's row says `stated_in_audit`. The log: a dropped template never returns, a null line takes away
  only a hashed file, a line after a torn last line goes on its own line, and a log that is not UTF-8 is one
  error line; the marker and the pack are written through a temporary file. The hand-written replacement file,
  the pack and the verdicts are refused if they hold a carriage return. A template id now begins with its
  category (all 122 did), so the tests pinned to the pool excuse exactly the templates the log drops, and the
  duplicate-id check, now unreachable, goes. `--authoring`, `--f-audit` and the census give one error line
  where they gave a traceback. Each mutation copy drops `POOL.json` and its log, so a mutant of a frozen module
  is judged by its tests, not by the marker. `--complete-pool`'s success path and `--log-change` are tested
  through the CLI. FEASIBILITY section 1 has the steps after the marker in order, with the first counted
  census's protocol; DECISIONS D-027 lists every change of both rounds; the four reports are committed in
  `docs/reviews/2026-12-17-build-audits/`. 22 more logic mutants (1,075; the stale ones are rewritten), all
  killed.
- **(f)'s document patterns find the plain wordings of each field (D-027, A2.2).** The method audit found the
  committed lists, equal to their first lists, missed the plainest statements of the asked value ("The project
  ended in June 2019", "Start date: 2015-03-01", "disbursed EUR 5.2 million", "Category: B", "Sector code
  14030"). A2.2 lets patterns grow before the marker (a wide pattern costs only anchors), so six templates gain
  one pattern each: an end (`ended`, end date, `conclu…`, `terminat…`, completion), a start (start date or
  started on or in, began, `commenc…`), a planned start (scheduled, expected or planned to start or begin),
  any `disburs…`, a risk category or rating (`category: A–C`, risk rating or classification, environmental and
  social or E&S rating), and a sector code or OECD. Each list still holds its first list. A test runs every
  (f) template's patterns over plain wordings written for it, never read from the corpus. `document-check.json`
  is recomputed locally and `design.json` follows the template hashes; the authoring run shows all 122
  templates done with no `agree` or `guard` failure, every non-(f) line as before.
- **(e) replacements are computed; a document prints its reference; C3's sides follow R6 (D-027, A1.1, A1.6,
  B3.4).** The census now applies `e-replacements.jsonl` line by line: a line rejects a drawn (e) instance of
  its kind and document, which leaves the deal (unplaced, "replaced at gold-writing") and is never offered
  again, and the family's next instance in its own queue (its reserve instance of lowest rank, not the
  category's) is drawn in its place. Nothing is dealt anew, so the cap still covers every anchor offered; a
  family with none left is thin and counts toward no floor. A line for an anchor never offered, still in
  reserve (an order skipped) or rejected before stops `--census`; the loader refuses a line twice, a line
  with no justification and a document whose projects give different strata. Before, the census only counted
  the lines. A document slot's `reference` surface now prints "wds-1 (project P123456; 2015-03-01)": the id,
  the project ids and the date; check 1 still reads the id, and a document with no project or two dates has
  no reference. C3's count of d1 families per side no longer counts a reserve family the ladder's second rung
  draws on (with one, S0 had read "assessed" on a fixture). 20 more logic mutants (1,053), all killed.
- **Fixes after two audits of the build: the marker and the owner's (f) audit (D-027, M1, M2, A2.4).** Two
  independent audits (method and engineering) read the build before the marker. The marker now hashes
  `chunks.py`, `documents.py`, the (e) drop list and the first (f) patterns too, by fixed paths, so a test that
  patches a module's constant cannot change what is frozen; it refuses a file holding a carriage return (git
  checks out LF, so a CRLF copy would hash otherwise); it is written once; and every log line is checked: one
  frozen file, or one template of the marker by a drop (hash null) or a defect fix, a hash of 64 hex digits or
  null, and a decision that exists in DECISIONS.md. `kglab feasibility --log-change` writes a line with the hash
  computed; a refusal names each differing file with its hash now. `--complete-pool` reruns both local checks
  first, and the census gives one `error:` line for a refused input. The (f) audit: a stated item stays dealt
  with the item `audit:stated`, as do its R9 siblings, so it is never available and the ladder's fill takes its
  place (setting it aside before the deal let a sibling return the same question); a partial audit is "audit
  incomplete: k of n answered", never scored; a failed audit heads `TABLE.md` and labels (f) in every table; a
  pack item whose template is dropped is "stale" and listed; the draw refuses unless a fresh census gives the
  committed `instances.jsonl`; the pack is checked for duplicates, `|` in a value and malformed items; the
  verdicts are written through a temporary file; `--f-audit` skips stale items and ends with one error line,
  the answers so far saved. DECISIONS records the changes under D-027 and adds the (f) audit and the 20 (e)
  checks to D-022's owner's-word list, with A2.5's, B6's and B4.3's statements; EVAL_DESIGN section 3 states
  (f) apart; ONTOLOGY marks CQ05 and CQ06 fixture only. The mutation copy now holds DECISIONS.md. 35 more logic
  mutants (1,033; the stale ones are rewritten and two equivalent ones go with the code they tested), all
  killed.
- **What the pool-complete marker holds, and when `--complete-pool` refuses (D-027, M1, M2).** The marker
  moves to `kglab.feasibility.marker`. Besides each template's hash, `POOL.json` now hashes `headings.json`,
  `document-check.json`, the document index, `gold-dataset.json`, `design.json`, each file of
  `src/kglab/feasibility/` and `src/kglab/gold_dataset.py`. After the marker every run checks the pool and these
  files against it (a module added to the package is a difference too). A file or template may differ only
  through a line of `eval/templates/POOL-log.jsonl` naming it, its new SHA-256 (null for one taken away) and the
  DECISIONS entry that allows the change; a line that lacks any of them is refused. `--complete-pool` runs the
  authoring run and prints its lines, then refuses unless every template is done with no `agree` or `guard`
  failure, (e) has a file or a listed drop for each pair, both results files exist and agree with the index,
  the build's gold dataset (B4's refusal included) is the committed `gold-dataset.json`, `design.json` is
  current, and every (f) file has its patterns, `answerable`, `neighbour` and `neighbour_reason`; it never
  refuses for a family count. `design.json` now hashes the written templates too, so the first counted census
  leaves it unchanged; it is rewritten with them (122 more input hashes, nothing else). 22 more logic mutants
  (995; the two on the old marker check go), all killed.
- **The owner's audit of (f): draw, pack, verdicts and local read (D-027, A2.4).** `kglab.feasibility.faudit`
  draws the audit after the first counted census: the drawn (f) instances of both splits, ordered within a
  template by `20261216|f-audit|<template>|<slot values>` and across templates by
  `20261216|f-audit-template|<template>`, one per template per turn up to 30. `kglab feasibility --f-audit-draw`
  writes `data/feasibility/v1/f-audit-pack.json` (ids only) once and refuses a second draw or a draw before the
  pool-complete marker. `kglab feasibility --f-audit` runs on the machine that holds the texts: for each
  unanswered item it prints the question and every text the check read (the anchor's open text, other records'
  chunks that name it, local chunks that name it, each document once and only with the index's hash), takes
  "stated", "not stated" or "unsure", and saves `f-audit-verdicts.json` (ids and verdicts, no text) after each
  answer. "Unsure" counts as "stated". The census sets a stated item aside before the deal (the usual fill
  applies), refuses a verdict on no valid (f) instance, and the table prints the audit beside (f): drawn,
  audited, stated, the share with its Wilson 95% interval, "not audited" for filled items, and "the document
  check failed its audit" above one in ten stated. `design.json` hashes the pack, the verdicts and (e)'s
  replacements once written. 30 more logic mutants (975), all killed.
- **The census reports (f) and (e) per family, and `study-country` apart (D-027, A1.5, A1.6, A2.7, B1).**
  The table prints, per (f) family, its absence kind, its bindings pending the document check, hit and clear,
  its answerable twins with their valid instances (and any twin family on the dev side, which leaves it no test
  twin), and the publishers of either side; per (e) family, its anchors eligible, drawn and in reserve, its
  replacements and whether it is thin, then the replacements by kind and by stratum; and per category the
  bindings failing `study-country` beside those failing `split`. (e)'s replacements are read from
  `data/feasibility/v1/e-replacements.jsonl` (none before gold-writing), each line checked against D-025's
  kinds and reasons and given its document's stratum; a replacement of an anchor the census never offered for
  that kind stops `--census`. The (e) runs no longer read a gold query that (e) does not have (R4's flag and
  G7's rerun skip an empty one). The committed census of the empty pool is regenerated for the new lines only:
  "answerable twins: not computed" gives way to the (f), (e) and study-country lines, every one "none" or 0.
  15 more logic mutants (945; one table mutant of the removed "not computed" line goes), all killed.
- **(e)'s path through the census, and its 25 templates (D-027, A1).** The loader takes an (e) template as one
  pair of D-025's list: `doc_type` and `kind`, the answer `narrative` (only (e) has it), `fact_sheet = false`,
  one `document` slot printed by the new `reference` surface (its id with its projects and date; check 1 reads
  the id), a candidates query that projects the slot, and no `gold` or `python`; two files may not share a pair.
  Its signature is category, document type, kind and slot types (`signature.document_signature`;
  `templates.signature_text` now gives every template's). `kglab.feasibility.headings` reads each document's
  stratum from committed fields only (a document of several projects is a candidate for a pair only if every
  project's stratum gives the kind), and every run holds each (e) template's candidates equal to its stratum's
  documents, stopping on any difference. `kglab feasibility --headings` runs D-025's heading rule over the
  local texts, read as D-025's audited census read them, and writes `data/feasibility/v1/headings.json`: for
  each of the 1,370 documents with a stratum, its id, its text's SHA-256 (checked against the index) and the
  kinds whose section the rule finds; no text. `--local-check` recomputes it, or `document-check.json`, and
  fails on a difference. The census reads the file, never local text, and refuses it unless it covers exactly
  the documents with a stratum, with the index's hashes and their strata's kinds; `design.json` hashes it.
  (e)'s checks are `surface`, `heading` and `split`; an instance is tagged `none`. The authoring runner now
  reports (e) like every category. `eval/templates/e/` holds the 25 files, one per pair; their candidates
  queries read the instrument group through each project's commitment (`kgl:hasFinancing/kgl:instrument`),
  where the graph records it, and the stratum test shows they give exactly the strata. Every (e) template is
  done, so `e/dropped.json` lists none; `--complete-pool` refuses a pool without a file or a listed drop for
  every pair. A test holds that `kglab overlap` reads the (b) and (e) files and the drop list. 36 more logic
  mutants (930), all killed; one surface-check mutant is pinned to its own check.
  *Disclosed (D-027, M3):* while finding why the first candidates query gave no documents, a probe of the
  build graph printed, per document type, the number of its type triples. These are corpus counts outside
  the authoring runner. The committed build report (`data/build/build-report.json`) already publishes the
  number of documents of each type, which these slightly exceed (a document of two projects is typed in two
  graphs). They show nothing of the pool, a binding, a split, a country or a source; probes since read
  examples only.
- **(f)'s two document checks (D-027, A2.1 to A2.3).** `kglab.feasibility.doccheck` adds two checks for (f),
  run after `guard` and before `study-country`. `local-document` fails a binding whose anchor record (its
  project slots) has a local document; such a binding is "document check pending" and counts toward nothing.
  `document` runs the template's `document_patterns` over the anchor's open text fields, one at a time, and over
  every chunk, of a local document or of another record's open text, that holds the anchor's printed id as a
  whole token; a hit fails. Ids are found by a token index (one pass per text, whatever the number of ids). The
  local texts are read once, on the maintainer's machine, by `kglab feasibility --document-check`, which refuses
  unless each of the 1,512 indexed texts has the index's SHA-256 and writes
  `data/feasibility/v1/document-check.json`: document ids and hashes, per (f) template its patterns' hash and
  its hits as anchor, document and chunk ids, no text. The census refuses the file unless it covers exactly the
  index's documents and hashes and the pool's (f) patterns; a test holds the committed file to that, and
  `design.json` now hashes it as an input. The loader refuses an (f) template with no project slot and compiles
  each pattern as the check matches it. The authoring runner shows every (f) template done, each with passing
  bindings, so none is dropped. 18 more logic mutants (894), all killed; one on the pattern compile is rewritten.
- **The study-country check is its own (D-027, B1).** A country slot outside the 13 study countries now fails
  `study-country`, run just before `split`, rather than the split itself: it reads the fixed list, never the
  draw. The authoring runner counts such a binding as failed, not passing, and the census record names it
  apart from a wrong side. FEASIBILITY sections 3 and 5 cite the ruling. 2 more logic mutants (864), all killed.
- **A country outside the study fails check 6.** A country slot that holds one of the 85 countries that are not
  study countries has no side, and the graph holds its records only where they also name a study country, so a
  question about it would be answered from part of its records. `Sides` carries the study countries, and asking
  for a non-study country's side raises. Set while the pool is written, for the council's ratification with it.
  3 more logic mutants (834), all killed.

### Fixed

- **The mutation runner's hang limit is per mutant.** `scripts/logic_mutation.py` gave every mutant five
  times the whole shard's baseline. In CI that baseline took 8 minutes, so a hung mutant could run 41 minutes,
  past the job's 45-minute limit once setup is counted. On `a66090e`, core logic 1/3 hit that limit with no
  result 37 minutes after its baseline, which fits a hung mutant, and the run was cancelled. Each mutant now
  gets five times what its own test files took in the baseline (from pytest's JUnit report), at least two
  minutes. `tests/test_logic_mutation.py` covers the limit and checks that every mutant's targets exist.
- **The gold dataset held DAC concepts that only enrichment put there (D-027, B4).** The builder defines a DAC
  concept that a D-014 link reaches in its code list's graph, so 42 purpose codes and 13 categories that no
  record uses were in gold as if a source had said so. The gold dataset now drops every DAC concept no record
  is classified under, unless it is the category of a code a record is classified under: 55 concepts, 330
  quads (`gold-dataset.json` counts them; 195,021 quads, 33,752 inferred). The enrichment stand-in brings each
  back as a *concept unit*, read with any D-014 decision that reaches it (the code it links to, then that code's
  dropped category), with its own graphs in the one store so every inferred triple still has one owner. The
  build graph does not change. `gold_dataset.only_used_dac` refuses a gold store that names one; tests plant a
  linked code in the synthetic build and hold the real count. `design.json`'s input hash follows.
  `--authoring` was run again: all 95 templates print the same line as before, done, with no agree or guard
  failure. 13 more logic mutants (847), all killed; two whose snippets the change rewrote are
  updated.
- **The namespace IRIs resolve.** perma-id/w3id.org#7558 was merged on 2026-12-17: `…/ont` and `…/shapes`,
  `/id/...` and `/vocab/...` redirect as D-017 planned, each checked to answer 200. D-017 (marked) and
  ONTOLOGY.md no longer say the IRIs do not resolve.
- **Resolver clusters had no side in the split.** `split.organisation_records` keyed an organisation by its
  IRI's last segment (`r-...`), while answers and slots spell it `er/r-...`. Check 6 could not place a
  cluster in an organisation slot, and an answer holding one was read as test-only, so a cluster that spans
  both sides could reach a test answer unflagged. It is keyed by the answer normalisation now. It came to light
  when the first (b) template with an organisation slot stopped the authoring runner; no census had counted a
  template. A test and a mutant hold the key.
- **CI's mutation job outgrew its 45 minutes** (771 logic mutants after the shapes). It is now a matrix: the
  shape mutants on one runner and the logic mutants on three, each taking every third mutant
  (`scripts/logic_mutation.py --shard K/N`).
- **Two logic mutants had stopped running.** Their snippets no longer occurred exactly once (a second
  identical line in `cli.py` from the country draw; a reworded check in `Links.mentions_of`), so the script
  reported them as errors beside the kills. Both are repointed, a mutant now covers the country draw's
  `--check` too, the reworded check gained the test it lacked (a registry organisation no link reaches), and
  `test_doc_numbers` holds every snippet to its file, so a refactor that strands one fails the build. 731
  mutants in all.
- **The merges page stated D-013's 95% recall interval as valid** (D-016 audit, finding 3; D-019 required the
  page to change with the README). It now states recall in D-019's order:
  - among scored and similar-name pairs, 86%;
  - over the frame, 73% as a point estimate, with its heuristic floor and "not established at 95%";
  - then the addendum: 73% (60% to 88%), at least 62% at 95%.
  Version 1's comparison loses its interval too.
- **"Rule of three" was worded as a bound.** The README, the merges page and PROPERTIES.md now call it a
  heuristic floor, which allows 3 errors even in strata labelled in full (audit, finding 10).
- **`kglab serve` answered any `Host`, so a DNS-rebinding page could read it.** It now answers only `localhost`
  or an IP address (audit, 14b).
- **EVAL_DESIGN's PC2 said the KG holds no narrative text.** It holds the open text slice (D-015). PC2 now rests
  on (e) being answered from World Bank documents the KG never holds, with (e)'s frame kinds leaving out what
  the slice holds (D-024). Section 1 gives the corpus as built (1,512 documents, 214,752 chunks), and section 8
  says which cost lines the larger corpus changes (data audit, 6).
- **Stale documents** (audit, finding 4 of each audit):
  - DATA_SOURCES records the corpus as built (D-015) against the Phase 0 plan, the date of its revision, and
    the licence-reading risk (data audit, 11).
  - D-013 has a marked note: "fresh" means fresh pairs over the same 953 records, and the intra-rater kappa is
    void (data audit, 5).
  - D-012 has a marked note on the unrun third-rater pack.
  - ONTOLOGY no longer calls the offline build planned.
  - The README's status, enrichment section and diagram follow D-019 and D-020.
  - data/README covers `data/census/` and the addendum.
  - MAINTAINING lists the audit's accepted limits with their reasons (13b, 13c, 13f, 14a, 14c).
- The deposit workflow named the deposit by a glob that matched both the tarball and its unpacked folder once
  unpacked, so its first run on 0.5.1 stopped after checking the tarball's SHA-256 (which passed). It now uses
  the exact names `kglab-sources-X.Y.Z.tar.gz` and `kglab-sources-X.Y.Z/`.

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
