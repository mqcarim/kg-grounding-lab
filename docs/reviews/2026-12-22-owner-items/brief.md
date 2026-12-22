# Council brief: the owner's remaining items, after "do it all yourself" (2026-12-22)

Repository: <repo> (read-only for you; do not edit, commit or run anything that writes).

## What the owner said

On 2026-12-20, after delivery of the verification packs: "labelling done.. do whatver you can and finish up". The
"labelling" was Claude Sonnet 5.5 answering all four packs, now recorded apart as D-029 (not ingested).

On 2026-12-22: "just do it all yoursflef now. or dispatch sonnet.. finish up now.. make sure all is excellen before
you say youre done".

Standing delegation (2026-12-16, quoted in D-022): "keep going until everything is done.. dont wait for me.. any
questions.. fomr council and cinsult fable", and "i approve all.. just do wat must be done.. carry on going.. only
ata the end if theres anything you simply cannot do then ill do it". The owner's hard rule from the project
kickoff: stop and ask before changing the pre-registered acceptance criteria; any post-hoc change must be marked
as such in the file. The owner has since approved everything but spending money.

## The owner's open items (docs/PACKS_DELIVERY.md; D-022; D-027 A2.4)

1. The four verification packs (D-020, D-028). Gold answers for questions needing a resolved organisation, a DAC
   link or a cross-source project match read only what the owner verifies (D-016, D-020). Unreturned by the expiry
   (2027-01-18) they count as declined, "unless the owner sets another date in writing first" (D-022); the
   ladder and the trigger table then apply mechanically, and those questions shrink (data/feasibility/v1/TABLE.md
   by scenario). Pack A and the census pack also decide the D-002 trigger.
2. The (f) audit: 30 items read in full (D-027, A2.4; EVAL_DESIGN section 9). Default if not done: "not audited by
   the owner"; H-S2 stays not assessed.
3. The closing-signature line: "trigger rule ratified" or "widen" (D-022). Default: "not ratified by the owner";
   never widened.
4. Zenodo (Ask 6): needs the owner's login; out of scope here.

The AI labels the packs check were made by Claude Sonnet 5.5 and Claude Opus 5.5 (D-012, D-018, the enrichment
labels). The (f) gold is "absent by rule and by committed patterns", designed by Claude-family councils. The
World Bank texts the (f) audit shows are local-use only (never quoted publicly), but the lab's design does send
document chunks to models for processing.

## Read first

docs/DECISIONS.md entries D-016, D-020, D-022 (the expiry, the trigger table, the ladder), D-027 (A2.4), D-028,
D-029, D-030; docs/PACKS_DELIVERY.md; docs/PACKS.md section 5 (ingest, gold-links); docs/EVAL_DESIGN.md sections 1
and 9; docs/reviews/2026-12-20-packs-ai-rater/README.md; data/feasibility/v1/TABLE.md.

## The question

How should the maintainer honour "do it all yourself / dispatch sonnet / finish up now" for items 1 to 3, so that
the record stays truthful and the pre-registration intact? Options include, but are not limited to:

- (A) Read the message as the owner declining to verify, in writing, and setting the expiry to today: put the
  declined scenario in force now (the "scenario in force" commit), keep D-029 descriptive, (f) "not audited by
  the owner", trigger "not ratified by the owner".
- (B) Let AI stand in for the owner: ingest AI answers as gold (from Sonnet, or a fresh model), marked post hoc,
  reported as AI-verified, not owner-verified. Say what that does to D-016/D-020's independence and to every
  claim that reads those layers.
- (C) A hybrid: (A) for the pre-registered record, plus an AI-verified scenario reported apart as a sensitivity
  analysis, never as the primary result.
- (D) Keep waiting for the owner until 2027-01-18.

Also say: whether an AI may run the (f) audit and in what standing; whether anything may be signed for the owner;
what must be written where (DECISIONS entry, PACKS_DELIVERY, CHANGELOG, README claims); and what the maintainer
must not do.
