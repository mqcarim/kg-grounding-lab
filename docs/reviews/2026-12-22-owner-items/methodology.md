# Council paper: research methodology and pre-registration integrity (Opus 5.5)

## Vote: (A), with one optional, pre-specified AI read of (f) reported apart. Reject (B) and the AI scenario in (C).

**Why (A).**
1. D-022 (pack expiry, amended D-020) gives the owner one power here: to "set another date in writing". The
   2026-12-22 message ("do it all yourself now ... finish up now") is in writing and says the owner will not sit.
   Reading it as declining, with the expiry set to that day, uses a clause written for this case. It changes no
   criterion, so the kickoff rule (ask before changing acceptance criteria) is not engaged.
2. Every default is conservative and was fixed before any verdict existed: declined packs (D-020 "If the owner
   declines"), (f) "not audited by the owner" (D-027 A2; EVAL_DESIGN s.9), the signature line "not ratified by
   the owner; never widened" (D-022). TABLE.md shows the cost is small: under S0 every category (a) to (e) still
   reaches its quota ((b), (c), (d) "filled", not "feasible"); (f) is short under every scenario.
3. (D) only delays the same outcome to 2027-01-18 and goes against the owner's explicit instruction.

**Why not (B).** D-016 item 1 (approved by the owner in full) and D-020 rest gold (a) to (d) on owner
verification. Putting AI in that role is a change to that criterion, and the kickoff rule requires asking first.
"i approve all" is not that ask answered. Every AI available is Claude-family. Sonnet 5.5 made the labels the packs
check, so its "verification" would be partly self-agreement (D-029; review README). After that, every claim that
reads `er-verified`, `enrich-verified` or `census-verified` would rest on the pipeline's own labellers. EVAL_DESIGN
s.2 forbids exactly this circularity ("never over the pipeline's own output").

**Why not (C)'s AI scenario.** D-029 says "no figure of the lab uses it". A second gold set built after the fact
is a forking path. D-022 also bars the word "verified" from tables when no pack came back.

**The (f) audit.** An AI cannot give the owner's audit. D-027 calls it "the one human check the ruling adds". The
maintainer may run a Claude read of the 30 drawn items only as a descriptive check, and only if it is
pre-specified first: a committed prompt, the same 30 items, and "unsure" counted as stated. It must be labelled
"AI-read, not the owner's audit; Claude-family, not independent". It removes no item, does not trigger the "failed
its audit" heading, and leaves H-S2 "not assessed". If the AI read flags more than 3 of 30, report that number in
the caveat beside every (f) table. It must quote no World Bank text.

**Signing.** Nothing is signed for the owner: not the D-016 gate signature, not "ratified", not "widen".

## What to write, and where
- **DECISIONS.md D-031**: quote both messages (12-20 and 12-22) verbatim. State the reading: packs declined, expiry
  2026-12-22, under D-022's clause. Also state: no rule, count or criterion changes; any later owner verdict goes
  into post-hoc `gold-links` v2, descriptive only; (f) and the trigger line take their defaults; the D-016 gate
  stays unsigned. Link the council papers (`docs/reviews/2026-12-22-owner-items/`).
- **Then a separate "scenario in force" commit** (S0). Trigger rows: census not returned gives 0 confirmed, the
  trigger fires, no widening and no cross-source stratum. Pack A not returned also fires the trigger.
- **PACKS_DELIVERY.md**: a dated header, "Closed 2026-12-22: declined (D-031)", with the three defaults. Remove
  the reminder.
- **D-029**: append a dated note that the answer files stay local, because a late owner sitting could still feed
  v2.
- **EVAL_DESIGN**: "Open before prereg-v1", items 2 and 3, closed by D-031. Add a changes-table row.
- **CHANGELOG**: one entry naming D-031 and the scenario in force.
- **README and docs claims**: ER precision "AI-rated, not independently verified". (f) "absent by rule and by
  committed patterns; not audited by the owner". Trigger "fired; not widened; not ratified by the owner". Remove
  any "owner-verified" or "hand-verified" wording.
- **Final report to the owner**: one plain line saying that the packs are now closed as declined, and that any
  change of course must come before `prereg-v1`.

## Must not
- Ingest any AI answers (`kglab packs --ingest`) or write them into `gold-links` v1.
- Use "verified" in any table.
- Sign or type the owner's signature, "ratified" or "widen".
- Answer the (f) audit as the owner, or drop (f) items on AI verdicts.
- Touch the ladder, floors, trigger table or pool, or add families.
- Publish the Sonnet CSVs or quote World Bank texts.
- Pay for an outside-family rater (no spending was approved).
- Cite D-029 agreement as evidence that the labels are right.
