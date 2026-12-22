# Methodology (Claude Opus 5.5), written blind

*The member's reply, as returned.*

**Q1. Scope.** The draft misses the item that most protects validity: a frozen configuration for every arm.
The (a)–(d) gold is deterministic and recomputable from the repo, so sealing it protects little; what stops
steering is that every arm setting is fixed before test runs. `acceptance.yaml` must hash the prompts,
few-shot sets, the validator and its empty-result admissibility rule, the verbaliser; retrieval settings (k,
fusion weights, reranker top-n, context token cap); PPR damping and seeding, the entity linker; model digests,
seeds, the runner version. Also closed before the tag: leakage (commit the embargo draw, probe list and metric
code; seal the canary values by hash; the build may run later); the judge (its selection rule, the substitute
rule and the 160-item sampling code); GraphRAG (register it as descriptive with its document rule now, or drop
it now: leaving it open is a forking path); items 6 and 7 (measured and recorded; the paid 20-item dry runs
come after the tag). Cost: about a day; no owner time.

**Q2. Who drafts.** A Claude model is the only route the rules allow (pulling a local model is forbidden;
qwen models are evaluated; Claude is not evaluated and the judge is non-Claude, so no self-preference reaches a
scored arm), but recording Anthropic's terms is not enough. The record is overdue: Claude models have already
read World Bank text (the maintainer, and audit readers), so record the terms now, marked post hoc, and
disclose that earlier processing. Separation matters: drafting runs in a fresh session with a committed prompt
and the model snapshot named, writing straight into the sealed file; the maintainer sees counts, hashes and
validator results. Validators: offsets inside the detected section and matching the index hash; the 12-word
overlap check; an automatic no-value check against the project's graph values; each paraphrase keeps every
slot surface, adds no gold string, keeps an (f) presupposition, and names no lab or corpus. Drafting gold is
labelling, so the kickoff rule applies: one closed question to the owner now. Cost: one owner message; about
half a day of validators.

**Q3. Owner's checks.** A default with a label may apply, registered before the tag with a fixed consequence
and an expiry before the test run. The checks are audits, never edits; a repair after the tag is post hoc.
Paraphrases: more than 4 of 40 rejected heads every paraphrase result "paraphrase check failed"; if not done,
"paraphrases AI-written (Claude family), not checked by the owner", and H-S5 keeps that label. (e) spans: more
than 2 of 20 wrong, or restating a graph value, heads (e) "gold check failed"; if not done, "(e) gold
AI-drafted, not reviewed by the owner". No test statistic changes. Missing from the draft: if the 160 judge
items are not labelled, it is a failed bar under section 7 ((e) "not assessed", C4/C5 on (a)–(d), n = 200);
without that rule, AI labels could be chosen after the results are known. Cost: none if the owner declines;
about 1.5 hours if not.

**Q4. The sealed file.** Sealed, per test item: the canonical question and its paraphrase, the gold answer or
(e) facts with document id and offsets, the (f) kind, and the ladder's S0 selection (from the ladder, not
`drawn`). Canonical JSONL, sorted keys, LF, UTF-8. Kept locally plus a copy in the encrypted private backup
(D-016 item 7). Committed at the tag: the whole-file SHA-256 and a salted per-item hash list; counts by
category, family and kind; the generator code, both drafting prompts and the model snapshot; the dev file in
full. After the run: publish the file in the same form, after the overlap and person-name scans. Cost: small.

**Q5. Order.** I disagree with the draft's order: materialising test before the arms are built puts test
answers and paraphrases into the context of whoever tunes the arms.
1. Item 8; record Anthropic's terms (marked post hoc); ask the owner "Claude drafts the (e) gold and
   paraphrases; approve?"
2. Materialise dev only.
3. Build the arms on dev under a tuning protocol registered first: every dev run committed and the number of
   configurations per arm reported; one shared context budget; the vector arm tuned as hard as the others (C2,
   C4 and C5 all predict "beats vector").
4. Freeze the arm configurations; commit their hashes.
5. The SPARQL floor once on the frozen prompt; few-shot examples exclude the asked question's family; commit
   the result at once. If the API fallback fires, the API model is chosen by rule with its terms recorded
   before the tag, and the owner's yes on spending.
6. The runtime benchmark.
7. Materialise test through a command that prints only hashes and counts; (e) replacements, the ladder rerun
   and `--check`.
8. The owner's checks, or the registered default.
9. `acceptance.yaml` and its test.
10. An independent audit (Fable), disclosed as Claude-family.
11. The owner's closed yes on a one-page summary; the tag, release and Software Heritage save.

Cost: about two extra days, one owner message now and one at the tag.

**Q6. Criteria and the frozen census.** Nothing needs a criterion changed, but six things are marked or made
explicit: (1) under S0 the confirmatory population is "questions whose gold needs no entity-resolution,
enrichment or cross-source link", and claims name it (arms that read `graph:er` can lose to registry-exact
gold: a known bias against the KG and hybrid arms); (2) (d) has no d2 family under S0, so C3 tests
within-scheme taxonomy only; (3) (f) has 24 base questions, so the test set is 264 base and 528 items; (4) (e)
replacements and the ladder rerun (D-027, A1.6) happen before the tag; (5) the new defaults and the
judge-unlabelled rule are design changes, logged in EVAL_DESIGN before the tag and named in the owner's
question; (6) a primary-model swap by the floor rule is an outcome of the rule, not a change. Cost: narrower
claims, the honest price of S0.
