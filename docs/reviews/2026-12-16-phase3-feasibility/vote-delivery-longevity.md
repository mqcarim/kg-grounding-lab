# Vote: owner time, delivery and longevity lens (model: Fable 5.2)

Repository read at HEAD `4719b51` (tags `v0.5.0`, `census-v1.2`, `er-addendum-v1` present; tree clean but for this
folder). Read-only. Disclosure: I am a Claude-family model, as are the raters and the chair; my agreement is not
independent evidence. Counts below are mine, from `uv run kglab query` and from `data/er`, `data/enrich`,
`data/census`. No document text was opened.

Principle I vote by: an owner hour is spent once. Nothing the council decides may cause a pack to be built,
verified and then invalidated, and nothing may wait on a pack that can proceed without it.

## F1. The feasibility census: option (a), with a headroom rule and a per-pack price

- **(a).** A deterministic `kglab feasibility` whose output is committed (`data/feasibility/`) and re-checked in CI
  with a `--check` mode, as `kglab addendum --check` is (DECISIONS.md:1074). Option (b) cannot name anchors or a
  whitelist, so it cannot freeze the packs; it would be redone.
- **Templates are drafts, bounded.** The pre-registration may drop, reword or narrow a template, each change
  logged. It may **not** add a template that needs a link outside the frozen anchors and whitelist; such a
  template goes to a flagged descriptive stratum. This is what stops a second pack round.
- **Headroom.** A category passes only at 12 candidate test families (1.5 times the 8 required) under "owner
  verifies all", so later drops do not reopen the packs. Report 8 to 11 as "reached, no margin".
- **One extra output for the owner:** per pack, families and instances unlocked per estimated owner minute, and
  a fourth scenario, "pack A and the enrichment whitelist, no pack B". The owner then sees what each sitting buys.
- **Who writes:** the Claude maintainer. These are gold-query shapes, not question wording; authorship is
  disclosed and resolution §2 item 5 already keeps the family out of the confirmatory tiers. Waiting for another
  family would stall stage 3 for no checkable gain.
- Evidence: no `feasibility` subcommand exists (`src/kglab/cli.py:752-857`); no `acceptance.yaml`; EVAL_DESIGN.md
  change log has one row (line 247); split table EVAL_DESIGN.md:42-56.

## F2. Anchors and the split

- **Choice: rule-based eligibility, then a seeded stratified draw.** Eligible = the entity gives a non-empty,
  unambiguous answer in at least 3 templates. Draw by seed 20261216, stratified by source combination and
  region. Publish the eligible pool size beside the draw. Greedy coverage is rejected: it picks the best-linked
  entities and nobody can re-derive why.
- **Split by a stable hash**, `sha256(seed | source identifier)`, 4 to 1 as the table is (280:70). A hash survives
  rebuilds and new records for years; a shuffled list does not. ADB is assigned by source project (388), never by
  activity (557). A confirmed census operation goes whole to one split.
- **Pack B: 30 anchor organisations, 24 test and 6 dev**, drawn in a fixed order. The tool prints the candidate
  rows per anchor before the freeze; if the total passes about 600 rows (60 minutes at 6 seconds a row), anchors
  are cut from the end of the draw order. Owner time is the binding constraint, and the cut needs no judgment.
- **Disjointness is on the slot entity**, not on everything an answer touches. Documents inherit their project's
  split. The five publishers and the group-level funders are declared glossary entities, exempt when they appear
  as reporter or funder. The tool reports how many test instances have a dev anchor in their answer set.
- Evidence: 690 resolved organisations, 400 with one project, 178 with 2 to 4, 93 with 5 to 19, 19 with 20 or
  more; 66 seen in two or more sources (my queries). Connected components would not split: `financedBy` has
  1,318 uses and the funders are few (not counted by me). The 30 largest clusters hold 639 of 2,080 mentions (`data/er`), so a
  random draw over all 690 would waste the pack on single-mention names. 573 organisations are `er-unmerged-2`
  singletons; only 8 rest on a crosswalk method.

## F3. The enrichment whitelist

- **Every decision any candidate template instance crosses, dev and test, reserve templates included.** Dev gold
  feeds the few-shot examples and the SPARQL floor; a test-only list would also need a second sitting if a
  template moves split.
- **Crossing is computed as a closure.** A template that quantifies over a DAC code or family crosses every
  concept whose key label, or either rater's label, falls in that family, **and every non-link** of a concept
  used in the same World Bank sector family. A wrong non-link changes a count as surely as a wrong link.
- **Non-links: yes.** Three energy codes with no link carry 162 of 434 energy uses.
- **Expected size 80 to 100, hard cap 110.** If over, templates are dropped, not concepts. With the random 40
  and 10 decoys that is at most 160 items, inside the 45 to 60 minutes of Ask 4. All 62 sector concepts belong
  on it if any sector-family template survives; themes only where a template names them.
- Evidence: 223 decisions, 62 sector and 161 theme (`data/enrich/concepts.jsonl`); 56 labelled `none`; 44 not on
  an `agreed` basis (`links.jsonl`). Energy: LZ 84, LP 61, LC 17 uses, all `none`; 162/434 = 37%. Concepts with
  at least 20 uses: 98, covering 88% of uses, so a cap near 100 loses little.

## F4. The D-002 trigger: decided now for both outcomes, option (b)

- **At least 40 confirmed:** the trigger has not fired. Scope stays. Cross-source project questions are a
  normal family set, limited by the confirmed operations.
- **Below 40:** the trigger has fired and is reported as fired. **The scope is not widened for `prereg-v1`.**
  Cross-source project questions are a smaller, flagged, descriptive stratum capped at the confirmed matches.
- **The widened census of D-018 still runs offline, AI-rated, as descriptive evidence** ("widening would have
  added N accepted pairs"). It decides nothing. If it shows 40 or more, not widening is recorded as a marked
  post-hoc departure from D-018's default, with this reason: widening is named work for a later benchmark version.
- **Reasons.** Widening reopens ER, enrichment, the document selection and every hash one day after 0.5.0 was
  tagged. It would void pack A's 115 groups after the owner verified them, or hold all packs until a second
  census is rated and confirmed. Either way the owner pays twice. Deciding "no widening" in both branches also
  frees question drafting now, because D-002 forbids questions only before the decision, not before the count.
- **The owner's own word:** yes, one line, not a sitting. D-016 (approved in full) said this could not be
  delegated; the later delegation is recorded verbatim in a new decision, work proceeds on it, and the Phase 2
  closing signature (Ask 9) carries a yes or no on this line. An owner "no" means widening after `prereg-v1`
  planning restarts; the cost is stated to them in that line.
- Evidence: D-002 says widening "is proposed", owner decides (DECISIONS.md:79-84); D-018 default and "decides in
  writing either way" (977-982). 34 accepted, 24 review, so 40 needs 6 of the 24 (`data/census/summary.json`);
  19 of the 34 are ADB with EBRD, 17 operations. Rating 2,794 pairs took 112 sessions, 12 stopped by the usage
  limit (1005-1008). The store holds 0 `ProjectMatch` today (query), so no cross-source question can be drafted yet.

## F5. A category that falls short: a fixed ladder, applied mechanically

1. Fill from families whose dependency is `none` or `registry-exact`.
2. If "owner verifies all" still gives fewer than 8 test families, or fewer than two thirds of the planned base
   questions, the category is **reported as descriptive and its confirmatory test is "not assessed"**, declared
   in the pre-registration before any system runs. Holm stays over 5, the conservative choice.
3. Between two thirds and the full count: run at the reachable n, with the power table recomputed and printed.
- **Never:** merge categories, lower the 8-family floor, or redesign a category around what the graph happens to
  hold. Those change the hypothesis after the data was seen.
- The same ladder is re-applied after the verdicts arrive, with no new council sitting.
- (d): policy-marker families are capped at one or two (40 GCF projects carry all 65 significance values, my
  query). Taxonomy families over `skos:broader` (271 triples) and the published code lists need no enrichment
  link, so (d) should pass on `none` items; the tool must show it. (b): only publisher-reported shapes are
  `none`; any count over an organisation's projects needs pack B, because 573 singletons may hide a miss.

## F6. Pack timing and the owner's absence

- **Proceeds now, with no verdict:** templates and the census; question wording for dev and test families tagged
  `none`; the arm datasets (named-graph lists, fact sheets, validator, PPR); the second gold computation from the
  normalised tables (resolution §2 item 2); scoring code; a runtime benchmark and a *pilot* SPARQL floor on
  `none` dev items; stages 5 and 6 preparation (redacted IATI, `fetch --from-archive`); `acceptance.yaml` in draft.
- **Waits:** `gold-links`; gold for any tagged item; the `ProjectMatch` rebuild (the second and last hash
  change); the official SPARQL floor (it must cite the final build hash); the cross-source stratum; `prereg-v1`.
- **Order of the owner's sittings, by what a minute buys:** (1) the 14 addendum pairs, shown first in pack A,
  about 5 minutes, settling recall 0.73 against 0.58; (2) the rest of pack A; (3) the enrichment whitelist;
  (4) pack B; (5) the census pack; (6) the random 40. Each pack saves and resumes, and a partial file is valid
  (D-020: a skipped item stays unverified).
- **Amend D-020 with a clock.** Packs are tagged `packs-v1` and delivered with a date. After 21 days a pack not
  returned counts as declined **for `prereg-v1`**, and D-020's fallback applies mechanically with F5's ladder.
  Verdicts that arrive later are ingested as `gold-links` version 2 in a marked post-hoc release; they never
  change the confirmatory set. Confirm the rest of D-020's fallback as written.
- Evidence: D-020 covers "declines", not silence (DECISIONS.md:1142-1144). `tools/labelling/label.html` already
  saves to `localStorage` and exports a file, so the pack tools extend existing code. Hash rule: resolution §4.

## F7. What the plan misses (ranked by cost if left alone)

1. **No expiry on packs.** A pack unanswered stalls stage 4, the Phase 2 gate (line 5) and `prereg-v1` with no
   rule to move on. Fix in F6. Evidence: DECISIONS.md:1142-1144; resolution §5 item 5.
2. **Freezes have no third-party timestamp and no DOI yet.** `CITATION.cff` and README hold no DOI, SWHID or
   Zenodo reference (grep, no match); a void tag `census-v1.1` already shows a tag can be pushed in error. Request a Software
   Heritage save for each freeze tag the day it is pushed (no login needed), and for `packs-v1` before delivery.
3. **The local model is not pinned by any recorded digest, and `ollama` is not on the PATH here** (`which
   ollama`: not found; no digest in `docs/`, `config/` or `pyproject.toml`). EVAL_DESIGN.md:27-28 promises a
   pinned digest. Record the tag, digest, file hash and Ollama version now, through its HTTP API, without
   touching the owner's containers. A tag re-pointed upstream in five years is otherwise unrecoverable.
4. **No ledger of total owner hours.** EVAL_DESIGN.md:241 still says "about 250 entity-resolution pairs are
   labelled" (superseded by D-012 and D-020) and line 60 says "hand-verified". Phase 2 packs (about 3 to 3.75
   hours) and Phase 3 and 4 (about 280 judgements, lines 235-239) are stated in two documents. One table, kept
   current, lets the owner plan and lets a reader audit the human evidence.
5. **The widened census has a capacity cost nobody priced.** At the measured rate (2,794 pairs, 112 sessions,
   12 usage-limit stops) it competes with the question work for the same account. Under F4 it is descriptive,
   so it runs last and may be cut to the co-financing tier plus a seeded sample, marked as such.
