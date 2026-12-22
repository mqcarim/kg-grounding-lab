# Council brief: the plan for the pre-registration step (2026-12-22)

Repository: <repo> (read-only for you; do not edit, commit or run anything that writes, and do not call the
local Ollama server).

## Where things stand

- Phase 3's census is frozen (`pool-complete`, `feasibility-v1`); the packs are closed as declined (D-031),
  and the owner confirmed that in writing on 2026-12-22 (D-032): "yes confirm D-031 and start the
  pre-registration". Scenario S0 is in force ([SCENARIO_IN_FORCE.md](../../SCENARIO_IN_FORCE.md)): (a) 40/40
  test instances from 13 families, (b) 60/60 from 10, (c) 40/40 from 16, (d) 60/60 from 9, (e) 40/40 from 20
  (anchors eligible, gold pending), (f) 24/40 from 3 (not assessed). Gold reads only questions tagged `none`
  or `registry-exact`.
- No arm exists yet in code: no retrieval, no embedding index of the chunks, no SPARQL generator, no PPR, no
  runner. The templates, both gold implementations (SPARQL and Python, which agree), the dealt instances
  (`data/feasibility/v1/instances.jsonl`) and the gold dataset exist. Local models are pinned in
  `eval/models.json` (qwen3:8b primary, qwen2.5:3b continuity) on the owner's Ollama, which the lab may call
  for inference but never pull to, stop or reconfigure.
- The owner's standing delegation: "keep going until everything is done.. dont wait for me.. any questions..
  fomr council and cinsult fable"; "i approve all.. just do wat must be done.. carry on going.. only ata the end
  if theres anything you simply cannot do then ill do it". Hard rules from the kickoff: never spend money
  without asking; stop and ask before labelling data, downloading more than 2 GB, or changing the
  pre-registered acceptance criteria; any post-hoc change is marked.
- D-001 item 9 and DATA_SOURCES "Third-party model APIs": local-use World Bank text goes to a model provider
  only once that provider's terms (no training on API inputs, limited retention) are recorded there with URL
  and date. None is recorded yet. The maintainer and every council member are Claude-family models served by
  Anthropic.

## What the design says is open before `prereg-v1` (EVAL_DESIGN, "Open before `prereg-v1`")

4. Gold for tagged instances, from `gold-links`; the sealed test file. (Under S0 no `gold-links` exists, so
   no tagged instance has gold; gold is the `none` / `registry-exact` questions.)
5. The SPARQL floor, measured once on the final dev set (section 5): validity of qwen3:8b on the 50
   KG-answerable dev questions, with the rule for qwen2.5-coder:7b and the API fallback.
6. The local embedding runtime and the dry runs of section 8.
7. The model providers' terms on API inputs, recorded in DATA_SOURCES §2a before the first paid run.
8. The w3id redirects merged (merged 2026-12-17; not yet marked closed).

Also in EVAL_DESIGN: the design "will be frozen in `acceptance.yaml` and tagged `prereg-v1` at the end of
Phase 3, after the owner approves it"; paraphrases are "written by a model that is not evaluated, and the owner
checks 40 of them"; (e) gold spans are "drafted by a model that is not evaluated. The owner reviews 20";
"Sealed test file. Its hash is committed at the tag, and the test split is run once". The evaluated models are
qwen3:8b, qwen2.5:3b and two non-Anthropic API tiers chosen in Phase 4; the judge is a non-Anthropic mid-tier
API model. The paid API runs ($16 planned, $20 cap) come after the tag and need the owner's yes on spending.

## Read first

docs/EVAL_DESIGN.md (all); docs/DECISIONS.md D-001, D-016, D-022 (plan steps and "What proceeds without
verdicts"), D-027, D-031, D-032; docs/FEASIBILITY.md sections 1, 7 and 8; DATA_SOURCES.md sections 2a and
"Third-party model APIs"; docs/SCENARIO_IN_FORCE.md; data/feasibility/v1/TABLE.md; eval/models.json.

## The maintainer's draft plan (to be judged, not assumed)

1. Close item 8 (a doc line).
2. Item 7, in part: record Anthropic's API terms in DATA_SOURCES (URL, date, quoted clauses), so that a
   non-evaluated Claude model may draft (e) gold facts from local-use chunks; the evaluated API tiers' terms are
   recorded in Phase 4 when the rule picks them, before any paid run.
3. Item 4: materialise the question set under S0 from the frozen deal and ladder: render each question from
   its template and surfaces, compute gold with both implementations (they must agree), write the dev file
   (committed) and the test file (sealed: kept out of git until the test run, its SHA-256 committed at the
   tag). (e): a non-evaluated Claude model drafts gold facts in the lab's own words with document id and
   character offsets (DATA_SOURCES §2a). Paraphrases: a non-evaluated Claude model writes one per test question.
4. Build the four arms and a resumable runner, run on dev only: `kg_sparql` (schema prompt, few-shot from dev
   families and CQ fixtures, validator, one retry), `vector` (bge-small + BM25 + reranker over chunks and fact
   sheets), `hybrid_ppr`, `closed_book`.
5. Item 5: measure the SPARQL floor once on the final dev set and apply section 5's rule.
6. Item 6: measure the chunk embedding runtime and a 20-question dev benchmark of the local models; write the
   measurements into section 8.
7. Write `acceptance.yaml` (the design in machine-readable form, with a test that it matches EVAL_DESIGN and
   the census), then an independent audit (Fable), then the owner's approval of the design, then the tag,
   a release and a Software Heritage save.
8. The owner's checks (40 paraphrases, 20 (e) spans): batched into one local session at the end, with a
   default if not done.

## The questions

1. Is the plan's scope right: which items must close before the tag, and what does "closed" mean for each?
   Is anything missing (for example the leakage build of section 6, the canaries, the GraphRAG option, or
   the judge-validation sample)?
2. Who drafts (e) gold facts and the paraphrases, given "a model that is not evaluated", D-001 item 9, and that
   the maintainer's family wrote the templates and labels? Is recording Anthropic's terms enough, or is there
   a better route (a local non-evaluated model would mean pulling a model onto the owner's Ollama)?
3. The owner's checks (40 paraphrases, 20 (e) spans; the 160 judge items come after the test run): must they
   be done before the tag, or does a default with a stated label apply, as D-031 did for the packs? What
   label and what effect on claims?
4. The sealed test file: what exactly is sealed, where is it kept, and what is committed (hash, counts,
   dev file in full)? Note that (e) gold facts rest on local-use documents and §2a's rules.
5. Order and gates: what may run on dev before the tag (arms, floor, benchmark), and what independent checks
   each step needs before the next. What must the owner see before the tag, given "after the owner approves
   it" and the owner's standing "i approve all"?
6. Anything in the plan that would change a pre-registered criterion or the frozen census, and so must be
   marked or avoided.

Answer each question with a ruling, its reason, and what it costs. Say plainly where you disagree with the
draft plan. At most 900 words. Write your answer as your reply; do not write files.
