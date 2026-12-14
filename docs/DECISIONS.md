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

## D-010 Organisation entity resolution: model, sample and evaluation. *Adopted 2026-12-14; fixed before any label.*

This refines the probabilistic step of D-007 (`kglab er`, `src/kglab/er.py`). Everything below was fixed, and
the gold candidates drawn, before any pair was labelled.

**Unit.** A *name record* is one distinct (publisher, name, IATI reference, country) among the mentions that
D-009's exact rules left unresolved: 2,080 mentions become 938 records. Each label of a registry organisation
is a record too (15), so a cluster that reaches one resolves to that organisation. A record's country is the
project's country, `multi` if the projects lie in several, `none` if they name none.

**Model.** Splink 5.0.0 (DuckDB), dedupe:
- comparisons: the normalised name (Jaro-Winkler at 0.95, 0.88, 0.75, plus exact), shared significant words
  (1, 2, 3 or more), a shared short form (a parenthesised acronym that spells the initials or is written in
  capitals, a one-word name with capitals, or the initials of a name of three or more words), the IATI
  reference, and the country;
- blocking: same country and first word; a shared short form; the same normalised name; the same reference;
- training: the prior from exact-name pairs (assumed recall 0.6), u from 2 million random pairs (seed
  20261214), then two EM passes, blocked on country and on first word, so every comparison is estimated in at
  least one pass;
- a **cannot-link rule**: two *domestic public bodies* tied to different countries are never the same
  organisation, whatever their names, and are not scored. A record is a domestic public body if every role it
  appears in is borrower, implementing or accountable and its name contains a public-body word (ministry,
  government, authority, agency and similar; 471 of 953 records). Without the rule the model merged
  "Ministry of Finance and Planning" across Rwanda, Sri Lanka and Tanzania. International bodies (donor
  agencies, UN agencies, funds) are unaffected, because they are named as financiers or carry no public-body
  word;
- clusters: connected components of the pairs at **match probability ≥ 0.95**, a threshold fixed now and not
  tuned on the labels.

The model is not independent of its features (the name and word comparisons overlap), a known limit of the
Fellegi-Sunter model; the gold set measures the result, not the assumption. The saved model and all outputs are
byte-reproducible (`stabilise_model` drops Splink's random run id and rounds EM's last-bit float noise), and are
committed, as D-007 requires. If the data ever leave a comparison level unobserved, Splink refuses the model
and the run fails; it never fits a degenerate one silently.

Result on the full scope: 2,666 scored pairs, 776 clusters, 273 records in clusters of two or more.

**Sample.** Pairs are drawn in strata, without replacement, seed 20261214:

| Stratum | Pairs in it | Drawn |
|---|---|---|
| match weight below −5 | 971 | 64 |
| −5 to 0 | 1,239 | 64 |
| 0 to 5 | 151 | 64 |
| 5 to 10 | 305 | 64 |
| 10 and above | 0 | 0 |
| **outside blocking**: never scored, but sharing a significant word (includes cannot-linked pairs) | 70,608 | 40 |

The labeller sees the pairs shuffled, sides swapped at random, **with no score** (`data/er/gold/candidates.jsonl`);
each pair's stratum and inclusion probability are in a separate file (`design.jsonl`). The sample is frozen:
it cannot be redrawn once drawn without an explicit `--resample`, and never once labels exist. Labelling
follows [LABELLING_GUIDE.md](LABELLING_GUIDE.md), version 1, with 30 pairs repeated blind for self-consistency.

**Evaluation.** Each labelled pair is weighted by the inverse of its inclusion probability. Reported: pairwise
precision, recall and F1 at the fixed threshold (a pair is predicted *same* if both records fall in one
cluster), with 95% intervals from 2,000 bootstrap resamples drawn within each stratum; the number of *unsure*
labels (left out); the self-consistency kappa; and the precision-recall curve over thresholds, as description,
not to choose one.

**Where this departs from D-007.**
- *B-cubed F1 is not reported.* It needs every record's true cluster, which a sample of pairs cannot give
  without labelling all 953 records.
- *Intervals come from a bootstrap over pairs within strata, not over canonical entities.* Canonical entities
  are not known for unlabelled records. Pairs that share a record are not independent, so the intervals are
  somewhat too narrow; this is stated beside them.
- The outside-blocking stratum is large (70,608 pairs) and lightly sampled (40), so a single *same* label there
  carries a weight of about 1,765 pairs. Recall is therefore reported with and without that stratum, so the
  reader can see how much of the uncertainty comes from what blocking never compared.

---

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
