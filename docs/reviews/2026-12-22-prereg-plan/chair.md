# Chair's ruling (Claude Fable 5.2): the pre-registration plan, 2026-12-22

*The chair's reply, as returned, lightly reformatted. It read the brief and the three blind answers and checked
their factual claims in the repository.*

**Checked in the repository.**
- Counted S0 totals (`TABLE.md`): test 40+60+40+60+40+24 = 264 base, 528 with paraphrases; dev 66, of which 50
  are (a)–(d). Not 280/560.
- (d) under S0: "d1 DAC side 3, d1 World Bank side 6, d2 0; C3 assessed".
- `eval/models.json` pins only qwen3:8b and qwen2.5:3b; qwen2.5-coder:7b appears only in rule text. *(The
  maintainer then read the owner's Ollama model list, read-only, on 2026-12-22: qwen2.5:3b and qwen3:8b only.)*
- Claude models have already processed World Bank document content: D-025's precision audit ("Two Opus 5.5
  readers judged each item") and D-015's heading rule, tuned on fetched documents. DATA_SOURCES records no
  provider terms, so methodology's "overdue" is right.

## 1. Rulings

**Q1 Scope.** Items 4–8 close before the tag, plus four additions: an arm-configuration freeze hashed in
`acceptance.yaml`; counted totals read from `table.json`; a test-split guard in the runner; the judge's
selection rule, substitute rule and sampling seed. Leakage (with delivery): `prereg-v1` freezes section 6 as
text, with the embargo seed and the metric definitions; the build and the probe-file hash go in
`prereg-leak-v1`, before any probe runs and with the arm configurations unchanged. Building it now costs about
3 days and protects nothing the second tag does not. GraphRAG stays as registered: optional, first cut,
descriptive, document rule committed before its index.

**Q2 Drafting.** Claude drafts both, in a fresh non-maintainer session with a committed prompt and a named
snapshot; a different Claude model verifies, with deterministic validators. The reviewer's evaluated-qwen
flagger is rejected: no evaluated model sees test items before the run. The terms recorded are those of the
channel actually used (delivery), marked post hoc with the earlier processing disclosed. "Claude-family, the
maintainer's family" is disclosed wherever the gold is described. Drafting gold is labelling, and that hard
rule outranks "i approve all"; the owner is reachable, so ask now.

**Q3 Owner checks.** A default with a label, offered once at the tag. Corrections change gold only before the
tag; after it the checks are audits only. Thresholds (methodology): more than 4 of 40 paraphrases rejected
gives "paraphrase check failed"; more than 2 of 20 spans gives "(e) gold check failed". Labels if not done:
"paraphrases AI-written (Claude family), not checked by the owner"; "(e) gold AI-drafted, AI-verified, not
reviewed by the owner", worded as "applied under standing delegation", never "owner approved". The 160 judge
items: the default is registered now (two of three members): if they are not labelled within 30 days of
delivery, section 7's failure path applies ((e) "not assessed (judge not validated)", C4/C5 on (a)–(d),
n = 200). Leaving it open lets the choice be made after results are known.

**Q4 Seal.** Integrity, not secrecy: (a)–(d) and (f) are derivable from public files. Two git-ignored files,
`test-questions` (runner only) and `test-gold` (scorer only), canonical JSONL. Committed at the tag: both
SHA-256s, a salted per-item hash list, counts by category and family, the dev file in full, the generator,
prompt hashes and a text-free drafting log. A second copy outside the working tree (the encrypted backup)
before the tag. A resume rule for crashes and a run-once ledger. Published after the run, once the overlap
and person-name scans pass.

**Q5 Order.** Methodology wins on the main point: dev only until the arms are frozen; test is materialised
afterwards by a command that prints only hashes and counts. Delivery wins on sequencing: runner and benchmark
first. The floor is measured once at the `dev-freeze` commit; the reviewer's "re-measure if rebuilt" is
rejected (a rebuild after the freeze is a marked post-hoc change). The owner gives one explicit yes on a
one-page summary; spending is always a separate ask.

**Q6.** No criterion changes; the items in section 4 are logged.

## 2. Adopted plan

| # | Step | Done means | Gate |
|---|---|---|---|
| 1 | Close item 8. Record the terms of the channel in use in DATA_SOURCES, post hoc, with the earlier processing disclosed. Put the owner's question A. | Committed; the owner has answered | The owner's answers |
| 2 | Log the design changes (section 4) and the tuning protocol in EVAL_DESIGN | Committed before any dev run | Self-check against this ruling |
| 3 | Runner, cache, `closed_book` and the test-split guard; then the 20-question dev benchmark, each item twice | Guard tested; runtime and processor split in section 8 | Tests pass |
| 4 | Materialise dev only, (a)–(d) and (f); dev (e) drafting only if A1 and A2 are yes | Double run byte-identical; both gold implementations agree; dev file committed | `--check` |
| 5 | Embed all chunks; build `kg_sparql`, `vector` and `hybrid_ppr`, tuned on dev | Every dev run committed; configurations per arm counted; one shared context budget | An independent code review |
| 6 | `dev-freeze` commit with every configuration hash | No template, surface or prompt changes after it | The review closed |
| 7 | The floor, once, from a clean tree; few-shot examples exclude the asked question's family | Result committed at once; section 5's rule applied | Any coder pull or API fallback is a hard stop for the owner |
| 8 | Materialise test; (e) test gold and paraphrases drafted in the isolated session; replacements through the ladder, in a layered file | Validators pass; the maintainer sees only counts and hashes; second copy made | `--check --census` |
| 9 | `acceptance.yaml` and its test against EVAL_DESIGN and `table.json` | Test passes | – |
| 10 | Independent audit (Fable), disclosed as Claude-family | Findings fixed or logged | Audit closed |
| 11 | The owner's question B on a one-page summary; then the tag, a release and a Software Heritage save | The owner's yes recorded verbatim | The owner |
| 12 | `prereg-leak-v1` before any probe; evaluated tiers' terms and the spending ask before any paid run | – | The owner on spending |

## 3. Questions for the owner

**A, now:**
1. May a Claude model that is not evaluated draft the (e) gold facts and the paraphrases, labelled
   "AI-drafted, Claude family"? yes / no
2. (e) drafting sends World Bank chunks to Anthropic through this Claude Code session. Which plan is it, and is
   "use my data to improve models" off? plan name; off / on / don't know
3. If the SPARQL floor triggers, will you pull qwen2.5-coder:7b (about 4.7 GB)? If no, that branch is skipped
   and marked. yes / no

If 2 is "on" or "don't know", (e) drafting stops and the question returns to the owner; no model is pulled as
a workaround.

**B, at the tag:**
1. The one-page summary (264/528 totals, floor result, runtime, default labels, change table): approve
   freezing it as `prereg-v1`? yes / no
2. The 40 paraphrase and 20 span checks take about an hour, one command: do them now, or accept the "not
   checked by the owner" labels? now / labels

## 4. To log in EVAL_DESIGN "Changes" (before the tag, unless marked post hoc)

- Counted totals: 264 base, 528 items, 66 dev; (f) 24.
- S0's confirmatory population: gold needs no entity-resolution, enrichment or cross-source link; the known
  bias against arms that read `graph:er` is stated.
- C3 tests within-scheme taxonomy only (d2 = 0).
- Three new defaults: the two owner-check labels with their thresholds, and the judge-unlabelled rule.
- Leakage registered in a second tag.
- Arm settings named (reranker, fusion, top-k, PPR, linker, context caps), as a completion.
- The floor is tuned and measured on the same 50 questions.
- Determinism means replay from cache.
- Who drafts and who verifies.
- **Post hoc:** the provider-terms record and the earlier Claude processing of document content.
- **Marked if it happens:** skipping the coder branch; any change after `dev-freeze`.

## 5. Dissents

- Methodology: leakage artefacts (canary hashes, probe list) belong in `prereg-v1`. Overruled on cost; the
  second tag binds equally.
- Reviewer: no judge default now, and a second-family checker for paraphrases. Overruled; the same-family
  limitation stands and is named in claims.
- Delivery: questions materialised early, in parallel. Overruled for test, kept for dev.
- Reviewer (stands): the seal is trust-only, and every gate here is Claude-family. Agreement among the members
  is not independent evidence.
