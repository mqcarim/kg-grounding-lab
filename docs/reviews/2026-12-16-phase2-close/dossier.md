# Council dossier: closing Phase 2 and opening Phase 3 of kg-grounding-lab

## Your role

You sit on a council that decides how to close Phase 2 and set up Phase 3 of a public research project. The owner's standard, in their words: "any decision should be made towards the most professional and most world class outcome.. longevity also to play a part". They want no gaps and no amateur spots. They will not start Phase 3 until Phase 2 is excellent.

Vote independently. You will not see the other members' votes. Disagree with the audits where your own reading of the repository supports it.

## The project

- Repository: the repository, public at github.com/mqcarim/kg-grounding-lab.
- It builds an institutional knowledge graph from open development-finance records (the World Bank, plus ADB, AfDB, EBRD and GCF through IATI). It adds 1,512 World Bank project documents, chunked locally.
- It will then compare four ways to ground an LLM, under a pre-registered protocol: vector RAG, KG QA (LLM-written SPARQL), a hybrid (GraphRAG-style), and closed book.
- Phases:
  - Phase 2 is the data: ingestion, entity resolution (ER), SKOS enrichment and documents.
  - Phase 3 is the pre-registration: the question set, the gold answers and the acceptance criteria, frozen as a `prereg-v1` tag.
  - Phase 4 runs the arms.
- Read README.md, docs/DECISIONS.md (D-001 to D-015), docs/EVAL_DESIGN.md (the Phase 3 draft), DATA_SOURCES.md and docs/ONTOLOGY.md as needed.

## The two independent audits of Phase 2 (both say "NOT YET, fixable")

- Data and method: audit-phase2-data.md
- Engineering and longevity: audit-phase2-eng.md

Read both in full.

Every finding that is a plain defect will be fixed anyway; you need not vote on those. Examples: wrong numbers in the README, CLI tracebacks, the fetcher caching error pages, missing CI gates, stale text in EVAL_DESIGN, the missing data licence notice. You vote only on the decisions below.

## Hard constraints (owner's rules; not negotiable)

- No money spent without the owner's explicit approval. The Phase 4 API cap is USD 20. Labelling by AI subagents in this environment costs nothing extra.
- No single download over 2 GB without asking.
- Public data only, licences respected. World Bank document text is local-use only (D-001; DATA_SOURCES §2a): never in git, never in the graph, never redistributed.
- Never work around access controls.
- Once tagged, a pre-registered criterion is changed only with the owner's approval, and every post-hoc change is marked as such.
- The owner chose AI labels as the answer key for ER (D-012) and "AI, then I spot-check 30" for enrichment (D-014), because the owner's own labelling time is scarce. The owner can still give some hours; each owner-hour you ask for is a real cost. Be specific about how many hours, and what an hour buys.
- The current machine has about 100 GB free. A local Ollama model (qwen3:8b, about 5.2 GB) is needed for the SPARQL floor rule on dev (EVAL_DESIGN §5). Installing it needs the owner's yes, because it is over 2 GB.

## Decisions to vote on

For each one: choose an option (or write your own), give at most 5 lines of reasoning, and name the evidence you checked (file:line or a command). Weigh three things: scientific credibility to a top-venue reviewer (for example the NeurIPS Datasets and Benchmarks track), professionalism, and longevity (5+ years).

**D1. Where gold answers for Phase 3 categories (a) to (d) get their ER and enrichment links.**
- (a) Owner hand-verifies every link a gold query can touch: all 115 merge groups plus the full mention set of each anchor organisation (about 1 to 2 hours), and all 223 enrichment decisions (about 1.5 hours). This keeps EVAL_DESIGN's "hand-verified" rule.
- (b) Gold uses AI-consensus links, consistent with D-012. The owner verifies a stratified sample (for example 60 ER groups and 60 enrichment decisions, about 1 hour), and the measured error rate is reported as a bound on gold noise.
- (c) Gold queries avoid ER and enrichment links entirely: anchors only through exact identifiers and registry crosswalks. This narrows categories (b), (c) and (d).
- (d) A hybrid of the above.

**D2. Whether ER merges are applied in the main graph.**
- (a) Apply resolver v2's clusters in a separate named graph (`graph:er`), each link carrying its method and probability; the arms see them.
- (b) Apply only owner- or AI-verified merges.
- (c) Do not apply any; leave ER as a measured, separate artefact.
Note that the multi-hop competency question CQ02 returns 0 rows today because of this.

**D3. The D-002 cross-source project census and widening trigger**, which was pre-registered and never evaluated.
- How should project matches be found (exact references first, then candidate pairs) and confirmed (owner, AI two-rater, or both)?
- If the trigger fires (fewer than 40 confirmed cross-source project matches), D-002 says widen the scope. That is a large re-fetch. Should it be honoured as written, or amended now, before Phase 3 and marked post hoc?

**D4. The ER recall claim.**
- (a) Label 1,500 to 2,000 more pairs with AI in the never-scored strata, as a marked post-hoc addendum to D-013, and report the new interval.
- (b) Narrow the claim only: recall among scored and similar-name pairs, with the floor printed.
- (c) Both.
- Also: report an entity-clustered interval?

**D5. Conventions that the Phase 3 gold depends on.** Choose one for each:
- (i) Sums across currencies (USD, XDR, EUR, KZT): convert (whose rates, which date?), or sum per currency only.
- (ii) ADB activity against project: add the ADB project number to the graph and count projects, or count activities.
- (iii) Multi-country records: count fully in each country, or exclude from country aggregates, or split.
- (iv) IBRD/IDA against "World Bank", and AfDB against the African Development Fund: one consistent rule.

**D6. The persistent namespace.** All IRIs are now `https://mqcarim.github.io/kg-grounding-lab/...`, hashed into every build and, from Phase 3, into every gold answer.
- (a) Move to `https://w3id.org/kg-grounding-lab/` now, before Phase 3. This needs a pull request to the w3id.org repository from the owner's GitHub account.
- (b) Keep github.io.
- (c) Another option.

**D7. Archiving for longevity.** The raw inputs (634 MB) exist only on this laptop.
- (a) Zenodo deposit of the open-licensed raw files plus a GitHub release; Zenodo needs the owner to log in once.
- (b) Attach the open raw files to a GitHub release only.
- (c) Software Heritage plus a release.
- Also: whether to keep a private encrypted off-site backup of the local-use documents (allowed? where?).
- Also: whether to commit the per-document chunk lists (ids, offsets and hashes, no text; about 20 to 30 MB).

**D8. The `verify/` property ledger.**
- It holds 61 tracked files, written by an outside tool (`100x`) whose hash cannot be recomputed from the repository.
- (a) Commit an in-repository checker and a README that make it reproducible.
- (b) Remove it from the repository.
- (c) Keep it as is.

**D9. Refactoring before the freeze.** Split er.py (1,247 lines), type the pipeline's state, centralise the paths, pin the embedding model revision, fix the sdist: now, or later?

**D10. Python 3.12 pin** (end of life October 2028): widen to 3.12 and 3.13 now, with CI proving the same build hash? Or keep the pin?

**D11. The order of work and the gate.** What exactly must be true for Phase 2 to be declared excellent, and who declares it: a fresh re-audit by a different model, the owner, or both? List the gate as checkable criteria.

**D12. Anything the audits missed** that a world-class reviewer would flag. Name at most 3, with evidence.

## Output

- Write your vote to vote-<your lens>.md and return it as your final answer.
- Start with a one-line summary of your positions.
- Read-only: do not edit, create or delete files in the repository; do not run git commands that write; no network.
- Never quote text from files under data/raw or data/interim (local-use documents).
