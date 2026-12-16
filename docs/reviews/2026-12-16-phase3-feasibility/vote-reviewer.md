# Vote: sceptical top-venue reviewer (NeurIPS Datasets and Benchmarks lens), Sonnet 5.5

Disclosure first: I am a Claude-family model, as are the chair, the design author, both label raters and both
auditors (resolution.md:5). My agreement with other members is not independent evidence. I read the dossier,
resolution.md, D-018 to D-020, EVAL_DESIGN.md, `data/census/summary.json`, `data/enrich/evaluation.json`,
`data/er/summary.json`, README, and ran `uv run kglab query` (1,404 `kgl:Project`; 4,036 `resolvedTo` links).

## F1. What the feasibility census is: option (a), with a binding rule

- Choose (a). Option (b) is a promise nobody can falsify. A reviewer wants a table that says "category X: n
  anchors give a non-empty, unambiguous answer under scenario S", computed by code that is committed.
- Templates written now are a **frozen draft**: committed and tagged (`feasibility-v1`) before the census runs.
  They become part of `prereg-v1` only for the families actually used; families may be added or dropped
  between the census tag and `prereg-v1`, each change logged as a change, never silently. Anything dropped
  after seeing dev results is logged with its reason.
- Who writes: Claude may draft the shapes (it already designed everything, resolution.md:5), but the dependency
  tags and "unambiguous answer" rule are computed by code, not judged. Add a second check that is not a
  Claude family model: have the owner (or a non-Claude local model, no cost) sanity-check 10 question texts
  per category for naturalness. Say plainly that the author family wrote the questions; EVAL_DESIGN §2 line 52
  only excludes the *evaluated* models for paraphrases, not the authoring family (resolution D12 item 5, still
  open: EVAL_DESIGN.md:33-38).
- Concern a reviewer will raise: gold queries and the kg_sparql arm run over the same graph and the same
  ontology (resolution D12 item 2). The census must also emit, per instance, an independently computed answer
  from the normalised tables (no SPARQL); count only instances where both agree.

## F2. Anchors and the split of anchors: seeded random within strata, disjoint by connected component

- Do not use greedy-for-coverage: it picks the easiest anchors and biases every category toward
  well-resolved entities, which inflates KG results (selection on the outcome-adjacent variable).
- Choose seeded random, stratified by source and country, among anchors with a non-empty unambiguous answer.
  Seed and population list are frozen in the commit.
- Disjointness: build a graph linking every project, organisation, document and cluster that shares an entity
  (via `hasParticipation`/`resolvedTo`, document ownership, and accepted `ProjectMatch`), take connected
  components, and assign whole components to dev or test. Large components (a development bank financing
  hundreds of projects) will go wholly to one side; report that this restricts test anchors and does not
  hide it. Large organisations like the World Bank cannot be "disjoint" at all, so the rule must be on
  anchored entities in the question, not on every entity touched. State that interpretation explicitly, since
  EVAL_DESIGN.md:56 is ambiguous.
- ER pack B: up to 30 is correct. Do not shrink it to fit owner time without recording that category (b)
  shrinks; choose anchors that serve (b) first, since the 6 registry organisations alone (resolution.md:148)
  are too few.

## F3. Enrichment whitelist: every decision any template instance crosses (dev and test), non-links included

- Test-only is tempting but leaves dev gold crossing unverified links, so dev-tuned prompts and the SPARQL floor
  rule (EVAL_DESIGN §5) would be measured on a gold that has not been verified. A reviewer reads that as gold
  leakage of AI error into model selection.
- Include non-links (energy LZ, LP, LC), as D-020 states: otherwise "unanswerable because no link" questions
  rest on an unchecked absence.
- Size: 223 concepts total (`data/enrich/evaluation.json`: concepts 223, links dac3 54, dac5 113, none 56). A
  whitelist over 100 is likely; it is cheaper for the owner to verify all 223 (about 35 extra minutes, resolution
  D1) than to defend a partial whitelist. I recommend the whole 223 if the whitelist exceeds about 120.

## F4. D-002 trigger: write the rule for both outcomes now; do not widen below 40; owner's word on the count

- Confirmed count >= 40: the trigger fires; D-018 line 977-982 already says widening is proposed and the
  default is not to widen unless the widened census reaches 40. State that this still needs the owner's written
  decision, as D-018 itself says (DECISIONS.md:973-975).
- Below 40 (the likely case: the AI key has 34 accepted pairs, 24 split, `data/census/summary.json`; 17
  operations): option (b). Do not widen. Record cross-source project questions as a **small, flagged,
  descriptive stratum** outside the confirmatory family, marked as a post hoc departure from the letter of D-002.
  A top-venue reviewer prefers an honest small stratum to a re-fetch that reopens every hash after the freeze.
- Option (a) re-fetch is acceptable only if the owner chooses it before any gold is built; it must not be
  done after dev results. Option (c) bounded widening invites the garden of forking paths; reject.
- Needs the owner: yes, the final decision is listed as non-delegable (resolution.md:159). The council can
  pre-write the default, and the owner confirms it with the count. I would not treat the delegation as covering
  this one: it is the one choice made after seeing a count.
- Note: with 17 operations, no category can draw 8 families x several instances from cross-source projects.

## F5. Category shortfall rule: report "not assessed" first, merge only by pre-stated rule

- Rule, fixed now: if a category cannot reach 8 test families with at most 8 instances, **do not redesign it
  after the census**. Options in order: (1) reduce the number of instances only if the total stays >= 24 per
  category and the MDE statement is updated; (2) if under 24, drop the category from the confirmatory family
  and report it as "not assessed", with the shortfall in the paper; (3) never merge categories to rescue a
  confirmatory test (C3 is category (d) only, EVAL_DESIGN.md:91).
- Category (d): policy markers for 40 GCF records only. A claim "KG > vector on definitional questions" built on
  40 records of one funder is a one-publisher result; a reviewer would discount it. I recommend dropping C3 from
  the confirmatory family if (d) draws on under 8 families from two or more sources, and replacing it with a
  descriptive result. The pre-registration may change **before** the tag, so do this now, not after dev.
- Category (b): ER-dependent items carry tag `er-verified`. If pack A/B are declined, (b) shrinks to registry
  exact items only; the same rule applies.
- Power: EVAL_DESIGN.md:119-123 admits tests below 20 points are undetectable at n=60. At n below 40 the test is
  uninformative; say so in the rule.

## F6. Pack timing and the owner's absence

- Meanwhile (allowed, no verdict needed): freeze templates, anchors and whitelist; build the harness; run the
  SPARQL floor on dev with the AI-only gold clearly marked "unverified" and never used for decisions that
  affect the test split other than the floor rule; write the independent no-SPARQL answer computation (F1);
  draft question text.
- Must wait for verdicts: any `er-verified` or `enrich-verified` gold; any claim about ER precision beyond
  "AI-rated"; the `prereg-v1` tag.
- If a pack is never returned: confirm D-020's fallbacks. In addition require that the paper state the result
  as "no human verification of ER or enrichment; one human rater at most", and drop the word "verified" from
  every table. A benchmark whose gold is entirely AI-labelled by one family is the most likely rejection
  reason; a benchmark with one human rater is a lesser, disclosable weakness.
- Ask: a no-cost second rater of a different family (resolution Ask 10) for the anchor mention sets; report
  agreement on a subset of at least 30 items so there is some inter-rater figure.

## F7. Missed items (ranked by cost)

1. **Gold and arms share one family and one implementation.** README:391-395 and resolution.md:5 say so. Add a
   non-Claude check for question text and the no-SPARQL recomputation. Cost if ignored: rejection.
2. **EVAL_DESIGN still says "hand-verified" links (EVAL_DESIGN.md:60)** while the plan makes them
   "owner-verified AI proposals" (resolution D1). Correct the text before the freeze, or the pre-registration
   says something the data does not do.
3. **Anchoring in the packs.** Decoys measure attention only (D-020). Publish decoy catch rate and the number
   of items the owner changed; if the owner agrees with the AI on over 95% of items, say that anchoring cannot
   be excluded.
4. **Contamination of closed-book.** The data is public and the qwen3 knowledge cutoff is unknown to the
   design; EVAL_DESIGN.md:140-141 has the sensitivity re-run but no threshold. Pre-register the share of
   items flagged as memorised at which a category is declared contaminated.
5. **Frame sizes versus anchors.** 1,404 projects and 2,080 mentions give few anchors per source after
   disjointness; check that test families are not dominated by one source (World Bank), or the "multi-source"
   claim fails. Report per-source counts in the feasibility table.
