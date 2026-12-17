# Vote: reviewer (Sonnet 5.5)

Lens: what a hostile reviewer would attack. I read the code named in the dossier and the text of D-022, D-024, D-025 and FEASIBILITY.md. I did not quote data/raw, data/interim or data/documents, and ran no command that changes state. `data/feasibility/v1/families.jsonl` and `instances.jsonl` are empty, so I checked each reading against the code, not against counts.

Summary: confirm R1, R3, R4, R5, R6, R10. Amend R2 (to refuse), R7, R8, R11, W. Overturn R9's tie-break. Eight gaps at the end; G1 to G4 matter most.

## R1. Single answer read through `resolvedTo` onto an unmerged organisation
**Vote: confirm.** The code does what the dossier says (`tags.py:90-97`: resolver link, not in a merge group, answer in `SINGLE_ANSWERS` gives an `anchor` item).
- Reason: it is the stricter reading. Q3 says such a query is "never `none`"; option (b) would let gold assert an identity nobody checked.
- The cost is bigger than the dossier says. `run.py:170-178` makes an organisation an eligible anchor only if a valid instance binds it in an organisation slot. An organisation that appears only as the answer is never eligible, so it is never drawn, and R8 then discards the instance. In practice R1 instances survive only when the answer organisation also happens to be a drawn slot anchor. R1 behaves almost like option (c). Say so in the table.
- Attack on my vote: the anchor verifies an organisation's whole mention set, while a single-record answer only needs "this mention is this organisation". The item is not aimed at the claim. Reply: it is still a human look, and a hostile reader prefers too strict to too loose.
- Not an amendment: it reads Q3 and Q5 more strictly than the text.

## R2. Census lookups and an answer that is the absence of a match
**Vote: overturn to (c).** Refuse, at load, any template whose gold query reads `kgl:correspondsTo` or `kgl:matchedProject` inside NOT EXISTS, MINUS or OPTIONAL, and any (f) absence kind about a missing match.
- Reason: `Links.matches` (`links.py:201-209`) logs a lookup only for an accepted pair that touches the record. For a record with no accepted pair nothing is logged, and `tags.derive` gives `none`. The owner may accept a review pair or a near miss (24 and 30 pairs). The "no match" gold would then be wrong, in the one place nobody looks. The census pack's own purpose is to decide those pairs.
- Cheap: D-022 ruling 5 puts cross-source project questions in a descriptive stratum outside C1 to C5, so no confirmatory category needs it.
- Fallback if the council keeps absence: (b), with an item for every pair touching the record, and change the census pack's unlock count to match. Never (d): a flag lets the gold stand.
- Also note the non-empty case. A set answer built on NOT EXISTS `correspondsTo` is refused by the static guard when no pair is touched (`tags.py:146-151`, `instances.py:244-246`). That is safe but it hides the problem inside "guard" counts. The load-time refusal is clearer.
- Attack on my vote: it removes a legitimate (f) kind, so it could be read as shrinking (f) to dodge a problem. Reply: it shrinks supply, not the bar, and it is decided before any template exists.
- Amendment: yes. It adds a loader rule that no ruling states. Log it.

## R3. The reserve and the cap of 8
**Vote: confirm.** `allocate.py:137` holds `min(cap, len(queue))` over drawn and reserve together; `run.py:262-267` deals spare families with planned 0.
- Reason: the cap exists to stop one family padding the set, and the ladder fills from the reserve, so the cap must hold there. Option (b) could put 12 in a family.
- Attack on my vote: a category short of instances stays short. Reply: that is the cost the rule accepts ("never pad").
- Reading, not amendment.

## R4. The static guard and an empty answer
**Vote: confirm,** with one line of wording. Check 2 (`instances.py:197-202`) rejects every empty answer except (f), so the exemption at `instances.py:244` touches (f) only. Say that in FEASIBILITY.md.
- (f) is held by three empty runs (bare, S4, full graph) plus the twin on `only(())`, which is stronger than the static guard.
- Attack on my vote: an NOT EXISTS query is not monotone. It can be empty on S0 and on S4 and non-empty on S1 to S3, and no scenario between the two is tested. Reply: the twin reads nothing for (f) and the owner can only accept or reject proposals, so I expect this to be rare. But name it as a limit (G6).
- Reading.

## R5. One universe for projects and ADB activities; a mixed-country record
**Vote: confirm both parts.** `surfaces.py:41-42` has both slot types on `kgl:Project`; `instances.py:117-136` puts a record in `mixed` on the test side and requires a test country slot beside it.
- Reason: part 1 is the stricter reading (329 of 1,404 titles fail). Part 2 matches how a spanning organisation is treated (F2). (c), the first country in code order, is arbitrary, and (b) is a loss for no gain.
- Part 1 re-reads "of its type" as "of the shared universe", which is narrower. Log it in the reading list as a stricter reading, not as an amendment.
- Attack on my vote: a mixed record's question is scoped to a test country but its answer may hold dev-country facts. Only the report `touches_dev` shows this (`instances.py:88-101`), and nothing blocks it. Reply: F2 asks for a count, not a block. Keep the count and show it per category.

## R6. What the floor counts; when a reserve family qualifies
**Vote: confirm both parts.** `ladder.py:189-190` counts families with an available drawn instance before the fill; `ladder.py:177` takes the union of tags over a family.
- Reason: both are the harder reading. (b) would raise "margin" and category status by filling. Per-instance qualification would let a half-tagged family into the fill.
- Attack on my vote: the union only covers placed instances (at most 8 per family), so a tagged instance beyond the cap does not bar the family. Reply: those instances are never asked, so they cannot reach a question.
- Reading.

## R7. The dev split never decides the test
**Vote: amend.** Keep that dev does not decide "not assessed". But a category with dev short must not read "feasible" or "filled" alone.
- Reason: F5 defines "feasible" as "8 test families, 2 dev, the planned questions, disjoint". `ladder.py:199-216` makes the step ignore dev, and `Rung.status` (`ladder.py:107-113`) drops it. The "dev short" note exists only in the flags column (`table.py:246-247`). A hostile reader sees "feasible" for a category F5 would not call feasible.
- Amend how: put the dev result in the status string ("feasible, dev short") and in `table.json`, so a summary line cannot lose it. Leave "not assessed" as D-022 ruling 6 lists it (test families and two thirds only).
- Attack on my vote: option (b) is the literal F5 list, and the tool's reading is a departure. Reply: ruling 6's "not assessed" lists only test families and two thirds. I read "feasible" as a label, not a gate. This is a change to a defined term, so log it.
- Amendment: yes.

## R8. Which instances are discarded for an undrawn anchor
**Vote: amend.** Keep the tool's reading, but log it as an amendment and show its cost.
- Reason: the dossier says (b) has the "same availability". It does not. `run.py:246-252` removes the instance before the deal. Under (b) it would be dealt, occupy one of the planned places, and never be available. The drawn set then falls short and the ladder must fill from the reserve, so a category that reads "feasible" under the tool reads "filled" or "reduced" under (b). The tool's reading is the more favourable one.
- It is also a rule change: F5 text says "organisation-slot instances". The tool discards every instance with an `anchor` item, including R1 answers and sets of organisations (`tags.py:84-89`).
- Amend how: (1) log it as an amendment; (2) report per category the instances discarded for an undrawn anchor, split into organisation-slot and other (`Census.discarded` is built at `run.py:248` and never rendered; I found no use in `table.py`); (3) add a sensitivity row for the ladder under (b).
- Attack on my vote: the real question set can only be drawn from instances that can become available, so discarding is realistic. Reply: that is a fair defence, and it is why I keep the reading. It still needs the cost shown.
- Amendment: yes.

## R9. Two templates of one family with the same slot values
**Vote: overturn the tie-break; replace "first by id" with "first by the digest of `20261216|template|<id>`" (option (c)).**
- Reason: ids are chosen by the maintainer, and `run.py:237` walks templates in id order. A maintainer can pick which template wins by naming it. The templates are not equal: they can carry different tags, items and gold queries, so the winner changes availability. And under `class:role` (D-024 Q1) a "who implemented P" and a "who financed P" template are one family and bind the same project, so the dossier's "they ask one question" is not true; they ask two, and one is dropped.
- The seeded digest is the lab's own device for exactly this (`draw.ordered`).
- Also: list the loser with the winner's tags beside it, so a hostile reader can see the choice did not change a tag.
- Attack on my vote: (b), refusing overlap, is cleaner. Reply: with `class:role` merging it would leave one template per family and remove the reason to allow several. The dossier should state which of the two it wants.
- Not an amendment: section 2 does not say which template keeps the id.

## R10. What "crosses the taxonomies" means; a dropped template's instances
**Vote: confirm.** `run.py:40-41,162` derives the crossing predicates from the same table as the tags, and `run.py:273-280` keeps a dropped template's instances in the deal.
- Reason: D-014's links are the only cross-taxonomy layer, so a query with no `skos` link crosses nothing. (c), leaving the pool, would need a re-deal that depends on the whitelist. It would be circular, and section 7's order is deal first, whitelist second.
- Cost to say plainly: dropped instances occupy planned places and are unavailable everywhere, which lowers the table. That is the honest direction.
- Attack on my vote: a template that reads `hasClassification` of the other taxonomy through a non-D-014 route would escape the drop. Reply: no such route exists in the data. Add a test that fails if one appears.
- Reading.

## R11. Country, source, dev contact, full-graph flag
**Vote: confirm country and dev contact; amend source; amend full-graph flag.**
- *Country (lane):* confirm (`world.py:67-80`). The lane is the first country in code order, so a multi-country instance always goes to the earliest lane. Label the `by_country` table as "lane", not coverage.
- *Dev contact:* confirm (`instances.py:88-101`).
- *Source:* amend. `world.py:78` gives "mixed" as its own source. In the 60% test (`ladder.py:132-139`) an instance that touches the World Bank and another publisher counts for neither. A category at 65% World Bank with a tenth of its instances mixed reads 55% and escapes the flag. That hides a flag. Amend how: raise "source-dominated" if either (i) one source (mixed as its own) holds over 60%, or (ii) any one publisher appears in over 60% of the test instances, counting a mixed instance once for every publisher it touches. Do not take the first publisher by code (option (c)); it is arbitrary.
- *Full-graph flag:* amend. `instances.py:254` sets the flag when the query gives something on `kg.nq` (`not ctx.full_graph(...)`), and `world.py:93-96` returns only emptiness. F7.13 wants an instance whose gold answers on the full graph. A query that returns a different, wrong answer there still passes. Amend how: compare the full-graph answer with the gold answer after the usual normalisation, and set the flag only if they are equal. The flag then needs the answer, not a boolean, but the file still stores only a flag.
- Attack on my vote: option (b), the answer's records for the lane, would not be computable for sets anyway. Agreed.
- Amendment: the source change alters when a flag fires, so log it. The full-graph change reads F7.13 more strictly.

## W. The whitelist tie-break
**Vote: amend.** Break ties by the digest of `20261216|template|<id>`, the same as R9. Drop in the same order as the tool, and take the closure again after each drop.
- Reason: `whitelist.py:74` uses `max(..., key=(family_digest, template))`, so the highest template id goes first, and ids are maintainer-chosen. The family text says "highest family digest", so a family-level drop (option (b)) is the literal reading, but it over-drops when a family holds a template that crosses no theme.
- Attack on my vote: option (b) needs no discretion at all. Reply: it is the safer fallback if the council dislikes a second digest.
- Not an amendment.

## Gaps the dossier did not list
- **G1. Counts and sets of organisations.** R1 sets "no item" for a set or count of unmerged organisations (`tags.py:96`). A count of distinct organisations is wrong if two singleton clusters are one organisation, and no human looked. The table says a set of organisations needs "every merge group its mentions touch"; it does not cover singletons. Either read those through `mentionName` (so the answer is a count of printed names, and the frame says so), or give them anchor items. Choose before any template.
- **G2. Hidden cost: two table inputs are never filled.** `world.load` (`world.py:214-225`) builds `World` without `lost_to_unmerged` or `answerable_twins`, so `TABLE.md` prints "none" for both. D-024 Q3 and Q6 require them. The dossier says the table reports them. Fix or the table understates the cost of R1 and of (f).
- **G3. Hidden cost: R8 and the dev-short count are not in the table.** See R8 and R7. `Census.discarded` is not rendered.
- **G4. Whitelist cap can be exceeded silently.** `whitelist.py:70-72` stops when no theme-crossing template is left, and `over_cap` (`whitelist.py:45`) is never read outside a test. D-022 calls 110 a hard cap. Make an over-cap result an error, or print it as a red line in `TABLE.md`.
- **G5. Anchors "disjoint" is hard-wired.** `ladder.py:165` defaults `disjoint=True` and `table.py:149` never passes it. Split by entity makes it true by construction, but nothing checks it. Add an assertion over the placed test and dev anchors.
- **G6. Forking paths in the pool.** Templates can be edited while the maintainer reads each `--census` run. Nothing says how many runs are allowed or that earlier tables are kept. Rule: commit `TABLE.md` for every census run, and log in DECISIONS.md any template added, dropped or edited after the first run that counted its family, with the reason. Without it every R-reading above can be tuned by editing templates.
- **G7. Monotonicity.** The per-instance rerun tests two points (required items only and S4). A NOT EXISTS or MINUS query can differ at an intermediate scenario. Add a test, over the pool, that runs each such gold query at S1, S2 and S3 and reports any change.
- **G8. Dossier wording.** R8 "same availability" is wrong (see R8). R1's "30 of 147" is too kind (see R1). R9 "ask one question" is wrong under `class:role`. Correct them in the record.

## Which readings change a pre-registered rule (log as amendments)
- R2 (c): a new loader refusal.
- R7: "feasible" no longer needs 2 dev families; the label must carry "dev short".
- R8: the discard covers every anchored instance, not only organisation slots.
- R11 source flag: changes when "source-dominated" fires.
- G6's rule, if adopted, is a new procedural rule.

Everything else (R1, R3, R4, R5, R6, R9, R10, W, and R11's lane, dev contact and full-graph flag) reads a gap and may be logged as readings, provided the stricter versions above are adopted.
