# Council dossier: the feasibility census, the anchors and the owner packs (Phase 2, stage 3)

## Your role

You sit on a council that settles how kg-grounding-lab finishes stage 3 of the Phase 2 close plan and sets up
Phase 3. The owner's standard, in their words: "any decision should be made towards the most professional and
most world class outcome.. longevity also to play a part", and now "make sure the quality is excellent". The
owner has delegated every open decision to this council and its chair (Fable), and asked the maintainer to keep
going without waiting. What only a human can do (the verification packs, logins, the backup key, the closing
signature) is still left to the owner at the end.

Vote independently. You will not see the other members' votes. Disagree with earlier papers where your own
reading of the repository supports it.

## Read first

- The approved resolution that governs this work: `docs/reviews/2026-12-16-phase2-close/resolution.md`
  (sections 1 D1 and D3, 2 items 2 to 5, 3 Asks 3 to 5, 4 stage 3, 5, 6).
- `docs/DECISIONS.md` D-016 to D-020 (D-020 defines the owner packs, decoys and blinding; D-018 the project
  census; D-019 the recall addendum).
- `docs/EVAL_DESIGN.md`: the Phase 3 draft (categories (a) to (f), the split table in section 2, families,
  disjoint anchors, gold answers).
- `README.md` (current state and numbers), `docs/ONTOLOGY.md`, `tests/cq/` (the twelve competency questions),
  `data/census/summary.json`, `data/er/summary.json`, `data/enrich/evaluation.json`.

You may run read-only commands: `uv run kglab query "<SPARQL>"` (it opens the store read-only), `git log`,
`grep`, and Python that reads `data/normalised/`, `data/er/`, `data/enrich/` or `data/build/`. Do not open
`data/raw/`, `data/interim/` or `data/documents/` text, and never quote World Bank document text: it is
local-use only (DATA_SOURCES §2a). Write nothing but your own vote file.

## Where things stand (2026-12-16)

- Release 0.5.0 is tagged and pushed: the w3id namespace, `graph:er` (resolver version 2 applied with method,
  version and probability), ADB project nodes, the D5 conventions. CI is green.
- The project census (D-018) is AI-rated: 34 pairs both models accept (17 operations), 24 split, 2,436
  rejected; the trigger of D-002 (40 confirmed cross-source matches) fires unless the owner's confirmation of
  the split pairs reaches 40.
- The recall addendum (D-019, post hoc) is labelled: frame-wide recall 0.729, exact floor 0.620.
- Enrichment: 167 links of 223 concepts (D-014), AI consensus; owner verification pending.
- No owner pack has been built. No question, family or anchor has been written. `qwen3:8b` and `qwen2.5:3b`
  are already installed in Ollama on this machine (no download needed).

## Hard constraints (not negotiable)

- No money spent. The Phase 4 API cap stays USD 20.
- No single download over 2 GB without asking.
- Public data only, licences respected; World Bank document text is local-use only.
- Never work around access controls.
- A freeze (protocol, sample, pack definition, anchors) is committed, tagged and pushed before any label or
  verdict under it exists. Every post-hoc change is marked.
- The resolution says the D-002 trigger decision "cannot be delegated". The owner has since delegated all
  decisions to this council. Treat that as the owner's instruction, but say plainly in your vote whether any
  part should still wait for the owner's own word.

## Decisions to vote on

For each one: choose an option (or write your own), give at most 6 lines of reasoning, and name the evidence
you checked (file:line, a command and its output). Weigh scientific credibility to a top-venue reviewer (for
example the NeurIPS Datasets and Benchmarks track), professionalism, owner time, and longevity (5+ years).

**F1. What the feasibility census is.** It must show, per category, whether the split table of EVAL_DESIGN
section 2 can be reached (at least 8 test families per category, at most 8 instances per family, disjoint
anchors between dev and test). Options:
- (a) A deterministic tool (`kglab feasibility`) that enumerates candidate *family templates* (gold-query
  shapes, written now as SPARQL with a parameter slot) and counts the anchors that give a non-empty,
  unambiguous answer, with each instance's dependency tag (`none`, `registry-exact`, `er-verified`,
  `enrich-verified`) and its required verified items; scenarios computed for "owner verifies all", "owner
  verifies pack A only" and "owner verifies nothing".
- (b) A count of what the graph could support, without writing templates (cheaper, less binding).
- (c) Your own.
Say also: are the templates written now part of the frozen Phase 3 design, or drafts that the pre-registration
may change? Who may write them (the authoring model family is Claude; D12 item 5)?

**F2. Anchors and the dev/test split of anchors.** How are anchors chosen and assigned (seeded random,
stratified by source and country, or greedy for coverage)? How many anchor organisations go into ER pack B (D-020
says at most 30)? How are projects, organisations and documents kept disjoint across splits when one project
links to several organisations?

**F3. The enrichment whitelist.** Which D-014 decisions go on it: every decision any template instance crosses,
or only those crossed by test instances? Include non-links (as D-020 says)? Expected size?

**F4. The D-002 trigger.** The owner's census confirmation (pack, D-020) is pending. Decide now, in writing, what
happens for each outcome: confirmed count at least 40; below 40. Options for "below 40": (a) widen the scope as
D-002 says (a re-fetch; ER, enrichment, documents and every hash reopen); (b) do not widen, and record
cross-source project questions as a smaller, flagged stratum, marked as a post-hoc departure from D-002; (c) a
bounded widening (name it). Does any of this need the owner's own word?

**F5. Category feasibility risks.** The resolution flags category (d) (policy markers exist for 40 GCF records
only; 37% of energy-sector uses have no DAC link) and category (b)'s dependence on ER. If a category falls
short, what is the rule: merge categories, change family counts, redesign the category, or report it as not
assessed? Decide the rule now, before the census runs.

**F6. Pack timing and the owner's absence.** Packs are built after the freeze. The owner may take days or weeks
to return them. What does the maintainer do meanwhile (draft the question families? dev questions? the SPARQL
floor on dev?), and what must wait for the verdicts? What happens if a pack is never returned (D-020 states
fallbacks; confirm or amend)?

**F7. Anything the plan misses.** At most five items, ranked by cost if left alone, each checked against the
repository.

## Output

Write your vote to `docs/reviews/2026-12-16-phase3-feasibility/vote-<your-lens>.md`: a heading with your lens and
model, then F1 to F7, each with the option, reasons and evidence. At most about 120 lines.
