# Vote: methodology (Opus 5.5)

Lens: three questions for each reading. Can the gold be checked? Are the draws free of choices made after seeing the data? Is every claim the table supports honest? I read the code at HEAD `ceba4e1`. I checked counts from `data/build/kg.nq`, `data/census` and `data/enrich`, and I quote no text.

**My own checks**
- R5: 329 of the 1,404 titled records fail check 1 with one universe, as the dossier says. With two universes, 307 of 557 ADB activities and 20 of 847 other records fail: 327 in all. Option (b) would let only 2 more records pass, and those 2 are exactly the titles that also name a record of the other kind.
- R2: the census labels are 34 accepted, 24 review and 2,736 rejected, with 30 near misses. 88 census units are touched by a review pair or a near miss but by no accepted pair. For each of them, the tool would tag a "no match" answer `none` today.
- W: there are 19 fallback links (17 at category basis, 2 at group basis), as D-020 says.

## Votes

**R1. Confirm, with the text amended to match the code.**
- The code: `tags.py:90-97`, with `SINGLE_ANSWERS = {"value"}` at `:43`. Any resolver lookup that lands on an unmerged organisation in a `value` template needs that organisation's anchor. This holds whether or not the organisation is the answer. A superlative over organisation rows ("which agency implemented the most …") needs an anchor for every unmerged organisation it reads. The dossier's wording covers only the answer, so fix the wording.
- Reason: this is the only option under which an identity that no human checked never becomes available gold. Q3's printed-name route (`none`, "named on the record as") stays open for the honest single answer. Option (b) would put a tag reading "verified" on a claim that nobody verified.
- Strongest attack: it is inconsistent with sets, counts and sums. Those need no item for unmerged members (`tags.py:96` falls through). In practice R1 instances survive only when the organisation happens to be one of the 30 drawn anchors, so most are discarded under R8. See gap G3.
- A reading, not an amendment: F1 and Q3 are silent on this case.

**R2. Overturn. Replace with (c) for C1 to C5, and (b) wherever such a template is kept.**
- The code: `links.py:201-209` logs a `match` only when an accepted pair touches the record. A miss logs nothing, so a "no match" answer is tagged `none`. That breaks F1's rule that tags derive from what the instance reads. Reading the absence of a link is a read of that layer. The same accessor already logs a D-014 non-link as a lookup (`links.py:182-189`) and logs an unresolved mention (`:138-140`).
- Why (c): an answer that says record X corresponds to nothing is a cross-source project question. D-022 F4 puts every such question in a flagged descriptive stratum outside C1 to C5, and says "no gold reads an unconfirmed match". The 88 units above show the exposure is not small.
- If a descriptive template is kept, use (b): `matches()` logs a lookup on a miss, and its items are the owner's verdict on every pair in the census pack that touches X (accepted, review or near miss). The census pack's unlock count changes, and the table says so.
- Strongest attack: (c) bars a cheap absence shape that the full-graph check (D-024 Q6) already covers. It does not cover this case. The full graph holds 0 `ProjectMatch`, so the check passes trivially, and the owner's verdicts can add matches that S4 lacks.
- This applies F4, so it is not an amendment. The tool's own reading departs from F1 and F4.

**R3. Confirm. Log it as an amendment.**
- The code: `allocate.py:133-147`. The cap of 8 counts drawn and reserve instances together (`:137`).
- Reason: F3's closure covers reserve instances. A bounded reserve keeps the whitelist and pack B coverage to instances the ladder can actually use. Option (b) breaks the cap.
- Strongest attack: the cap could be applied when the ladder fills instead (an uncapped reserve, but no family above 8 in the selected set). That would let candidates 9 and later replace unavailable ones under S0. I reject it because the larger closure pushes the whitelist toward 110, and then theme families are dropped.
- It changes F2's "the rest is the family's reserve", which leaves the reserve uncapped. So log it as an amendment.

**R4. Confirm, on two conditions.**
- The code: `instances.py:244-249`. The static guard runs only on non-empty answers. The per-instance rerun always runs.
- Reason: a twin that legitimately reads nothing (a project with no mention) would fail the guard wrongly. Check 2's (f) inversion, the rerun and the full-graph check still apply.
- Condition 1: every accessor logs a lookup on a miss (R2's fix). Otherwise an absence that does rest on a link layer passes as `none`.
- Condition 2: the table counts the (f) instances tagged `none` whose gold query names a link predicate (the instances the guard skipped). Readers can then see which absences rest on a twin that stopped early.
- Strongest attack: verdicts can add links that S4 lacks (missed mentions in pack B, review pairs, changed D-014 labels), so an absence can flip after the freeze. Condition 1 limits this. It cannot remove it.
- A reading.

**R5. Confirm both parts.**
- Part 1: `surfaces.py:30-31` (one `kgl:Project` universe). The cost is exactly 2 records (see my checks). Option (b) would let 2 titles through that a reader, and the KG arm, cannot tell apart.
- Part 2: `instances.py:73-75, 127-135` and `world.py:177`. This is F2's own text for records ("anchors test questions only, scoped to a test country"), not a reading. Option (c) would split a record by code order, which no rule supports.
- Strongest attack: part 1 counts collisions that the frame's noun ("activity" or "project") might resolve. The ontology gives both kinds one type, so the KG arm cannot use that noun.

**R6. Part 1: amend. Part 2: confirm.**
- The code: `ladder.py:189-190, 201, 232`. The floor counts only families whose *drawn* instances are available.
- Part 1, amended: count the test families of non-reserve templates that hold a selected instance after the fill (`ladder.py:226` already computes this as `test_families`). An instance a main family takes from its own reserve counts for that family. Families of reserve templates never count toward the floor or the status.
- Reason: the draw ran on S4. Whether a family's first 3 or 4 hashed instances happen to be available under S0 is luck. Under the current rule, a family whose drawn instances need a pack, but whose reserve instances do not, drops out of the floor even though it is in the test set. The clustered analysis (F7.2) sees the families that are actually run, so the floor should count those.
- Strongest attack on part 1: my amendment raises counts, so it can look outcome-driven. It is not: no family or instance count exists yet. It still keeps reserve templates as fill only, as F5's order requires.
- Part 2 (`ladder.py:177`): F5 says "reserve templates whose tags are …", so the literal reading is right. Qualifying per instance would fill with the untagged subset of a template that mostly needs packs (registry organisations only, for example), which is a biased sample of its shape.
- Both parts are readings.

**R7. Confirm.**
- The code: `ladder.py:206-216`. The table prints "dev short" beside the step (`table.py:246-247`).
- Reason: F5's step 4 lists only test conditions for "not assessed". Losing a confirmatory test because three dev countries are thin would let the dev draw decide the study.
- Strongest attack: step 1 defines "feasible" with 2 dev families. A dev-short category must never show "feasible" without the flag beside it. `prereg-v1` must also say that a dev-short category's SPARQL floor and few-shot examples rest on fewer items.
- A reading.

**R8. Confirm.**
- The code: `run.py:246-251`. Any instance that needs an anchor outside the drawn and uncut anchors is discarded before the deal.
- Reason: D-024 Q3 says such an instance "is unavailable if the anchor was not drawn". Discarding it means it is unavailable and also takes no drawn slot. Both draws are seeded, so no choice enters.
- Strongest attack: discarding makes the instance draw depend on the pack B draw. That order (pack B, then instances) was fixed in advance.
- A reading of Q3's "unavailable". The discard goes beyond organisation slots, so it inherits R1's breadth.

**R9. Confirm the mechanism. Amend the stated reason and the order.**
- The code: `run.py:237-245`.
- The claim "they ask one question" is false in general. D-024 Q1 folds role and milestone constants into `const:role` and `const:milestone`, and the signature ignores FILTERs. So "named on P as lender" and "named on P as co-financier" are one family with one binding and two different answers. The true reason is that F2's draw key (family plus slot values) cannot tell them apart, so one is kept.
- Amend 1: the table counts the duplicate bindings whose two answers differ. Write a flag, not the answer.
- Amend 2: template ids are frozen at the first census run. A later rename is logged.
- Amend 3: run the duplicate check after the anchor discard. Today a binding discarded under the first template also blocks its twin (`run.py:242` runs before `:246`).
- Strongest attack: (c) ordering by digest removes the author's control over ids. But the template text changes under the wording edits that are allowed before `prereg-v1`, so a digest would be less stable than a frozen id.
- A reading.

**R10. Confirm both parts.**
- The code: `run.py:162-163, 278`.
- Part 1: "crosses" means it reads a D-014 decision. The static guard (`tags.py:50`) and the twin's `decision` log agree on this. Option (b) would count as crossing a query that reads no decision, so it would add nothing to a closure of decisions.
- Part 2: a dropped template keeps its instances, which are available in no scenario. Option (c) would mean redealing and re-splitting families after the closure was seen. That is a redraw. The fill replaces them from the reserve.
- Strongest attack: the dropped template's drawn slots are wasted, and that cost falls on theme families. The table must show them as "dropped at the whitelist cap", not only as unavailable.
- Readings.

**R11. Confirm country, dev contact and the full-graph flag. Amend source.**
- The code: `world.py:67-80`, `instances.py:88-101, 254`.
- Country is only a queue lane: no choice enters, and spanning entities already need a test-country slot. Dev contact follows F2's count. The full-graph flag is a regression test and never gold.
- Source, amended: `mixed` must not dilute the 60% test. Count an instance toward every publisher its records name when testing for dominance, and keep `mixed` as a shown column. Option (c), taking the first publisher in code order, would always favour `adb`.
- Strongest attack: touch counting flags more categories. The flag is a disclosure, not a gate, so flagging too often costs nothing in validity. Flagging too rarely hides how far C4 and C5 rest on the World Bank.
- Readings. Note that an organisation's records, and so its lane and source, come from the full graph's resolver links (`world.py:173`).

**W. Confirm.**
- The code: `whitelist.py:70-77`. Ties go to the highest template id first (it takes the max of digest and id). Write that direction in FEASIBILITY. The closure is taken again after each drop. Fallbacks: `whitelist.py:49-51`, 19 verified.
- Reason: F3 says templates are dropped, not families. Option (b) would drop more than the cap needs.
- Strongest attack: the tie-break follows ids the author chose. They are frozen before any count, under R9's amendment 2.
- A reading.

## Readings that change a pre-registered rule (log as amendments)
- R3: it caps the reserve that F2 leaves uncapped.
- None of the others. R2's own reading departs from F1 and F4. My overturn restores them.

## Gaps the dossier missed
- **G1. F4 is not enforced.** Neither `ladder.py` nor `table.py` sets aside `census-verified` instances. A cross-source project question would count toward C1 to C5. The tool must report these instances as the descriptive stratum, outside every category's ladder.
- **G2. `matches()` logs nothing on a miss** (`links.py:201-209`). This is the root of R2 and R4. Every other accessor logs a lookup on a miss.
- **G3. Counts and sums of organisations need no item** (`tags.py:43, 96`). D-024 Q3 said "a set of organisations". The code extends that to count, sum and absent, and this is not listed as a reading. A missed merge changes a count of organisations, so the gold is wrong, not just scored badly. Log it as a reading. The table should count the instances whose answer counts or lists unmerged organisations, and should not call those instances "verified" under S0 (D-020 as amended).
- **G4. The order of R9's duplicate check** (R9, amend 3).
- **G5. Pack B eligibility counts only organisation slots** (`run.py:170-178`). An aggregate over an organisation that is derived, not a slot, needs an anchor that can be drawn only by coincidence. R8 discards it. That is honest, but the table should show the loss separately from the 600-row cut.
