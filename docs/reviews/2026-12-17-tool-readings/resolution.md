# Resolution: the feasibility tool's readings (chair: Fable 5.2)

Date: 2026-12-17. State read: HEAD `ceba4e1`, read-only. No template has been counted: `families.jsonl` and `instances.jsonl` are empty, and the only templates are 8 draft (a) files.

Disclosure: the chair and both members (Opus 5.5, Sonnet 5.5) are Claude-family models, and so is the maintainer. Agreement among us is not independent evidence.

Authority: the owner's delegation recorded in D-022.

**Chair's checks** (code read, nothing run, no count recomputed):
- `Links.matches` logs a lookup only inside the loop over accepted pairs (`links.py:205-213`). A miss logs nothing.
- `tags.derive` adds an anchor for an unmerged organisation only when the answer type is `value` (`tags.py:43, 96-97`).
- `run.census` checks duplicates before the anchor discard, in template-id order (`run.py:237-251`). `Census.discarded` is not printed by `table.py`.
- The floor reads `base_families` (drawn only, `ladder.py:189-190, 201, 232`). `Rung.status` carries no dev result (`ladder.py:107-113`).
- `whitelist.py:74` drops the highest `(family_digest, template)` first and stops silently when no theme-crossing template is left.
- `world.facts` gives `mixed` as one source (`world.py:78`). The full-graph path returns only "gives nothing" (`world.py:93-96`).
- **New, found by the chair, read and not run.** The per-instance rerun (`instances.py:248`) stands in only the instance's required items. An unmerged organisation's resolver links sit in that organisation's own `er` item (`standins.er_items`). So a set or count read through `resolvedTo` with an unmerged member, which names no item for it, should fail `guard` today. If that is right, the gap in methodology G3 and reviewer G1 gives no wrong available gold today. It hides a loss inside the guard counts instead, and the line of D-024 Q3 "unmerged members need nothing" never takes effect. Ruling G-org below is correct under either outcome.
- Not rechecked: the 88 exposed census units and the 329 and 327 title counts. The maintainer recounted the first; the methodology member counted the second.

**One principle used throughout.** D-022 F2 says every draw uses the digest. So no order in the tool may follow a name the maintainer chose (R9, W).

---

## Rulings on the readings

### R1. Confirmed, and widened by G-org
**Reading** of D-024 Q3.
- A resolver lookup that lands on an unmerged organisation needs that organisation's anchor (`anchor:<org>`, pack B). This holds whether or not the organisation is the answer.
- G-org below extends it to every answer type.
- The route tagged `none` stays: the printed name, read through `orgMention` and `mentionName`, with a frame that says "named on the record as".
- The table reports, per category, the instances that need an anchor for an organisation that fills no slot, and how many survive R8. It says in words that such an instance survives only when its organisation was also drawn as a slot anchor.

No dissent.

### R2. Overturned
Both members voted to overturn. Three parts.

1. **Amendment (a new loader rule).** The loader refuses a template if:
   - its answer is `absent` and its gold query names `kgl:correspondsTo` or `kgl:matchedProject`; or
   - its gold query names either predicate inside NOT EXISTS, MINUS or OPTIONAL.

   Reason: "record X corresponds to nothing" also rests on the 2,736 pairs the AI rejected, which the owner never sees. No item can verify it.
2. **Reading of F1** ("derived from what the instance reads"). `Links.matches(X)` logs a `match` lookup for every pair of the census pack that touches X: accepted, review or near miss. This is how a D-014 non-link is already logged.
   - The census pack's items become every accepted, review and near-miss pair. Review and near-miss pairs stand in as non-matches.
   - The table's census item count and unlock figures change, and the table says so.
   - The table states that the census pack verifies the pairs shown, not that no match was missed.
3. Option (d), a flag only, is rejected. A flag lets wrong gold stand.

Chair's addition: part 2 covers positive answers too. A set or count of the records matching X is wrong if the owner accepts a review pair that touches X.

Dissent: none on the direction. Methodology would keep an absence template in the descriptive stratum under option (b). The chair refuses it, for the reason in part 1.

### R3. Confirmed
**Amendment to F2** ("the rest is the family's reserve"). The cap of 8 holds over a family's drawn and reserve instances together. Instances past the eighth are listed "beyond the cap" and are never offered.

Reason: the ladder fills from the reserve, so an uncapped reserve breaks "never more than 8". Capping at fill time instead would enlarge the whitelist closure.

Dissent: the reviewer calls this a reading. It is logged as an amendment because that costs one line.

### R4. Confirmed, on three conditions
**Reading.**
1. FEASIBILITY says the exemption touches (f) only, because check 2 rejects every other empty answer.
2. Every accessor logs a lookup on a miss. R2 part 2 fixes the one that did not. A test covers each accessor.
3. The table counts the (f) instances tagged `none` whose gold query names a link predicate.

See G7 for the scenario check.

### R5. Confirmed, both parts
- Part 1: one universe for projects and ADB activities. **Reading**, stricter than the text. Separate universes would pass 2 more records, and those 2 are the titles a reader cannot tell apart.
- Part 2: a record that names a dev and a test country is test only, beside a test country. This is F2's own text.
- The count of test answers that touch a dev entity stays in the table, per category.

No dissent.

### R6. Part 1 amended. Part 2 confirmed
**Reading**, chosen before any count exists.
- **Part 1.** Under a scenario, a test family counts toward the floor of 8 and toward the family status when both hold:
  - it is a family of non-reserve templates;
  - it holds at least one instance in the selected test set after the fill, either a drawn instance or one from its own reserve.

  A family of reserve templates never counts. The same rule gives the dev count of 2.
- The table prints both numbers: families with an available drawn instance, and families counted by this rule. The step is still "filled" whenever any instance was filled.
- Reason: the floor exists because families are the effective sample (F7.2), and the analysis sees the families that are run. Which of a family's hashed instances were drawn first is luck.
- **Part 2.** A reserve family qualifies for the fill only if the union of its placed instances' tags is within `none` and `registry-exact`.

Dissent: the reviewer would keep the tool's part 1 as the harder reading, because the amended one can raise a status. Answer: it counts only main families that are in the test set, and the other number is printed beside it.

### R7. Confirmed, with the label fixed
**Reading.**
- The test split alone decides the step. Dev never makes a category "not assessed".
- When dev has under 2 families, or is under its planned count after the fill, the status string is "<step>, dev short". This holds in `Rung.status`, `table.json` and `TABLE.md`.
- The word "feasible" is never printed alone for a dev-short category, so F5's definition of the term is unchanged.
- `prereg-v1` says that a dev-short category's few-shot examples and SPARQL floor rest on fewer items.

Dissent: the reviewer would log this as an amendment.

### R8. Confirmed, with its cost shown
**Amendment** to D-024 Q3, whose word is "unavailable", and to FEASIBILITY section 7, which says "organisation-slot instances".
- Every instance that needs an anchor outside the drawn and uncut anchors is discarded before the deal.
- Reason: no pack can make it available, so it is not a question the lab could ask.
- The table prints, per category, the instances discarded. It splits them by organisation-slot or other, and by "not drawn" or "cut".
- The table adds a sensitivity block: each category's ladder status per scenario if these instances had been dealt and left unavailable (option (b)). The tool's reading is the more favourable one, and this block shows by how much.

Dissent: methodology calls it a reading.

### R9. Mechanism confirmed. Tie-break replaced
**Reading.**
- One binding in one family is one instance, because F2's draw key (family and slot values) cannot tell two templates apart. The dossier's reason, "they ask one question", is false. Two role templates of one `class:role` family ask two questions about one project.
- **Which template keeps a binding:** the one with the smallest SHA-256 of `20261216|duplicate|<family>|<slot values>|<template id>`. The choice is made per binding, so no template wins everywhere.
- The choice is made after the anchor discard, among the templates whose instance survives it.
- The loser is listed as unplaced, with the winner's id. The table counts the duplicate bindings, and those whose two answers or two tag sets differ. It writes a flag, never an answer.
- Template ids are frozen at the pool-complete commit (G6). A later rename is a logged change.

Dissent: the reviewer asked for one digest per template, and methodology for id order. The per-binding digest takes the reviewer's device, and it also keeps a template from losing every binding it shares.

### R10. Confirmed, both parts
**Reading.**
- A template crosses the taxonomies when its gold query reads `skos:closeMatch` or `skos:broadMatch`.
- A dropped template keeps its instances and its drawn places. They are available in no scenario.
- The table shows them as "dropped at the whitelist cap", apart from other unavailable instances.
- A test fails if the gold dataset with the stand-ins holds any other predicate that links a World Bank concept to a DAC concept.

No dissent.

### R11. Lane and dev contact confirmed. Source and full-graph flag amended
**Readings**, both stricter.
- **Country:** confirmed. The table's `by_country` column is headed "lane", not coverage.
- **Dev contact:** confirmed.
- **Source:** an instance carries the set of its records' publishers.
  - A category is "source-dominated" when any one publisher is among the publishers of more than 60% of its test instances.
  - The denominator is all test instances. A mixed instance counts once for each of its publishers.
  - `mixed` and `none` stay as shown columns. Neither is a source for the test.
- **Full-graph flag:** set only when the query's answer on the full build graph equals the gold answer after the usual normalisation.
  - The separate path takes the normalised answer in and returns one of three flags: nothing, equal, different.
  - No answer is written.
  - The table counts "different" per competency question.

Dissent: methodology would confirm the full-graph flag as it is. The reviewer would log the source rule as an amendment.

### W. Amended
**Reading** of F3.
- Above 110, theme-crossing templates are dropped by highest family digest. Among templates of one family, the one with the highest SHA-256 of `20261216|template|<template id>` goes first.
- The closure is taken again after each drop.
- The 19 fallback links are always on the list.
- Dropping whole families is rejected: F3 says templates.

Dissent: methodology would keep ties by id.

---

## Rulings on the gaps

### G-org. Sets, counts and sums over unmerged organisations (methodology G3, reviewer G1)
**Amendment to D-024 Q3** (the line "unmerged members need nothing").
- Every resolver lookup that lands on an unmerged organisation needs that organisation's anchor, whatever the answer type. `SINGLE_ANSWERS` goes.
- The other route is the printed name. A set or count of the names printed on a record, read through `mentionName`, is `none`. Its frame says names, not organisations.
- The maintainer adds a fixture test first: a set and a count through `resolvedTo` with one unmerged member. The test records which check they fail today, and the result goes in the log entry.
- These instances then show as "anchor not drawn" under R8, not as guard failures.

Dissent: methodology would keep sets and counts with no item, count them in the table, and not call them "verified".

### G-F4. Cross-source questions are not set apart (methodology G1)
**Reading** of F4. The tool does not yet do what F4 says.
- A template whose gold query names `kgl:correspondsTo` or `kgl:matchedProject` belongs to a stratum of its own, category `x`, in `eval/templates/x/`.
- The loader refuses those predicates in categories (a) to (f), and requires one of them in `x`.
- `x` has no planned count, no ladder, no status, and no part in any category's families, floor or deal.
- Its families are split and its instances queued by the usual rules, at most 8 a family.
- The table gives `x` its own block: families, instances, distinct operations among the anchors, by lane, under S4, with the Uzbekistan concentration stated.

### Other gaps
- **Methodology G2** (`matches` logs nothing on a miss): fixed by R2 part 2.
- **Methodology G4** (the order of the duplicate check): fixed by R9.
- **Methodology G5** (pack B eligibility reads organisation slots only): eligibility stays as F2 wrote it. R8's split shows the loss.
- **Reviewer G2** (two table inputs are never filled): `lost_to_unmerged` and `answerable_twins` must be computed before the pool-complete commit. Until then the table prints "not computed", never "none".
- **Reviewer G3** (hidden costs): met by R7 and R8.
- **Reviewer G4** (the cap can be passed silently): if the closure is still above 110 when no theme-crossing template is left, `--census` fails with an error. Concepts are never dropped.
- **Reviewer G5** (`disjoint` is hard-wired): the census computes it over the placed instances and passes the result to the ladder. It is true when no entity anchor fills a slot in both a dev and a test instance. Glossary slots, and concepts beside a country slot, are exempt as F2 says.
- **Reviewer G7** (scenarios between the two tested points): after the deal, each placed instance whose gold query holds NOT EXISTS, MINUS or OPTIONAL is rerun under every preset scenario in which it is available. An answer that differs from its S4 answer makes `--census` fail and names the template. The limit stays on record: a verdict can still add a link that no stand-in holds.
- **Reviewer G8** (errors in the record): the papers stay unedited. Errata, to be repeated in FEASIBILITY:
  - R8's "same availability" is wrong.
  - R1's "30 of 147" understates the cost.
  - R9's "ask one question" is wrong.
  - The reviewer's "never eligible" (R1) is too strong, as the maintainer's checks show.

### G6. Templates and census runs (reviewer G6)
**Amendment** to D-022: a new rule of procedure for F1's freeze and for plan steps 4 and 5. It replaces the interim discipline in `checks.md`.

**Stage 1: authoring, until the pool-complete commit.** The maintainer uses the authoring runner only. Its code is committed, FEASIBILITY lists its output fields, and a test fails if it prints any other field.

It may print:
- loader and validator errors;
- each template's signature, any clash with another family, and the number of families per category (none of this reads data);
- per template, the number of bindings that pass every check but the split, and the count of the others by first failed check;
- per template, the set of tags its passing bindings carry, with no count per tag;
- per template, one yes or no: at least one binding passes every check, the split included. This is step 4's "done when".

To debug a defect, the maintainer may open single named bindings and compare the two implementations' answers on screen. Nothing is written.

The maintainer may not compute, print or read, for the real pool:
- any family's split, or any count by split, country, lane or source;
- the pack B draw, the whitelist or its size;
- any scenario availability, ladder step, family status, margin or pack unlock.

`kglab feasibility --census` is not run on the real pool with its output read. How CI stays green is the maintainer's choice, for example a census that refuses a pool with no pool-complete marker.

**Stage 2: the counted runs.**
1. The maintainer pushes a "pool complete" commit that lists every template id and file hash. The census refuses a pool without it.
2. Every `--census` run from then on is a commit that holds its `TABLE.md` and `table.json`. No run is thrown away.
3. After the first counted run, a template may be dropped or have a defect fixed.
   - A defect is a loader refusal, a twin and query that disagree, a guard failure, a wrong surface, or a frame that misstates its query.
   - A change to what is asked, or to which bindings are candidates, is not a defect fix.
   - Each change is logged in DECISIONS with its reason and the commits of the tables before and after. A fix to the tool is logged the same way.
4. No template is added between the first counted run and the `feasibility-v1` tag. After the tag, F1's rule on additions applies as written.
5. A change to any ruling in this file after the first counted run goes back to a council, with the tables.

Reason: step 4 needs templates run to find defects. It does not need the outcomes of the draws. F5 forbids a redesign after the census, and this rule says when "after" starts.

Dissent: none. The rule is narrower than the reviewer's wording, which logged edits from "the first run that counted its family". Under stage 1, no run counts a family before the pool-complete commit.

---

## Not ruled here
The maintainer's three open items: (e)'s path through the census; (f)'s pending document check and its twins; CQ05 and CQ06. Each needs its own dossier, or a logged decision to leave the templates out, before the pool-complete commit.

## Amendments and readings
**Log as amendments** (marked in the entry they change):
- R2 part 1: the loader refusal (D-022 F1, F7.13).
- R3: the capped reserve (D-022 F2).
- R8: the discard before the deal (D-024 Q3).
- G-org: anchors for every unmerged organisation (D-024 Q3).
- G6: the procedure (D-022 F1, plan steps 4 and 5).

**Readings:** R1, R2 part 2, R4, R5, R6, R7, R9, R10, R11, W, G-F4 and the other gaps.

## Dissents that remain
- R6 part 1: the reviewer.
- R9 and W tie-breaks: methodology, for id order.
- R11 full-graph flag: methodology.
- G-org: methodology.
- R2: methodology, on a descriptive absence template.
- Amendment or reading: R3, R7, R8 and R11 source, as noted under each.

## What the maintainer implements, before any template is counted
1. Record this as the next decision in DECISIONS.md, with the five amendments marked in D-022 and D-024. Push it.
2. `tags.derive`: anchors for every unmerged resolver lookup. Run the fixture test of G-org first.
3. `Links.matches`: log every pack pair that touches the record. Census items are the whole shown pack. Add the loader refusals of R2 and category `x`.
4. `run.census`: the duplicate choice by per-binding digest, after the discard. Print the discard by kind. Add the R8 sensitivity block. Compute `disjoint`. Add the G7 rerun.
5. `ladder`: the family count of R6, with both numbers kept; "dev short" in the status; the source rule of R11.
6. `whitelist`: the digest tie-break, and an error above the cap.
7. The full-graph path with three flags. Fill the two empty table inputs, or print "not computed".
8. The authoring runner and the pool-complete marker of G6.
9. Update FEASIBILITY to these rulings, with the errata. Each changed rule gets a test and a mutant in `scripts/logic_mutation.py`.
