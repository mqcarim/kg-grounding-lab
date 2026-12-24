# Step 8 of D-033 (materialise and seal the test split): the ruling and the council on its defaults, 2026-12-24

Before any test row was materialised, the maintainer's plan for step 8 went to an independent methodologist,
who ruled on it and named two choices that must be registered before any test paraphrase or (e) gold exists.
They went to a council under the owner's delegation ("any questions.. form council and consult fable"). Every
member is a Claude-family model, as the maintainer is, so their agreement is not independent evidence; each was
read-only, and none opened a test instance or any World Bank document text.

| Paper | What |
|---|---|
| [brief.md](brief.md) | The maintainer's plan for step 8, as the methodologist read it |
| [ruling.md](ruling.md) | The methodologist's ruling (Fable 5.2), as written: four findings that change the plan (no edit to a file `dev-freeze` hashes, so the code lives in `src/kglab/seal.py`; (e) replacements change the canonical layer; (e) questions hold no document text; scan before the tag), the subagent conditions, a dev rehearsal first, and the two defaults |
| [council-brief.md](council-brief.md) | The brief both members read: the two defaults as proposed |
| [sonnet.md](sonnet.md) | Sonnet 5.5's answer, as written |
| [opus.md](opus.md) | Opus 5.5's answer, as written, with a third default ((e) gold that fails verification) |
| [chair.md](chair.md) | The chair's decision (Fable 5.2), as written: each amendment adopted, merged or rejected with a reason, and the registered text |

D-035 adopts the chair's decision; its text is in EVAL_DESIGN sections 2, 4, 7 and 9. The chair was told one
fact the members did not have: the dev rehearsal's first pass (66 of 66 drafts passed the deterministic checks,
the verifier failed 5 as ungrammatical). Rehearsal 1 finished before D-035 was committed (5 of 5 redrafts
passed; 132 items, none flagged) but was not committed: its hex keys tripped gitleaks. Rehearsal 2, with
decimal keys and the same prompts, passed 66 of 66 on the first draft; its files are in
[data/questions/v1/rehearsal/](../../../data/questions/v1/rehearsal/rehearsal-manifest.json). `<repo>` is the
repository and `<scratch>` the maintainer's scratch folder outside it.

**Part A on test (after D-035 was pushed).** The test split was materialised twice to the same bytes and its
manifest pushed before any drafting. The drafter passed the deterministic checks on 261 of 264 (3 `hedge`),
the redraft on 3 of 3, and the verifier passed all 264; 528 items, none flagged, no overlap, no person name.
Three paraphrases add no word the question lacks (an inference that they only reorder it was withdrawn after the step 10 audit): no rule fails them and none was redrafted,
since D-035 redrafts no item alone; the count is in the manifest (`final.lexical_change`).
