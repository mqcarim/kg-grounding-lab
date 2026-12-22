# Delivery and engineering (Claude Fable 5.2), written blind

*The member's reply, as returned. It read the brief, EVAL_DESIGN, D-001, D-022, D-031, D-032, DATA_SOURCES §2a,
SCENARIO_IN_FORCE, TABLE.md, `eval/models.json`, `pyproject.toml` and `.gitignore`; it ran nothing against
Ollama and opened no document text. Runtime figures are its estimates, not measurements.*

**1. Scope: right items, wrong size in three places.** Before the tag, "closed" means:
- Item 8: a doc line.
- Item 4: `kglab questions` renders (a)–(d) and (f) byte-identically from the frozen deal (a double run);
  both gold implementations agree; the dev file is committed; the test file is sealed; "no tagged gold
  exists under S0" is recorded.
- Item 5: one floor run from a clean tree at a recorded commit.
- Item 6: measured numbers written into section 8.
- Item 7: only the channel actually used for drafting; the evaluated tiers wait for Phase 4.

Missing: an **arm configuration freeze** (the design names no reranker, fusion rule, top-k, PPR damping,
entity linker, `num_ctx` or `num_predict`; each needs a pinned name, file hash and prompt-template hash in
`acceptance.yaml`); **counted totals** (S0 gives 264 base and 528 test items, not 280/560, and 66 dev; C4/C5
stay at 240; `acceptance.yaml` reads `table.json`, not section 2's planned table); **a default for the 160
judge items** (question 3); **a test-split guard in the runner** (refuses test unless the tag is an ancestor,
the hashes match and no run-once ledger exists; tested). Too big: **leakage** (freeze section 6 as text;
register the probe-file hash in a second tag, `prereg-leak-v1`, before any probe runs) and **GraphRAG**
(optional, first cut; its document rule is due before its index, not before the tag). Cost: about 8 to 10
maintainer days; about 3 saved by deferring leakage.

**2. Drafting: Claude for both, with one condition.** Paraphrases hold no local-use text, so a non-maintainer
Claude model can write them now. (e) gold sends chunks to Anthropic: the terms to record are those of the
channel in use, the owner's Claude Code plan and its training setting, not the API terms in general; only the
owner can confirm that, in one line. If it cannot be verified, stop; do not pull a model onto the owner's
Ollama. "Stop and ask before labelling data" applies; record that the design's own text plus the delegation
covers it. Tooling: a drafter and a second-model verifier, with write-time checks that offsets resolve,
`kglab overlap` passes, no person names appear, no graph-held value appears, and the slice check holds. Cost:
about 1.5 days, no money, the same-family disclosure.

**3. Owner checks: a default, with a cut-off at the tag.** One local command for the 40 paraphrases and 20
(e) spans; corrections change gold only before the tag; a later check is reported and changes no item.
Labels: "(e) gold: AI-drafted, AI-verified, not reviewed by the owner" and "paraphrases not checked by the
owner". C4/C5 are printed as registered with the (a)–(d) line beside them (section 4). Judge items: register
now that if the 160 are not labelled within a stated window after the test run, section 7's failure path
applies ((e) "not assessed (judge not validated)", C4/C5 on n = 200); that is a new default, in the change
table, for the owner's sight. Cost: (e) will probably end up descriptive.

**4. The seal: integrity, not secrecy.** `instances.jsonl` and the templates are public, so (a)–(d) and (f)
test questions are derivable by anyone. Two sealed files under a git-ignored path: `test-questions`
(canonical plus paraphrase), all the runner may load, and `test-gold` (with (e) facts), all the scorer may
load. Committed: both SHA-256s, per-category counts, the dev file in full (dev (e) facts in the lab's words
with offsets), the generator, the drafting prompt hashes and a text-free drafting log. The (e) gold and
paraphrases cannot be regenerated, so a second copy outside the working tree is required before the tag.
Cost: half a day.

**5. Order: benchmark first, not sixth.** qwen3:8b is 5.2 GB and the workstation GPU has 6.1 GB, so context
length decides whether layers spill to CPU; the 52-hour estimate is the plan's largest unknown.
1. Runner, cache and `closed_book` (the D-001 cache key, digest refusal, atomic per-item writes); then the
   20-question benchmark, recording the processor split and running each item twice for rerun stability.
2. Questions (item 4), with (e) drafting in parallel.
3. Embedding of all chunks, checkpointed by chunk id, vectors local (it touches test-country documents but
   runs no question, so it is permitted).
4. The other arms, tuned on dev.
5. A `dev-freeze` commit, then the floor once.
6. `acceptance.yaml`, the audit, then the owner.

Independent checks: one code review after step 4 (the guard, quote caps, few-shot and twin-frame rule) and the
Fable audit before the tag. The owner sees one page (counted totals, the three default labels, the measured
runtime, the floor result) and answers one closed question. Any API-primary fallback spends money and is a
hard stop.

**6. What would change a criterion or the census.** `eval/models.json` pins two models; if qwen2.5-coder:7b
is not on the owner's Ollama, section 5's first branch cannot run without the owner pulling it; settle this
before measuring (skipping the branch is a marked change). (e) replacements from the reserve go in a separate
layered file, or `--check --census` breaks on "replaced 0". Rendering never swaps an instance by hand: ladder
only, logged in POOL-log. Naming the reranker and fusion rule is a completion; log it. The floor is tuned and
measured on the same 50 questions: disclose it. Determinism: the claim is replay from cache, not regeneration.
