# The pre-registration on one page (D-033 step 11): for the owner's yes

*Prepared by the maintainer on 2026-12-24 for the owner. Nothing below is final until the owner answers the
three questions at the end. The answers are recorded here word for word; then they are applied, and the tag
`prereg-v1` is made.*

## What would be frozen

- **The design:** [EVAL_DESIGN.md](EVAL_DESIGN.md), held by its hash in [acceptance.yaml](../acceptance.yaml).
  Four arms (`closed_book`, `kg_sparql`, `vector`, `hybrid_ppr`) on `qwen3:8b`, frozen at the `dev-freeze` tag.
  Five confirmatory tests (C1 to C5), Holm at 0.05.
- **The questions:** 264 test questions ((a) to (f): 40, 60, 40, 60, 40, 24), each run as itself and as one
  paraphrase, 528 items. They are sealed: the maintainer has seen counts and hashes only. Dev: 66 questions.
- **Measured on dev:** the SPARQL floor, 39 of 50 valid (0.78, rule 0.50), so `qwen3:8b` writes the queries.
  The `qwen3:8b` test run takes about 9.8 hours on this machine and costs nothing. The design also registers
  `qwen2.5:3b` (local: about 3.5 hours, measured on dev on 2026-12-25), two paid API tiers, an API judge and an
  optional GraphRAG arm, all inside a hard cap of USD 20; the maintainer will spend nothing without your yes in
  Phase 4.
- **`qwen2.5:3b` on dev (2026-12-25, descriptive, after the final check).** The four dev runs
  (`data/runs/dev-time-*-qwen2-5-3b-01`, 198 items each) took 2.6, 7.2, 6.8 and 7.0 seconds an item
  (`closed_book`, `kg_sparql`, `vector`, `hybrid_ppr`), so the 528 test items take about 3.5 hours. Their
  settings give the four `qwen2.5:3b` hashes `acceptance.yaml` freezes, so these were checked against a real
  run for the first time. The 3b model writes its own SPARQL and few of its queries are valid
  (147 of 198 items end invalid, against 59 for `qwen3:8b`); the floor rule is for the primary model only, so
  this is a descriptive result for the continuity model and changes nothing.
- **How the paraphrases were made:** written by a Claude model (Sonnet 5.5) and checked by another (Haiku 5.5)
  and by fixed checks. 3 of 264 failed a check and were redrafted; none is flagged. 3 paraphrases add no word
  the question lacks (weak ones); this is printed beside the paraphrase result.
- **Rules decided without you (under your delegation to councils and Fable):** D-034 (round 6, both changes
  dropped by their own rules), D-035 (a paraphrase that fails; (e) gold that fails; (e) if you do not confirm
  the setting below), and the step 10 audit's fixes (seeds and the judge's rules). Every change is in the table
  at the end of EVAL_DESIGN.
- **Marked post hoc:** Anthropic's terms were recorded after Claude models had already processed World Bank
  text (D-015, D-025). **Also disclosed** (not post hoc): the coder-model branch of the floor rule was skipped
  (you said no pull), and the drafting models are named by the alias each session reported, as no dated
  snapshot is exposed.
- **Labels already settled:** the (f) audit "not audited by the owner" (D-031, confirmed by you in D-032) and
  the AI-labelled entity-resolution gold (D-012). **A label you can still change:** "paraphrases AI-written
  (Claude family), not checked by the owner" (question 3).

## Your three answers

1. **Is "Help improve Claude" off** (claude.ai, Settings → Privacy)? *off / on / don't know*
   - **off:** the (e) answer key is drafted by a Claude model, which means World Bank document passages are
     sent to Anthropic through this Claude session; the setting decides whether Anthropic may train on them.
     The key is checked; you may review 20 of its facts (or keep the label "(e) gold AI-drafted, AI-verified,
     not reviewed by the owner"); the files are re-sealed and the audit repeated; then the tag. After the
     test run, an API judge (paid, inside the cap) grades the (e) answers; you label 160 judged items within
     30 days, and 30 of them again a week or more later, or (e) is "not assessed" all the same.
   - **on or don't know:** no document text is sent, and **this is final**: a later "off" does not reopen it.
     (e) is reported "not assessed"; C4 and C5 use (a)–(d) only (200 questions); PC2 and H-S1 are not
     assessed; no judge is run. The tag follows with no (e) gold loop.
2. **Freeze this as `prereg-v1`?** *yes / no*
3. **The 40 paraphrase checks**, about 30 minutes: *now / keep the label*. "Now" means: run
   `uv run kglab seal owner-pack`, which prints the file's path; open it yourself, outside any window this
   session is attached to (it holds test questions); write `same` or `different` for each. A `different` needs
   your own paraphrase on its Replacement line, keeping every name and id exactly; it replaces the drafted one
   and changes the sealed files and their hashes before the tag. Then run `uv run kglab seal owner-take`. More
   than 4 of 40 `different` heads every paraphrase result "paraphrase check failed".

**Order.** Answers 1 and 3 are applied first (the (e) state, your paraphrase verdicts), then the tag under
answer 2; under "off", the tag follows the (e) gold loop under the same yes.

## Then: the backup

The sealed files have a second copy outside the repository: plain, on this machine. The sessions' transcripts,
which hold the test questions, are a third plain copy on this machine. After your answers are applied the
maintainer refreshes the copy; **then please copy that folder (its path is in the maintainer's message) into
your encrypted backup** and check it: `uv run kglab seal check --split test --copy <the backup folder>` (it
prints only whether every file matches).

## Then: the public record

After your yes, the tag `prereg-v1` is pushed and Software Heritage keeps a permanent, dated copy. Its
identifier goes in the README, and no test question is run before that visit is confirmed. No new DOI now: it
comes with the results release 0.6.0, which cites the tag. Nothing for you to do. (Why no release now: the usual
release changes the version in the graph, which would move four of the frozen hashes; a council ruled,
[docs/reviews/2026-12-25-prereg-release/](reviews/2026-12-25-prereg-release/).)

## The owner's answers

*(Recorded word for word when given.)*
