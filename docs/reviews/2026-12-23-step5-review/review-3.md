# Step 5 code review 3 (D-033): `280766a..8dffb8e`, before `dev-freeze`

Reviewer: an independent Claude Fable subagent (Claude-family, disclosed). Read-only: nothing in `<repo>` was
edited, staged, committed or deleted; no network call, no call to the Ollama server, no `kglab eval run`, no
retrieval run. No passage, quote or chunk text is reproduced here: ids, counts, hashes and paths only.

Scope: the 7 commits `2263b43`, `9489ad4`, `cc7d1e4`, `7244640`, `5a3c329`, `a7918d9`, `8dffb8e` (HEAD), with
`280766a` read for the fixes triage-2 names.

Checks run at HEAD (tree clean before and after):
- `uv run --group er --group enrich pytest -q -n 6 -p no:cacheprovider tests/test_eval_*.py tests/test_retrieval_*.py`: 357 passed, no traceback printed.
- `uv run --all-groups mypy`: no issues in 222 files. `uv run ruff check src tests`: all checks passed.
- Every `data/runs/dev-tune-*/manifest.json` and `score.json` read by script; both `grid.json` files; the
  items, run files and cache records of the round 4 and 5 runs read for counts and lengths only.
- The local corpus and dense index loaded once, read-only, and compared with the committed manifest.

## Verdict in one paragraph

**Ready to freeze: yes after fixes.** The code in scope is correct, tested, and every hash I could recompute
agrees with the record: the table's numbers match the committed scores cell by cell, and the final runs match
the code, prompts, corpus and index at HEAD. There is no blocker in the code and no test-split leak. What is
not ready is the text the freeze would make permanent: one sentence of EVAL_DESIGN about `rerank_n` is false
on the committed record (finding 1); the "noise" the three repeats measure is not what the text uses it for
(finding 2); and three decisions that cannot be made after the freeze are not yet written down: the screen
withholds 20% of `vector`'s and 37% of `hybrid_ppr`'s (e) answers on dev, for a rule the model is never told
(finding 3); the frozen retrieval setting reaches the region questions' fact sheets at BM25 ranks 21 to 96 of
100, with the more general setting tied and passed over by the tie rule (finding 4); and `kg_sparql` is frozen
below its own best, with no round of its own since configuration 04 (finding 5). Findings 1, 2, 6 and 7 are
text; 3, 4 and 5 need a recorded decision (keep and disclose is an acceptable one for each). None needs new
code. Counts: blocker 0, major 5, minor 8, nit 4.

## Findings

### 1. MAJOR: "`rerank_n` 20 showed the model the same units as 10, since the budget keeps fewer" is false
- Where: `docs/EVAL_DESIGN.md:64-65`; `src/kglab/retrieval/config.py:15-16` (docstring, "keeps fewer than
  10"); the commit message of `9489ad4`.
- Evidence: in `data/runs/dev-tune-vector-qwen3-8b-07/items` (repeat 0), the step `retrieve` has
  `kept == 10 == len(reranked)` on 50 of 66 questions (45 of 66 in `vector` 06). The budget is not the bound
  there: those 50 prompts hold 4,682 to 11,917 source characters, median 10,398 of 12,000. With `rerank_n` 20
  the arm would have shown more units on most questions. `grid.json` records counts only, and the counts are
  not equal across the pair elsewhere either: grid 01 rows 0 and 1 (34 and 35 gold shown), rows 8 and 9 (36
  and 37); grid 02 rows 0/1 and 8/9 the same.
- What is true: at the chosen `b`, `factsheet_first` and `lexical_first`, the two values tie on both measures
  (40/18 in grid 01, 42/22 in grid 02), and the rule's tie-break took the first, 10.
- Why it matters: "all arms share one context budget" is a registered promise. `vector` uses a median 10,750
  characters and under 9,000 on 11 of 66 questions; `hybrid_ppr` 07 uses 11,845 to 11,997 on every question.
  The unused room is a consequence of `rerank_n` 10, not of the budget, and the document says the opposite.
- Fix: replace the sentence in both places with what the record shows (tied on both measures at the chosen
  setting; 10 kept by the tie rule; under it all 10 units fit on 50 of 66 dev questions and the arm fills a
  median 87% of the budget). No run needed.

### 2. MAJOR: the three repeats are replays of one request, not a noise estimate for comparing configurations
- Where: `docs/EVAL_DESIGN.md:148-150` ("a difference of two or more between configurations is not
  run-to-run noise, and a difference of one is"), `:184-185`; `CHANGELOG.md` ("spread at most 1 of 50");
  `src/kglab/eval/runner.py:132-135`.
- Evidence: the repeat index enters only the cache key (`params["repeat"]`); the options are the same for
  every repeat (`seed` 42, `temperature` 0 in all 27 manifests). The answers confirm it: across the three
  repeats the `answer` field differs on 1 of 66 questions (`vector` 07), 4 (`hybrid_ppr` 07), 4
  (`kg_sparql` 07), 6 (`vector` 06), 4 (`hybrid_ppr` 06).
- So the spread measures the server's residual nondeterminism. It does not measure what differs between two
  configurations: the document's own figures are 25 and 31 of 66 `kg_sparql` queries rewritten by an edit to
  one line of the shared instruction, worth about 2 of 50 valid and 1 to 3 correct (20, 19, 19, 18/17/17
  over configurations 04 to 07 with no change aimed at it).
- Why it matters: triage-2 item 3 says "each kept change is judged against" the spread. Judged against 1,
  `hybrid_ppr`'s round 5 (34 to 35: (b) +3, (c) -1, (d) -1) and every `kg_sparql` movement since 04 look
  like effects or their absence; judged against prompt sensitivity they are not separable.
- Fix: say in the round 4 paragraph that the repeats send identical requests (same seed, temperature 0), name
  the count of answers that differ, and call the spread a replay check. State the second, larger figure
  (about 2 to 3 of 50 from a wording change that should be neutral) as the yardstick for comparing
  configurations. No run needed.

### 3. MAJOR (cannot be changed after the freeze): the screen withholds a fifth to a third of the passage arms' (e) answers
- Where: `docs/EVAL_DESIGN.md:187-188` ("6 of `vector`'s 198 and 11 of `hybrid_ppr`'s, all on (e), which is
  not scored on dev"); `src/kglab/eval/screen.py` (rule `overlap`); `eval/prompts/instruction.txt`,
  `vector.txt`, `hybrid_ppr.txt`.
- Evidence (cache records with status `refused`, error class only): `vector` 07: 6, all (e), all `overlap`,
  2 of the 10 (e) questions on each repeat; `hybrid_ppr` 07: 11, all (e), all `overlap`, 4 of 10 questions
  (3, 3, 3 and 2 repeats); `vector` 06: 5; `hybrid_ppr` 06: 12 (5 questions). `kg_sparql` and `closed_book`:
  0, as they are shown no local-use text. The right denominator is the 30 (e) items, not 198: 20% and 37%.
- No prompt tells the model the rule. The instruction asks for "the value alone, never a sentence"; nothing
  says an answer may not repeat 12 words in a row of a source.
- Why it matters: section 3 scores a withheld answer 0 everywhere. (e) is 40 of the 240 questions of C4 and
  C5, all of PC2 (vector beats KG on (e)) and H-S1 (hybrid minus vector on (e), lower bound above -0.15),
  and part of PC1 and H-S6. A rule the arm is never told then moves registered tests, more for `hybrid_ppr`
  than for `vector` on dev (10 questions; the interval is wide, but the direction is against C4 and H-S1).
  (e) has no dev gold, so no round of tuning ever saw this category's score; the retrieval settings and
  fact sheet first were chosen on (a) to (d) alone.
- Fix, one of, decided and written before the freeze:
  (a) add one sentence to `vector.txt` and `hybrid_ppr.txt` only (answer in your own words; never copy more
  than a few words in a row from a passage) and rerun both arms at three repeats, logged as a declared
  exception to "round 5 was the last" with the reason that it is a compliance rule, not an accuracy change; or
  (b) keep the prompts, and register in section 3 and section 4 the dev rate per (e) item, that withheld
  items are reported per arm and category beside every (e) result, and a descriptive line for PC2, H-S1, C4
  and C5 with withheld items left out. Either way correct the denominator in the round 5 paragraph.

### 4. MAJOR (disclose): the frozen setting reaches the region questions through word overlap, at BM25 ranks up to 96 of 100; the general setting tied and lost on order
- Where: `data/runs/dev-grid-retrieval-02/grid.json` rows 14 and 22; `src/kglab/retrieval/grid.py:141-146`
  (the rule); `docs/EVAL_DESIGN.md:60-63, 193-196`; `consult-round5.md` ("What was done").
- Evidence: for the 4 `b-document-project-region` questions the anchor fact sheet's BM25 rank in
  `data/runs/dev-tune-vector-qwen3-8b-07/retrieval/` is 27, 96, 50 and 21 (absent from the top 100 in
  `vector` 05 and 06). With `factsheet_all` 0 a sheet at rank 101 is not kept. In grid 02, `factsheet_all` 1
  is strictly better at every other `b` (gold 40, 41, 41 against 36, 37, 38; anchors 21, 22, 22 against 15,
  16, 17) and ties only at `b` 0.1 (42/22 both), where the tie rule takes the earlier row.
- The rule was fixed before the grid ran and was followed; that is sound. But the adviser asked for "one
  general rule", the general rule was built, and the freeze keeps the variant that works on dev because the
  restored line shares two words with the dev template. EVAL_DESIGN says the words are shared; it does not
  say how close to the cut-off the result is, nor that half the test items are paraphrases (264 of 528),
  which keep slot surfaces but not the template's other words. Dev holds no paraphrase.
- Also undisclosed: the new line "DAC categories of these purpose codes" shares "DAC", "categories",
  "purpose codes" with the dev templates `d-project-dac3` and `b-adb-project-sector`. Round 5's list of
  things not done includes "lines worded as the question templates".
- Fix: state the four ranks, the comparison across `b`, and the paraphrase caveat in section 1; add the DAC
  line to the disclosure. Optionally register a descriptive, retrieval-only replay on test with
  `factsheet_all` 1 (no model call), marked as not confirmatory. Changing the setting now would break the
  rule and is not what I propose.

### 5. MAJOR (decide and record): `kg_sparql` is frozen below its best, with nothing of its own since configuration 04
- Where: the table, `docs/EVAL_DESIGN.md:94-122`; `:31-32` (the promise names `vector` only).
- Evidence: correct on (a) to (d): 20 (04), 19, 19, 18/17/17 (07). Its own changes after 04: validator 3 and
  the few-shot exclusion (review fixes) and "cite ids alone". Every other movement came from instruction
  edits made for the passage arms; abstentions went 6 to 12 with the scoped instruction and stayed. In 07,
  per repeat: 12 of 50 invalid, 12 abstained (a valid query that found nothing), and on `d-dac-label`, a
  lookup of a code's name, 1 of 5 correct (3 abstained, 1 wrong) where `vector` and `hybrid_ppr` have 5 of 5;
  `c-country-sector-records` 0 of 4. Rounds 4 and 5 (a 48-setting grid, two templates, a prompt sentence)
  were spent on the passage arms: `vector` 22 to 30.
- Why it matters: C1 and C3 predict KG above vector, so an under-tuned KG arm is conservative there. C5
  predicts hybrid above KG: there it is not. A reader will ask why the arm with the most failures got the
  last two rounds off.
- Fix: either one declared round for `kg_sparql` before the freeze (its failures by check are in the
  manifest: `terms` 29, `admissibility` 21, `syntax` 6 of 56 failed final queries over three repeats), or
  a paragraph in section 1 that says so in numbers, and a line under C5. Also list, as the `vector` bullet
  does, what was left as built for `kg_sparql` (4 examples, 50 rows, `LIMIT` 1,000) and `hybrid_ppr`
  (damping 0.85, 50 nodes, fact share 0.5, the linker's thresholds) and for all arms (`num_ctx`,
  `num_predict`, the 12,000 characters): section 1 says each "is chosen on dev", and none of these was varied.

### 6. MINOR: to settle in the `dev-freeze` commit itself (the hashes)
- No file names the frozen settings yet. `runner.FROZEN_SETTINGS` (`src/kglab/eval/runner.py:211-221`)
  includes `repeat`, so the value `acceptance.yaml` must carry depends on the test run's repeat count, which
  EVAL_DESIGN does not state. From the final manifests, `runner.frozen_sha256` gives (first 12 hex digits):

  | Arm | Run | Commit | `arm.config_sha256` | frozen, repeat 3 | frozen, repeat 1 |
  |---|---|---|---|---|---|
  | `closed_book` | `dev-tune-closed-book-qwen3-8b-06` | `9489ad4` | `a80d9d881a22` | `1c1b6499db73` | `d79f5e15e6e1` |
  | `kg_sparql` | `dev-tune-kg-sparql-qwen3-8b-07` | `9489ad4` | `f2536963e4c5` | `5d3dc2bac2c2` | `a2f0f1f771e2` |
  | `vector` | `dev-tune-vector-qwen3-8b-07` | `a7918d9` | `55ac3435c50a` | `e6360659691a` | `0392357917b4` |
  | `hybrid_ppr` | `dev-tune-hybrid-ppr-qwen3-8b-07` | `a7918d9` | `5cd15d7ee8de` | `f65717156b1c` | `31f69fd165c3` |

  Shared: instruction `39123253c17b`, answer schema `3a0de4e02ce1`, retrieval config `2b3b1e68b41f`, corpus
  manifest `0b677e652a4e`, dense index identity `9864ff2185f9`, vectors `b6e54e5eaa5f`, screen names
  `4e9931463757`, model digest `500a1f067a9f`. Recompute them with the repo's own function at the freeze
  commit; mine are a cross-check.
- Fix: state the test repeat count in section 1 or 8 and name the matching hashes. Two of the four final
  runs were made at `9489ad4`, before template 4 and the prompt sentence; nothing they read changed since
  (`git diff 9489ad4 HEAD` touches no `kg_sparql` or `closed_book` template, and `prompts.py` only in a
  comment; schema hash equal), so they stand, but say so beside the hashes.

### 7. MINOR: the retrieval config's recorded hash is not the hash of the recorded dict
- Where: `src/kglab/retrieval/config.py:94-103`; `src/kglab/retrieval/search.py:254-270` (`search_manifest`);
  review 2 finding 10, second bullet, which triage-2 item 10 does not answer.
- Evidence: `vector` 07 records `config_sha256` `2b3b1e68…`; `sha256(canonical(config))` of the dict beside
  it is `6a99571e…`, because `lexical_first: 0` and `factsheet_all: 0` are in the dict and left out of the
  hash. The frozen configuration is exactly such a case.
- Fix: one sentence in EVAL_DESIGN and beside the hash in `acceptance.yaml` ("as `RetrievalConfig.sha256`
  computes it: a setting added in tuning is hashed only when not 0"). No code change before the freeze.

### 8. MINOR: stale docstrings and comments that describe the frozen behaviour wrongly
- `src/kglab/retrieval/search.py:11-13` (stage 4) and `:46-48` (the `RUN_FORMAT` note) name `lexical_first`
  only. Under the frozen config `lexical_first` is 0 and it is `factsheet_first` that puts an unsorted unit
  first (all 66 lists in `vector` 07 start with a fact sheet; on 44 its logit is not the highest).
- `src/kglab/retrieval/config.py:3-5`: "Four were tuned by the declared grid (… `dev-grid-retrieval-01`: 32
  settings …)"; five axes and a second grid of 48 now. `:15-16`: finding 1.
- `src/kglab/eval/vector.py:5-10`: "keeps `rerank_n` of them" with no word of the fact sheet kept first.
- `docs/EVAL_DESIGN.md:35`: the heading "As built, before tuning" stands over bullets that now give the
  tuned values.
- Fix: comments only; they change no hash the runs record (`prompts.py`'s comment edit did not either).

### 9. MINOR: claims in EVAL_DESIGN and the papers with no committed evidence
- "rank 473 for one" (`docs/EVAL_DESIGN.md:158`; `config.py:27`; commit `7244640`): run files hold
  BM25's top 100 only. I confirm "in none of BM25's top 100" for all 4 in `vector` 05 and 06; the rank
  itself came from a measurement that is not in the repository.
- "a scratch prototype had run first on part of it" (`docs/EVAL_DESIGN.md:54`; `grid.py:6-7`): which
  settings, which measures, and whether its results chose the axes or the rule is not said. The committed
  order does support the rest (grid code in `280766a` at 16:32:59Z, grid 01 from `2263b43` in 814 s before
  `9489ad4`; `factsheet_all` in `7244640` before grid 02 from `5a3c329`).
- "decided before any run of round 5" (`consult-round5.md`, `docs/EVAL_DESIGN.md:166`): the code of the
  decisions is committed before the runs (`7244640` 21:06Z, runs from 21:33Z), but the paper that says
  "last round" and lists what not to do is first committed in `8dffb8e`, after both runs finished.
- Fix: say what the prototype measured; mark the rank as measured ad hoc; note in the README that the
  adviser's paper was committed after the runs it governs.

### 10. MINOR: triage-2 says three things were done that are done only in part
- Item 2, "the table reports changes of each arm's own as well as runs": the table has no such column; a
  sentence before it lists them (`docs/EVAL_DESIGN.md:87-92`).
- Item 3, "the scoped instruction is stated as kept on principle, with no measured effect on (f)":
  EVAL_DESIGN reports 0 of 6 before and after but never says the line is kept on principle.
- Item 10: the omission-rule note is missing (finding 7).
- Everything else triage-2 lists is in the code and tested: the `-05` runs (`ef2a5f9`); the grid; three
  repeats; the `kg_sparql` 05 row; the left-out line dropped; "37 of 37" reworded; ids cited alone in
  `hybrid_ppr.txt` and `kg_sparql_verbalise.txt`; "20 words" (tested); template 3 then 4; `from_dict`'s
  docstring and test with `AS_BUILT`; `vectors_sha256` and `identity_sha256`; `in_fused` named once; the
  two `lexical_first` edge tests; the HTTP repeat-limit test (`tests/test_eval_ollama.py:202`). The two
  fixes "found wanting" are described honestly, with the right numbers (finding "sound" below).

### 11. MINOR: "configurations tried" counts end-to-end runs only
- Where: `docs/EVAL_DESIGN.md:87-88` ("`vector` 7"); `CHANGELOG.md`.
- Evidence: 7, 6, 7, 7 match the table and the run folders. Beside them `vector` (and through it
  `hybrid_ppr`) had 48 distinct retrieval settings scored against dev gold, 32 of them twice, plus the
  prototype. The bullet above the table says so; the count does not.
- Fix: "7 end-to-end configurations, and 48 retrieval settings measured without a model".

### 12. MINOR: round 5 bundles three changes, and the prompt sentence is kept with no measured effect
- Template 4, the second grid and the "name (id)" sentence ran as one configuration, as review 2 finding 5
  objected for template 2. The sentence repeats the shared instruction ("a thing as its id or its name, not
  both"); after it `vector` still scores 0 of 2 on `a-project-status` and writes both on 3 country
  questions, and `hybrid_ppr` lost one `c-project-largest-sector` answer it had (2 to 1 of 4). The text
  reports all of this; it does not say the sentence is kept without evidence that it helps.
- Fix: one clause ("kept; no measured effect, and it cannot be told apart from template 4").

### 13. MINOR: small omissions in the record of the final runs
- `dev-tune-kg-sparql-qwen3-8b-07/manifest.json`: `context.length_stops` 1 (a `generate` call on a
  `d-dac5-siblings` question, repeat 0, stopped at `num_predict`). The last statement in EVAL_DESIGN on this
  is "no reply ran past `num_predict` … in any arm" (`:136`), about an earlier round.
- Server version: `eval/models.json` and `docs/EVAL_DESIGN.md:216` say Ollama 0.40.22; the bench and
  `kg_sparql` 01 to 04 ran on 0.40.23; every run since on 0.40.25. The version is not a frozen setting.
  Name the version of the final runs at the freeze and say what happens if the server updates before test.
- Section 8 still promises that the grounded arms' runtime "is measured when they are built, and the
  estimate above is replaced then". Measured: 198 items in 70 min (`vector`), 64 min (`hybrid_ppr`), 72 min
  (`kg_sparql`), 14 min (`closed_book`); the 52-hour estimate is not replaced.

### 14. NIT
- `grid.py:93`: gold strings of 3 characters match as substrings (an ISO code inside a country name), so
  "gold shown" saturates and no longer separates settings: 8 rows of grid 02 tie at 42 of 42 and 22 of 22
  and order alone chose among them. Worth one sentence in section 1.
- `tests/test_retrieval_search.py`: `_best_factsheet`'s tie to the smaller position is not tested.
- `grid.read_questions` needs `gold` in the questions file, so it cannot run on the sealed test questions
  as planned (gold apart); a one-line refusal of any split but dev would make that a rule, not an accident.
- Dev covers 14 scored templates of a much larger pool; five rounds were tuned on them. Not a leak (the
  repository holds no test file: `data/questions/v1` is `dev.jsonl`, `dev-bench.jsonl` and their manifest),
  but dev scores of the passage arms are optimistic for test and section 1 could say so.

## Checked and found sound

- **Fixes of triage-2**: see finding 10; all in code, all tested, 357 tests pass.
- **New code.** `search.py`: `factsheet_all` picks the best-scoring fact sheet of all (ties by position),
  `None` when none scores; a sheet outside the fused list is still read by the reranker, not listed twice,
  and the list keeps `rerank_n` distinct units. `config.py`: `factsheet_all` refused without
  `factsheet_first`; hashes of all 48 grid settings distinct; the as-built hash `ef2cb634…` reproduced.
  `grid.py`: 48 settings, as-built first; the rule is a pure function; grid 01's 32 rows and hashes equal
  grid 02's `factsheet_all` 0 rows (tested against the committed file). `commands.py`: the git state is read
  before the grid runs (tested). `factsheet.py`: template 4 as documented; the fixture is regenerated by the
  test. `hybrid_ppr.py`, `vector.py`, `rankings.py`: one `RetrievalConfig()` default for both arms; run
  files reused per question; the screen is given local-use blocks only.
- **Hashes against history** (27 manifests): every `prompt_templates` hash equals the file at the recorded
  commit and the run's own `prompts/` copy; every retrieval config hash is reproduced by `RetrievalConfig`;
  every run file carries its manifest's config and corpus hash; each `corpus_manifest_sha256` equals
  `data/retrieval/index-manifest.json` at the run's commit; `dense_index_manifest_sha256` is the whole-file
  hash in `vector` 01 to 05 and the identity in 06 and 07, as documented. All runs from `c45861d` on are
  `dirty: false`; `hybrid_ppr` 01 is committed as `running`, unscored, as the table says.
- **The final runs against HEAD.** `eval/prompts/*.txt` at HEAD hash to the values the four final runs
  record. All 394 fact sheets in the reranked lists of `vector` 07 and of `hybrid_ppr` 07 have the text hash
  that HEAD's `factsheet-4` renders (and 391 of 391 in `vector` 06 do not: template 3). The local corpus
  loaded at HEAD has manifest `0b677e65…` and scope `4f38c719…`; the local index's vectors hash to
  `b6e54e5e…`; identity `9864ff21…`: all equal to the committed manifest and to both `-07` runs.
- **The table against the scores**, recomputed from `score.json` joined to `dev.jsonl` by question id and
  category: every "correct" and "(f) abstained" cell of the scored rows; per repeat, `closed_book` 06: 0, 0,
  0 and 6, 6, 6; `kg_sparql` 07: 18, 17, 17, valid 38, 38, 38, (f) 4, 4, 4; `vector` 06: 21, 20, 20;
  `hybrid_ppr` 06: 34, 34, 34; `vector` 07: 30, 29, 29; `hybrid_ppr` 07: 35, 35, 35; (f) 0 of 6 for both in
  every repeat. Configurations per arm: 7, 6, 7, 7.
- **The prose of rounds 4 and 5**, per template: `a-document-project` 1 to 3 of 3 and the dates 2 to 3 of 3
  (`vector` 05 to 06); ADB country 5, 0, 2 of 5; ADB sector 0, 0, 3 of 5; region 0, 0, 3 of 4 (`vector`) and
  1, 1, 4 of 4 (`hybrid_ppr`); `a-project-status` 0 of 2 throughout (`vector`); `d-project-dac3` 4 to 3 in
  both arms; `hybrid_ppr` 15, 15 and 6 of 6 on the three families named. Quotes at the 125-character cap:
  72 of 241 and 72 of 230 (round 4), 49 of 214 and 51 of 228 (round 5); citations at 100 characters: 0, 0
  and 0, 3. Withheld: 6 and 11, all (e).
- **The grids**: 32 and 48 rows; as built 34 of 42 and 9 of 22 (grid 01), 34 and 11 (grid 02); chosen row 14
  in both, 40/18 and 42/22; both `dirty: false`, at `2263b43` and `5a3c329`, with the corpus and index of
  those commits; the 42 measured questions are the 50 less the 8 counts, the 22 anchors the questions with
  a `project` or `document` slot.
- **Fact sheets under template 4**: 379 of 1,404 over 512 tokens of the pinned tokeniser, as stated (I count
  346 with the cut in the theme list against the stated 345, by an approximate offset). Longest 6,317
  characters; 1 sheet over the 6,000 `hybrid_ppr` leaves for passages; no passage was cut in any round 4 or
  5 item.
- **Context**: `over` 0 and `repeat_stops` 0 in all final runs; largest prompt 6,112 of 8,192 tokens.
- **Leakage**: no test question, gold or probe file exists in the repository; the grids and every run read
  `dev.jsonl` (`asked_sha256` `9f0bdf21…` in every run that records one); the template-wording overlaps are
  findings 4 and 14, disclosed in part.
- **Honesty of the record**: the two fixes that failed (the 20-word line, the study region after its
  country) are reported as failures with correct numbers; the losses of round 5 (the DAC outline number,
  "name (id)" answers) are reported and left unfixed, as the pre-declared stop requires.

## Verdict

**Ready for `dev-freeze`: yes after fixes.** No blocker. Before the freeze commit:
1. Correct the `rerank_n` sentence in EVAL_DESIGN and `config.py` (finding 1).
2. Reword what the repeats show and name the real yardstick (finding 2).
3. Decide and write down the (e) screen question: a prompt sentence with a declared rerun of the two passage
   arms, or the registered disclosure and descriptive lines (finding 3). This is the one item that may cost
   a run.
4. Disclose the rank-96 margin, the tie with `factsheet_all` 1, the paraphrase caveat and the DAC line's
   wording (finding 4).
5. Decide and write down `kg_sparql`'s position: one declared round, or the numbers and a line under C5; list
   what was left as built for every arm (finding 5).
6. Name the test repeat count and the hashes, with the hash rule of the retrieval config (findings 6, 7).
7. The text and comment corrections of findings 8 to 13.

If item 3 is settled by disclosure and item 5 by text, nothing here changes a setting, a prompt or a hash,
and the four final runs stand as the frozen configurations.
