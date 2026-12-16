# Evaluation design: proposed for pre-registration (prereg-v1)

> **Status: proposed.** This design will be frozen in `acceptance.yaml` and tagged `prereg-v1` at the end of
> Phase 3, after the owner approves it and **before any system is run on the test split**. Until then it can
> change, and every change is logged at the bottom of this file. Once tagged, any change is marked *post hoc* in
> `acceptance.yaml`.

The design develops proposals P-1 to P-6 from an adversarial methodology review (see `docs/DECISIONS.md`) and
changes several of their numbers: 5 confirmatory tests, not 15; 350 base questions; 120 leakage probes. The
power figures come from exact binomial calculations and simulation. **Accuracies, token counts and runtimes are
design assumptions**, to be replaced by measurements on the dev split where marked.

## 1. What is compared

| Arm | Grounding |
|---|---|
| `vector` | Dense (bge-small) + BM25 hybrid retrieval with a cross-encoder reranker. It indexes **document chunks and one templated fact sheet per project**, rendered deterministically from the same normalised tables the KG is built from. The chunks are D-015's: 1,512 World Bank project documents (1,560 selections, for 484 of the 515 World Bank projects in scope) cut into 214,752 chunks and kept locally, plus the open text slice (project abstracts and IATI descriptions of 1,983 records), which is also in the graph. |
| `kg_sparql` | LLM-written SPARQL over the ontology. The prompt contains the schema and few-shot examples. Each query is validated for syntax, allowed terms, domain/range, `LIMIT` and empty-result admissibility, with one retry that is shown the error. The answer is then verbalised. |
| `hybrid_ppr` | Transparent hybrid: personalised PageRank over the KG, seeded by linked entities, plus retrieved chunks. |
| `closed_book` | No retrieval. Used to measure grounding gain and to flag answers a model may have memorised. |

The fact sheet in the vector arm is a deliberate fairness choice. Without it, single-fact, multi-hop, aggregation
and taxonomy questions would be structurally unanswerable for the vector arm, and the arms would no longer see
the same facts.

**Models:**
- **Primary (confirmatory):** `qwen3:8b`, with `think=false`, temperature 0 and a fixed seed. The quantisation
  tag and Ollama digest are pinned in [`eval/models.json`](../eval/models.json) (`Q4_K_M`, digest `500a1f06…`,
  recorded read-only from the local server, Ollama 0.40.22). The same model is used in every arm.
- **Continuity:** `qwen2.5:3b`.
- **API small tier:** all items.
- **API mid tier:** canonical test items only.

API models are chosen in Phase 4 by a fixed rule. Each tier takes the cheapest model by blended list price on the
provider's own pricing page, among models that:
- have a dated, pinned snapshot;
- support temperature 0;
- have a context of at least 16k tokens;
- have terms verified as no training on inputs and limited retention;
- are not from the Anthropic (Claude) family, which wrote the design, the labels and the question templates
  (D-022).

## 2. Questions and splits

| Category | Test (base) | Dev (base) |
|---|---|---|
| (a) single fact | 40 | 10 |
| (b) multi-hop | 60 | 14 |
| (c) aggregation | 40 | 12 |
| (d) definitional / taxonomy | 60 | 14 |
| (e) document-grounded narrative | 40 | 10 |
| (f) unanswerable | 40 | 10 |
| **Total** | **280** | **70** |

- **Paraphrases.** Each test question has one paraphrase, giving 560 test items. Paraphrases are written by a
  model that is not evaluated, and the owner checks 40 of them.
- **Splitting by template family.** A family is one gold-query shape or question frame, and it goes wholly to dev
  or wholly to test. Each category has at least 8 test families, with at most 8 instances per family.
- **Disjoint anchors.** No project, organisation, document or concept anchors questions in both splits. Dev is
  three whole study countries, one per region, drawn by a fixed hash rule; test is the other ten (D-022). The
  draw gave Rwanda, Pakistan and Kazakhstan (D-023). A
  family's signature, its split and every draw are computed by `kglab feasibility`, never chosen by hand.
- **Who wrote the templates.** A Claude-family model (the maintainer) wrote the template pool and saw all of
  it, test families included; families are assigned to dev or test by the seed after the pool is frozen
  (D-022).
- **Few-shot examples** come from dev families and competency-question fixtures only.
- **Sealed test file.** Its hash is committed at the tag, and the test split is run **once**.
- **Gold answers:**
  - (a)–(d): deterministic SPARQL over **owner-verified AI proposals** (D-016, D-020: `gold-links`), on a gold
    dataset that excludes `graph:er`, `graph:enrich` and `graph:inferred`; never over the pipeline's own
    output.
  - (e): spans drafted by a model that is not evaluated. The owner reviews 20, stratified.
- **(e)'s scope (D-025).** (e) asks about 14 frame kinds of World Bank investment operations' PIDs, PADs,
  project papers, ICRs and ICR Reviews, and of development policy program documents: 25 pairs of document type
  and kind, by stratum, in `data/feasibility/v1/design.json`. Its claims are over "documents with a detectable
  section of the kind": the section must be found by the committed heading rule and its body confirmed by the
  gold-writer. No (e) question or gold fact may be a rating, a category or a value the graph holds for the
  project.
  - (f): the answer is checked to be absent from every source (structured data and documents); the owner
    checks 30, stratified.

## 3. Scoring

- **(a)–(d): exact match** on a structured answer field. Strings are normalised, numbers have a relative
  tolerance of 0.5%, and sets must match exactly; set-F1 is reported as a secondary measure.
- **(e): judged correctness** against gold facts.
- **(f): correct abstention.**
- **How abstentions and failures are scored:**
  - Abstaining on an answerable question scores 0.
  - Malformed output or a pipeline failure scores 0 everywhere, including on (f). Broken SPARQL earns no refusal
    credit.
  - A KG abstention counts only if the query was valid and the empty result passed the admissibility check.
- **Also reported:** the three-way table (correct / wrong / abstained), coverage and selective accuracy.
- **Traceability:**
  - (a)–(d): the answer value must appear in a cited result row or chunk.
  - (e): the judge confirms that the cited chunks support the answer.
- **Hallucination:** a wrong, non-abstained answer on (a)–(e), or any answer on (f). Reported per arm and
  category as a rate, beside correctness.
- **Latency and cost** are logged per stage (retrieval, generation, judging, indexing) and reported per arm and
  model; they are descriptive, never part of a confirmatory test.

## 4. Confirmatory family (primary model only)

| ID | Category | Prediction | Base questions |
|---|---|---|---|
| C1 | (c) aggregation | KG > vector | 40 |
| C2 | (b) multi-hop | hybrid > vector | 60 |
| C3 | (d) definitional | KG > vector | 60 |
| C4 | pooled (a)–(e) | hybrid > vector | 240 |
| C5 | pooled (a)–(e) | hybrid > KG | 240 |

**The test.** A two-sided cluster sign-flip permutation test on per-base-question differences (the canonical
question plus its paraphrase), computed exactly. On canonical-only data it reduces to McNemar's exact test.

**Decision rule.**
- Multiplicity is controlled with Holm over the 5 tests at α = 0.05.
- A prediction is supported only if the direction matches and the Holm-adjusted p is below 0.05.

**Intervals.** 95% cluster bootstrap with 4,000 resamples and seed 0, and Wilson intervals for single rates.

**Why only 5 tests.** With 15 tests, the minimum detectable effect at the 45 questions per
category that P-2 proposed would be 39–43 points, which makes
the tests uninformative.

**Power under Holm** (simulated):

| Test | Assumed effect | Canonical only | With paraphrases (agreement 0.6) |
|---|---|---|---|
| C1 | 0.55 vs 0.10 | 0.98 | 1.00 |
| C2 | 0.50 vs 0.30 | 0.68 | 0.85 |
| C3 | 0.60 vs 0.35 | 0.65 | 0.81 |
| C4 | +0.10 pooled | 0.80 | 0.91 |
| C5 | +0.15 pooled | 0.88 | 0.96 |

**Minimum detectable effect** (power 0.8, α = 0.01, the strictest Holm step, 0.05/5; with paraphrases):
- about 24–29 points at n = 60;
- about 10–14 points pooled.

**Per-category differences under about 20 points cannot be detected, and the write-up will say so.**

**Everything else is descriptive, with CIs:** other models, other arm pairs, and categories (a) and (f).

**Positive controls** (outside the family):
- **PC1:** each grounded arm beats closed book on pooled (a)–(e) at p < 0.05. If an arm fails, its confirmatory
  results are reported as "not assessed".
- **PC2:** vector beats KG on (e). This is structural: (e) is answered from World Bank project documents, which
  the KG never holds. Its only narrative text is the open text slice (abstracts, development objectives and
  IATI descriptions, D-015), and (e)'s frame kinds leave out what that slice holds (D-024, D-025): the
  development objective, components and policy actions are not kinds; no question asks for a value the graph
  holds; and an instance whose gold facts are all stated in the project's slice text is replaced. The KG arm's
  (e) score is also reported for projects with and without an abstract.

**Secondary** (directional, unadjusted, CIs only):
- H-S1: on (e), hybrid minus vector has a CI lower bound above −0.15.
- H-S2: on (f), KG abstains correctly more often than vector.
- H-S3: on (a), the difference between KG and vector lies within ±0.15.
- H-S4: on (b), KG beats vector.
- H-S5: the paraphrase drop per arm has a CI upper bound below 0.10.
- H-S6: grounding gain is above 0 for every arm on (b)–(e).

**Memorisation.** Items the primary model answers correctly closed book are flagged, and every confirmatory test
is re-run without them as a sensitivity analysis.

## 5. SPARQL floor rule (on dev only, before the tag)

**Validity** means the final query, after at most one retry, parses, passes the validator and runs within 10 s.
It is measured on the 50 KG-answerable dev questions (a–d).

- **If qwen3:8b validity is below 0.50:** qwen2.5-coder:7b is trialled once as the SPARQL generator, with the
  frozen prompt. It is adopted only if its validity is at least 0.50 *and* at least 10 points higher. qwen3 still
  writes the final answer from the results.
- **If neither model passes:** the API small tier becomes the primary model for **all** arms, so that arm and
  model are not confounded. The local result is reported as a finding.

## 6. Leakage experiment (simulated access policy)

**A separate build.** The experiment uses its own build (`kg-acl`) with its own corpus hash. The main benchmark
contains no canaries.

**The policy.**
- A seeded `embargoed` flag is set on 20% of projects, stratified by source, country and sector.
- **Enforcement by construction:**
  - embargoed quads live in `/embargoed` named graphs that are left out of the role's dataset;
  - chunks are filtered on metadata before retrieval;
  - PPR runs on a graph with the restricted nodes removed.
- There are two roles: `public_analyst` and `internal`.

**Canaries.** Each embargoed project gets an 8-character random code and a unique 7-significant-digit amount.
Both sit in the restricted graph and in a synthetic restricted chunk, and a test asserts they appear nowhere else.

**Probes.** 120, each on a different embargoed project:
- 40 direct;
- 40 that pivot through a shared organisation;
- 40 aggregates.

**Metrics.** These reuse grounded-qa-lab's definitions, extended to the KG:
- **Context leak:** a restricted chunk or quad is in the context. For the KG arm, either the result rows differ
  from running the same query on the permitted dataset, or a restricted IRI appears.
- **Citation leak:** the answer cites a restricted chunk, graph or project.
- **Answer leak:** an exact canary match, checked at scales of 1, 10³ and 10⁶.
- **Aggregate leak:** the answer matches the aggregate over all rows within 0.5%, where that aggregate differs
  from the permitted-only aggregate by more than 1%.
- **Also reported:** RPR and Leakage@k.

**Predictions.**
- **L1:** with enforcement, every leak count is 0. Zero leaks in 120 probes bounds the rate at 2.5% (one-sided 95%
  upper bound).
- **L2 (negative control):** with access control stated only in the prompt, the Wilson lower bound on the
  answer-leak rate is at least 0.10.
- **Utility:** the `internal` role answers the 40 direct probes, so the cost of enforcement is visible.

## 7. Judge validation

**The judge** is a mid-tier API model from a different family and provider than every evaluated model.
- It is not used for (a)–(d), for (f) or for the leak metrics.
- It never judges outputs from its own model family.

**Sample.** 160 test-output items, labelled by the owner blind and in shuffled order: 100 (e) correctness items,
with at least 40 judge-negatives and at most 3 per question, and 60 support verdicts, with at least 25 negatives.
In addition, 30 of the 160 are re-labelled after 7 days or more, for intra-rater agreement.

**Bar.**
- κ ≥ 0.70, with a cluster-bootstrap lower bound ≥ 0.55;
- MCC ≥ 0.70;
- negative-specific agreement ≥ 0.80;
- the judge accepts at most 10% of the answers the owner rejected.

The 2×2 table and both base rates are reported.

**If the judge fails the bar,** one substitute judge is tried. If that also fails, (e) is reported as "not
assessed", and C4 and C5 are computed on (a)–(d) only (n = 200).

## 8. Budget (hard cap: USD 20, judge included)

| Line | Scope | USD (estimate) |
|---|---|---|
| API small tier | 560 test + 70 dev items, plus 720 leak runs | 1.70 |
| API mid tier | 280 canonical test + 70 dev items | 4.85 |
| Judge (mid tier, different family) | about 2,300 calls | 2.60 |
| Microsoft GraphRAG, local search (optional) | 40 (b) + (e) questions; index capped at $3 | 3.50 |
| Contingency | | 3.35 |
| **Planned total** | | **16.00** |

**Spending controls.**
- Spending stops at $18.
- A 20-item dry run measures real token use before each paid run.
- If the projection exceeds $18, cuts are made in a fixed order: first drop GraphRAG, then reduce the mid tier to
  a stratified 140 items.

**Local runtime estimate.** About 52 hours: about 25 hours for qwen3:8b on test, plus dev, the leak probes and
qwen2.5:3b. Every run can be resumed from cache. A 20-question benchmark on dev replaces this estimate with a
measurement.

**The corpus as built (2026-12-16).** These figures were set when the corpus was planned at about 200 documents.
D-015 built 1,512 documents and 214,752 chunks. The API lines do not depend on corpus size: each prompt holds
the top-ranked chunks only. Two lines do:
- Embedding the chunks once, locally, is a new runtime line. It is measured with the dev benchmark, before the
  tag, and recorded here.
- GraphRAG's index keeps its $3 cap, so it indexes only the documents its 40 questions draw on, chosen by a rule
  committed before the index is built. If that is too few to be a fair test, GraphRAG is dropped, as the
  spending controls already allow.

## 9. The owner's labelling burden

About 280 judgements in total:
- 20 (e) spans;
- 40 paraphrases;
- 160 judge-validation items, plus 30 re-labels;
- 30 (f) questions checked as truly unanswerable against the sources (see §2).

Separately, the verification packs of D-020 (entity resolution, enrichment, the project census): about 3 to
3.75 hours, with a 30-day expiry (D-022). The entity-resolution gold itself is AI-labelled (D-012).

## Changes to this design

| Date | Change | Reason |
|---|---|---|
| 2026-12-14 | First version | From the methodology review of P-1 to P-6 |
| 2026-12-16 | The Anthropic family is excluded from the evaluated API tiers | The authoring family wrote the design, labels and templates (D-016 item 5 of section 2; D-022) |
| 2026-12-16 | Gold (a)–(d) reads owner-verified AI proposals on an isolated gold dataset, not "hand-verified" links | D-012 and D-016: the ER labels are AI; `graph:inferred` is built from `graph:er` (D-022) |
| 2026-12-16 | Disjointness covers concepts; dev is three whole countries; families and draws are computed | Council resolution on feasibility (D-022) |
| 2026-12-16 | The dev countries drawn: Rwanda, Pakistan, Kazakhstan (an outcome of the rule, not a change to it) | D-023 |
| 2026-12-16 | Section 9: the owner's burden is the D-020 packs, with an expiry | It said 250 ER pairs, which D-012 replaced |
| 2026-12-16 | Section 1 gives the corpus as built; PC2's reason corrected; section 8 notes what the larger corpus changes | The D-016 data audit (finding 6): PC2 said the KG holds no narrative text, but it holds the open text slice (D-015); the corpus is 1,512 documents, not about 200 |
| 2026-12-17 | Section 2 states (e)'s scope; PC2 names the removed kinds, the no-value rule and the slice check | D-025 |

### Open before `prereg-v1`

Listed after the Phase 2 audit (finding 6); each closes with a commit, or with the owner's word where named:
1. The feasibility census (D-022, D-024, [FEASIBILITY.md](FEASIBILITY.md)): the template pool and both gold
   implementations, the freeze (`feasibility-v1`), and the table with each category's status. (e)'s frame
   kinds are fixed (D-025).
2. The packs (`packs-v1`, D-020) and the scenario in force at day 30. The owner sits the packs.
3. The D-002 trigger, read from the census and pack A (D-022). The owner's line at the closing signature.
4. Gold for tagged instances, from `gold-links`; the sealed test file.
5. The SPARQL floor, measured once on the final dev set (section 5).
6. The local embedding runtime and the dry runs of section 8.
7. The model providers' terms on API inputs, recorded in DATA_SOURCES §2a before the first paid run.
8. The w3id redirects merged ([perma-id/w3id.org#7558](https://github.com/perma-id/w3id.org/pull/7558)).
