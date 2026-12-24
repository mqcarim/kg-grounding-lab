# The pre-registration on one page (D-033 step 11): for the owner's yes

*Prepared by the maintainer on 2026-12-24 for the owner. Nothing below is final until the owner answers the
three questions at the end; the answers are recorded here word for word, and then the tag `prereg-v1` is made.*

## What would be frozen

- **The design:** [EVAL_DESIGN.md](EVAL_DESIGN.md), held by its hash in [acceptance.yaml](../acceptance.yaml).
  Four arms (`closed_book`, `kg_sparql`, `vector`, `hybrid_ppr`) on `qwen3:8b`, frozen at the `dev-freeze` tag.
  Five confirmatory tests (C1 to C5), Holm at 0.05.
- **The questions:** 264 test questions ((a) to (f): 40, 60, 40, 60, 40, 24), each run as itself and as one
  paraphrase, 528 items. They are sealed: the maintainer has seen counts and hashes only. Dev: 66 questions.
- **Measured on dev:** the SPARQL floor, 39 of 50 valid (0.78, rule 0.50), so `qwen3:8b` writes the queries.
  The test run takes about 9.8 hours on this machine for the four arms; it costs nothing.
- **How the paraphrases were made:** written by a Claude model (Sonnet 5.5) and checked by another (Haiku 5.5)
  and by fixed checks. 3 of 264 failed a check and were redrafted; none is flagged. 3 paraphrases add no word
  the question lacks (weak ones), disclosed beside the paraphrase result.
- **Rules decided without you (under your delegation to councils and Fable):** D-034 (round 6, both changes
  dropped by their own rules), D-035 (a paraphrase that fails; (e) gold that fails; (e) if you do not confirm
  the setting below), and the step 10 audit's fixes (seeds and the judge's rules). Every change is in the table
  at the end of EVAL_DESIGN.
- **Disclosed as post hoc:** Anthropic's terms were recorded after Claude models had already processed World
  Bank text (D-015, D-025); the coder-model branch of the floor rule was skipped (you said no pull); the
  drafting models are named by the alias each session reported, as no dated snapshot is exposed.
- **Labels that stand unless you act:** "paraphrases AI-written (Claude family), not checked by the owner";
  the (f) audit "not audited by the owner" (D-031); the entity-resolution gold is AI-labelled (D-012).

## The second copy

The sealed files have a second copy outside the repository: plain, on this machine, not yet in your encrypted
backup. **Please copy that folder (its path is in the maintainer's message) into your encrypted backup**, then
check it: `uv run kglab seal check --split test --copy <the backup folder>` (it prints only whether every file
matches).

## Your three answers

1. **Is "Help improve Claude" off** (claude.ai, Settings → Privacy)? *off / on / don't know*
   - **off:** the (e) answer key is drafted by a Claude model from the World Bank documents and checked; you
     review 20 of its facts; then the files are re-sealed and re-audited, and the tag follows.
   - **anything else:** no document text is sent; (e) is reported "not assessed", C4 and C5 use (a)–(d) only
     (200 questions), no judge is run, and the tag follows now.
2. **Freeze this as `prereg-v1`?** *yes / no*
3. **The 40 paraphrase checks** (about 30 minutes: `uv run kglab seal owner-pack`, open the file it names, write
   `same` or `different` for each, then `uv run kglab seal owner-take`): *now / keep the label*

## The owner's answers

*(Recorded word for word when given.)*
