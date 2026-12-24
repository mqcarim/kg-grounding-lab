# Decision log

Decisions that shape the data, the design or the evaluation, with the reasons for each. Each entry has a status:

- **Approved:** decided by the project owner.
- **Adopted:** a design choice made within an approved decision.
- **Proposed:** waiting for the owner's decision; it takes effect only once approved.

A decision recorded here is never edited after the fact. A change becomes a new entry that refers to the old one.

**How the Phase 0 decisions were reviewed.** The owner approved decisions D-001 to D-005 on 2026-12-14. Before
they were built into the lab, three reviewers checked them adversarially. The reviewers were separate AI model
instances, each given only the repository files and one lens, so they were separated from the design work but
not independent of it in the way human reviewers would be:
- licensing and data protection;
- evaluation methodology;
- knowledge-graph architecture and reproducibility.

Their amendments are adopted or rejected below, each with a reason. Reviewer statements marked as judgement, not
fact, were not treated as verified.

---

## D-001 Documents: local-use tier, never redistributed. *Approved 2026-12-14.*

World Bank project documents (PAD/PID/ICR) carry no open licence: they are "for public use" under non-commercial,
no-derivatives site terms. They are fetched and indexed locally for non-commercial research and are never
committed. The full policy is in [DATA_SOURCES.md](../DATA_SOURCES.md) §2a.

**Amendments adopted from the review:**
1. **Cache keys built from text are dropped.** The keys in grounded-qa-lab (the author's earlier
   retrieval-augmented QA evaluation lab, whose cache and leak metrics this lab builds on) hash prompts that
   contain passage text, so CI could not rebuild them without the documents. The new key is
   `sha256(arm, question_id, model_id@digest, params, prompt_template_sha, [(chunk_id, chunk_text_sha256)…], corpus_manifest_sha)`.
   It is used for generation, judge and support-verifier caches alike.
2. **No passage text in scoring at replay time.** In grounded-qa-lab, `supported()` (a function that checks a
   claim against passage text) read passage text, so it
   could not run in CI here. Support and traceability verdicts are computed locally, cached with evidence as char
   offsets, and replayed in CI.
3. **No chunk embeddings of local-use text in git**, because embeddings are partly invertible. Instead the repo
   commits retrieval run files: per question and stage (dense, BM25, fused, reranked), the ordered chunk ids and
   scores.
4. **Quote caps enforced when a cache record is written:** ≤ 25 words per quote and ≤ 50 words per answer. A local
   12-word-overlap check runs before every commit and push. It is local-only, and that is disclosed.
5. **Chunk identity:**
   - `doc_id = sha256(raw bytes)`;
   - canonical text is NFC with LF line endings under a versioned normaliser;
   - offsets are code points;
   - `chunk_id = sha256(doc_id|norm_v|chunker_v|start|end)[:16]`, plus a separate `text_sha256`.
   If a document drifts upstream, it is marked stale and the fetch fails closed; nothing is re-indexed silently.
6. **Every reported number is labelled with how it was produced.**
   - *Re-executed in CI:* KG build, SHACL, materialisation, SPARQL execution, PPR, scoring and statistics.
   - *Replayed from cache:* LLM outputs, dense, BM25 and rerank rankings, and judge verdicts.
   - *Local-only:* fetch, chunk and index.
   The vector arm's retrieval can only be replayed in CI, while the KG arm re-executes. That is an asymmetry in
   auditability, not in accuracy, and the methodology will say so.
7. **Open text slice.** World Bank `project_abstract` and `pdo` (CC BY; returned only with `fl=`) and IATI
   `description` narratives can be redistributed. They let CI rebuild the chunker, indexes and retrieval end to end.
8. **Personal data.** No question or gold answer targets a person. Committed answers and judge outputs pass a
   person-name scan.
9. **Third-party APIs** receive local-use text only if their terms state no training on API inputs and limited
   retention, verified and recorded before the first paid run. Otherwise those documents run on local models only.
   GCF funding proposals, which are third-party authored, move to the link-only tier.

**Amendments rejected:**
- *HMAC-keyed chunk hashes* (to stop brute-forcing short chunks). Rejected because a secret key would stop
  outsiders checking their rebuilt corpus against the committed hashes. Instead, chunks have a minimum length of
  200 characters and table cells are never chunked alone, which removes the brute-force risk at its source.
- *A salted n-gram Bloom filter committed so CI can check overlap.* Rejected as too complex for the risk it
  covers. The overlap check is local-only, and the README discloses that.

## D-002 Scope: ~1,500 projects. *Approved 2026-12-14.*

The scope is 13 countries × Energy/Water/Transport, approved or started from 2000 onward
([DATA_SOURCES.md](../DATA_SOURCES.md) §4). It is defined in one hashed `config/scope.toml`, which feeds
`corpus_manifest_sha`. A change in scope therefore invalidates every retrieval and generation recording, by design.

**Adopted: the widening trigger is pre-registered now.** It must be fixed before the data is seen, to avoid a
forking-paths problem.
- **When:** after the Phase 2 census and before any question is written.
- **Condition:** widening is proposed if there are fewer than 40 confirmed cross-source project matches or fewer
  than 100 true-match organisation pairs.
- **Lever:** add agriculture/irrigation. Dropping the World Bank year filter adds no cross-source cases.
- **Who decides:** the owner.

**Adopted: normalised tables for the full scope are committed.** They are CC BY, CC0 or ODC-BY and small, so CI
rebuilds the KG at full scope, not only from the sample.

## D-003 Local models. *Approved 2026-12-14; pins adopted.*

- **qwen3:8b** is the main local model; if it is unavailable, **qwen2.5:7b-instruct**.
- **qwen2.5:3b** is a small-model floor, kept for continuity with grounded-qa-lab.

**Adopted pins.** Each response records:
- the exact quantisation tag and the Ollama model digest;
- the Ollama version;
- `num_ctx`, temperature 0 and seed;
- for qwen3, **`think=false`**. Thinking mode multiplies output tokens several times and changes behaviour. A
  thinking-on run, if any, is a separate labelled condition.

**Adopted feasibility gate.** The development machine (a laptop with 32 GB RAM and a GPU with about 6 GB of
video memory) cannot hold an 8B model on the GPU alone, so an 8B Q4 model will be partly offloaded to the CPU.
Before any full run, a 20-question benchmark measures tokens per second and wall-clock time, and context and
top-k are capped to fit.

**Open: model licences to verify before Phase 4.** Model licences are not yet verified (Qwen2.5-3B may carry a
research-only licence). Non-commercial use is consistent with this lab; each model's licence will be checked and
recorded before Phase 4.

## D-004 Leak metrics reused from grounded-qa-lab. *Approved 2026-12-14.*

The lab reuses grounded-qa-lab's context, citation and answer leak metrics (Apache-2.0; attribution kept).
**Adopted:** the metrics are redefined for KG results, so that a triple or SPARQL result row from a restricted
graph counts as a context leak, and an aggregate computed over restricted rows counts as an answer leak. The
licence tier (`accessTier`) and the simulated access-control label (`visibility`) are modelled as separate
properties.

## D-005 No circumvention of access controls. *Approved 2026-12-14.*

The rule as approved: never work around access controls (a 403, robots.txt or a login), and never spoof a user
agent. A blocked source is recorded as unverified. **Adopted extensions:**
- CAPTCHAs, paywalls, terms that forbid automated access, proxies or IP rotation, and mirrors or archive copies
  used to get around a block are covered too.
- `429` and `Retry-After` are honoured, with capped retries.
- robots.txt (`Disallow`, `Crawl-delay`) is checked on every host.
- The fetcher records each block (URL, status, reason, time), reports the source as not fetched and never
  retries it, with tests. Persisting blocks to the manifest is planned.

## D-006 Provenance as named graphs. *Adopted 2026-12-14.*

Provenance is modelled as **one named graph per source file and fetch activity**, plus separate graphs for
inferred, entity-resolution and provenance triples. The provenance graph describes each source graph with PROV-O.
"PROV on every triple" holds because every triple sits in exactly one attributed graph, and a fact attested by two
sources appears in both.

Checked in pyoxigraph 0.5.14 and rdflib 7.6.0, with a measured cost at 60k base facts:

| Option | Size | Verdict |
|---|---|---|
| RDF 1.2 triple terms | 25 MB | Rejected. pyoxigraph accepts them only in object position, and rdflib 7.6 cannot parse them, so pySHACL could not validate the graph. |
| Classic reification | 44 MB | Rejected. Six times the size, and hard for LLM-written SPARQL to query. |
| Named graphs | 8 MB N-Quads | **Chosen.** LLM-written SPARQL stays simple by querying the union of graphs. |

Further rules:
- No triple may sit in the default graph.
- Serialisation will be deterministic: sorted N-Quads and skolemised IRIs, with no blank nodes (the exporter is
  part of Phase 2).

## D-007 Entity resolution: organisations primary. *Adopted 2026-12-14.*

Organisations are where the volume is: an estimated 1,000–1,500 mentions. Cross-source *project* matches are
likely to be few (estimated 30–80). So:
- **Organisation ER is the primary evaluation.** Project ER is reported descriptively, with exact counts.
- Organisations are resolved in two steps. First, a deterministic crosswalk on IATI organisation references.
  Then Splink for free-text World Bank borrowers and implementing agencies.
- Each mention stays an `OrgMention` linked to its canonical `Organisation` with `resolvedTo` and a match
  probability. `owl:sameAs` is not used.
- **The gold set has ≥ 100 true-match and ≥ 150 non-match organisation pairs** (at least 250 labelled pairs in
  total).
  - Pairs are sampled by score stratum, including pairs outside the blocking rules (so recall is not overstated)
    and hard negatives such as one agency code reused for different agencies.
  - CIs come from a cluster bootstrap over canonical entities; B-cubed F1 is reported too.
- The labelling guide goes to the owner before any labelling.
- The KG-arm QA gold is derived from **hand-verified** links, not from Splink output. Otherwise the KG arm would
  be scored against its own pipeline.
- Splink cluster assignments are committed, because EM floats may differ between operating systems.

## D-008 World Bank sector shares: which field wins. *Adopted 2026-12-14.*

The Projects API reports sector shares twice, and the two disagree in form. `sectordata` is coded but, in some
records, all zero, incomplete, or listing a code twice (once at 0% beside its real share). `sector1` .. `sector5`
are the top five sectors by name, sometimes under older labels (code EW appears both as "Workforce
Development/Skills" and as "Workforce Development and Vocational Education"). The scope filter needs codes, so the
choice decides which projects are in scope. Precedence, applied by `kglab.normalise.worldbank.sector_shares`:

1. **`sectordata`, if its shares sum to 100** (a code's zero row beside its real row is dropped): coded and
   complete.
2. **Otherwise `sector1` .. `sector5`, if they sum to 100.** A name takes its code from `sector5` (which carries
   one), else from the same record's `sectordata`, else from a crosswalk built from every coded occurrence in the
   cache. A name seen with two codes is left out of the crosswalk and keeps no code.
3. **Otherwise** whatever shares exist, marked `partial`.

Measured on the 2,909 cached projects (`scripts/profile_worldbank.py`):

| Basis | All projects | Approved 2000 or later, not dropped | Of those, in the sector scope |
|---|---|---|---|
| `sectordata` | 2,202 | 991 | 410 |
| `sector1` .. `sector5` | 337 | 219 | 80 |
| partial | 47 | 34 | 25 |
| none | 323 | 57 | 0 |

The in-scope World Bank count is therefore **515**, against 510 in the Phase 0 count, which read codes from
`sectordata` alone. Only one name stays uncoded among in-scope-year projects: "Health" (codes JA and HG), on 23
projects; it is outside the sector scope, so no scope decision depends on it.

**Rejected:** using `sector1` .. `sector5` first. They cover at most five sectors, carry a code only in `sector5`, and
use labels that changed over time.

## D-009 Organisations, roles and the builder's mapping rules. *Adopted 2026-12-14.*

The builder (`kglab.build`) turns the normalised tables into the graph. Every place where a source value has
to be interpreted is listed here, with how often the rule applied on the full scope (`data/build/build-report.json`
records each count; `scripts/profile_iati.py` and `scripts/profile_worldbank.py` reproduce the source counts).

**Registry.** `config/organisations.toml` lists the organisations known before entity resolution: the five
reporting institutions (World Bank, AfDB, ADB, EBRD, GCF) and the African Development Fund, which belongs to
the AfDB group. A mention resolves to one of them only by an exact rule, with probability 1, recorded in
`graph:er` with its method (the deterministic step of D-007):
- `iati-ref-crosswalk-1`: the mention's IATI organisation reference is one the registry lists (1,426 mentions);
- `source-crosswalk-1`: a World Bank financing line names one of the Bank's own windows (530 mentions).

Every other mention stays unresolved, for the probabilistic step, which is measured against the gold set.

**Roles.**

| Source value | Role in the graph | Count in scope |
|---|---|---|
| IATI funding organisation (role 1) of the reporting group | lender | AfDB 145, EBRD 134, GCF 40 |
| IATI funding organisation from outside the reporting group | co-financier | AfDB 74 |
| No funding organisation named: the `provider-org` of each commitment, by the same two rules | lender or co-financier | ADB 530 of 557 activities (the other 27 have no commitment) |
| IATI accountable organisation (role 2) | accountable | ADB 557 |
| IATI extending organisation (role 3) of type 10, government | borrower | AfDB 87 (87 of 87) |
| IATI extending organisation of another type | not stored, counted | 0 |
| IATI implementing organisation (role 4) | implementing | 1,162 |
| World Bank financing line naming the Bank's own window (`Ida Credit`, `Ibrd Loan`, ...) | lender, resolved to the World Bank | 530 |
| World Bank financing line naming a category, not an organisation (23 names, such as `Borrower/Recipient`, `Trust Funds`) | not stored, counted | 389 lines |
| Any other World Bank financing line | co-financier | 217 |
| World Bank `borrower`, `impagency` | borrower, implementing | 277, 283 |

ADB names no funding organisation at all: it names itself as accountable and as the provider of every
commitment. Without the provider rule, no ADB activity would have a lender, and "who financed this project?"
would have no answer in the graph for a third of the projects. The rule uses only what ADB publishes, and it
applies only where no funding organisation is named, so it changes nothing for the other publishers.

**Other values the builder interprets.**
- World Bank status is mapped to the IATI ActivityStatus code that matches it (Active → 2 implementation,
  Closed → 4 post-completion, Pipeline → 1, Dropped → 5); the Bank's own status is kept beside it.
- World Bank environmental category `F` is read as FI (financial intermediary): the API writes FI as `F`,
  and the Bank's documented categories are A, B, C and FI (12 projects). `U` is undocumented and not stored
  (10 projects).
- A theme share over 100% is a source error: the classification is kept and the share is not stored (1
  project: P177140, "Energy" at 101%).
- A World Bank sector share without a code, and a code never published with a name, are not stored (9 and 1).
- IATI transactions are netted per flow type and currency. A net below zero (more reversals than flows in
  the file) would not be stored; none occurs in scope.
- A World Bank concept (sector, theme, instrument) is defined once, in the graph of the first page that uses
  it. A sector's label is its most frequent name; the other names become `skos:altLabel`.

**Not modelled yet.** IATI document links (the document tier of D-001 comes later in Phase 2) and the amount of
each World Bank financing line (the project's total commitment is stored).

## D-010 Organisation entity resolution: model, sample and evaluation. *Adopted 2026-12-14; revised the same day after review, still before any label.*

This refines the probabilistic step of D-007 (`kglab er`, `src/kglab/er.py`, `src/kglab/er_eval.py`).
Everything below was fixed, and the gold candidates drawn, before any pair was labelled.

**History.** The first version of this decision trained EM on pairs blocked by country and by first word. An
independent review (Fable) found the fit degenerate. Exact-name agreement had a smaller m probability (0.028)
than looser levels, and "no shared word" had m = 3.8e-17, a veto no evidence could overturn. EM had learnt
"shares words", not "same organisation". The review also found that its sample design could not support the
stated estimates. That version was withdrawn before labelling. The model, sample and guide below replace it,
and a check now refuses any fit like it (`check_model`).

**Unit.** A *name record* is one distinct (publisher, name, IATI reference, country) among the mentions that
D-009's exact rules left unresolved: 2,080 mentions become 938 records. Each label of a registry organisation
is a record too (15), so a cluster that reaches one resolves to that organisation: 953 records in all. A
record's country is the project's country, `multi` if the projects lie in several, `none` if they name none,
and `any` for registry records.

**Three steps, each with its own rule.**
1. *Exact names.* Two records whose normalised names are identical are paired with probability 1 (265 pairs),
   unless the cannot-link rule (below) forbids it.
2. *The model* scores the other pairs that blocking brings together (2,464 pairs).
3. *Clusters* join pairs at **match probability ≥ 0.95** (match weight ≥ 4.25 bits), a threshold fixed now and
   not tuned on the labels, under three rules that hold for the whole cluster, not just one pair:
   - two registry organisations never share a cluster, because the registry says they differ. Without this,
     "African Development Bank", whose initials are ADB, chained the African and Asian banks together;
   - domestic public bodies of two countries never share a cluster (the cannot-link rule, so a chain through a
     multi-country record cannot break it);
   - a name that lists several bodies (`lists_bodies`: two or more comma- or semicolon-separated parts that
     each name a body, 116 records) joins only records of exactly its name. Otherwise a list chained the
     bodies it lists into one cluster. This is the labelling guide's rule 4, in code.

   Pairs are joined strongest first, so where a rule refuses a join it refuses the weaker pair. Result: 753
   clusters, 307 records in clusters of two or more.

**The cannot-link rule.** Two *domestic public bodies* tied to different countries are never the same
organisation, whatever their names, and are never scored. A record is a domestic public body if every role it
appears in is borrower, implementing or accountable and its name contains a public-body word (ministry,
government, authority, agency and similar): 471 of 953 records. Without the rule the model merged "Ministry of
Finance and Planning" across Rwanda, Sri Lanka and Tanzania. International bodies (donor agencies, UN agencies,
funds) are unaffected, because they are named as financiers or carry no public-body word.

**Model.** Splink 5.0.0 (DuckDB), dedupe. Names are compared on their *core*: the name without a donor-country
prefix ("Germany: ") or parenthesised text.
- Comparisons: the core name (exact; Jaro-Winkler ≥ 0.95; Jaro-Winkler ≥ 0.88 or three shared significant
  words; two shared words; one shared word; none); a shared short form (a parenthesised acronym that spells
  the initials, is three or more of them in order, or is written with two or more capitals; a one-word name
  with capitals; or the initials of a name of three or more words); and the same IATI reference.
- Blocking: same country and first word; a shared short form; the same reference.
- Training: the prior from exact-name pairs (assumed recall 0.6); u from 2 million random pairs (seed
  20261214); then EM **only where true matches are common**: once on pairs sharing their first short form,
  once on pairs sharing a reference. Blocking EM on country or first word, as the first version did, gives EM
  a "match" class that is mostly "shares words".
- `check_model` refuses the fit, and the run fails, unless every level is trained with m ≥ 1e-6, and the name
  levels are ranked. Their Bayes factors must fall strictly from the first level (which must favour a match) to
  the first level that counts against one, and every later level must count against one too. Among those
  last levels the order is free: an acronym and its full name share no word, so "no shared word" may count
  less against a match than "one shared word", and here it does.

The fitted Bayes factors (m / u):

| Comparison | Level | m | u | Bayes factor |
|---|---|---|---|---|
| name | exact core | 0.794 | 0.00129 | 617 |
| name | Jaro-Winkler ≥ 0.95 | 0.0351 | 0.000121 | 290 |
| name | Jaro-Winkler ≥ 0.88, or 3+ shared words | 0.129 | 0.00927 | 13.9 |
| name | 2 shared words | 0.00638 | 0.0220 | 0.289 |
| name | 1 shared word | 0.00128 | 0.125 | 0.0102 |
| name | no shared word | 0.0344 | 0.842 | 0.0409 |
| short form | shared | 0.917 | 0.00101 | 910 |
| short form | not shared | 0.167 | 0.999 | 0.167 |
| reference | same | 0.857 | 0.0198 | 43.3 |
| reference | different | 0.143 | 0.980 | 0.146 |

The prior probability that two random records match is 0.00177 (−9.1 bits). The comparisons are not
independent (a shared short form usually comes with a similar name), a known limit of the Fellegi-Sunter
model; the gold set measures the result, not the assumption. The saved model and all outputs are
byte-reproducible (`stabilise_model` drops Splink's random run id and rounds EM's last-bit float noise) and
committed, as D-007 requires.

**The frame and the sample.** The evaluation sees every pair of records whose core names share at least one
significant word, except two registry records (the registry already knows those). Each such pair falls in
exactly one stratum:

| Stratum | Pairs in the frame | Drawn |
|---|---|---|
| exact name | 265 | 20 |
| model weight ≥ 10 | 0 | 0 |
| model weight 4.25 (the threshold) to 10 | 154 | 40 |
| model weight 0 to 4.25 | 5 | 5 |
| model weight −5 to 0 | 55 | 40 |
| model weight below −5 | 2,250 | 40 |
| never scored, word Jaccard ≥ 0.5 | 344 | 40 |
| never scored because of the cannot-link rule, Jaccard ≥ 0.5 | 1,052 | 20 |
| never scored, sharing a word | 67,632 | 20 |
| **total** | **71,757** | **225** |

The unscored pairs are split by rules that do not depend on the model, so a miss by blocking and a miss forced
by the cannot-link rule are measured apart. Pairs are drawn without replacement (seed 20261214). The labeller
sees them shuffled, sides swapped at random, **with no score** (`data/er/gold/candidates.jsonl`). 30 pairs
whose names differ come back later, sides swapped, at least 100 pairs after the first showing, for
intra-rater agreement: 255 rows. Each drawn pair's stratum, the stratum's size and the **prediction frozen at
draw time** (same cluster or not) are in a separate file the labeller does not open (`design.jsonl`).

The sample is frozen. `kglab er --sample` refuses to replace one; `--resample` redraws it only while no label
exists; `--topup` adds 20 more pairs per stratum with the next seed, never a pair already drawn, under the same
sample id, so labels carry over. Labelling follows [LABELLING_GUIDE.md](LABELLING_GUIDE.md), version 2.

**Evaluation** (`kglab er --evaluate`, fixed now):
- The prediction scored is the frozen one: whether the two records were in one cluster. Each label stands for
  N/n pairs of its stratum (N in the frame, n labelled there), so estimates cover the frame, not the sample.
- **Headline: precision, recall and F1 without the exact-name stratum.** Exact names are nearly always right and
  would flatter the result. The estimate over all strata is reported beside it, and so is recall over the
  scored strata only (recall given the blocking rules).
- 95% intervals from 2,000 bootstrap resamples drawn within each stratum (seed 20261214).
- A **floor for recall** by the rule of three: in each stratum where no miss is seen among n labelled pairs,
  up to 3/n of its pairs may be misses.
- *Unsure* labels are left out, and the scores are reported again with every unsure pair counted as same, then
  as different.
- Intra-rater agreement: Cohen's kappa over the three answers, from the 30 repeats.
- A pairwise precision-recall curve over match weights, as description; the threshold stays where it is.
- **A top-up is due** if the labels hold fewer than 100 *same* or 150 *different* (D-007).

**Limits, stated beside the results.**
- *Recall is conditional on a shared word.* Pairs whose core names share no word (an acronym and its full
  name, a translation) are outside the frame. Their recall is not measured.
- *The never-scored strata are large and lightly sampled.* One *same* label among the 20 pairs drawn from
  67,632 stands for 3,382 pairs, so recall is reported with its interval, its floor and the scored-only figure.
- *B-cubed F1 is not reported.* It needs every record's true cluster, which a sample of pairs cannot give
  without labelling all 953 records.
- *Intervals come from a bootstrap over pairs within strata, not over canonical entities*, which are not known
  for unlabelled records. Pairs that share a record are not independent, so the intervals are somewhat too
  narrow.

## D-011 The graph explorer: static, in the browser, checked against the build. *Adopted 2026-12-15.*

A reader should be able to ask the graph a question and check where the answer came from without installing
anything. Three ways were considered:

| Option | For | Against |
|---|---|---|
| A hosted SPARQL endpoint | Any query, any size | A server to pay for, run and keep up; the repository's own CI cannot check what it serves |
| Pre-rendered answers | No engine in the page | Nothing beyond the stored questions; a reader cannot test a doubt with a query of their own |
| **The store in the browser** | Any read query; free on GitHub Pages; CI checks the published files themselves | A download (792 kB compressed) and about 310 MB of WebAssembly memory |

**Chosen: the store in the browser**, with the same engine as the pipeline (Oxigraph 0.5.14: pyoxigraph at build
time, its npm WebAssembly build in the page), so both read SPARQL the same way. The rules that keep it honest:

1. **The graph is the checked one.** `kglab site` refuses to publish unless the store's N-Quads hash and quad count
   match the committed build report. The page refuses to load a download whose SHA-256 differs from the manifest.
2. **The answers are the build's.** Each question's answer is reduced to a canonical form: one line per row, each
   cell in N-Triples, the unordered `graphs` lists sorted, and the lines sorted by code point. The build stores the
   SHA-256 of that form, and the page recomputes it. A JavaScript port of the term writer and the digest is tested
   for parity with the Python one, under Hypothesis, through a Node bridge.
   The page's pinned engine files themselves answer the twelve competency questions and all the explorer's own on the
   materialised fixture under Node, and each digest must equal pyoxigraph's.
3. **The page reads and never reaches out.** Only SELECT, ASK, CONSTRUCT and DESCRIBE run. `SERVICE` is refused
   before the engine sees the query, because the WebAssembly build answers `SERVICE SILENT` with an empty row
   instead of an error. The Content Security Policy allows no inline script and connections only to the page's own
   origin.
4. **The engine is pinned.** `site/vendor.json` holds the SHA-256 of the two engine files, and a build with any
   other file stops. A Dependabot bump of the engine therefore fails until the pins are updated by hand.
5. **Names stay as written.** The trace and the answers show an organisation's name as the source writes it
   wherever D-009 left the mention unresolved. Merging waits for the gold-labelled evaluation (D-010).
6. **IRIs resolve without a server.** Pages has no rewrites. Every `/id/...` and `/vocab/...` path therefore
   reaches `404.html`, whose script (allowed by its hash alone) forwards to the explorer's description of that IRI.
   The cost: such a path answers with status 404 before forwarding, so content negotiation for RDF is not offered.
   The page says so. A later host with rewrites could serve Turtle at the same IRIs without changing them.

**Rejected:** a JavaScript SPARQL engine (Comunica). It is a different implementation, so an answer that differed
from the build would not show which side was wrong.

---

## D-012 The gold labels come from two AI models, not from the owner. *Approved 2026-12-15. A post-hoc change to D-007 and D-010, made after their design was fixed and the sample drawn.*

**What changed.** D-007 and D-010 planned for the owner to label the gold sample by hand. The owner chose
instead to use AI labels as the answer key. The owner had labelled three pairs in the offline tool before that
choice; they are not used. Nothing else in D-010 changed: the frame, the strata, the frozen predictions, the
threshold, the weights, the intervals and the top-up rule are as fixed there, and so is the labelling guide
(version 2).

**The raters.** Two models labelled every pair shown, each in a fresh session given only the guide and the
pairs to label: no score, no design file, no prediction and no other rater's answers. Round 1 is Claude Sonnet
5.5 (`claude-sonnet-5-5`); round 2 is Claude Opus 5.5 (`claude-opus-5-5`). Each could look up facts about an
organisation, as the guide allows. Round 1 also read the docstring of `er.py` that states the cluster rules (no
score in it). Both rounds are committed as they were written (`data/er/gold/ai-round-1.jsonl`,
`ai-round-2.jsonl`), with each label's confidence and reason.

**The answer key** (`labels.jsonl`), by a rule fixed before any score was computed: where the two rounds agree,
their label; where they differ, *unsure*. D-010 leaves unsure pairs out of the estimate and reports the scores
again with them counted as same, then as different.

**Agreement.** The rounds agree on 355 of the 360 distinct pairs (Cohen's kappa 0.97): 221 of the first 225 and
134 of the 135 added by the top-up. Each model gave every one of the 30 repeated pairs, shown again with its
sides swapped, the same label both times (intra-rater kappa 1.0). The five disagreements are hard cases
the guide does not settle: a division and its ministry (Pakistan), a ministry renamed several times (Uganda), a
planning department with no province, a roads ministry and the ministry of infrastructure (Rwanda), and a fund
line tied to IBRD or to IDA.

**The top-up.** The first 225 pairs held 75 *same* labels, short of D-007's 100. As D-010 requires, `kglab er
--topup` drew 20 more pairs per stratum with the next seed (135 in all, as two strata had fewer left), and both
models labelled them the same way. The key now holds 120 same, 233 different and 7 unsure pairs, and no further
top-up is due.

**Results** (`data/er/gold/evaluation.json`; headline without the exact-name stratum, as D-010 fixed):

| | Precision | Recall | F1 |
|---|---|---|---|
| Headline (exact names left out) | 1.000 | 0.227 (95% interval 0.151 to 0.372) | 0.370 (0.262 to 0.542) |
| All strata | 1.000 | 0.531 (0.419 to 0.684) | 0.694 (0.591 to 0.812) |
| Scored strata only (recall given blocking) | 1.000 | 0.627 (0.488 to 0.849) | 0.771 (0.656 to 0.918) |

- No pair the resolver merges was labelled different. Over all strata, with unsure pairs counted as different,
  precision is 0.993 and recall 0.533; counted as same, 1.000 and 0.523.
- Recall is low because the resolver is cautious: 25 of the 55 pairs scored just below the threshold are the same
  organisation, and so are 5 of 60 drawn from the 2,250 pairs scored far below it, which stand for about 190.
- The cannot-link rule was wrong once in 40 pairs: "Department of Tourism-Sikkim State", an Indian state body,
  is named on regional projects in Nepal and in Bangladesh. The rule takes a body's country from its projects.
- The rule-of-three recall floor is 0.017, because the 67,632 never-scored pairs that share a word are covered by
  40 labels.

**Added after the first scores (descriptive only).** With no false merge to resample, the bootstrap interval for
precision is 1.000 to 1.000, which says nothing. `er_eval.precision_floor` gives a lower bound by the rule of
three, as D-010 does for recall: in each stratum where no false merge was seen among its *k* merged pairs, up to
3 of them (or all *k*, if fewer) may be wrong, scaled to the frame. Headline precision is at least 0.893 by
that bound. No acceptance criterion changes.

**Limits.**
- *Not hand-checked.* The page and the README say the pairs were labelled by two AI models, not by hand.
- *One model family.* Both raters are Claude models and may share blind spots; their agreement measures
  consistency, not correctness. A third rater from another family is planned (a labelling pack is prepared
  locally for the owner). Its labels will be reported beside these, not used to change this key.
  *Note 2026-12-16 (marked):* that pack, kept locally and out of git, has not been run. The Phase 2 resolution
  (D-016) makes a rater from another family optional and only at no cost; the independent check is now the
  owner's pack A (D-020).
- *The owner's three labels.* Of the three pairs the owner labelled before this decision, the owner and both
  models differed on one: a name that lists two bodies, which the guide's rule 4 calls different from either.
- D-007's rule that the question-answering gold for the KG arm comes from hand-verified links is not changed by
  this decision.

## D-013 Entity resolution version 2, measured on a fresh holdout. *Approved 2026-12-15: the owner asked for the low recall of D-012 to be fixed before Phase 4. Pre-registered here before any holdout pair is labelled.*

**Why.** Version 1 proposed no wrong merge but found only 23% of the true matches (D-012). Most misses were
one organisation written two ways: "Nepal" and "Government of Nepal", "M-KAT GREEN LLP" and "M-KAT Green
Limited Liability Partnership", "Ministry of Finance" and "Ministry of Finance (MoF)" in one country. The
graph's arm in Phase 4 depends on such names being joined, so low recall would measure this resolver, not
the method. Lowering the threshold does not help: on version 1's labels it buys little recall and drops
precision to about 0.84.

**What changed** (`src/kglab/er.py`). The labelling guide (version 2) is unchanged, and the rules follow it.
1. *Canonical names* (`canonical_name`). Legal forms, a short form or aside in parentheses, "formerly ...",
   "represented by ..." and the many names of a state are set aside (guide rules 1 and 3). "Government of the
   Republic of Kenya", "THE REPUBLIC OF KENYA" and "Kenya" all become the state of Kenya. A state is
   recognised only by a fixed list of country names, so "Government of Sindh" (a province) and "Bank of
   Tanzania" stay as written. A part that only names the state is dropped beside a body ("Ministry of Finance,
   United Republic of Tanzania"). A donor's country stays in its name (rule 9). Instrument words ("Grant",
   "Credit", "Syndicated Loan") are dropped from co-financier lines only.
2. *Rules decided before the model*, each with the cannot-link rule:
   - the same canonical name (`canonical-name-2`);
   - a bare short form and the one name in its country that declares it in parentheses (`short-form-2`):
     "TANESCO" and "Tanzania Electric Supply Company Limited (TANESCO)";
   - a renamed ministry (`portfolio-2`, rule 5): two ministries of one country whose portfolios nest, read
     from a closed list of portfolio words, only where the nesting is unambiguous on both sides. "Ministry of
     Water" joins "Ministry of Water, Irrigation and Energy" (Ethiopia). Sri Lanka's "Ministry of Ports and
     Aviation" and "Ministry of Transport and Highways" both sit inside its later merged ministry, so neither
     is joined to it.
3. *Siblings* (`siblings`): two names alike but for one word in the same place, where the two words are not
   spellings of one word, are never the same ("NUR Sherabad Solar PV" and "NUR Samarkand Solar PV"; "Roads and
   Highways Department" and "... Division"). This holds for whole clusters, so no chain can join them.
4. *The model* compares canonical names. A missing short form is no evidence, where it used to count against a
   match. Two comparisons are added: every word of the shorter name in the longer, and the same country. In
   version 1's fit about 100 pairs sat within 0.05 bits of the threshold, so a tiny change in the fit moved
   all of them at once; in version 2 the nearest group is 0.45 bits away. The model check (D-010) ranks the
   similarity levels as before. The word-subset level is another kind of evidence, so it is checked only to
   favour a match.

The threshold (0.95), the clustering rules, the evaluation code, the weights, the intervals and the top-up
rule are as D-010 fixed them.

**Development data.** Version 2 was built while reading version 1's 360 labelled pairs and the merges it
proposes over the whole data (all 31 groups that join different canonical names were read; none looked wrong).
Those 360 pairs are now development data. On them, in-sample and so optimistic, version 2 scores:

| On version 1's labels (in-sample) | Precision | Recall | F1 |
|---|---|---|---|
| Headline: version 1 → version 2 | 1.000 → 1.000 | 0.227 → 0.649 | 0.370 → 0.787 |
| All strata: version 1 → version 2 | 1.000 → 1.000 | 0.531 → 0.787 | 0.694 → 0.881 |

These figures are not the result. The result comes from the holdout.

**The holdout** (`data/er/gold-v2/`, sample `er-gold-v2-20261215`, seed 20261215).
- *Population.* The frame as D-010 defines it, computed on version 2's output, less the 360 development pairs.
  The frame's word test uses version 1's core names, so the frame does not move with the model. Each stratum's
  size N_h counts only pairs in the population, and each label stands for N_h/n_h of them.
- *Strata.* As D-010, plus `rule`: pairs joined by a canonical-name, short-form or portfolio rule whose
  normalised names differ. The headline leaves out only `exact-name` (the same normalised name), as before.
- *Sizes.* Up to 80 pairs (w<-5), 60 (w-5..0, wt..10, rule, unscored-similar), 40 (w0..t), 30
  (unscored-cannot-link, unscored-other) and 20 (w>=10, exact-name). Where a stratum is smaller, it is taken
  whole. 413 pairs were drawn, and 30 of them are shown again later with sides swapped: 443 shown.
- *Frozen.* The predictions (same cluster or not) were frozen in `design.jsonl` when the sample was drawn, and
  the code, model and sample are committed with this entry before any holdout label exists.

**Labels.** As in D-012: two models, each in a fresh session with only the guide and the pairs, blind to every
score, design file and other rater. Round 1 is Claude Sonnet 5.5, round 2 Claude Opus 5.5. Where they agree,
their label; where they differ, *unsure*. The top-up rule is D-010's: below 100 *same* or 150 *different*, 20
more pairs per stratum with the next seed, never a development pair.

**Acceptance criteria**, fixed now, on the holdout's headline (exact names left out):
- precision at least **0.95**, and
- recall at least **0.60**,

both as point estimates. The 95% intervals and the rule-of-three floors are reported beside them. If either is
missed, it is reported as missed. Version 2 is not tuned on the holdout. A version 3 would need another
sample that version 2's work never saw.

**Limits.** The same as D-012: AI labels from one model family, not hand-checked. Version 1's sample, labels
and scores stay as they were, as the record of version 1.

**Results** (added 2026-12-15, after the holdout was labelled and scored; nothing above this line changed).
Both criteria are **met**: headline precision **1.000** (at least 0.905 by the rule of three) and recall
**0.728** (95% interval 0.628 to 0.842), from `data/er/gold-v2/evaluation.json`.

| | Precision | Recall | F1 |
|---|---|---|---|
| Headline (exact names left out) | 1.000 | 0.728 (0.628 to 0.842) | 0.843 (0.771 to 0.914) |
| All strata | 1.000 | 0.844 (0.775 to 0.913) | 0.915 (0.873 to 0.955) |
| Scored strata only (recall given blocking) | 1.000 | 0.855 (0.784 to 0.926) | 0.922 (0.879 to 0.961) |
| *Version 1, on its own sample (D-012)* | *1.000* | *0.227 (0.151 to 0.372)* | *0.370 (0.262 to 0.542)* |

- *Labels.* The two rounds agree on 404 of the 413 distinct pairs (Cohen's kappa 0.95), and each model gave all
  30 repeats the label it gave the first time (intra-rater kappa 1.0 for each; a model may remember its first
  answer within a session, so this says little). The key holds 125 same, 279 different and 9 unsure pairs; no
  top-up is due. Each round looked one fact up, as the guide allows: the World Bank's carbon funds (round 1)
  and the 2015 renaming of Sri Lanka's Ministry of Economic Development (round 2).
- *No false merge.* None of the 111 holdout pairs the resolver merges was labelled different, including all 60
  pairs the new rules join. One of them is unsure: "International Finance Corporation" and its "Syndicated
  Loan-Private" line.
- *Misses.* 15 labelled pairs are the same organisation but not merged: 8 are Ethiopia's finance ministry under
  its successive names (MoFED, MoFEC, MoF, written with and without the state), 4 are Sri Lankan ministries
  renamed or merged, and 3 are a listing of two Pakistani utilities in the other order, "Kenya Electricity
  Generation Company" against "Generating Company Limited", and Sindh's planning department written two ways.
  They are reported, not fixed: version 2 is not tuned on its holdout.
- *Unsure labels counted either way* (D-010). Counted as different, headline precision is 0.986 and recall
  0.730; counted as same, precision 1.000 and recall **0.577, below the 0.60 target**. Two pairs carry most
  of that fall because each stands for many: the World Bank's "Global Environment – Associated IBRD Fund"
  against "… IDA Fund" (cannot-link stratum, about 37 pairs) and Sri Lanka's Ministry of Economic Development
  against its 2015 successor (about 20 pairs). The criterion is the point estimate with unsure pairs left out,
  as fixed above, so it is met; the bound is stated here and in the README so nobody reads more into it.
- *Development against holdout.* On version 1's labels, which version 2 was built against, its headline
  recall was 0.649; on the holdout it is 0.728. Both intervals hold both figures.
- *Floors.* The rule-of-three recall floor is 0.031, as low as before, because 67,534 never-scored pairs that
  share a word stand behind 30 labels, none of them the same organisation.

**Added after the first holdout score (descriptive only).** The evaluation report printed the unsure bounds
only over all strata. `er_eval.evaluate` now gives them for each section, the headline included, and `kglab er
--evaluate` prints the headline's. No estimate, label or criterion changed.

**Note added 2026-12-16 (D-016 audit, finding 5; marked; no estimate, label or criterion changed).**
- "Fresh" means fresh *pairs*. The holdout shares no pair with development, but it is drawn over the same 953
  name records: 340 of its 413 pairs contain a record that appears in a development pair.
- The sheets showed the repeat flag and the same pair id. The intra-rater kappa of 1.0 is therefore void, not
  merely weak. `gold-v2/evaluation.json` is frozen and still reports it; the addendum (D-019) dropped both the
  flag and the statistic.
- Precision 1.000 measures agreement with one guide, which the rules follow and the labellers apply, by one
  model family. The independent check is the owner's pack A (D-020).

## D-014 Semantic enrichment: World Bank sectors and themes linked to DAC purpose codes. *Approved 2026-12-15 (labels: two AI models, then an owner spot-check). The published links were changed from a matcher's to the labellers' consensus after the development split was scored and before the test split was labelled; marked below.*

**Why.** The World Bank classifies projects by its own sectors and themes, and the IATI publishers (ADB, AfDB,
EBRD, GCF) by the OECD DAC purpose codes. Without a link between the two, a question such as "which projects,
in any source, are about renewable energy?" sees only the IATI half (the explorer said so until now). The
Phase 4 comparison asks such questions, so the link has to exist and its accuracy has to be known.

**The frame** (`src/kglab/enrich.py`, `kglab enrich`).
- *Concepts:* every World Bank sector and every theme at each of its three levels that a project in scope
  uses: 223 (62 sectors, 161 themes), each shown with its broader themes and up to three project titles.
- *Targets:* the active DAC 5-digit purpose codes (296) and 3-digit categories and groups (49) of the IATI
  code lists, by name only (RESEARCH_NOTES O2: the OECD long descriptions are not copied). 7-digit codes and
  withdrawn codes are left out.
- *Answers:* at most one link per concept. `dac5:<code>` (`skos:closeMatch`) when one purpose code covers
  most of the concept; `dac3:<code>` (`skos:broadMatch`) when only the narrowest category or group does;
  `none` when nothing does (gender, fragility, a concept spanning groups). The grab-bag categories 430, 910,
  930 and 998 are never a cover. The rules are in [ENRICHMENT_GUIDE.md](ENRICHMENT_GUIDE.md).
- *Split:* a seeded hash (seed 20261216) puts a third of the concepts in a development split (65) and the rest
  in a test split (158). Everything was chosen on development; the test split was labelled last.

**The labels.** As in D-012, two AI models label every concept blind to each other, to any score and to the
matcher: Claude Sonnet 5.5 (round 1) and Claude Opus 5.5 (round 2), each from the guide, the item file and
the DAC list only. Lookups were allowed and are marked in the notes; round 2 used the IATI Sector code list
page on 48 items, round 1 none.
- *Guide version 1 to 2, on development only (post-hoc, before any test label).* The first development rounds
  agreed on 55 of 65 exact labels. Their disagreements showed gaps in the guide: codes DAC has for jobs and
  rural development, how much of a concept one code must cover, the "Public Administration - X" sectors and
  the grab-bag categories. Version 1 also had a wrong example. Version 2 fixed these (guide §5) and both models
  labelled development again; version 1's rounds are kept in `data/enrich/gold-dev/guide-1/`.

**The published links (changed before the test labels).** The plan was to publish an embedding matcher's
links and measure them against the labels. On development the matcher (BAAI/bge-small-en-v1.5 on CPU, names
only, method and thresholds chosen by 5-fold cross-validation over 18 variants) put the labellers' DAC category
first only 68% of the time (41 of 60); the right code was in its top 10 for 97% of concepts but first for 59%.
Links that wrong about a third of the time would make the graph's arm in Phase 4 worse than the data. So:
1. *Published links are the labellers' consensus* (`enrich.published`): the label both rounds gave; else the
   category, or the group, that both labels fall in, as a broad match; else no link. A grab-bag category is
   never published. A concept the rounds split on between a code and `none` gets no link.
2. *The matcher is kept as a baseline*, frozen (`data/enrich/baseline.jsonl`, written 22:58, before either
   test round existed; `kglab enrich --predict` refuses once a test round exists) and scored on the test split.
   It answers "how far does a small local model get on its own?", which Phase 4 can reuse.
3. *The consensus links cannot be scored against the labels they come from.* Their accuracy is measured by
   the owner: a seeded random 30 of the written links, judged correct, wrong or unsure in an offline page
   (`tools/labelling/spot-check.html`, guide §6), scored by `kglab enrich --evaluate` as the share correct with
   a Wilson 95% interval. The agreement between the two rounds is reported beside it.

**Results** (from `data/enrich/evaluation.json` and `data/enrich/gold-*/evaluation.json`).

| | Development (65) | Test (158) |
|---|---|---|
| Rounds agree on the exact label | 56 (86%) | 123 (78%) |
| ... on the DAC category | 60 (92%) | 136 (86%) |
| Cohen's kappa, exact label | 0.85 | 0.77 |
| Agreement where both rounds were at least medium confidence | 47 of 51 | 104 of 118 |
| Agreement where either round was low confidence | 9 of 14 | 19 of 40 |

- *Published:* 167 of 223 concepts linked: 113 close matches and 54 broad matches. 148 links are labels both
  rounds gave, 17 the shared category and 2 the shared group. 56 concepts get no link: 31 that both rounds
  called `none` and 25 the rounds split on.
- *Baseline on test* (frozen matcher against the key, unsure left out): exact label 0.447 (55/123, 95% interval
  0.362 to 0.535); DAC category 0.706 (96/136, 0.624 to 0.776); precision of the links it would write 0.748
  (89/119, 0.663 to 0.817); coverage 0.767 (89/116, 0.683 to 0.835). On development: category 0.683 (41/60).
  The two splits agree, so the development tuning did not overfit much, and the matcher stays a baseline.
- *Owner's spot-check:* **pending.** 30 links are drawn to `data/enrich/spot-check/sample.jsonl`. Until they
  are judged, the links' accuracy rests on the agreement of two models of one family.
- *In the graph:* the links sit in their own derived graph, `graph:enrich`, generated by a
  `kgl:EnrichmentActivity` named by the SHA-256 of the links. The explorer's renewable-energy question now
  counts World Bank projects through them: Kenya has 30 such projects, not the 19 the IATI sources show alone.

**Limits.**
- Both raters are Claude models, so they share blind spots; a disagreement shows doubt, but an agreement does
  not prove a link right. The owner's spot-check is the only human measure, and it covers 30 links.
- What the raters found ambiguous, and where they split: how much of a concept "most" means (rule 3); which
  of two near-identical DAC codes to choose (16061 or 16066; 43040 or 16020 for rural employment); whether a
  "Public Administration - X" sector that spans groups has a policy code; pollution and disaster themes that
  DAC has no single code for; and whether a theme's sub-parts (reproductive health under health systems) push
  it to `none`.
- Names only: the DAC long descriptions were not used by the matcher and only consulted on the web by one
  rater. A link judges the concept's meaning, not each project's.
- Mapping to the Rio markers is out of scope: a marker scores an activity's objective, not its class.

## D-015 Project documents and their chunks. *Adopted 2026-12-16, under D-001. The selection rule and the chunk sizes were fixed before any document text was read; the heading rule was tuned on fetched documents (40, then 300 after an independent review) before `chunk-1` was frozen, and no benchmark question exists yet that tuning could favour.*

**Why.** Phase 4 compares arms that read project documents. D-001 fixed how World Bank documents may be used
(fetched and indexed locally, never redistributed) and how a chunk is identified; this decision fixes which
documents, how they are cut, and what of them the repository and the graph hold.

**Which documents** (`src/kglab/fetch/documents.py`, `kglab documents`).
- For each of the 515 World Bank projects in scope, its document list from the Documents & Reports API (WDS
  v3), one request each, with named fields only: id, type, date, language, title, report number, project ids
  and URLs. Author fields are never requested (the API adds a few fields of its own, abstracts among them:
  they stay in the raw cache, unread). A page that is not a document list, holds fewer documents than the API
  counts, or lists a core document with no id or not naming the project among its projects is refused before
  it is cached.
- Core types only (D-001): Project Appraisal Document (older: Staff Appraisal Report), Program Document,
  Project Paper, Project Information Document, Implementation Completion (and Results) Report, and its review.
- **Selection rule:** per project and type, the English document with a text version, the latest by date, then
  by WDS id. One rule, written before any text was read: 2,370 core documents listed, 1,560 selected
  (1,512 distinct: 39 serve more than one project, as an additional-financing paper does, so 48 rows repeat a
  document; corrected 2026-12-16, first written as "48 serve two"), for 484 projects;
  31 projects list no core document. By type: Project Information Document 345, Project Paper 318, Project
  Appraisal Document 303, Implementation Completion Report 267, its review 261, Program Document 66.
- Texts are the `.txt` files the World Bank serves (about 212 MB in all), fetched at the host's crawl delay
  into the gitignored cache and recorded in `data/manifests/documents.jsonl`. Every selected text was served:
  none was refused or missing (`data/documents/unavailable.jsonl` is empty), and 490 of them are not UTF-8.
- *Fails closed:* a document list or text fetched before whose bytes differ from its manifest SHA-256 is not
  re-listed or re-indexed; the run stops. A file the source refuses or lacks is recorded with the reason, and
  any other error (a server error, a corrupt cache file, a malformed list) is named and fails the run. An
  offline run (`--offline`) reproduces the index from the cache, and a run with any file missing or failed
  never rewrites the committed index. Every file is written whole, then moved into place.

**Chunks** (`src/kglab/chunks.py`; normaliser `norm-1`, chunker `chunk-1`).
- Canonical text: UTF-8 (a file that is mostly UTF-8 with a few bad bytes keeps its UTF-8 and marks those
  bytes U+FFFD; else Windows-1252, else Latin-1), CR and CRLF to LF, other C0 and C1 control characters to a
  space except tab, LF and form feed, then NFC. Offsets are code points (D-001 amendment 5).
- Paragraphs (split at blank lines and page breaks, and before a heading inside a paragraph) are packed into
  chunks of up to 1,200 characters; a paragraph over 1,600 is cut at the last sentence end before 1,200 (else
  the last white space), never before 200; a heading starts a new chunk; no chunk is shorter than 200 unless
  the whole text is (and then a local-use document has none). A chunk holds at most 2,000 characters with each
  run of white space counted once, unless it is one run with no white space at all. A chunk records its page
  (from the form feeds) and the heading over most of its text.
- *Changed once after the whole corpus was chunked, before anything was committed:* one chunk of 3,736
  characters broke the bound, a column of figures with line breaks but no spaces, so a long paragraph with no
  sentence end is now cut at any white space, not only at a space. That changed one document's chunks.
- *The heading rule, tuned on a sample before freezing:* the first version took numbered paragraphs ("325. The
  borrower will …"), table rows, map labels and running page headers for headings. A heading is now a short
  numbered title (a number up to 20, a letter or a Roman numeral with its stop, at most ten words, not ending in
  a number or in punctuation) or a short line in capitals of two or more real words, seen at most three times
  in the document; a line that runs on into a lowercase line is a sentence, not a heading.
- Result: 214,752 chunks, median 1,015 characters (349 to 1,390 for 90% of them), none over the bound;
  98.3% name a section and 94.2% a page. A document has a median of 66 chunks. Four texts have no text in them
  (a password-protected PDF, scans with no text layer, a 10-byte file): they are indexed with no chunks.

**What is committed and what the graph holds.**
- *Committed:* the documents manifest (keys, URLs, SHA-256, sizes, times, terms) and the index
  (`data/documents/worldbank.jsonl`): per document and project, the type, title, date, URLs, the SHA-256 and
  size of the text, the number of chunks and a SHA-256 over the chunk list (id, start, end and text hash of
  each). Anyone who fetches the same bytes rebuilds the same chunks, and the digest shows it.
- *Local only:* the text and the chunk lists (`data/interim/chunks/`). The chunk lists hold no text and could be
  committed under D-001, but nothing needs them before Phase 4, and they would add 214,752 rows.
- *The graph:* each World Bank document is a local-use `kgl:Document` (type, title, date, page URL, terms,
  checksum) in the graph of its project's document list, with no chunks: 214,752 chunk nodes would multiply
  the graph several times over and the explorer's download with it, for no question the graph answers.
- *The open text slice* (D-001 amendment 7): every World Bank abstract and development objective (CC BY 4.0)
  and IATI description (its publisher's open licence) is an open-tier document of its record, 1,983 in all,
  with its 2,305 chunks and their text in the graph. A chunk's IRI holds its document's id, because 240 of
  these texts are word for word the same as another and a chunk belongs to exactly one document.
- Ontology 0.4.0 adds the document-type scheme (`kgv:doctype`). Nothing else in the ontology changed: the
  classes, properties and shapes for documents and chunks were in place from Phase 1.

**The leak check** (`kglab overlap`, DATA_SOURCES §2a). Built with this decision, run by the pre-commit and
pre-push hooks, local-only because CI has no corpus. It fails if any file git would commit shares 12 words in a
row with a cached document, read the same way on both sides (NFKC, case folded, escapes undone, any text
encoding; JSON read value by value, URLs as citations), and it reports a hit as file, line and document id,
never the words. Two exemptions were added, both marked in §2a: words that also occur in the open
tables (a project's objective is often copied into its appraisal document, and its CC BY copy may be
committed), and the titles in the document index. Its first run found one real overlap: the lab's definitions
of the four environmental assessment categories (`ontology/vocab/schemes.ttl`) quoted the safeguard policy's
wording, which appraisal documents quote too. They are rewritten in the lab's own words. A planted 20-word copy
of a document was caught (9 sequences). Over the whole corpus: 261 files against 1,512 documents, no overlap.

**Deferred.**
- *IATI document links* (5,706 in scope): the link-only tier (D-001). They need the IATI DocumentCategory code
  list and each publisher's terms for documents checked, so they come with Phase 3's corpus census, not now.

**Limits.**
- Section names are a heuristic over the text layer of PDFs: some map labels in capitals still pass. The page
  is the reliable locator; a chunk always has its offsets.
- Older documents are scans whose text layer has OCR errors; the chunker keeps what the World Bank serves.
- "Latest" is by document date: for a project with additional financing, the latest Project Paper is the
  additional-financing paper, by design, since the original appraisal is a different type.

## D-016 Closing Phase 2: audits, council, resolution. *Approved 2026-12-16 by the owner, in full.*

The owner ruled that Phase 3 starts only when Phase 2 is shown excellent, and that open decisions go to a
council, decided for "the most professional and most world-class outcome", with longevity weighed.

- **Audits.** Two independent audits of commit `9ff623c` (data and method; engineering and longevity), both by
  Fable 5.2, both "not yet, fixable". The data audit's blockers: the D-002 cross-source census was never run;
  entity resolution is measured but not applied (6 organisations in the graph) and no link is hand-verified;
  the headline recall interval is not a valid 95% interval. The engineering audit's: the raw inputs exist on
  one machine; the leak-check hook was not installed; the fetcher cached error pages; documents contradicted
  the code.
- **Council.** Four members voted independently on twelve decisions (methodology, longevity, KG engineering,
  a sceptical reviewer; Fable 5.2, Fable 5.2, Opus 5.5, Sonnet 5.5), and a chair (Fable 5.2) ruled on the
  splits. All are Claude-family models: their agreement is not independent evidence. The papers are in
  [docs/reviews/2026-12-16-phase2-close/](reviews/2026-12-16-phase2-close/).
- **Approved resolution, in short** (the resolution file is the full text and governs):
  1. *Gold links.* Gold answers for categories (a) to (d) read only an owner-verified link set (`gold-links`),
     outside every arm's dataset; each gold item is tagged by what it depends on (`none`, `registry-exact`,
     `er-verified`, `enrich-verified`). The owner verifies all 115 merge groups, the 15 known misses and the
     mention sets of the anchor organisations, and the enrichment decisions on a frozen whitelist plus a random
     40, with seeded decoys. This narrows D-012 and D-014 for gold use only; their labels stand.
  2. *ER in the graph.* Resolver version 2, frozen as it is, is applied in `graph:er`, every link with its
     method, version and probability (D-017).
  3. *Census.* The D-002 census runs as written, under a protocol pushed before it runs (D-018); the threshold
     of 40 is not amended; the owner decides on widening in writing.
  4. *Recall.* The headline is narrowed now; an AI-labelled addendum to D-013 (at least 3,200 pairs of the
     never-scored stratum and the 1,113 cannot-link pairs) is designed and pushed before any label (D-019),
     and reported as post hoc. D-013's verdict stays as written.
  5. *Conventions* for amounts, ADB projects, multi-country records and lending windows (D-017).
  6. *Namespace.* The IRIs move to `https://w3id.org/kg-grounding-lab/` in release 0.5.0 (D-017).
  7. *Archive.* Zenodo (software and dataset records), a GitHub release and a Software Heritage save; IATI
     files deposited only with `contact-info` removed; an encrypted private backup of the local-use documents;
     the chunk list (no text, no section names) published in the deposit.
  8. *`verify/`* is removed, its properties tied to tests in `docs/PROPERTIES.md`.
  9. *Refactoring.* CI gates on `data/er` and `data/enrich` first; then the er.py split, byte-identical; the
     embedding model pinned by revision; typed pipeline state deferred.
  10. *Python.* 3.12 is the reference interpreter; 3.13 is a trial, adopted only on identical hashes.
  11. *The gate.* Twenty checkable criteria (resolution, section 5); declared by a fresh re-audit by a
      different model, then the owner's signature.
  12. *Licences.* CC BY 4.0 for the lab's labels, data products and ontology; code stays Apache-2.0.
- **What the owner does last.** The owner asked the maintainer to do everything it can and to leave to the end
  only what it cannot: the verification packs (items 1 and 3), the Zenodo login, naming the storage for the
  backup, and the closing signature.

## D-017 Graph conventions for release 0.5.0: namespace, resolved organisations, ADB projects, lending windows, counting. *Adopted 2026-12-16, under D-016 (council resolution D2, D5, D6).*

These are fixed before any Phase 3 question is written, because every gold answer depends on them. Each is
stated in the question text, or in one glossary given identically to every arm; a convention only the gold
query knows would be a hidden advantage for the KG arm.

**Namespace (D6).** Every IRI the lab mints moves from `https://mqcarim.github.io/kg-grounding-lab/` to
`https://w3id.org/kg-grounding-lab/`, in one breaking release (0.5.0). The website stays on GitHub Pages; w3id
redirects to it:

| IRI | Redirects to |
|---|---|
| `…/ont` (terms `…/ont#Term`) | Turtle clients: the published `ont/kgl.ttl` (303); everyone else: the ontology page `ont/` (303) |
| `…/ont/<version>` | that release's `ontology/kgl.ttl`, at the tag, through jsDelivr (served as `text/turtle`; 303) |
| `…/id/…`, `…/vocab/…` | the explorer's description of the resource (302) |
| anything else, and the root | the same path on the website (302) |

The base IRI is one constant in the code (`kglab.namespaces`), so a later move is one line and a rebuild.

*Clarified 2026-12-16, when the redirect was written (marked):* the shapes, `…/shapes` (terms `…/shapes#…`)
and `…/shapes/<version>`, are not on the website, so the last row would answer 404 for them; they redirect to
`ontology/shapes.ttl` through jsDelivr, at `main` or at the release's tag (303). The rules are proposed to w3id
in [perma-id/w3id.org#7558](https://github.com/perma-id/w3id.org/pull/7558). *Note added 2026-12-17 (marked):* the
pull request was merged on 2026-12-17, and the IRIs resolve: `…/ont` to the ontology (303), `…/shapes` to
jsDelivr, `/id/...` and `/vocab/...` to the explorer's description (302), each checked to answer 200.

**Resolved organisations (D2).** Resolver version 2 (D-013), frozen as it is, is applied in `graph:er`:
- every mention that version 2 clusters gets `kgl:resolvedTo` its cluster's organisation, with
  `kgl:matchMethod` and `kgl:matchProbability` from `data/er/pairs.jsonl`: the strongest pair that joins the
  record to another member of its cluster; a record its cluster shares with no other gets method
  `er-unmerged-2` and probability 1;
- a cluster that reaches a registry record resolves to that registry organisation; any other cluster is a new
  `kgl:Organisation`, `id/organisation/er/<record>`, named after its representative record (the member with
  the most mentions, then the lowest record id), so the IRI does not change while that record stays in the
  cluster; its `skos:prefLabel` is the representative's name and every other member's name is a
  `skos:altLabel`;
- the 15 known misses are not patched: a version 3 would need a new holdout (D-013);
- the resolver itself reads only mentions that no exact crosswalk resolves, so applying its clusters does not
  change its input (CI proves `data/er` unchanged).

The arms see `graph:er`; the gold never reads it (D-016 item 1). Gold answer fields hold source identifiers or
literals, never an IRI minted for a cluster.

**ADB projects (D5 ii).** ADB publishes one IATI activity per loan, grant or technical-assistance operation of
a project. Each ADB activity is now `kgl:partOfSourceProject` a `kgl:SourceProject` that carries the ADB project
number as `dcterms:identifier` (557 activities, 388 projects). "ADB projects" counts source projects; a
question across sources counts "records reported by" each source.

**Lending windows (D5 iv).** One rule, at group level:
- "World Bank" means IBRD and IDA together; "AfDB Group" means the African Development Bank and the African
  Development Fund. IFC is not part of "World Bank".
- IBRD and IDA are organisations `org:subOrganizationOf` the World Bank; the African Development Bank and the
  African Development Fund are `org:subOrganizationOf` the African Development Bank Group.
- A mention resolves to a window only by an exact rule that names it (an IATI reference, `44001` or `44002`,
  or a World Bank financing line that names the window); a name merged by the resolver resolves to the group,
  because version 2 is frozen and its registry records do not change. Queries at group level follow
  `org:subOrganizationOf*`. No confirmatory gold answer depends on telling windows apart.

**Amounts (D5 i).** Never converted (R7). A sum is taken within one currency and one measure (the World Bank's
total commitment, or an IATI source's commitment transactions); the question names both. Comparisons across
sources use counts.

**Multi-country records (D5 iii).** A record counts in every country it names ("projects that include Kenya");
a sum of amounts by country uses single-country records only, and the question says so. No regional total is
built by adding country counts. This affects 31 records (30 GCF, 1 EBRD).

**Licences.** The ontology, the lab's labels and its data products are CC BY 4.0; the code stays Apache-2.0.

## D-018 The cross-source project census (D-002): protocol. *Adopted 2026-12-16, under D-016 (council resolution D3). Fixed, committed and pushed before any candidate pair is rated; the candidate count below was measured on a draft before this entry, and no pair had been looked at for a match.*

**Why.** D-002 pre-registered a widening trigger on "confirmed cross-source project matches", but no census was
ever run (data audit, D-016). The count decides whether the scope is widened, so how it is counted is fixed
here, before the count is known.

**What a match is.** Two project records from different sources match when they describe *the same financed
operation*: the same physical investment or programme, financed jointly or in parallel, with overlapping scope
in the same place. These are **not** matches: a follow-on phase or a predecessor; another project in the same
series or umbrella programme; a different component, sub-loan or technical-assistance grant that finances
something else; two projects in the same sector, country and years with no shared operation. A World Bank
additional-financing record matches if it finances the same operation as the other record. The guide
(`docs/PROJECT_MATCH_GUIDE.md`, version 1) states this with examples and is what the raters see.

**The unit.** A World Bank project; an AfDB, EBRD or GCF activity; and an **ADB source project** (D-017: the
activities that share ADB's project number). The frame is the in-scope records of the committed tables:
515 World Bank, 388 ADB projects (557 activities), 158 AfDB, 134 EBRD, 40 GCF, so 1,235 units. Only pairs of
units from different publishers are candidates (the African Development Fund publishes in the AfDB's file and
counts as the AfDB).

**Candidates: three tiers, their union, every pair kept with the tiers that found it** (`kglab census --draw`,
frozen in `data/census/candidates.jsonl`).
1. *Exact references.* An identifier of one record found in the other: a World Bank project number
   (`P` and six digits) in an IATI activity's identifier, `other-identifier`, title, description or document
   link, or an IATI identifier in a World Bank record (identifiers of at least seven characters: GCF's
   five-digit internal numbers would match by chance). Measured before this entry: IATI `other-identifier`
   holds only publisher codes (2,844 of type B1, the publisher's previous identifier, and 350 of type A1, GCF's
   internal number), and no IATI title or description holds a World Bank project number. The tier runs anyway,
   so the code says what was looked for.
2. *Explicit co-financing evidence.* A participating organisation or World Bank financing line of one record
   that names the other record's publisher (by an exact registry reference, or the publisher's registry label
   or alternative label), and the two records share a country and fall in the date window below. Measured
   before this entry: 13 GCF activities name another publisher as implementing entity, and 14 World Bank
   financing lines name another publisher.
3. *Blocked similarity.* The two records share at least one study country, their dates are at most three
   years apart, and their titles share at least one content word: lower-cased letters only, words of three or
   more letters, less a fixed stop list (common function words, and the words *project, programme,
   program, phase, additional, financing, sector, development, support, loan, grant, tranche, facility,
   investment*, their plurals where used, and roman numerals II to IV; the full list is in `design.json`). The date of a World Bank project is its approval date; of an IATI
   activity, its earliest commitment transaction, else its actual start, else its planned start; of an ADB
   source project, the earliest over its activities. A draft of this rule (with start dates only for IATI)
   gave 10,012 pairs in the country and date block and 2,157 with a shared title word; the frozen code's
   counts are recorded in `data/census/design.json`.

   *Clarified 2026-12-16, before the freeze and before any pair was rated:* the stop list and the identifier
   length are stated as the frozen code has them. The frozen draw holds 1,235 units, 9,692 pairs in the block
   and 2,494 candidates: 0 found by exact reference, 448 by co-financing evidence and 2,100 by title (a pair
   can be found by two tiers), plus the 300 audit pairs. They are rated in 19 batches of at most 150, with the
   prompt in `data/census/PROMPT.md`.

**What the title filter misses is measured.** 300 pairs are drawn at random (seed 20261216) from the pairs that
meet the country and date block but share no title word and no evidence of tiers 1 and 2. They are rated with
the candidates, unmarked. A match found there is a real match and counts if confirmed; the number the filter
misses over the whole block is estimated from them with an exact 95% bound and reported beside the count.

**Raters.** Two AI models, each in a fresh session given only the guide and the pairs, blind to the tier, the
draw, every score and the other rater: round 1 Claude Sonnet 5.5 (`claude-sonnet-5-5`), round 2 Claude Opus 5.5
(`claude-opus-5-5`), as in D-012 and D-013. Each pair shows both records' source, title, countries, date and
how it was dated, status, amount with currency and measure, sector names, participating organisations as
named, and up to 600 characters of open-tier description (World Bank abstract or development objective, IATI
description; never local-use document text, DATA_SOURCES.md section 2a). Order and sides are shuffled with
the seed; batches hold at most 150 pairs. Each label is *same*, *different* or *unsure*, with a confidence
from 1 to 5 and one sentence of reason. The prompts, the batch files and each model's snapshot id are
committed with the labels.

**The AI key.** Both *same*: accepted, pending the owner. Both *different*: rejected. Anything else: review.

**The owner confirms** (D-020): every pair accepted or in review, and 30 rejected near misses (the rejected
pairs with the highest title overlap, ties broken by the seed), with decoys. **The census count is the number
of pairs the owner confirms as the same operation.** If the owner does not confirm, the AI-accepted count is
reported as such, and is not the census count.

**What is counted.** Distinct confirmed pairs of units from different publishers (an ADB project once, however
many of its activities). Also reported: the operations they form (connected components), the count by pair of
publishers, and the miss estimate of the title filter. Every candidate pair is written to the graph as a
`kgl:ProjectMatch` (accepted, rejected or review), the method `census-1`, in `graph:er`; for an ADB project,
one match per activity in scope, carrying the project's decision. CQ08 then answers.

**The organisation condition of D-002** ("fewer than 100 true-match organisation pairs") is counted as the pairs
of distinct name records inside one merge group the owner has verified (D-020, pack A). Before the owner
verifies, resolver version 2's within-cluster pairs are reported with its measured precision, and are not used
for the trigger.

**The trigger, reconciled** (a clarification, marked: D-002 says widening "is proposed", DATA_SOURCES.md says the
scope "is widened only if"). The trigger firing means widening is *proposed*. Nothing is widened without the
owner's written decision, recorded as a new entry.

**If it fires.** The same frozen census, code and guide unchanged, runs offline on the widened scope (D-002's
lever: agriculture and irrigation, World Bank major sector AX and DAC 311xx) from the existing raw cache, which
holds every World Bank record of the 13 countries and the publishers' whole IATI files. **Default: do not widen
unless the widened census reaches 40 confirmed matches.** The owner decides in writing either way. If the scope
is not widened, questions across sources are capped at the confirmed matches, and the write-up says the
trigger fired.

**Frozen.** The code, the guide, the stop list, the seed and `candidates.jsonl` are committed and tagged
`census-v1`, and the tag is pushed, before any pair is rated.

**Amended before any valid rating** (2026-12-16, tag `census-v1.2`; marked as an amendment; the tag `census-v1.1` was pushed by mistake on the commit before this amendment and is void). Under the first
prompt, round 1 rated batches 01 to 03 (450 pairs). Two of the three sessions reported that they had read the
records through scripts that cut descriptions to 130-260 characters and had written the reasons for
*different* labels from a template; the third rated 150 pairs in under a minute. Each batch line is about
2,300 characters, longer than a session's file reader shows, which invited the scripts. Those answers are
discarded (`data/census/discarded/`, kept unchanged and used for nothing), and round 2 had written none. The
maintainer read none of the labels; the sessions' one-line reports gave their totals and named three pairs
they called the same, which is all that is known of them. What changed, and only this:
- *How a batch is read.* Each frozen batch is rendered, unchanged in content and order, as sheets of at most
  50 pairs (`data/census/sheets/`, 56 sheets) as indented JSON, one field per line; each session rates one sheet. The draw, the
  batches, the guide and the key are unchanged.
- *The prompt* (version 2, `data/census/PROMPT.md`, version 1 kept beside it) forbids any program, script or
  shell command, requires every field to be read and every reason to be written for its pair, and says the
  answers will be checked by a person.
- *An audit.* After each session the maintainer counts its tool calls by name (not its content); a session
  that ran a program is discarded and its sheet rated again in a fresh session. The audit is recorded in
  `data/census/rounds/<round>/RUN.md`.

**As rated** (2026-12-16; the AI key, pending the owner). Both rounds rated all 2,794 pairs under prompt
version 2, one sheet per session: 112 sessions, every one passing the audit (`rounds/*/RUN.md`; twelve were
stopped by the account's usage limit, six had already written their file and six were resumed in the same
session). The models agree with kappa 0.77. `kglab census --key` writes `labels.jsonl` and `summary.json`:
- *Candidates:* 34 accepted, 24 review, 2,436 rejected. By tier: title 33 / 20 / 2,047, co-financing
  evidence 4 / 6 / 438, exact reference none drawn. By pair of publishers, accepted: ADB and EBRD 19, EBRD and
  World Bank 6, ADB and World Bank 4, AfDB and World Bank 3, ADB and GCF 1, GCF and World Bank 1.
- *Operations:* the 34 accepted pairs join 45 units into 17 operations (twelve of two units, two of three, two
  of four, one of seven).
- *Audit:* none of the 300 random pairs is accepted or in review, so over the 7,198 pairs of the block the
  title filter drops, it misses at most 71.5 matches at 95% (exact one-sided bound).
- *The trigger:* 34 accepted is below 40. The census count is what the owner confirms (D-020: the 34, the 24
  in review and 30 near misses); unless those confirmations reach 40, the trigger fires and widening is
  proposed, for the owner to decide in writing.

## D-019 Recall addendum to D-013: design. *Adopted 2026-12-16, under D-016 (council resolution D4). Post hoc: D-013's verdict stands as written. Fixed, committed and pushed before any pair is labelled.*

**Why.** D-013's headline recall, 0.728, rests on strata where most true matches were seen, but 67,534
never-scored pairs that share a word stand behind 30 labels, so the rule-of-three floor is 0.031 and the 95%
interval is not a valid statement about them. The council chose to narrow the headline now and to measure the
two never-scored strata properly, with AI labels, as a post-hoc addendum.

**The headline now** (README and the ER page): "recall among scored and similar-name pairs 0.855", with the
frame-wide estimate 0.728, the floor 0.031, and "target met on the point estimate; not established at 95%".

**What is labelled** (`data/er/gold-v2-addendum/`; `gold-v2` is never edited):
1. *`unscored-other`*: **3,500 pairs** drawn without replacement from its 67,534, less the 30 pairs D-013 drew.
   The draw is proportional to six sub-strata, so every pair has the same chance and a bound on the whole
   stratum holds: same specific country or not, by Jaccard similarity of version 1's core-name words in
   [0, 0.2), [0.2, 0.4) or [0.4, 1]. Sub-stratum sizes are rounded by largest remainder. Seed 20261216.
2. *`unscored-cannot-link`*: **all 1,113 pairs**, a census. The 30 that D-013 labelled are labelled again
   and compared with their gold-v2 labels.

**The bound this design can reach, stated in advance.** Headline recall is 221.97 / (221.97 + 82.79 + X), where X
is the true matches missed among the never-scored pairs. It falls below 0.60 at X = 65.2. If none of the 3,500
pairs is a match, the exact one-sided 95% bound on X is 67,534 × (1 − 0.05^(1/3,500)) = 57.8 pairs, so recall
would be at least 0.612. With 3,200 pairs the bound would be 63.2 (0.603); with 2,000, 101 (0.547).

**Labels.** As D-013: guide version 2; round 1 Claude Sonnet 5.5, round 2 Claude Opus 5.5, each blind to the
stratum, the sub-stratum, every score and prediction and the other rater; agree gives the label, differ gives
*unsure*. No pair is shown twice: the repeat flag is gone and intra-rater kappa is no longer reported (D-013's
1.0 said little, as it noted). Prompts, seed, batch files and model snapshot ids are committed with the labels.

**Estimates, all marked post hoc.**
- Recall with the two never-scored strata replaced by the addendum's labels, unsure pairs left out, and again
  with them counted as same and as different.
- *Intervals by stratum.* For each stratum and sub-stratum the count of true matches has a Beta posterior
  (Jeffreys, Beta(s + 1/2, n − s + 1/2) on the match rate); 100,000 draws combine them into an interval for
  recall (seed 20261216), and a stratum with no match also gets its exact one-sided 95% bound.
- *Clustered.* A bootstrap that resamples gold entities, not pairs: a pair belongs to the entity of its
  left-hand record's resolver cluster, and the entities are resampled with replacement within each stratum
  (2,000 rounds), because pairs that share a record are not independent.
- If the addendum's estimate is below 0.60, the README says so in the sentence that gives D-013's verdict.

**Frozen.** The draw code, the sample, the seed and this entry are committed and tagged
`er-addendum-v1`, and the tag is pushed, before any label exists.

**As drawn** (recorded with the freeze, before any label). `kglab addendum --draw` (`src/kglab/er/addendum.py`)
reads only the committed outputs of the frozen resolver and the two earlier designs. Of `unscored-other`'s 67,534
pairs, the 30 D-013 drew leave 67,504, in six sub-strata (pairs, then pairs drawn): other country, Jaccard
below 0.2: 49,100, 2,546; other country, 0.2 to 0.4: 11,420, 592; other country, 0.4 or more: 824, 43; same
country, below 0.2: 4,709, 244; same country, 0.2 to 0.4: 1,327, 69; same country, 0.4 or more: 124, 6. Each
sub-stratum is drawn with its own generator (seed `20261216-<sub-stratum>`), so a change in one cannot move
another. With the 1,113 cannot-link pairs that makes 4,613 pairs; the resolver put the two records of one of
them in the same cluster. Labellers see the D-013 labelling rows without the repeat flag, shuffled and sides
swapped by the seed, in 47 sheets of at most 100 pairs (`sheets/`), and are given `PROMPT.md` (version 1):
guide version 2, no program, no code, a look-up on the web allowed as the guide's section 4 says and noted.
Each session is audited as the census's are (D-018): its tool calls counted from its transcript, a session that
ran a program discarded and its sheet labelled again. Answers go to `rounds/round-1/` (Sonnet) and
`rounds/round-2/` (Opus); the first answer file freezes the draw. CI runs `kglab addendum --check`.

**As labelled** (2026-12-16; post hoc, as this entry says; D-013's verdict stands). Both rounds labelled all 4,613
pairs; every one of the 94 sessions passes the audit (`rounds/*/RUN.md`; one round 1 note repeats for two pairs
that differ only in publisher, accepted and noted). The models agree on 4,606 pairs (kappa 0.73); the key
(`labels.jsonl`) has 8 *same*, 4,598 *different* and 7 *unsure*. The 30 cannot-link pairs D-013 labelled get the
same labels again. `kglab addendum --key` writes `evaluation.json`:

- *What was found.* In the 3,500 drawn `unscored-other` pairs, one match, and the resolver had already joined it
  (the IFC pair, its one same-cluster pair). In the 1,113 cannot-link pairs, 7 matches the resolver misses:
  four renamed ministries (Ethiopia's finance ministry twice, Uzbekistan's investment ministry twice), one
  spelling variant (Rwanda's EWSA), one identical name kept apart by a wrong country tag (Tajikistan's customs
  service tagged KGZ through a regional project), and one Bangladeshi list written with a short form.
- *Recall,* unsure pairs left out: **0.729** (true positives 241.3, misses 89.8, weighted); 0.730 with unsure
  counted as different, **0.578 with unsure counted as same**.
- *Intervals.* Clustered bootstrap over entities: 0.604 to 0.885. Jeffreys, `unscored-other` pooled: median
  0.695, 0.577 to 0.800; by sub-stratum: median 0.615, 0.488 to 0.735 (each empty sub-stratum's prior adds about
  N_h/2n_h phantom misses, so this is the more cautious of the two, as the module says).
- *The exact bound.* No *missed* match among the 3,498 decided drawn pairs, so at 95% they hold at most 57.8;
  recall is then at least **0.620**. *Post-hoc interpretation, marked:* the entry states the bound for "none of
  the 3,500 pairs is a match"; one was, but caught, and X is the matches missed, so the bound stands.
- *The verdict, post hoc.* The 0.60 target is met on the point estimate, on the exact bound and on the clustered
  interval; it is not met by the Jeffreys interval by sub-stratum, nor if the 7 pairs the models split on are
  all matches. The estimate is not below 0.60, so D-013's verdict sentence is unchanged (this entry's rule);
  the README gives these numbers beside it. The 7 split pairs are the cheapest open question: the owner's
  verdict on them settles whether recall is 0.73 or 0.58 (D-020 pack).

## D-020 What the owner verifies, and how. *Adopted 2026-12-16, under D-016 (council resolution D1, Asks 3 to 5). Fixed before any pack is built.*

**Why.** Gold answers in Phase 3 may read only links the owner has verified (D-016, item 1). The owner checks
AI proposals; that anchors judgment, so each pack measures attention with decoys, hides what it can, and records
every verdict with its time.

**Packs** (offline HTML tools in `tools/labelling/`, verdicts saved to a local file the owner returns; nothing
is sent anywhere):
- *ER pack A* (about 45 to 60 minutes): the 115 merge groups of resolver version 2 (each shows its names with
  sources, countries and roles), the 15 misses D-013 found, and 10 decoys.
- *ER pack B* (about 45 to 60 minutes): for each anchor organisation (at most 30), every name record that could
  be it (the resolver's cluster, its blocking candidates and the D-013 labelled pairs that involve it), shown
  as one list **without the resolver's cluster ids or scores**. The owner ticks the names that are the anchor.
- *Enrichment pack* (about 30 minutes): the frozen whitelist of D-014 decisions that gold answers cross (the 19
  fallback links included; non-links included, as for energy codes LZ, LP and LC), then a random 40 of the
  rest (seed 20261216), and 10 decoys. The whitelist is listed first, so the owner can go on to all 223.
- *Census pack* (D-018): every accepted and review pair, the 30 near misses, and 10 decoys.

**Decoys.** Items built to be wrong by a rule that needs no judgment, shown as ordinary proposals: in ER, two
registry organisations that are certainly distinct (for example two development banks) presented as one group;
in enrichment, a sector linked to a DAC code of another sector family; in the census, two records of one country that share a title word but are dated more than ten years apart,
presented as a match. The
decoys are drawn with the seed and their positions are shuffled in. The report gives the decoy catch rate per
pack and the rate at which the owner differs from the AI labels.

**Blinding.** Pack B hides cluster ids and scores. Pack A cannot hide that its items are proposals, and says so.
No pack shows the AI raters' confidence or reasons.

**Anchors and whitelist** are chosen by the feasibility census of Stage 3 (each question category reaching its
family and instance counts with disjoint anchors) and frozen in a pushed commit before any pack is built.

**Verdicts** go to `data/gold-links/` with a verification log (date, pack, item count, time taken, decoy catch
rate, disagreement with the AI labels). Gold answers read only this folder; a test proves no arm's dataset
holds it. An item the owner skips stays unverified, and a gold item that would need it is dropped, not guessed.

**Amended 2026-12-16, before any pack is built (marked):** ER pack A also holds the recall addendum's
(D-019) 7 pairs the two models split on and its 7 matches the resolver misses, shown as pairs like the
other items, without the models' labels. The split pairs decide the addendum's recall between 0.73 and 0.58,
so a few minutes of the owner's time buy the largest change in any estimate; the 7 misses are checked as
D-013's 15 are. The report states the addendum's recall again with the owner's verdicts, still post hoc.

**If the owner declines a pack.** As the resolution states: gold uses only items that depend on nothing or on an
exact registry link; ER precision stays "AI-rated, not independently verified"; the feasibility census reports
how much each category shrinks. If only half is possible, pack A comes first.

## D-021 The open deposit of the raw inputs, as built. *Adopted 2026-12-16, under D-016 (item 7; council resolution D7). Two departures from the resolution's text, found while building and marked below.*

**What it is.** `kglab archive --out DIR` writes the deposit: the 39 open source files of
`data/manifests/raw.jsonl` under `raw/`, the public chunk list, a manifest, a README and `SHA256SUMS`;
`--tarball` packs it reproducibly (sorted names, zero times, no owners). The manifest is also committed as
`data/manifests/archive.jsonl`: per file, the SHA-256 the lab was built from and the SHA-256 of the deposited
copy. `kglab fetch --from-archive DIR` checks each deposited file against that committed manifest, never against
the deposit's own copy, and restores the raw cache, which accepts a deposited copy only under its recorded
SHA-256. A test requires the committed manifest to cover every raw file with its recorded bytes.

**Redactions.**
- *IATI activity files (18).* Every `contact-info` element is cut from the bytes, with the line break before
  it: 5,860 elements (staff names, e-mail addresses, telephone numbers, postal addresses). Nothing else changes.
  The cut is checked: the redacted file must parse, hold no `contact-info`, and have lost exactly as many as the
  original held. Every e-mail address in these files sat inside `contact-info`; none is left.
- *World Bank project pages (3 of 13), a departure, marked.* The resolution named only the IATI files. Three
  pages carry staff names in free text (co-task leaders in three development objectives, and a person given as
  one implementing agency); the lab's privacy filter already drops them from the tables (RESEARCH_NOTES F5).
  The deposit applies that same filter to every string of every page: 5 sentences dropped in 3 pages. A page it
  leaves alone is deposited byte for byte.
- *Everything else* (code lists, the IATI dataset index, which holds no e-mail address, the country list): byte
  for byte.

**The proof.** A cache restored from the deposit, normalised, gives `data/normalised` byte for byte (measured
2026-12-16 on all four files). CI repeats it from the release asset.

**The chunk list.** 214,752 rows, one per chunk of the 1,512 local-use World Bank documents: document id, chunk
id, offsets, page and the SHA-256 of the chunk's text; no text, no section heading (DATA_SOURCES §2a, as
amended by D-016). *Departure, marked:* the resolution said a 128-bit hash. The full SHA-256 is kept, because
the per-document digests committed in the document index are computed over it, so the published list can be
checked against git; a shorter hash would make it uncheckable, and a hash of either length lets someone holding
a text confirm it, nothing more. `--from-archive` refuses a list whose digests differ from the index.

**Licences.** Each source file keeps its publisher's licence (CC BY 4.0, ODC-BY 1.0 for EBRD, CC0 1.0 for GCF),
listed per file; the deposit README carries the attribution the sources require. The lab's own additions are
CC BY 4.0 (D-016 item 12).

**Where it goes.** A GitHub release asset at each release from 0.5.1 on, then the Zenodo dataset record and a
Software Heritage save (D-016 item 7). Zenodo needs the owner's login (Ask 6); until then the GitHub asset is
the only copy, which the README states.

## D-022 The feasibility census, the anchors, the D-002 trigger and the pack expiry. *Adopted 2026-12-16 by a council under the owner's delegation; fixed, committed and pushed before any template, anchor or pack exists.*

**Authority.** The owner, on 2026-12-16: "keep going until everything is done.. dont wait for me.. any
questions.. fomr council and cinsult fable", after "i approve all.. just do wat must be done.. carry on going..
only ata the end if theres anything you simply cannot do then ill do it". Four members voted (methodology and
delivery: Fable 5.2; KGQA engineering: Opus 5.5; reviewer: Sonnet 5.5); the chair (Fable 5.2) ruled. All are
Claude-family models. The papers, unedited, are in
[docs/reviews/2026-12-16-phase3-feasibility/](reviews/2026-12-16-phase3-feasibility/); the resolution's text
governs where this summary is shorter. (The resolution calls this record D-021; that number went to the open
deposit first.)

**The rulings, in short.**
1. *The tool.* `kglab feasibility` runs over a frozen pool of templates (`eval/templates/`), each with gold
   SPARQL and a second implementation in Python over the tables, which must agree. Families are defined by a
   computed signature; an instance counts only if its names are unambiguous, its answer is non-empty, within
   the cap, untied and not the whole population. Scenarios S0 (nothing verified) to S4 (every pack). Outputs
   in `data/feasibility/v1/`, checked in CI by `--check`. The tool writes counts and ids, never answers.
2. *The gold dataset* excludes `graph:er`, `graph:enrich` and `graph:inferred`: the role shortcuts in
   `graph:inferred` are built from the resolver's `resolvedTo` links, so gold that used them would read the
   resolver. A gold-only inferred graph and link layers replace them; a test fails if gold can reach any of the
   three. Dependency tags are derived, never typed: `none`, `registry-exact`, `er-verified`,
   `enrich-verified` and a fifth, `census-verified`.
3. *The split.* Dev is three whole study countries, one per region; test is the other ten. The qualifying
   combinations (15% to 25% of records wholly inside; at most 4 of the 17 AI-accepted census operations; a
   multi-source cluster in each country) are ordered by the SHA-256 of `20261216|dev-countries|XX-YY-ZZ` and the
   smallest is taken, with no redraw. The rule on census operations was written after the members saw that
   Uzbekistan holds 10 of them; it is disclosed. Entities follow their country; an entity that spans both sides
   anchors test only. Concepts alone in a slot split by hash. Families go to dev or test by the seed. Every draw
   orders by SHA-256 of `20261216|<purpose>|<id>`, so it survives a change of language or library.
4. *Pack B:* 30 anchor organisations (24 test, 6 dev), a seeded, stratified draw (several-record and
   single-record clusters), capped at 600 candidate rows. *The enrichment whitelist:* every D-014 decision any
   instance crosses, dev and test, non-links included, as a computed closure; all 62 sector decisions once a
   cross-taxonomy template survives; hard cap 110.
5. *The D-002 trigger,* following D-018 as written (not a departure):

   | Case | Outcome |
   |---|---|
   | 40 or more project pairs confirmed, and 100 or more organisation pairs verified in pack A | The trigger does not fire; the scope stays |
   | Fewer than 40 confirmed | The trigger fires; the scope is not widened |
   | The census pack not returned by its expiry | 0 confirmed; the trigger fires; not widened; no cross-source stratum |
   | Pack A not returned, or fewer than 100 organisation pairs verified | The trigger fires on D-002's organisation condition; not widened |

   In every case cross-source project questions are a flagged descriptive stratum outside C1 to C5, and no gold
   reads an unconfirmed match. When the trigger fires, the frozen census runs on the widened scope offline,
   after the packs, and gates nothing. Widening happens only on the owner's written yes.
6. *A category that falls short* follows a fixed ladder: reserve instances, then reserve templates tagged `none`
   or `registry-exact`; at two thirds of the planned questions, run at the reachable number with power
   recomputed; below 8 test families or two thirds, the category's confirmatory test is "not assessed" and Holm
   runs over the tests `prereg-v1` registers. Never merge, lower the floor, pad or redesign. (d) is reported as
   d1 (within a source) and d2 (cross-taxonomy); C3 needs at least 3 families on each side. (b) includes shapes
   that need no resolved organisation.
7. *What proceeds without verdicts:* the tool, the templates, both gold implementations, the freeze, the packs,
   questions tagged `none` or `registry-exact`, the arm datasets and scoring code. *What waits:* `gold-links`,
   gold for tagged instances, the `ProjectMatch` rebuild, the sealed test file, `prereg-v1`. The SPARQL floor is
   measured once, on the final dev set. No arm runs on a test-country item before `prereg-v1`.

**Amended by D-031 (marked, 2026-12-22, post hoc):** the expiry is set to 2026-12-22 on the council's reading
of the owner's message, and a written word from the owner before the `prereg-v1` tag restores 2027-01-18. The owner
confirmed the closure in writing the same day, which closes that window (D-032).

**D-020 amended (marked).** The packs are tagged `packs-v1` and delivered with a dated note: a reminder at day
21; a pack not returned by day 30 counts as declined, unless the owner sets another date in writing first. On
or after day 30 a "scenario in force" commit records what came back; from it the ladder and the trigger table
apply mechanically. A verdict that arrives later goes into a marked post-hoc `gold-links` version 2, for
descriptive tables only. If no ER or enrichment pack is returned, no table uses the word "verified". Sitting
order: pack A (the 14 addendum pairs first), the enrichment whitelist, pack B, the census pack, the random 40.

**Amended by D-024 (marked, 2026-12-16, before any template):** the signature's classes (F1), pack A in place
of pack B for registry organisations' clusters (F1), (e)'s signature and its source flag (F1, F5), (f)'s
full-graph check (F7.13), and an erratum to F2's strata counts (58 and 89, not 93 and 55).

**Amended by D-026 (marked, 2026-12-17, before any template was counted):** F1, a loader refusal of templates
whose answer rests on the absence of a census match (R2), and a procedure for authoring and counting the pool
(G6); F2, the reserve is capped with the drawn set at 8 a family (R3).

**Amended by D-027 (marked, 2026-12-17, before the pool-complete marker):** step 2, the gold dataset drops
every DAC concept no record is classified under (B4); step 6 and F5, (d)'s part and side are computed by the
loader and C3 is assessed only with 3 d1 test families on each side (B3); step 6, (f) is below the floor of 8
test families by construction, logged before any split, and H-S2 is not assessed; "one full-graph instance per
competency question" reads "per competency question a template carries (14 of 17)" (A3).

**What still needs the owner's own word.** (1) Sitting the packs (default at day 30: declined). (2) One line at
the closing signature: "trigger rule ratified" or "widen" (default: the rule stands as "not ratified by the
owner"; never widened). (3) Optionally, another expiry date. *(Added 2026-12-17 by D-027, A2.4 and A1:)* (4)
The (f) audit: 30 items read in full, about 1.5 hours (default by the pack's expiry: "not audited by the
owner", H-S2 not assessed). (5) The 20 (e) checks, each with the no-value question.

## D-023 The dev countries, as drawn: Rwanda, Pakistan and Kazakhstan. *Drawn 2026-12-16 by `kglab feasibility` under D-022 (resolution F2), before any template exists. No redraw.*

**The draw.** `kglab feasibility --write` applied F2's three rules to the 80 combinations of one study country per
region and took the qualifying combination with the smallest SHA-256 of `20261216|dev-countries|XX-YY-ZZ`. The
output, with every combination's counts and digest and the SHA-256 of each input file, is
[`data/feasibility/v1/countries.json`](../data/feasibility/v1/countries.json); CI and the tests recompute it.

- **Dev:** Rwanda, Pakistan, Kazakhstan (`RW-PK-KZ`, digest `0b037c9b…`). 299 of the 1,404 records (21.3%) lie
  wholly inside them; 3 of the 17 AI-accepted census operations touch them (one each); their single-country
  multi-source resolver clusters number 4, 2 and 3.
- **Test:** Bangladesh, Ethiopia, Kenya, Kyrgyzstan, Nepal, Sri Lanka, Tajikistan, Tanzania, Uganda, Uzbekistan.

**Against the chair's counts.** The tool reproduces every figure the resolution gives: records by country,
1,379 records naming one study country, 236 records inside Rwanda, Nepal and Kazakhstan and 243 inside Rwanda,
Sri Lanka and Kazakhstan, shares from 16.8% to 29.1%, 17 operations with 10 in Uzbekistan, 54 single-country
multi-source clusters, and **45 qualifying combinations**. One breakdown differs: the resolution says rule 2
removes exactly the 20 combinations with Uzbekistan and rule 1 removes 15 more. Rule 2 also removes
Tanzania, Pakistan and Tajikistan (5 operations touch it: Tanzania's 2, Pakistan's 1, Tajikistan's 1 and the one
naming Ethiopia, Kyrgyzstan and Tajikistan), so rule 2 removes 21 and rule 1 removes 14 more. The total and the
draw are unaffected; this is reported, not adjusted, as F2 requires.

**Disclosed again.** Rule 2 was written after the council saw that Uzbekistan holds 10 of the 17 operations;
its effect is to keep the cross-source stratum in test. The digest was computed only after the rules and the
tool were fixed; the chair had not computed it.

## D-024 The feasibility tool's open questions: signature classes, pack B's frame, unmerged and registry organisations, (e) and (f). *Adopted 2026-12-16 by a council under the owner's delegation. It amends D-022 (marked there) and was pushed before any template, anchor or pack exists.*

**Authority and papers.** The owner's delegation recorded in D-022 covers this entry. Fable 5.2 reviewed the
tool's first design. The review's findings that implement a ruling as written were adopted, and the six
questions the resolution left open went to two members (methodology: Opus 5.5; reviewer: Sonnet 5.5). Fable
5.2 chaired. All are Claude-family models, so their agreement is not independent evidence. The papers are
unedited in [docs/reviews/2026-12-16-feasibility-tool/](reviews/2026-12-16-feasibility-tool/), and the
resolution's text governs. The tool's design is [docs/FEASIBILITY.md](FEASIBILITY.md).

**The chair's counts.**
- The resolver has 688 clusters, 115 of them with several records.
- 573 single-record clusters carry 1,043 mentions.
- 6 clusters hold a registry organisation. All 6 have several records, and their 18 non-registry mentions are
  all co-financiers.

**The rulings.**
1. *Signature classes (Q1), an amendment to F1.*
   - `class:role` stands for the five role shortcuts and for the participation body they are built from
     (`hasParticipation`, `participationRole` with a role constant, `orgMention`, `resolvedTo`).
   - `class:date` stands for the six date shortcuts and the milestone body.
   - A body that is not complete keeps its predicates, with its constant written `const:role` or
     `const:milestone`.
   - Sector, theme, `correspondsTo`, `hasClassification` and `classifiedAs` stay apart, because they come from
     separate rules and C3 counts their sides.
   - A sequence path equals its expanded triples. ORDER BY with LIMIT 1 equals MAX or MIN in the same
     direction.
   - The reviewer dissented: they would also collapse the classification shortcuts.
   - Implemented in `kglab.feasibility.signature`. A test holds the map equal to `kgl:shortcutProperty` in
     `ontology/vocab/schemes.ttl`, so changing either is a decision.
2. *Pack B's frame (Q2): a reading, with an erratum.*
   - A record is the resolver's name record. The frame is 147 clusters: 58 with several records and 89 with
     one.
   - F2's "93 and 55" was the chair's miscount. The draw stays 17 and 13.
   - The table reports 17 of 30 against 58 of 147 and gives results per stratum. Nothing is adjusted.
3. *Unmerged organisations (Q3): a reading.*
   - A single answer that is an unmerged organisation is the name the record prints, read through
     `orgMention` and `mentionName`, and tagged `none`. The frame does not claim identity ("named on the
     record as").
   - A query that uses `resolvedTo` or a role shortcut is never tagged `none`.
   - Any aggregate over an unmerged organisation slot needs pack B.
   - *Amended by D-026 (2026-12-17): every resolver lookup that lands on an unmerged organisation needs that
     organisation's anchor, whatever the answer type, so "unmerged members need nothing" no longer holds;
     and an instance whose anchor was not drawn or was cut is discarded before the deal, not dealt as
     unavailable.*
   - The table reports both the instances answered with an unmerged name and the slot instances lost.
4. *Registry organisations in clusters (Q4), an amendment to F1.*
   - An instance whose lookups, within its country and role scope, touch a non-registry record of a registry
     organisation's cluster is tagged `registry-exact` and `er-verified`, and needs that pack A group.
   - Every other instance stays `registry-exact`.
   - The tool derives this from the lookups, never from a typed country list.
   - The table says that pack A verifies the merge, not that no mention was missed.
   - The reviewer dissented, preferring the exact layer only.
5. *Other aggregates (Q5): a reading.* A sum, superlative, set or count over an organisation slot needs pack B.
6. *(e) and (f) (Q6), an amendment to F1, F5 and F7.13.*
   - **(e):**
     - The signature of an (e) template is its category, document type, frame kind and slot types.
     - The frame kinds are a fixed list, committed in `design.json` before any (e) anchor is counted.
       *Amended by D-025 (2026-12-17): the list is 25 pairs over 14 kinds, by stratum, with a per-document
       section check, a no-value rule and a slice check; the census consulted on the way is a disclosed
       deviation from this ruling's spirit.*
     - Its status is "anchors eligible, gold pending". It is never "reached", never counts as margin, and shows
       as "not evidenced" for C4 and C5.
     - It is flagged "source-dominated (by construction)", not exempted. The reviewer dissented: they would
       exempt it.
   - **(f):**
     - The absence kind is part of the signature.
     - A query must give nothing on the bare gold dataset, on the S4 stand-ins, and on the full build graph.
       The full graph is read through a separate path that writes only a flag.
     - "Absent from the lab's corpus" is one kind, never split by source.
     - "Document check pending" counts toward nothing.
     - (f) is reported by absence kind, with answerable twins.

*Amended by D-027 (marked, 2026-12-17): (f) has two kinds, `absent-from-corpus` and `false-premise`; an (f)
anchor with a local document is "document check pending"; the rest pass a committed pattern check; each (f)
template names an answerable twin with the same gold query, slots and frame. An (e) document prints its id
with its project and date.*

**What this changes in D-022.** F1's "sorted predicates", its pack B requirement for registry organisations,
and its signature for (e). F2's strata counts (an erratum). F5's exemption for (e), which is now a flag. F7.13's
inverted check, which gains the full-graph run.

## D-025 (e)'s frame kinds. *Adopted 2026-12-17 by a council under the owner's delegation. It amends D-024 Q6 (marked there). `data/feasibility/v1/design.json` was committed before the tool counted any (e) anchor; a census of section headings over the whole corpus was consulted first and is disclosed below.*

**Papers.** The evidence, both votes, the maintainer's checks after the votes and the chair's ruling are
unedited in [docs/reviews/2026-12-16-feasibility-tool/](reviews/2026-12-16-feasibility-tool/) (the files whose
names start with `frame-kinds` or `vote-frame-kinds`). Members: methodology (Opus 5.5) and sceptical reviewer
(Sonnet 5.5); chair: Fable 5.2. All are Claude-family models, so their agreement is not independent evidence.
The ruling's text governs.

**What was decided.**
1. *The list.* 25 pairs over 14 kinds, by document type and stratum, in `kglab.feasibility.frame_kinds` and
   `design.json`. Strata come from committed fields only: `doc_type` and `date` from the documents index, and
   the project's `instrument_code` (investment: IPF, SIL, TAL, APL, LIL, FIL, ERL; development policy: DPL,
   PRC, SAL; P4R and no code are in no stratum). A pair is in when the World Bank's guidelines or its
   published documents name the section for that type and instrument; no share and no minimum count decides
   one. Development-policy ICRs and reviews are out, because both guideline texts cover investment operations
   only; so is P4R, and PID safeguards before the ESF (1 October 2018).
2. *Two kinds removed.* Components (PID, PAD) and policy actions (program documents), because the open text
   slice holds them: 291 of the 362 World Bank abstracts describe components. PC2 stays true.
3. *Per-document eligibility.* A (document, kind) anchor is a candidate only if the heading rule finds the
   kind's section. The gold-writer must then find the section's body and confirm it bears on the question; if
   not, the anchor is logged "section not found" and replaced by the next in draw order. An instance whose
   gold facts are all stated in the project's slice text is logged "slice-answerable" and replaced the same
   way.
4. *The no-value rule.* No (e) question or gold fact may be a rating, grade or category, the environmental and
   social classification, or a value the graph holds for the project (an organisation in a role, a date, an
   amount, a sector or theme, the development objective).
5. *The census.* `scripts/frame_kind_census.py` counted, over all 1,512 local documents and both splits, the
   documents with each kind's section. It decided no pair. The patterns were tuned while the shares were on
   screen, and the chair saw the shares. Its first version's output is `frame-kinds-census.json`, as
   consulted; the census on the final strata is `frame-kinds-check.json`, a check only. No per-split or
   per-country count was computed.

**The precision audit** (the ruling's step 3), drawn by hash and committed before any item was read
(`frame-kinds-audit-draw.json`; counts in `frame-kinds-audit.json`, verdicts only). Two Opus 5.5 readers
judged each item against the kind's definition; the maintainer checked four.
- All 125 matched items (5 per pair) were the kind's section somewhere among their hits. Many single hits are
  a contents-list entry, a ratings-table row or an annex, so the gold-writer picks the hit that opens the
  body.
- Bare patterns: "Implementation" in PIDs 8 of 10 (one heading with no body, one naming only the implementing
  ministry); "Sustainability" in ICRs 5 of 6 (one ratings row); "rationale" in project papers 2 of 5. The rule
  removes a pattern that fails more than 1 in 5, once: `rationale\b` is removed; "Implementation", at exactly
  1 in 5, stays.
- Recall: of 30 misses, 20 have the section under a heading the rule does not read (no space after a number,
  split or garbled lines, reworded headings) and 10 do not have it (four are truncated data sheets). Misses
  only shrink the frame; they are not tuned away, and every (e) claim is worded as over "documents with a
  detectable section of the kind".
- One document typed as a PID is an interim financial report. It stays as indexed.

**Counts.** By the committed fields there are 48 investment PIDs dated from 1 October 2018; the ruling's table
says 46, which was not reproduced. Nothing sits near the date. The other counts match the ruling's.

**What this changes.** D-024 Q6's list (marked there). EVAL_DESIGN section 2 states (e)'s scope and PC2 names
the removed kinds, the no-value rule and the slice check; FEASIBILITY sections 3 and 8 follow. `kglab
feasibility --check`, which CI runs, fails if `design.json` changes: its hashes cover the patterns, the
heading rule, the stratum function and both input files, so any later edit is a logged deviation.

*Amended by D-027 (marked, 2026-12-17):* a replacement is the next instance of the same family's queue, inside
the cap of 8; the heading rule's results reach CI through `data/feasibility/v1/headings.json` (ids, hashes and
kind names, no text).

## D-026 The feasibility tool's readings. *Adopted 2026-12-17 by a council under the owner's delegation. It amends D-022 F1 and F2 and D-024 Q3 (marked there). Ruled before any template was counted: eight draft (a) templates existed, none run through the census; the authoring runner of the interim discipline in the papers' `checks.md` had printed their pass counts and failed checks only.*

**Papers.** The dossier, both votes, the maintainer's checks and the chair's ruling are unedited in
[docs/reviews/2026-12-17-tool-readings/](reviews/2026-12-17-tool-readings/). Members: methodology (Opus 5.5) and
sceptical reviewer (Sonnet 5.5); chair: Fable 5.2. All are Claude-family models, as is the maintainer, so their
agreement is not independent evidence. The ruling's text governs; this entry summarises it.

**Why.** Building the tool (D-022 step 3) needed eleven readings and one tie-break the decisions did not settle
(R1 to R11, W). They went to a council before the pool is written, with the gaps the members found.

**Amendments** (marked in the entries they change):
1. *R2, to D-022 F1 and F7.13.* The loader refuses a template whose answer is `absent` and whose gold query
   names `kgl:correspondsTo` or `kgl:matchedProject`, or that names either inside NOT EXISTS, MINUS or
   OPTIONAL: "record X corresponds to nothing" rests on the 2,736 pairs the AI rejected, which no item verifies.
2. *R3, to D-022 F2.* The cap of 8 a family holds over its drawn and reserve instances together; the rest are
   listed "beyond the cap" and never offered.
3. *R8, to D-024 Q3.* An instance that needs an anchor outside the drawn and uncut anchors is discarded before
   the deal. The table prints the discards by kind and a sensitivity block: each category's ladder had they
   been dealt and left unavailable.
4. *G-org, to D-024 Q3.* Every resolver lookup that lands on an unmerged organisation needs its anchor, whatever
   the answer type. The route tagged `none` is the printed name (`mentionName`), whose frame says "named on the
   record as".
5. *G6, to D-022 F1 and plan steps 4 and 5: authoring and counting.* Until a pushed "pool complete" commit that
   lists every template id and file hash, the maintainer uses only a committed authoring runner, which prints
   loader errors, signatures and families per category, per template the bindings that pass every check but
   the split and the others by first failed check, the set of tags, and whether one binding passes every
   check. No split, draw, whitelist, scenario, ladder or pack figure is computed or read for the real pool.
   After that commit every census run is committed with its table; only drops and logged defect fixes are
   allowed; nothing is added before `feasibility-v1`; a change to this ruling goes back to a council.

**Readings** (the tool follows them; FEASIBILITY.md states them):
- *R1.* A resolver lookup that lands on an unmerged organisation needs its anchor (with G-org, for every answer
  type); the table reports the instances that need an anchor for an organisation that fills no slot.
- *R2, part 2.* `Links.matches` logs every census-pack pair that touches the record (accepted, review, near
  miss), as a D-014 non-link is logged; the census pack's items are all the pairs it shows.
- *R4.* The static guard applies to non-empty answers; only (f) is exempt, every accessor logs a miss.
- *R5.* One surface universe for projects and ADB activities; a record naming a dev and a test country is test
  only, beside a test country.
- *R6.* A test family counts toward the floor of 8 and the status when it is a family of non-reserve templates
  holding an instance in the selected test set after the fill; both counts are printed. A reserve family fills
  only if the union of its placed instances' tags is within `none` and `registry-exact`.
- *R7.* The test split alone decides the step; dev under 2 families or under its planned count reads
  "<step>, dev short".
- *R9.* A binding of one family is one instance; the template with the smallest SHA-256 of
  `20261216|duplicate|<family>|<slot values>|<template id>` keeps it, chosen after the anchor discard.
- *R10.* A template crosses when its gold query reads `skos:closeMatch` or `skos:broadMatch`; a template dropped
  at the whitelist cap keeps its places, shown as "dropped at the whitelist cap".
- *R11.* The lane is the country slot, else the first study country of the slot entities' records; a category
  is source-dominated when one publisher is among the publishers of more than 60% of its test instances; the
  full-graph flag is set only when the full graph gives the gold answer.
- *W.* Above 110, theme-crossing templates go by highest family digest, and within a family by highest SHA-256
  of `20261216|template|<template id>`; the census fails if the closure is still above 110.
- *G-F4.* Templates that name `kgl:correspondsTo` or `kgl:matchedProject` form category `x`, outside every
  ladder and confirmatory test, reported in a block of their own.
- *Other gaps.* `disjoint` is computed; placed instances with NOT EXISTS, MINUS or OPTIONAL are rerun under
  every preset scenario; inputs the table cannot yet fill print "not computed".

**Not ruled.** (e)'s path through the census, (f)'s document check and answerable twins, and CQ05 and CQ06,
which need chunk text or `GRAPH`. Each gets its own dossier, or a logged decision to leave it out, before the
pool-complete commit. *Ruled by D-027 (marked, 2026-12-17), which also adds the failed checks `heading`,
`local-document`, `document` and `study-country` to G6's fields and sets what `POOL.json` hashes.*

**Dissents.** The reviewer on R6 part 1; methodology on the R9 and W tie-breaks (id order), the full-graph flag,
G-org and a descriptive absence template under R2.

## D-027 What the pool needs before its pool-complete commit. *Adopted 2026-12-17 by a council under the owner's delegation. It amends D-022, D-024, D-025 and D-026 (marked there). Ruled before the pool-complete marker: 95 templates existed, every one done in the authoring runner; no split, draw, ladder or status of the pool had been computed.*

**Papers.** The dossier, both votes, the maintainer's checks and the chair's ruling are unedited in
[docs/reviews/2026-12-17-pool-rulings/](reviews/2026-12-17-pool-rulings/). Members: research methodology (Opus
5.5) and sceptical reviewer (Sonnet 5.5); chair: Fable 5.2. All are Claude-family models, so their agreement is
not independent evidence; the one human check the ruling adds is the owner's audit of (f).

**The rulings, in short** (the resolution's numbering):
- *(f) is short by construction.* Both members found it, and the dossier missed it: five (f) families (after
  A2.5) give 2 dev and at most 3 test families, at most 24 test questions, under the floor of 8. No (f)
  template or family is added; `--complete-pool` has no family-count gate; the ladder runs as written and (f)'s
  status is "short"; H-S2 is "not assessed" in `prereg-v1`. (f) is reported per arm and per family with Wilson
  intervals, its hallucination rate in a row of its own, never pooled. Methodology's dissent (add families to
  10 or more) is overruled: choosing more absences with pass counts in view is the padding D-022 forbids.
- *A1 (e):* one file for each of `design.json`'s 25 pairs, no `gold` or `python`, `answer = "narrative"`; the
  document prints its id, project and date (surface `reference`); checks `surface`, `heading`, `split`; a test
  holds every template's candidates equal to `frame_kinds.kinds_for`; a document of several projects is one
  candidate, only if every project's stratum lists the kind; the heading results reach CI through
  `headings.json`; a template with no eligible anchor is dropped, listed in `eval/templates/e/dropped.json`; a
  replacement comes from the same family's queue, inside the cap of 8, and is logged as it is made.
- *A2 (f):* two checks after `guard`: `local-document` (an anchor with a local document is "document check
  pending") and `document` (committed patterns over the anchor's open text and any chunk naming its id; a hit
  fails). Patterns start from `scripts/pool_document_counts.py`'s, committed in
  `eval/templates/f/patterns-first.json`, may only grow, and freeze at the marker; local hits reach CI through
  `document-check.json`. The owner's 30: drawn by digest from the drawn (f) instances of both splits; a full
  read; "unsure" counts as "stated"; a stated item leaves (f); more than 3 of 30 heads every (f) table "the
  document check failed its audit"; not returned, (f) is "not audited". `f-wb-accountable` fails the
  fair-reader test and goes; each (f) file records `neighbour` and `neighbour_reason`. An answerable twin has
  the (f) template's gold query, slots and frame; three (a) templates are added for the twins (an actual start,
  in `a-project-date`; a disbursed amount; a DAC code). No (f) frame names the lab or its corpus.
- *A3:* CQ05, CQ06 and CQ12 are left out of the pool, logged; they stay as fixture tests. (d) is "taxonomy and
  code lists", not "definitional".
- *B1:* ratified; a country outside the study fails a check of its own, `study-country`, before `split`.
- *B2:* ratified; the document templates of (a), (b) and all of (e) are single-publisher, disclosed.
- *B3:* (d)'s part is computed (d2 when the gold query reads `skos:closeMatch` or `skos:broadMatch`); a d1
  side is computed from its concept slots, scheme constants and `kgl:hasTheme`; a d2 side is `cross`; C3 is
  assessed only with at least 3 d1 test families on each side.
- *B4:* before the marker, the gold dataset drops every DAC concept no record is classified under (and a
  category kept only for one), and the enrichment stand-in adds them with their D-014 decision as the item. The
  reviewer's preference, a recorded limit, is overruled.
- *B5:* the kinds are `false-premise` (the candidates query holds the contradiction: today
  `f-active-actual-end`) and `absent-from-corpus` (every other); `not-published` goes, and
  `f-iati-board-approval` joins the World Bank date templates' family. Both earlier kinds were set by the
  maintainer without a council.
- *B6 and its conditions:* every template file a commit or the dossier's working tree held that the pool no
  longer holds, each dropped after the authoring runner had printed its line:
  - `f-gcf-dac` (working tree): check 2 rejected every binding (GCF reports DAC codes); it had no passing
    binding.
  - `f-wb-marker` (working tree): in its first form, with a marker slot, no binding passed the split (done
    "no"); it was rewritten with a constant marker before being dropped under the fair-reader test (the
    World Bank's mitigation theme closely matches the marker). A rewrite after a "done no" is what A1.5 now
    forbids; it is disclosed here.
  - `d-country-dac-wb-count` (working tree): padding, the count of the set `d-country-dac-wb-projects` lists.
  - `f-wb-accountable` (committed in `6409765`): the fair-reader test (A2.5).
  No committed template file was deleted before this ruling (`git log --diff-filter=D` over `eval/templates`).
- *B7:* the resolver-cluster side defect is noted; every "done" is read from the final authoring run.

**What the ruling asks the log to say** *(written out 2026-12-17, before the marker, after the method audit
found them missing):*
- *A2.5:* `f-iati-board-approval` is wider than CQ11's fixture: it asks the board approval date of every record
  its candidates query binds, where the fixture asks it of one GCF record. ONTOLOGY's CQ11 row says so and gives
  the kind as `absent-from-corpus`.
- *B6, condition 2:* one template was dropped for having few passing bindings: `f-gcf-dac`, with none (check 2
  rejected every binding). `f-wb-marker`'s first form had no binding pass the split ("done no"); it was dropped
  in its second form under the fair-reader test, not for its count. No other was.
- *B4.3:* the gold dataset drops 55 DAC concepts: 42 purpose codes and 13 categories that no record uses (330
  quads; commit be37726).

**M3, a departure from G6's letter.** The counts in the dossier and checks.md are counts by document type and
by publisher over the whole corpus, made outside the authoring runner while the pool was written; none is a
count of a template, binding, instance or split. They break the letter of G6 ("any count by ... source"); the
council records the departure, as D-025 recorded its heading census, and finds no harm to the split, the ladder
or any arm. checks.md item 11's counts were made after the votes. `scripts/pool_document_counts.py` is
committed as run, its output in the papers. From this ruling to the marker nothing is counted over the corpus or
the pool outside the authoring runner and the two local commands of A1.4 and A2.3.

**Before the marker** (M1, M2): `POOL.json` also hashes `headings.json`, `document-check.json`, the document
index, `gold-dataset.json`, `design.json` and every file of `src/kglab/feasibility/` and
`src/kglab/gold_dataset.py`; `--complete-pool` refuses unless every template is done with no `agree` or `guard`
failure, (e) has a file or a listed drop for each pair, both results files agree with the index, B4's test
passes, and every (f) file has its patterns, twin and neighbour. Each rule has a test and a mutant.

**Implementation, after two audits of the build and two rounds of re-audits (2026-12-17, before the marker).**
An independent audit of the method and one of the engineering, each by a model that had not built it, found
gaps the ruling's letter left open; each was then run twice more on the fixed build, and a fourth audit
checked the third round's fixes. The maintainer closed them
as follows. None changes a threshold or a criterion (the stale rule changes which items the audit counts, as
the ruling reads "stale"), and none was informed by any count of the pool. One changes
which bindings pass: the (f) patterns, widened as A2.2 allows before the marker; only the authoring run's
per-template lines were seen.
- *A2.2, the (f) patterns:* widened three times to the plain wordings of each field, first after the method
  audit, then to the fields' bare stems after its re-audit, then after the third audit to the stems'
  inflections (begins, beginning), a risk rating (risk, rated, Cat. B, Category 1), closure and expiry, and
  the words of a date range (`since`, `period`, `duration`, "from ... to", a range of years) and, after a
  fourth audit, a bare "rating", which are nearer paraphrase and were taken in
  because a wide pattern costs only anchors (A2.2) and principle 2 takes the stricter side; each list keeps its first list, the sentences that test
  them were written for the purpose (never read from the corpus), and the reasons are in the commit messages.
- *A2.4, a stated item:* setting it aside before the deal let R9's sibling (another template of the family with
  the same slot values) return the same question, and let the fill reach past the family's cap. The census now
  keeps a stated item dealt and gives it, and each R9 sibling, the item `audit:stated`, which no scenario holds;
  the ladder's usual category fill takes its place, and its row in `instances.jsonl` says `stated_in_audit`.
  The ruling's "the usual fill applies" is kept.
- *A2.4, the audit's status:* scored only once every item expected has its verdict; before then "audit
  incomplete: k of n answered", unless the items stated already pass a tenth of those expected, when it reads
  "the document check failed its audit" at once. A pack item whose template a logged change drops is "stale"
  and listed; its verdict, if it had one, still counts, and one never answered leaves the count. An item whose
  question cannot be printed is not asked and counts stale. A failed audit heads `TABLE.md` and labels (f) in every
  table. The draw refuses unless a fresh census gives the committed `instances.jsonl`.
- *A1.6, (e) replacements:* computed by the census, not counted. A line rejects only an anchor the ladder
  selects, with the lines before it applied: a drawn anchor (its family's next reserve instance is drawn in
  its place), or a reserve one the ladder's fill took (the fill moves on; it may take two of one family). Any
  other is refused, so no order is skipped. A family left with fewer drawn
  than it was dealt is thin.
- *A1.1, the `reference` surface:* it prints the document id with its project ids and its date; check 1 still
  reads the id.
- *M1:* the marker also hashes `chunks.py`, `documents.py`, the (e) drop list and the first (f) patterns, by
  fixed paths; it refuses a file holding a carriage return, as the census refuses one in the hand-written
  replacement file, the pack and the verdicts; every log line is checked (one frozen file, or a template of
  the marker by a drop or a defect fix; a hash or null; a DECISIONS entry that exists), a dropped template
  never returns, a null line takes away only a hashed file, and `kglab feasibility --log-change` writes it.
  A template id begins with its category, so a logged drop says what left, and the tests pinned to the pool
  excuse exactly the logged drops.
- *M2:* `--complete-pool` writes the marker once (it refuses if the marker or its log exists) and reruns the
  two local checks before the authoring run.
- *G6, after the marker:* the steps, in order, with the first counted census's protocol and what happens if it
  fails (the marker stays), are in FEASIBILITY.md section 1. The marker commit is pushed to a tag of its own
  before the first census runs, so no count is made for an unpushed pool; every census that writes is
  committed before a fix; a rescan that changes candidates, and a formatter's rewrite of a frozen module, are
  not defect fixes; a twin's drop leaves its (f) template with `answerable = "none"` (A2.7); a fix to the
  tool that moves a count is recorded here with the tables before and after.
The four reports are committed in [reviews/2026-12-17-build-audits/](reviews/2026-12-17-build-audits/), with
what was done about each finding; FEASIBILITY.md sections 1, 3 and 7 state the rules.

**Dissents that remain.** Methodology: (f) should reach the floor by added families; documented anchors should
stay under the pattern check; an interval on the twin difference. The reviewer: `f-wb-disbursement` and
`f-wb-actual-start` should go; B4 should be a recorded limit; frames should name the lab's corpus; d2 should
carry a computed side. The chair's own doubt on `f-wb-dac` (the crosswalk gives a code of the same type).

## D-028 The verification packs, as built. *Adopted 2026-12-18 by a council under the owner's delegation, after `feasibility-v1` and before any pack was tagged or any verdict existed. It implements D-020 as amended by D-022, D-024 and D-027; two of D-020's decoy rules are narrowed (marked), nothing departs from it, and the owner-time estimate is corrected.*

**Papers.** The design draft went to a chair (Fable 5.2) and a reviewer (Sonnet 5.5), each blind to the other;
their papers are unedited in [docs/reviews/2026-12-18-packs-design/](reviews/2026-12-18-packs-design/). The chair
ruled; both are Claude-family models, so their agreement is not independent evidence. The design as built is
[PACKS.md](PACKS.md); its text governs where this summary is shorter.

**What exists.** `kglab packs --write` builds `data/packs/v1/` (four pack files and `key.json`) from the frozen
inputs; `--check` rebuilds it in CI; `--ingest` reads an export of `tools/labelling/pack.html` into
`data/gold-links/v1/`. Pack A 154 items (the 14 D-019 pairs first); the enrichment pack 131 (whitelist sitting 91
with the decoys, random 40); pack B 30 anchors and 302 rows, no cut; the census pack 98.

**The chair's rulings on the draft's choices.**
1. Pack A's decoys exclude AfDB with the African Development Fund (a bank and its own fund): 14 pairs, 10 drawn.
2. *Narrowed:* enrichment decoys are sectors, as D-020 says, shown a second time with a code wrong by a
   stated rule (families 1 to 3 only, none its decision or either round reached, the same level, no category a
   related sector links to, no shared content word). The draft's theme decoys were overruled: theme links
   reach multisector families, so a theme decoy is not wrong without judgment.
3. All 10 enrichment decoys sit in the whitelist sitting, at least 11 places from their sector's real item.
4. Pack B has no decoys (D-020 names none).
5. Pack A's decoys sit after the 14 D-019 pairs.

**Findings applied** (the chair's B1 to B3 and M1 to M9, and the reviewer's): every pack B row must be marked,
and an anchor with no row asks for *seen*; verdicts settle as verified, refuted or unverified, never a refuted
item as truth; a cross-check over the owner's own *same* and *different* statements leaves an organisation
unverified when they join it to a record outside it or split it (a confirmed miss makes a merge group's mention
set incomplete); the page names each pack's guide; the 17 several-record anchors, shown as pack A groups two
sittings earlier, are disclosed and pack B's disagreement is reported by stratum; the one merge group of two
registry records stands in for no item (114 of 115); the log counts the census pairs confirmed as the same;
an export that drops verdicts is refused without `--allow-drop`; a test keeps `gold-links` unread by any module
until the gold step; *narrowed:* a census decoy's dates are read on every date shown (the later unit's first
date more than ten calendar years after the earlier one's last); an unsure decoy is not caught; export
reminders every 25 answers and at a sitting's end.

**The owner's time, corrected.** About 4.5 hours, not 3 to 3.75 (both reviewers; estimates, not measured):
pack A 60 to 75 minutes, enrichment 30 plus 15, pack B 45 to 60, the census 60 to 90. The expiry of D-022
(day 30) is unchanged.

**What the owner does.** Sits the packs in the order of F6, exports after each sitting and returns the files;
`kglab packs --ingest` reads them. Unanswered by day 30: declined, as D-022 says.

**After the pre-tag audit** (2026-12-18, Fable 5.2,
[audit.md](reviews/2026-12-18-packs-design/audit.md); a Claude-family model, so not independent evidence). The
first build (`57372ca`) was not tagged: the audit found a page key that overwrote a pack B row, an ingest that
refused a whole export for one unfinished verdict, trigger counts that counted unverified groups and went
stale, and a cross-check narrower than the chair's B3 while PACKS.md said it covered every case. All are fixed
in the page, the ingest, the tests and PACKS.md, each marked there; no pack file and no D-020 rule changed. The
cross-check now follows B3 in full and, as the audit asked, treats an unanswered pack A item as it does an
unsure one, so a merge group a D-019 or D-013 pair touches verifies only once that pair is answered. D-022's
trigger counts are recomputed from all packs at every ingest; the last log line's counts are the ones read on
day 30. The frozen enrichment guide names 9 concepts of its pack (11 items, 2 decoys): disclosed, and reported
apart in the log.

**After the re-audit** (2026-12-18, Fable 5.2, [reaudit.md](reviews/2026-12-18-packs-design/reaudit.md); not
independent evidence either). The fixes (`ba9266c`) were found ready to tag once CI was green. Its remaining
findings were fixed before the tag all the same: on a fully marked anchor no key changes a row until one is
selected, and a changed row is named; the 0.4-second guard covers clicks; a stale tab neither exports nor
imports; and, by B3's rule of never guessing a winner, a census pair called *different* whose projects the
owner's *same* pairs join stays unverified, with every *same* pair of that operation (the committed census pack
holds one such triangle). No pack file and no D-020 rule changed.

## D-029 An AI rater on the packs, recorded apart. *Recorded 2026-12-20, after the tag `packs-v1`. Post hoc and descriptive: no pack, key, rule, count or date of D-020, D-022 or D-028 changes.*

The owner had Claude Sonnet 5.5 answer the four packs from a prompt kept outside the repository
(`labels/packs-ai-rater/PROMPT.md`), one fresh agent per pack. These answers are not the owner's verification.
D-016 and D-020 rest the gold answers on what the owner verifies, and Sonnet 5.5 is one of the two models whose
labels the packs check. So the answers are not ingested, enter no `gold-links` version, and count toward no
trigger. `scripts/packs_ai_rater.py` checks each file against its pack and measures it with the log's own
`summary`. The figures are in [reviews/2026-12-20-packs-ai-rater/](reviews/2026-12-20-packs-ai-rater/README.md):
every decoy caught, and 11 of 338 compared items disagreeing with the AI labels. The answer files stay local
until the owner has sat the packs, or until the expiry, because they answer the packs item by item. The packs
stay open to the owner until 2027-01-18 as [PACKS_DELIVERY.md](PACKS_DELIVERY.md) says. Without the owner's
exports, the "scenario in force" commit records them as declined.

*Amended by D-031 (marked, 2026-12-22):* the packs were closed as declined on 2026-12-22, on the council's
reading of the owner's message; the answer files stay local until the reversal window closes at `prereg-v1`.

## D-030 A release's version triples in the frozen gold dataset. *Recorded 2026-12-22, at release 0.5.2, after `feasibility-v1`. A change no earlier decision provides for, logged in `eval/templates/POOL-log.jsonl` as the marker requires (D-027, M1); no template, rule, count or answer changes. Recorded by the maintainer and reviewed by an independent chair (Fable 5.2), not a council: like FEASIBILITY.md section 1 step 6, it changes neither what is asked nor which bindings are candidates.*

The gold dataset holds the ontology and the vocabularies, with the provenance graph's SHA-256 of each schema
file (the shapes are not in the store). The release bump from 0.5.1 to 0.5.2 (MAINTAINING section 3) changes
the ontology header's version triples (`owl:versionInfo`, `owl:versionIRI`, `owl:priorVersion`,
`dcterms:modified`) and the vocabularies' `owl:versionInfo`, and with them the provenance graph's SHA-256 of
those files; nothing else. That moves the gold dataset's `gold_nquads_sha256`, and with it the hash of
`data/feasibility/v1/gold-dataset.json`, which the pool-complete marker pins and the census reads. The marker
allows a frozen file to differ only through a logged line that cites a decision, and no decision provided for
a release. This entry is that decision.

**What changes.** `gold-dataset.json` changes in one value, `gold_nquads_sha256`. Every count in it is the
same: 195,021 quads, 33,752 inferred, 1,956 exact links and the rest. The ontology's terms are unchanged;
`kglab all --offline` gives 0 violations; and `kg_nquads_sha256` and every count of the build report are as
before. The census was rerun (`kglab feasibility --write --census`). Every file it writes is byte for byte as
before, `table.json` and `TABLE.md` among them, except `design.json`, which hashes the census's inputs: it
changes in the one line for `gold-dataset.json`, and is logged with it. The tables before are those of
`d9a36e9`; the tables after are this entry's commit, byte for byte the same.

**Rule for later releases.** A release that changes only these version triples (and the provenance hashes
that follow from them) is logged the same way, citing this entry: log `gold-dataset.json`, rerun the census,
check that only `design.json` changed and only in that input's hash, and log `design.json`. A release that
changes anything else in the gold dataset is not covered and needs its own decision.

## D-031 The packs closed as declined, on the council's reading. *Adopted 2026-12-22 by a council under the owner's delegation (papers in [reviews/2026-12-22-owner-items/](reviews/2026-12-22-owner-items/README.md)). Post hoc: it sets D-022's expiry to 2026-12-22 and adds a reversal window to D-022 (marked there). No rule, count, floor, ladder, trigger row or acceptance criterion changes.*

**What the owner wrote.** On 2026-12-20, after Claude Sonnet 5.5 had answered the packs (D-029): "labelling
done.. do whatver you can and finish up. at the end tell me whats left forme". On 2026-12-21: "do the checks or
send prompt. lemm know what i neeed for zanadu". On 2026-12-22: "just do it all yoursflef now. or dispatch
sonnet.. finish up now.. make sure all is excellen before you say youre done". The standing delegation
(D-022): "keep going until everything is done.. dont wait for me.. any questions.. fomr council and cinsult
fable". The brief the council read quoted the first message without its last sentence and left out the second;
an audit of this entry found both, and they are given here in full. The reversal window and the line to the
owner answer "whats left forme".

**The question.** Three readings were open: the owner declines to sit the packs (D-020's declined path); the
owner wants AI answers to stand in for the owner's verification; or nothing changes until the expiry of
2027-01-18. Three members (methodology, Opus 5.5; sceptical reviewer, Sonnet 5.5; delivery, Fable 5.2) wrote
blind; the chair (Fable 5.2) ruled.

**The ruling.**
- *AI answers do not stand in for the owner (3 to 0).* D-016 item 1 and D-020 rest the gold answers of (a) to
  (d) on what the owner verifies, and EVAL_DESIGN section 2 forbids gold "over the pipeline's own output".
  Sonnet 5.5 is one of the two models whose labels the packs check (D-029), so its answers, or a fresh
  Claude-family model's, would be the labellers agreeing with themselves. That would change an acceptance
  criterion, which the owner's kickoff rule (quoted in the council's brief) reserves to an explicit, informed yes. No AI answer is ingested,
  goes into any `gold-links` version, or counts toward the D-002 trigger. No AI-rated gold, scenario or
  trigger count is built (D-029 stands: "no figure of the lab uses it").
- *The packs are closed as declined, expiry 2026-12-22.* Under either reading the owner will not sit the
  packs, so only the date was open, and "finish up now" answers it. This is **the council's reading under
  the delegation, not the owner's words**: the record does not say "the owner declined". The declined
  scenario (S0) is the least favourable in [TABLE.md](../data/feasibility/v1/TABLE.md), and no arm has run, so
  no outcome could have steered the date.
- *The defaults apply.* The (f) audit: "not audited by the owner"; H-S2 not assessed (D-027, A2.4). The
  closing-signature line: "not ratified by the owner"; never widened (D-022). The gate's signature (D-016 item
  11) stays unsigned. Nothing is signed for the owner.
- *Reversal window (new, post hoc to D-022).* A written word from the owner before the `prereg-v1` tag
  restores the expiry of 2027-01-18, by a new marked entry; the owner may then sit the packs as delivered.
  After the tag, D-022 applies as written: a later verdict goes into a marked post-hoc `gold-links` version 2,
  for descriptive tables only.
- *The (f) audit by an AI* is optional and has no standing. It would be labelled "AI read, post hoc,
  Claude-family; not the owner's audit", stored under `labels/` (never in `f-audit-verdicts.json`, which has no
  rater field and which the census scores as the owner's), and would change no item, status or heading. It
  was not done: D-001 item 9 lets local-use text go to a model provider only once its terms are recorded in
  DATA_SOURCES §2a, which they are not yet (EVAL_DESIGN, open item 7).
- *The D-029 answer files stay local* until the window closes.

**Dissent (recorded).** The sceptical reviewer would have asked the owner one closed question ("decline the
packs now: yes or no?") and held the scenario in force until a written yes. The chair adopted its point that
the reading is the council's, and answered it with the reversal window.

**What follows.** A "scenario in force" commit of its own (`docs/SCENARIO_IN_FORCE.md`) records what came back
and the outcomes D-022 then fixes. PACKS_DELIVERY, EVAL_DESIGN and the README say the packs are
closed.

## D-032 The owner confirms D-031. *Recorded 2026-12-22, before `prereg-v1`. The owner's written word; no rule, count, date, floor, ladder, trigger row or acceptance criterion changes.*

**What the owner wrote.** Told that the packs were closed as declined on the council's reading and that a
written word before `prereg-v1` would reopen them, the owner answered: "1. you have my g ahead.. are we happy
that this is noe excellent, world class?". Asked "Shall I record your go-ahead as confirming D-031 and start
the pre-registration step?", the owner answered: "yes confirm D-031 and start the pre-registration".

**What it settles.**
- D-031's ruling stands as the owner's choice, not only the council's reading: the packs are declined, expiry
  2026-12-22, and the scenario in force is S0 ([SCENARIO_IN_FORCE.md](SCENARIO_IN_FORCE.md)).
- The reversal window of D-031 is closed by the owner's word. A verdict the owner sends later goes into a
  marked post-hoc `gold-links` version 2, for descriptive tables only (D-022).
- Nothing else is signed for the owner. The (f) audit stays "not audited by the owner", the D-002 trigger line
  "not ratified by the owner", and the gate's signature (D-016 item 11) unsigned; confirming a ruling is not
  verifying its answers. The D-029 answer files stay local (`labels/`, never committed).
- The pre-registration step starts: the open items before `prereg-v1` (EVAL_DESIGN), each closed by a commit,
  then an independent audit, then the tag.

## D-033 The plan for the pre-registration step, and the owner's three answers. *Adopted 2026-12-22 by a council under the owner's delegation (papers in [reviews/2026-12-22-prereg-plan/](reviews/2026-12-22-prereg-plan/README.md)), with the owner's written answers to three closed questions. Before any arm, dev run or materialised question exists. It logs changes to EVAL_DESIGN before the tag (marked there). No threshold, test statistic or census rule changes; the floor rule's coder branch is skipped (marked), and one new default moves C4 and C5 to (a)–(d), n = 200, if the judge sample is unlabelled.*

**The plan.** The chair's twelve steps ([chair.md](reviews/2026-12-22-prereg-plan/chair.md), section 2) are
adopted. In short: dev only until the arms are frozen; the runner and a 20-question dev benchmark first; every
arm built and tuned on dev with each run committed; a `dev-freeze` commit hashing every configuration; the SPARQL
floor measured once from it; only then the test questions, materialised by a command that prints counts and
hashes, and sealed; `acceptance.yaml` and its test; an independent audit; the owner's yes on a one-page summary;
the tag `prereg-v1`. Leakage (section 6) is frozen as text in `prereg-v1` and built under a second tag,
`prereg-leak-v1`, before any probe runs.

**What the owner was asked, and answered.** The kickoff rule "stop and ask before labelling data" outranks the
standing "i approve all" for drafting gold, so the questions went to the owner:
1. "May a Claude model that isn't one of the models being compared write the (e) gold answers and the
   paraphrases? They'd be labelled 'AI-drafted, Claude family'."
2. "What Claude plan is this session on, and is the 'use my data to improve models' setting off?"
3. "If qwen3:8b's SPARQL turns out too weak, would you install qwen2.5-coder:7b on your Ollama (about 4.7 GB)?"

The owner answered: "1 yes, 2 Max off.. i canswith on if needed. leme now where , 3 no".

The maintainer reads answer 2 as "plan: Max; setting: off". That is a reading, not the owner's words. The owner
asked where the setting is; the reply names it (Claude's settings, Privacy, "Help improve Claude") and asks the
owner to confirm it is off before any chunk is sent. No (e) drafting starts before that confirmation. The
questions as asked did not say that (e) drafting sends World Bank chunks to Anthropic, nor that a "no" to 3
sends the floor rule to its paid API branch: the owner's yes to 1 covers who drafts, not sending document text,
which rests on question 2 and the confirmation.

**What follows.**
- *Drafting.* A Claude model that is not evaluated drafts the (e) gold facts and the paraphrases, in a fresh
  non-maintainer session with a committed prompt and a named snapshot *(read since step 10 as the model alias the session reports: no dated snapshot is exposed to it)*; a different Claude model verifies, with deterministic
  validators. Wherever the gold is described it says "AI-drafted, Claude family, the maintainer's family". The
  setting stays off: it is what lets the channel carry local-use text (DATA_SOURCES, "Third-party model APIs",
  where Anthropic's terms are now recorded, marked post hoc with the earlier processing disclosed), so the
  owner's offer to switch it on is not taken up.
- *The floor rule (section 5), marked.* qwen2.5-coder:7b is not on the owner's Ollama (its model list, read
  without changing anything on 2026-12-22, holds qwen3:8b and qwen2.5:3b) and will not be pulled. If qwen3:8b's validity is
  below 0.50, the coder trial is skipped and the rule goes to its API branch, which spends money and so stops
  for the owner's yes.
- *Still the owner's, at the tag:* the yes on the one-page summary, and the 40 paraphrase and 20 span checks or
  their "not checked by the owner" labels (chair.md, section 3, question B).

## D-034 Round 6 before dev-freeze: the screen's rule in the passage prompts, one round for kg_sparql. *Adopted 2026-12-24 by a council under the owner's delegation (papers in [reviews/2026-12-24-freeze-council/](reviews/2026-12-24-freeze-council/README.md)). A declared exception to "round 5 was the last", before `dev-freeze`, so not post hoc. No threshold, test statistic or scoring rule changes.*

**Why.** Independent review 3 ([review-3.md](reviews/2026-12-23-step5-review/review-3.md)) found two things
that cannot be settled after the freeze. The screen withholds an answer that repeats 12 words in a row of a
local-use source the arm was shown, and scores it 0; no prompt states the rule, and in the final runs it
withheld 6 of `vector`'s 30 (e) items and 11 of `hybrid_ppr`'s, which moves C4, C5, PC1, PC2, H-S1 and H-S6.
And `kg_sparql`'s own changes ended at configuration 04 (20 of 50) while the passage arms had two more rounds
(its configuration 07: 18, 17 and 17), which favours C5's prediction. The council voted 3 to 0 for a declared
round 6 on both; the chair's ruling ([chair.md](reviews/2026-12-24-freeze-council/chair.md)) is adopted whole.

**A: the sentence.** Byte-identical at the end of the first paragraph of `eval/prompts/vector.txt` and
`eval/prompts/hybrid_ppr.txt`, never in the shared instruction: "Never copy 12 or more words in a row from a
passage into an "answer" string: write a long answer as short phrases; "quotes" stay verbatim." (The screen
reads answers and citations, not quotes, which the instruction asks to be verbatim.) Runs
`dev-tune-vector-qwen3-8b-08` and `dev-tune-hybrid-ppr-qwen3-8b-08`, three repeats. Kept in both only if both
arms pass all of: (e) items withheld at most 3 of 30 (`vector`) and 5 of 30 (`hybrid_ppr`); median correct on
(a)–(d) at least 27 (`vector`) and 33 (`hybrid_ppr`); (e) abstentions at most 3 of 30, nothing withheld on
(a)–(d) or (f), malformed 0, `over` 0. Otherwise dropped in both, the files back to 07's bytes. No second
wording; a gain on (a)–(d) is no reason to keep. Reported either way: withheld counts per arm, category and
rule; (e) abstentions and answer lengths; that (e) correctness is unmeasured on dev; that the sentence helps
`hybrid_ppr`, C4's and C5's predicted winner, more.

**B: the `kg_sparql` round.** One configuration, `dev-tune-kg-sparql-qwen3-8b-08`, three repeats. Admissible
only: (1) the retry message: after each unknown class or property, at most 3 nearest terms of its kind from
the schema text by one fixed string distance, ties sorted; for an admissibility or domain and range failure,
the failing triple pattern and the property's domain and range; never a literal or an instance IRI from the
graph; at most 600 characters; (2) at most three lines added to `kg_sparql_generate.txt`, each tied to one
failed check (`admissibility`, `terms`, `limit`, `syntax`), holding no term, id or value the 07 file lacks;
(3) a schema text change applying one rule to every class, property or scheme of a kind, from the ontology and
vocabulary files only; (4) `kg_sparql_retry.txt`'s wording, to carry (1). Inadmissible: the few-shot count,
pool or exclusions; the retry count; any check's verdict; the limits, rows shown, cell length, budget and
timeout; the shared instruction and the verbaliser; the answer schema, options, model, graph, gold, scorer and
post-processing; anything keyed to a family, template, question id or a dev question's wording; a second round;
a partial keep. Every first and final query of 07, replayed through the new checker, gets the same verdict
and check names. Before the run a reader who did not build the bundle maps every changed hunk to (1) to (4);
unmapped hunks are removed and the note is committed with the bundle. Kept only if, on every repeat: at least
20 of 50 correct, at least 36 valid, at least 4 of 6 (f) abstained, malformed 0, `over` 0; otherwise 07 is
final and 08 is tabled as tried.

**Order.** This commit declares both before any run of either. A's two runs come next; B's bundle is built
meanwhile in a separate tree (A reads no file `kg_sparql` reads) and committed with the reader's note after
them; then B's run; then a commit with the results, keeping or dropping each by its rule.

**The test repeat count and the server.** The test runs once a question (repeat 1): repeats send one request,
a replay check, not a noise estimate. `acceptance.yaml` carries the repeat-1 hashes, computed with
`runner.frozen_sha256` at the freeze commit. The Ollama version is not frozen; the model's digest is. The
freeze names the final runs' version (0.40.25) and corrects the version recorded beside the pin. All four test
runs must record one server version; if it differs from the final dev runs', each frozen configuration first
runs once on dev, reported beside the frozen numbers with no setting changed on the result; if the server
updates between test runs, the earlier arms run again and the same-version set is the confirmatory one.

**Registered either way (EVAL_DESIGN sections 3 and 4, written with the results).** Beside every result that
includes (e), withheld items are printed per arm and category with the rule broken, and the dev counts at the
frozen configurations are stated. C4, C5, PC1, PC2, H-S1 and H-S6 are also printed without the base questions
on which either arm of the pair had a withheld item: descriptive, with intervals and no p-value. Under C5, a
line states `kg_sparql`'s tuning against the passage arms' and the round 6 result.

## D-035 Step 8's three defaults: a paraphrase that fails, (e) gold that fails verification, (e) if the owner does not confirm the setting. *Adopted 2026-12-24 by a council under the owner's delegation (papers in [reviews/2026-12-24-step8/](reviews/2026-12-24-step8/README.md)). Before any test row is materialised, so before any test paraphrase is drafted. No test statistic or section 9 threshold changes; the third default can move C4 and C5 to (a)–(d), n = 200, as section 7's failure paths already do.*

**Why.** The methodologist's ruling on the step 8 plan ([ruling.md](reviews/2026-12-24-step8/ruling.md),
sections 1.3 and 1.7) named two choices that must be registered before any test paraphrase or (e) gold
exists, because otherwise they could follow the results: what happens to a paraphrase that fails twice, and
what happens to (e) if the owner never confirms that "Help improve Claude" is off (D-001 item 9; the owner's
answer to D-033's question A2, "Max off", is the maintainer's reading, not that confirmation). Two members
(Sonnet 5.5, Opus 5.5) adopted both with amendments and the Opus member added a third; the chair (Fable 5.2,
[chair.md](reviews/2026-12-24-step8/chair.md)) resolved each amendment with a reason. Every member is a
Claude-family model, as the maintainer is, so their agreement is not independent evidence.

**The registered text** (EVAL_DESIGN, written by this commit):
1. Section 2, "A paraphrase that fails": no base question dropped or replaced; at most three drafts (draft,
   redraft with reason codes, minimal); a draft failing a deterministic check never used; the first draft
   passing the checks and the verifier is used, else the last draft passing the checks, flagged `unverified`
   with the verifier's reason code; a stop for a council if an item has no draft passing the checks or more
   than 10 of 264 are flagged; a prompt or checker changes only after a new dev rehearsal, and then the whole
   layer is redrafted.
2. Section 2, "(e) gold that fails verification": the gold prompts committed before any chunk is sent; at
   most three drafts; "section not found" and "slice-answerable" are replacements (D-027, A1.6), never
   failures; chosen and flagged as for paraphrases; a stop if an anchor has no draft passing the checks or
   more than 4 of 40 are flagged.
3. Section 4, "Flagged items" and "If (e) is not assessed": every test registered with flagged items
   included, and also printed without them (descriptive); if (e) is not assessed, C4 and C5 on (a)–(d)
   (n = 200, Holm over the same 5 tests), PC1 on (a)–(d), H-S6 on (b)–(d), PC2 and H-S1 not assessed, the
   memorisation analysis without (e).
4. Section 7, "If the owner does not confirm the setting": the question is its own item on the tag's one
   page and is read with the tag's yes. "Off" starts the (e) gold loop and the tag follows it under that yes.
   Unanswered, "on" or "don't know": (e) gold is not drafted, no (e) anchor is replaced, no other model
   drafts it; the 40 (e) questions and their paraphrases are sealed and run; (e) is "not assessed (gold not
   drafted: no confirmation that local-use text may be sent)"; the judge is not run and the 160 items, 30
   re-labels and 20 spans are not offered; a later confirmation does not reopen it; gold drafted after the
   tag is post hoc and exploratory, by a fresh session that sees no output. The manifest then reads "(e)
   anchors final, gold not drafted", which ends step 8 part B under the default.
5. Section 9, "Flagged items": flagged paraphrases and spans go to the owner in packs of their own; a flagged
   item drawn among the 40 or the 20 counts there; the flagged packs' verdicts count toward no threshold.

**Rejected amendments.** Tying the flag limit to the dev rehearsal's flagged rate (Sonnet): a family goes
wholly to dev or to test, so a dev rate does not carry over (the 5 dev failures sit on one dev (d) template),
and a dev rate of zero would stop step 8 at the first flag; 10 of 264 stays, below section 9's one in ten.
Stating H-S5's expected direction (Sonnet): no committed document supports it. Keeping the 60 support
verdicts when (e) gold is not drafted (Opus): section 7's bar is set on 160 items, and a bar on 60 would be a
new threshold.

**The rehearsals (dev, before this text applied to test).** `kglab seal` (`src/kglab/seal.py`, outside the
`dev-freeze` record) ran the committed prompts on the 66 dev questions, each subagent fresh, not a fork. In
rehearsal 1 the drafter (Sonnet 5.5) passed every deterministic check on 66 of 66; the verifier (Haiku 5.5)
passed 61 and failed 5, all "ungrammatical", all on one (d) template; the redraft passed the checks and the
verifier on 5 of 5 (132 items, none flagged; no overlap, no person name). Its files were not committed: its
16-hex-digit keys tripped gitleaks' generic-key rule on 3 rows, and rewriting the subagents' outputs was not
an option, so the keys became 16 decimal digits and rehearsal 2 ran from scratch with the same prompts
([rehearsal/](../data/questions/v1/rehearsal/rehearsal-manifest.json); labelled, never run through an arm):
66 of 66 passed the checks and the verifier on the first draft, the (d) template included. 132 items, none
flagged. The drafts vary from run to run; the redraft path is exercised by rehearsal 1 and by the tests. The
prompts did not change.

## Proposed for the owner's decision (Phase 3 pre-registration)

The figures below are the reviewer's original proposals. [EVAL_DESIGN.md](EVAL_DESIGN.md) develops them and
supersedes their numbers; where the two differ, EVAL_DESIGN is the current proposal.

The evaluation-methodology reviewer found the planned comparisons underpowered. The original plan of about 250
questions over 6 categories leaves 25–30 test questions per category. At 40 questions, a single proportion has a CI half-width of
about ±15 points, and 6 categories × 3 arm pairs × 4 models makes 72 tests. These are proposals only. Nothing here
changes the evaluation design until the owner approves it.

- **P-1 One pre-declared primary model.** The confirmatory family would be 3 arm pairs × 5 answerable categories,
  15 tests, Holm-adjusted. Everything else would be descriptive with CIs.
- **P-2 About 330 base questions** (45 test + 10 dev per category), with a stated minimum detectable effect of
  about 25 points per category. The alternative is to merge categories.
- **P-3 A no-retrieval arm (closed book).** The data is public, so models may answer from memory. This arm
  measures how much grounding actually adds.
- **P-4 A SPARQL floor rule.** If the main local model's SPARQL validity on dev is below 50%, the API small tier
  becomes the main model for the KG arm. qwen2.5-coder:7b would be trialled as the SPARQL generator on dev only.
- **P-5 API tiering.**
  - One small or fast model on the full set.
  - One mid-tier model on a stratified third, because about 5M input tokens per full pass could use up the
    USD 20 cap (the lab's self-imposed API budget).
  - Judge calls count against the cap.
  - The judge is not one of the evaluated models.
- **P-6 Simulated access policy for leakage.**
  - Primary: a seeded `embargoed` flag on about 20% of projects, stratified, applied the same way to named
    graphs and document chunks.
  - Synthetic canary attributes that exist nowhere public; answer leaks are scored on canaries only, since a
    public fact stated from memory is not a leak.
  - Secondary: restriction by organisation.
  - Restriction by document tier is rejected, because only the vector and hybrid arms read documents.
  - At least 100 restricted-adjacent probes. With zero leaks observed, that bounds the leak rate at about 3%.
  - The policy is described as simulated.
