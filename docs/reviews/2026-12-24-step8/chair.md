# Chair's decision (Claude Fable 5.2): the step 8 defaults, 2026-12-24

*Read-only; the maintainer's family.*

**Numbers checked in `<repo>/docs/EVAL_DESIGN.md`.** Test 264 base, 528 items; (a)–(d) = 200; C4 and C5
registered at 240; (e) 40. Judge sample 160 = 100 (e) correctness + 60 support, plus 30 re-labels. Section 9:
more than 4 of 40 paraphrases, more than 2 of 20 spans.

## Default 1, a paraphrase that fails twice: adopted, amended

- **Opus 1 (which draft is used): adopted.** The brief leaves a case with no rule.
- **Opus 2 (prompts change only after a new dev rehearsal; whole layer redrafted): adopted.** Ruling 1.3 item 8.
- **Sonnet 1a and Opus 3 (flagged pack and the 40): merged.** A flagged item drawn among the 40 counts in
  section 9's threshold; the flagged pack's verdicts never do.
- **Opus 3 (C1–C5 also without flagged bases): adopted.** D-034's pattern.
- **Sonnet 1b (threshold tied to the dev flagged rate): rejected.** Section 2 sends a family wholly to dev or
  to test, so a dev rate does not carry over: all 5 dev failures sit on one dev (d) template. A dev rate of
  zero would also stop step 8 on the first flag. The threshold stays **more than 10 of 264**: below section
  9's one in ten (26 of 264), so a council sees a defect before it reaches a failed check's size.
- **Sonnet (state H-S5's direction): rejected.** No committed document supports it.

## Default 2, (e) if the owner never confirms: adopted, amended

- **Sonnet 2a (state n in section 4), 2b (post hoc gold), "when unanswered is read": adopted.** Section 4
  says 240; D-033: "the choice cannot follow the results".
- **Opus 1 (name every statistic that reads (e) gold): adopted, except the support items.**
- **Opus 2 (end the provisional state; "Max off" is a reading): adopted.** D-033's own words.
- **Conflict, the judge.** Opus keeps the 60 support verdicts; Sonnet runs no judge. **Sonnet prevails:**
  section 7's bar is set on 160 items, a bar on 60 would be a new threshold (D-033 allows none), and support
  is an (e) result (section 3).
- **Chair's addition:** a confirmation on the one page starts the (e) gold loop, and the tag waits for it.

## Default 3, (e) gold that fails verification (Opus): adopted, amended

FEASIBILITY's two replacement reasons do not cover it. **Opus's 4 of 40 is adopted** (section 9's rate for spans, 2 of 20). It governs a different layer from 10 of 264.

## When

One pushed commit holds D-035 and the EVAL_DESIGN text **before any test row is materialised**, so before any
test paraphrase is drafted. The dev rehearsal and the paraphrase prompts go in by
the same push; the (e) gold prompts before any chunk is sent.

## Registered text to add

**1. EVAL_DESIGN section 2, after "Paraphrases".**

> **A paraphrase that fails (D-035).** No base question is dropped or replaced, 528 does not shrink and the maintainer writes no paraphrase. Each item gets at most three drafts under the committed prompts: a draft, a redraft with the reason codes, and a last draft under the minimal prompt. A draft that fails a deterministic check is never used. The first draft that passes those checks and the verifier is used; if none does, the last that passes those checks is used, flagged `unverified` with the verifier's reason code. Flags are counted over the final 264 in the manifest and beside every paraphrase result. If an item has no draft that passes the deterministic checks, or more than 10 of 264 are flagged, step 8 stops for a council. The council may change a prompt or checker only after a new dev rehearsal; the whole test layer is then redrafted, no item alone.

**2. EVAL_DESIGN section 2, after the (e) gold bullet.**

> **(e) gold that fails verification (D-035).** The gold prompts are committed before any chunk is sent. Each anchor gets at most three drafts, the second and third with the reason codes. "Section not found" and "slice-answerable" are replacements (D-027, A1.6), never failures. Drafts are chosen and flagged as for paraphrases. If an anchor has no draft that passes the deterministic checks, or more than one in ten of the final (e) questions (4 of 40) are flagged, step 8 stops for a council.

**3. EVAL_DESIGN section 4, after "Withheld items".**

> **Flagged items (D-035).** Every test is registered with flagged items included. H-S5 and C1 to C5 are also printed without the base questions whose paraphrase is flagged, and C4, C5, PC1, PC2, H-S1 and H-S6 without the (e) questions whose gold is flagged: descriptive, with intervals and no p-value.
>
> **If (e) is not assessed (section 7, D-035).** C4 and C5, registered at n = 240, are computed on (a)–(d), n = 200, with Holm over the same 5 tests; the power figures below are not recomputed. PC1 is computed on (a)–(d) and H-S6 on (b)–(d); PC2 and H-S1 are not assessed; the memorisation analysis leaves out (e).

**4. EVAL_DESIGN section 7, after "If the owner does not label the sample".**

> **If the owner does not confirm the setting (D-035).** The one page asks, as its own item, whether "Help improve Claude" is off. The answer is read when the owner gives the tag's yes. "Off" starts the (e) gold loop, and the tag follows it under that yes. Unanswered, "on" or "don't know": (e) gold is not drafted, no (e) anchor is replaced and no other model drafts it. The 40 (e) questions and their paraphrases stay in the sealed file and are run; the screen applies and withheld items are reported. (e) is "not assessed (gold not drafted: no confirmation that local-use text may be sent)" and its scope sentence is marked not met. The judge is not run; the 160 items, their 30 re-labels and the 20 spans are not offered. A later confirmation does not reopen this. Gold drafted after the tag is written by a fresh session that sees no output, scored only against outputs already produced, and post hoc and exploratory.

**5. EVAL_DESIGN section 9, after "Defaults for the paraphrase and (e) checks".**

> **Flagged items (D-035).** Flagged paraphrases and spans go to the owner in packs of their own. A flagged item drawn among the 40 or the 20 counts there like any other; the flagged packs' verdicts count toward no threshold. Before the tag, a rejected item is redrafted by the pipeline or replaced by the owner's wording, recorded as owner-written. A pack not returned leaves the flag.

**6. EVAL_DESIGN "Changes", a row dated 2026-12-24:** "Sections 2, 4, 7 and 9: three defaults | D-035: the
step 8 ruling and a council, before any test row exists; no test statistic or section 9 threshold changes;
the (e) default can move C4 and C5 to (a)–(d), n = 200".

**7. DECISIONS, D-035:** paragraphs 1 to 5 verbatim; the two rejected amendments with reasons; the manifest
status "(e) anchors final, gold not drafted", ending step 8 part B under the default; and "'Max off' is the
maintainer's reading, not a confirmation".
