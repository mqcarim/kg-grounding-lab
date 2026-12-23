# Step 5 code review 2 (D-033): `c53c639..58762c2`

Reviewer: an independent Claude Fable subagent (Claude-family, disclosed). Read-only; nothing edited, staged or
committed; no eval run, no index build, no call to the Ollama server; `data/runs/dev-tune-*-05` not opened
(the two committed `-05` runs, `closed_book` and `kg_sparql`, were read through their committed files).

Checks run:
- `uv run --group er --group enrich pytest -q -n 4 -p no:cacheprovider tests/test_eval_*.py tests/test_retrieval_*.py`: 341 passed.
- `uv run ruff check src tests`: all checks passed. `uv run mypy src`: no issues in 108 files.
- Every committed manifest and `score.json` under `data/runs/` read by script; the 66 retrieval run files of
  `vector` 03/04 and `hybrid_ppr` 03/04 compared; all 1,404 fact sheets rendered with `factsheet-1`
  (from `8cada93`) and `factsheet-2` (HEAD) and compared by length only.

No blocker in the changed code itself. The blockers and majors are about what a `dev-freeze` at this point
would claim.

## Findings

### 1. BLOCKER (procedural): HEAD's default configuration has no committed dev run
- Where: `src/kglab/retrieval/factsheet.py:65` (`TEMPLATE = "factsheet-2"`), `data/retrieval/index-manifest.json`,
  `docs/EVAL_DESIGN.md:71` ("`vector` 4, `hybrid_ppr` 4") and the table.
- Evidence: `58762c2` changes the corpus (`corpus_manifest_sha256` `8ea01b09…` in runs 01–04, `e23ca2d2…` in the
  manifest at HEAD). No committed run of `vector` or `hybrid_ppr` records the new corpus;
  `git status` shows `data/runs/dev-tune-vector-qwen3-8b-05/` untracked; the table has no round 3 row.
- Fix: commit both `-05` runs with `score.json`, add their rows and update the per-arm counts before any
  `dev-freeze`. A freeze now would name a configuration no committed record supports.

### 2. MAJOR: "the vector arm is tuned with the same effort" is not supported by the table
- Where: `docs/EVAL_DESIGN.md:31-32` (the promise), `:71-95` (the table).
- Evidence, counted from the table and the manifests' `arm.config` diffs:
  - `kg_sparql`: 6 runs, of which 4 carry a change of its own (02 schema comments and two reading lines;
    03 validator 2; 04 the `AS` rule; 05 validator 3, see finding 4).
  - `closed_book`: 5 runs, 1 change of its own (02).
  - `vector`: 4 runs, 1 change of its own (04: one integer, `lexical_first` 0 to 1). 01–03 are shared changes.
  - `hybrid_ppr`: 4 runs (01 not completed), 1 change of its own (04: `MAX_ITERATIONS`, a bug fix) plus the
    shared retrieval change.
  - None of the settings section 1 says are "chosen on dev" has been varied for `vector`: `rerank_n`,
    `fused_top_k`, `rrf_k`, `dense_top_k`, BM25 `k1`/`b`, the 12,000-character budget, unit headers.
    One value of `lexical_first` was tried.
  - `vector` 04 stands at 18 of 50, (c) 0 of 12, (b) 4 of 14 (`score.json`), against `hybrid_ppr` 31.
  - A known, cheap failure is left: in run 04 the named project's fact sheet is still not among the 10 kept
    for 4 of the 21 questions that name a project (`wb-P162671`, `wb-P163461`, `wb-P099270`, `wb-P169071`;
    BM25 ranks 7, 10, 20, 91, a document chunk first each time).
- Why it matters: C1 to C4 each predict an arm beats `vector`. A reviewer of the paper will read 1 knob
  against 4 as an under-tuned baseline.
- Fix: before the freeze, run and commit a small declared grid for `vector` (for example `rerank_n`,
  `lexical_first` 2–3 or "best fact sheet by BM25 first", `fused_top_k`), or state in section 1 exactly which
  knobs were varied and which were left at their as-built value and why. Report "changes of its own" per arm,
  not only runs per arm: the run count (6, 5, 4, 4) hides the asymmetry.

### 3. MAJOR: decisions rest on single runs whose noise is unmeasured, and one change was kept without effect on its target
- Where: `docs/EVAL_DESIGN.md:97-116` (the paragraphs after the table); every manifest has `"repeat": 1`.
- Evidence:
  - Section 9 (`:450-451`) measured that at temperature 0 with a fixed seed 2 of 20 closed-book answers differ
    on a repeat. No such measure exists for the grounded arms.
  - Differences read as effects: `hybrid_ppr` 28 → 30 ("gained two"), 30 → 31 ("gained one"), `vector` 15 → 14,
    14 → 18. Only the last has support outside the score (finding 6 confirms the retrieval change is real and
    deterministic).
  - The `bac6660` instruction ("use only what they state about the thing the question names") was written for
    (f). (f) abstention after it: `vector` 0 of 6, `hybrid_ppr` 0 of 6, as before. Its other movements:
    `vector` −1 correct and abstentions 3 → 7; `kg_sparql` (a)–(d) abstentions 6 → 12 and (d) correct 4 → 2;
    `closed_book` 2 new wrong values on (a). It was kept, and the `kg_sparql` movement is "read as variation".
- Fix: run each arm's candidate final configuration at `--repeat` 3 or more on dev (or re-run one earlier
  configuration unchanged) and state the spread; then say for each kept change whether its effect exceeds it.
  Either show the scoped instruction does something, or say plainly it is kept on grounds of principle with
  no measured effect.

### 4. MAJOR: `kg_sparql` 05 against 04 is not "the caps only", and "run-to-run variation" is misattributed
- Where: `docs/EVAL_DESIGN.md:110-112` ("The caps change only the reply's bounds, so `kg_sparql` 05 against 04
  … is read as the model's run-to-run variation"); the table row "`kg_sparql` 05 | the capped answer schema".
- Evidence (manifest diff 04 → 05): `validator_version` 2 → 3; `few_shot.pool_sha256` `2bf79e06…` → `4390fb25…`;
  `templates.instruction` `5f344a61…` → `a4338f85…` (`b5e97a9` also reworded the quotes line of
  `instruction.txt`: "at most two", "50 words in all" dropped). The instruction is the system message of the
  generate call (`src/kglab/eval/kg_sparql.py:216-238`), so every one of the 66 generate prompts changed
  (`prompt_template_sha` and `prompt_eval_count` differ on 66 of 66) and 25 of 66 generated queries differ.
  For 05 → 06, with only the instruction changed: 31 of 66 generated queries differ, valid 37 → 39.
- So: an edit to the answer instruction made for `vector`/`hybrid_ppr` perturbs a third to a half of
  `kg_sparql`'s queries. That is prompt sensitivity, caused by the change, not sampling noise; and row 05
  also carries validator 3 and the few-shot exclusion from the review fixes.
- Fix: correct the row ("capped schema; the quotes line of the instruction; validator 3; fixtures excluded
  from few-shot") and the sentence. Consider whether the generate call should carry the answer instruction at
  all; if it stays, say that shared instruction edits move `kg_sparql`'s validity by about ±2 of 50.

### 5. MAJOR: `factsheet-2` bundles three changes, so its own withdrawal rule cannot be applied
- Where: `docs/EVAL_DESIGN.md:118-128`; `src/kglab/retrieval/factsheet.py:65-66, 158-169, 228-235, 263`.
- Evidence: one template version adds study regions (expected gain: up to 4 `b-document-project-region`
  questions), rewords the crosswalk, and adds the `LEFT_OUT` line. The rule is "a fall in correct (a)–(d)
  answers or a rise in abstention on (f)'s answerable twins on dev withdraws that line". With one bundled run
  a loss caused by the line can be hidden by the study-region gain; the rule has no threshold although
  single-run movements of 1 to 4 are unexplained (finding 3); and dev holds only 2 answerable twins
  (`a-dac-code`, 2 items; no `a-disbursed-amount` item on dev).
- Also: the three changes are steered by 6 (f) items from 2 of the 7 (f) templates (`f-wb-dac`,
  `f-wb-disbursement`). This is the third round in a row aimed at them (`bac6660`, `695484d`, `58762c2`).
  The document says so honestly, and tuning on dev templates is not a test leak (no test file exists in the
  repo; `git diff --stat c53c639 58762c2 -- eval data/questions` touches only `instruction.txt`). But the
  argument it gives against "none recorded" lines applies, more weakly, to the `LEFT_OUT` line too.
- Fix: one more pair of runs with `factsheet-2` minus `LEFT_OUT` (an ablation), or drop the line, or restate
  the rule with a threshold and an explicit admission that it is judged on a bundled run.

### 6. MINOR: the "37 of 37" evidence is true by construction, and one sentence overstates what `lexical_first` fixes
- Where: `docs/EVAL_DESIGN.md:48-53` and `:116`; `src/kglab/retrieval/config.py:13-18`.
- Recount from the committed run files (`vector` 03 and 04, 66 each):
  - Named fact sheet is BM25's best unit: 15 of 21. Confirmed.
  - Named fact sheet absent from the 10 kept in run 03: 9 of 21. Confirmed.
  - BM25's best unit is a fact sheet: 37 of 66; it is first in run 04's reranked list: 37 of 37. Confirmed, but
    `lexical_first = 1` puts BM25's best unit first always (66 of 66), so this cannot be evidence that long
    fact sheets need no splitting. "Named" is also wrong for the 37: only 15 are the named project's.
  - Of the 9 left out, 5 are cases where BM25 ranked the sheet first and are fixed; 4 are not (finding 2).
    The section 1 sentence reads as if all 9 were.
  - Also confirmed: run 04's lists equal run 03's with BM25's best moved to the front (no mismatch in 66);
    every list has 10 distinct units; `hybrid_ppr` 03/04 retrieval files are identical to `vector` 03/04's.
- "Whether to split them is settled on dev" was settled without a run. Under `factsheet-2` the sheets grew
  (mean +203 characters, max 5,821 → 7,101; over 2,000 characters 297 → 358; theme list starting past
  character 2,000: 3 → 16), so "a quarter are longer than 512 tokens" is stale.
- Fix: reword to "17 of 21 after the change, 12 of 21 before"; drop "37 of 37" or call it a consistency
  check; re-measure the over-512-token share for `factsheet-2`.

### 7. MAJOR (cheap to fix now, impossible after the freeze): the schema caps cut citations and a third of the quotes
- Where: `src/kglab/eval/prompts.py:42-44` (`CITATION_CHARS = 100`, `QUOTE_CHARS = 125`);
  `eval/prompts/hybrid_ppr.txt` ("a resource is written as its id, followed by its label in square brackets
  … Cite the ids you used"); `eval/prompts/instruction.txt` ("at most 25 words each").
- Evidence, counted from cache records (lengths only):
  - `hybrid_ppr` citations exactly 100 characters long: 10, 9, 8 in runs 02, 03, 04. The model cites facts as
    "id [label]" and the grammar cuts the string. `vector`: 0.
  - Quotes at the 125-character cap: `vector` 24 of 66 (run 03), 18 of 72 (run 04); `hybrid_ppr` 24 of 65,
    20 of 70. The instruction still promises 25 words; the grammar allows about 18 to 20.
  - `answer` at 20 items: 1 record in `vector` 03 and 04, 1 in `hybrid_ppr` 04 (harmless; gold sets are ≤ 10).
- Why it matters: traceability and citation checks (section 3, deferred by triage 10a) will be computed on
  test from these fields. Cut citations hit `hybrid_ppr` only; cut quotes end mid-word. EVAL_DESIGN says "no
  quote was withheld" under the 125 cap but not that about 30% are truncated.
- Fix before the freeze: tell `hybrid_ppr` to cite the id alone (or raise `CITATION_CHARS`, or define the
  citation as the text before the first space); define quote matching as "a prefix of a source span counts";
  state the truncation rate in EVAL_DESIGN; make the instruction's number agree with the cap.

### 8. MINOR: "Study regions" renders a country's property as the project's, the same thing the crosswalk rewording removes
- Where: `src/kglab/retrieval/factsheet.py:228-235`.
- Evidence: 29 of 1,404 sheets list a study region for only some of their countries (one fixture sheet lists at least 8 countries and a single study region); 7 sheets have two regions. The line label does not say
  whose region it is.
- Also: it is a pre-joined two-hop answer (project → country → `kgl:inRegion`) placed in `vector`'s corpus
  because `vector` scored 0 of 4 on the dev template that asks it. That is a defensible baseline-strengthening
  choice, but it is not "fidelity to the graph" in the sense used for the crosswalk; say so.
- Fix: word it per country ("Kenya (country-KEN), study region Eastern Africa (…)") or label it "Study regions
  of its countries"; disclose the pre-join in section 1.

### 9. MINOR: `hybrid_ppr` 04 changes two things at once
- Where: table row `hybrid_ppr` 04; manifest diff 03 → 04: `ppr.max_iterations` 100 → 200 and
  `retrieval_config_sha256` `ef2cb634…` → `71fed8c7…`.
- Evidence: items record `converged: false`, 100 iterations on 66 of 66 in run 03; `converged: true`, 102 to
  137 iterations on 66 of 66 in run 04 (the code comment's "about 142" is a bound; the observed maximum is 137).
  The +1 cannot be assigned to either change.
- Fix: say so in the paragraph; no new run needed if finding 3's repeats are made.

### 10. MINOR: `RetrievalConfig` hash and round trip around `lexical_first`
- Where: `src/kglab/retrieval/config.py:74-85`; `src/kglab/retrieval/commands.py:31-39`.
- Evidence:
  - `from_dict` of an as-built config (the `retrieval.config` of runs 01–03 has no `lexical_first` key) yields
    `lexical_first = 1` and hash `71fed8c7…`, not the recorded `ef2cb634…`. `commands.Options.settings` documents
    "fields it leaves out keep their defaults", so a config file copied from an old manifest silently gets the
    new behaviour. The hash check catches the mismatch, but only if someone compares.
  - With `lexical_first = 0`, `as_dict()` still holds the key while `sha256` omits it, so
    `sha256(canonical(manifest.config)) != manifest.config_sha256` for any future as-built run; a verifier must
    know the rule.
  - The test (`tests/test_retrieval_search.py:63-70`) round-trips only dicts that hold the key.
- Fix: add a test that `from_dict(<run 02's recorded config>)` is refused or documented as needing
  `"lexical_first": 0`; note the omission rule next to `config_sha256` in `search_manifest`.

### 11. MINOR: the index manifest at HEAD no longer supports what EVAL_DESIGN says about it
- Where: `data/retrieval/index-manifest.json`; `docs/EVAL_DESIGN.md:467-474`; `src/kglab/retrieval/dense.py:221`.
- Evidence: HEAD's manifest: `runs: [embedded 1404, reused 217057, 141 s, 9.95 units/s]`,
  `total.embedded 1404`. EVAL_DESIGN cites "61,277 units in 2,150 s, 28.5 units a second" from this file; that
  is the `5148de3` version (file SHA `76bd1486…`, the value runs 01–04 record). The manifest is rewritten on
  each corpus change, so the one four runs point to exists only in history. It holds wall-clock fields, so
  rebuilding the same index gives another hash: if `factsheet-2` is withdrawn, the frozen arm's
  `dense_index_manifest_sha256` can never equal the one runs 01–04 recorded. It holds no hash of the vectors.
- Fix: cite the commit for the timing; hash a timing-free subset (or add a vectors/shards hash) for the
  arm's identity.

### 12. NIT: `search.py`
- `src/kglab/retrieval/search.py:90`: `{q for q, _ in fused}` reuses the name `q` (the query embedding two
  lines up) inside the comprehension and rebuilds the set for each kept unit. Correct, but rename and hoist.
- `:44`: `RUN_FORMAT` is still `retrieval-run-1` although `reranked` is no longer sorted by score and may hold
  a unit absent from `fused`. The config hash separates them; a note in the format's description is enough.
- Edge cases read and found sound: fewer BM25 hits than `lexical_first` (slice gives fewer; the rerank fills
  the rest); no BM25 hit (as built); a kept unit already in `fused` (not read twice, not listed twice);
  `lexical_first == rerank_n` (`rest[:0]`); `lexical_first > rerank_n` refused in `__post_init__`.
  Not tested: the first two. Add one test each.

### 13. NIT: repeat-limit handling
- `src/kglab/eval/ollama.py:46, 218-224`: the match is on the server's English message inside an HTTP 500
  body cut to 300 characters (`:85`). No test goes through `urllib_transport`'s `HTTPError` path, and no
  capped run has met the limit (`repeat_stops` 0 in all 10 capped runs), so the path has run once, in the
  incident. Add a transport-level test with the recorded message.
- The pytest run prints a `ConnectionAbortedError` traceback from a test HTTP server (all tests pass). Quiet it.

## Checked and sound
- **Table against records.** Every "correct", "valid" and "(f) abstained" cell of rows `kg_sparql` 04–06,
  `closed_book` 03–05, `vector` 01–04, `hybrid_ppr` 02–04 equals its `score.json` summary (valid = 50 − failed
  on (a)–(d)): 20/35/4, 19/37/4, 19/39/4; 0/6 ×3; 12, 15, 14, 18 with 0 of 6; 28, 30, 31 with 0 of 6. The prose
  counts checked also hold: `vector` 01 17 withheld and 4 length stops; abstentions 3 → 7; (a) 3 → 5 and
  (d) 7 → 9 in `vector` 04; `closed_book` 05 two wrong on (a); withheld (e) answers 2 and 3 in round 1.
- **Manifests.** All 19 run folders are committed. Each run made at `c45861d` or later (13 runs) records `dirty: false`, its
  commit, `asked_sha256`, and template hashes equal to both the run's `prompts/` copies and
  `eval/prompts/` at the recorded commit. Schema hash `7008…` → `af3b…` (`b5e97a9`) → `3a0d…` (`bac6660`) as
  claimed; `vector`/`hybrid_ppr` 04 record `695484d` and retrieval config `71fed8c7…` with `lexical_first: 1`;
  01–03 record `ef2cb634…`, which `RetrievalConfig(lexical_first=0).sha256` reproduces (tested).
  `hybrid_ppr` 01 is committed as `running`, unscored, as the table says; the post-run correction of
  `vector` 01's context block is disclosed in `ef4467a`.
- **Sharing.** The instruction and the schema are one file and one object for all four arms;
  `hybrid_ppr` builds its retriever from the same `RetrievalConfig()` default as `vector`.
- **Fixture.** `factsheets-sample.jsonl` is reproduced byte for byte by the test from the committed tables
  (not skipped); field order holds for all 1,404 sheets; 511 sheets carry a crosswalk match and none of them
  has purpose codes of its own.
- **Context.** `over` 0, `length_stops` 0, `repeat_stops` 0 in every capped run; largest prompt 6,069 of 8,192.
  Under `factsheet-2` 4 sheets exceed the 6,000 characters `hybrid_ppr` leaves for passages when facts fill
  their half (0 before); such a sheet, kept first, is cut with an ellipsis and shown alone. Rare; worth a line.

## Verdict

**Ready for `dev-freeze`: no.**

The changed code is correct and the committed records match what EVAL_DESIGN reports, cell by cell. What is
not ready is the claim a freeze would make:
1. HEAD's configuration (`factsheet-2`) has no committed run (finding 1).
2. `vector` has had one knob of its own turned against four for `kg_sparql`, with a known retrieval miss
   left on 4 of 21 named-project questions (finding 2).
3. Changes are kept or explained on single-run differences of 1 to 4 questions with no noise estimate, and
   one explanation in the text is wrong on the record (findings 3 and 4).
4. `factsheet-2` cannot be judged by its own withdrawal rule as bundled (finding 5).
5. The reply caps cut `hybrid_ppr` citations and about 30% of quotes, which only matters on test, when it
   can no longer be changed (finding 7).

Minimum to freeze: commit and tabulate the `-05` runs; a small declared `vector` grid or an explicit list of
untried knobs; repeats (3 or more) of each arm's final configuration with the spread stated; an ablation or a
restated rule for the `LEFT_OUT` line; the citation and quote decisions of finding 7; the text corrections of
findings 4, 6 and 11.

Counts: blocker 1, major 5, minor 5, nit 2.
