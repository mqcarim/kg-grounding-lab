Verdict: ready after fixes

# Independent audit of the `dev-freeze` candidate, commit `f4b387a`

Auditor: Fable 5.2 (Claude family, as the maintainer and the council are; not independent evidence in the
strong sense). Date: 2026-12-24. Range: `f300154..f4b387a` (`070ba3f`, `20b2283`, `105d71f`, `f4b387a`) and
the tree at `f4b387a`. Read-only: nothing in `<repo>` was edited, staged or committed; no model call, no
Ollama, no Docker. Scripts are in `<scratch>/freeze-audit/` (`nums.py`, `refused.py`); they print counts,
hashes and ids only. `git status` was clean before and after.

Summary: every keep/drop decision follows its rule, every dropped change is back at the prior bytes, the
record matches the four manifests, and the chair's wording for sections 3, 4 and C5 is in place with correct
numbers. No blocker. Two majors, both cheap: a rule the design's own change table says is in section 1 is not
there, and the freeze check is narrower than its description. Six minors and three nits follow.

Counts: blocker 0, major 2, minor 6, nit 3.

## Findings

### 1. MAJOR: the server-version rule is not in EVAL_DESIGN, though its Changes row says it is

- Evidence: `docs/EVAL_DESIGN.md:692` (Changes, 2026-12-24): "Section 1: round 6 ...; the test repeat count;
  the server-version rule." `grep -n -i "version" docs/EVAL_DESIGN.md` gives lines 31, 285, 608, 615, 643,
  679, 692 only. Line 285 says the final dev runs ran on 0.40.25 and line 31 that the record holds the
  version. Nowhere does the design say what D-034 decided (`docs/DECISIONS.md`, D-034, "The test repeat count
  and the server"): the version is not frozen and the digest is; all four test runs must record one server
  version; if it differs from the final dev runs', each frozen configuration first runs once on dev, reported
  beside the frozen numbers with no setting changed; if the server updates between test runs, the earlier
  arms run again and the same-version set is the confirmatory one.
- Why it matters: this is a rule for how the confirmatory runs are made and which set counts. It lives only
  in DECISIONS.md and, in part, in a `note` in `eval/models.json`. A reader of the pre-registered design
  finds the change table pointing at text that does not exist.
- Fix: add the rule to section 1 beside "The test runs once (one repeat)" (line 230), in D-034's words,
  before the tag. No setting, hash or run changes.

### 2. MAJOR: `kglab eval freeze` can pass when behaviour changed; the record's description overstates it

`uv run kglab eval freeze` at `f4b387a` prints "the code gives every value of dev-freeze.json", exit 0, and I
confirm it is right today (see "Checked, nothing found"). But the check compares five values only
(`freeze.py:41-47`, `CODE_FIELDS`: the arm's config hash, template hashes, schema hash, screen settings,
corpus manifest). It passes in these cases, each of which it should catch or disclaim:

- **Code that is not in an arm's `config` dict.** The config hash is `sha256(canonical({arm, config}))`
  (`arms.py:107-109`); no source file is hashed. Evidence from this very range: the round 6 bundle changed
  the retry message builder in `kg_sparql.py`, and the arm hash moved only because the builder hand-added a
  `retry_feedback` version key to `config` (reader-note.md, row for line 301: "a version for the record").
  At 07 there is no such key, so an edit to `feedback()`, to the linker, to how a source block or fact line
  is assembled, to `prompts.fill`, to a name rule's regex (the screen records rule names, not patterns) or
  to the scorer leaves every frozen value unchanged.
- **Model and options.** `check()` never compares `model` or `options` (they are not in `CODE_FIELDS`), and
  nothing compares the record's digest with `eval/models.json`. The options are CLI arguments
  (`cli.py:1268`), so a changed default for `--num-ctx`, `--num-predict` or `--seed` passes. `think: false`
  is hard-coded (`ollama.py:214`, `runner.py:135`) and is in no manifest field the record keeps.
- **A missing arm.** `check()` iterates `frozen["arms"]` (`freeze.py:125`); a record with an arm deleted
  passes. Nothing compares `FINAL_RUNS` with the `run` names in the file.
- **`record()` (the `--write` path)** refuses an unfinished or dirty run and a code mismatch, but not a run
  made with `--limit`, on another questions file, at another repeat count or on a different server version
  from its siblings (D-034's rule presupposes one version across the final dev runs). All four are fine
  today (limit null, `dev.jsonl` `1ddc3a0ba79f`, repeat 3, 0.40.25), by my reading, not by the tool's.
- **No test binds the committed file.** `tests/test_eval_freeze.py` works on `tmp_path` fakes only; no test
  or hook compares `eval/dev-freeze.json` with the committed manifests or runs the check. A hand edit of the
  record would go unnoticed until someone runs the command, and the command needs the git-ignored index and
  store to build `vector` and `hybrid_ppr`, so it cannot run in a fresh clone.

The module docstring says "the check makes a change visible, it does not forbid one"; EVAL_DESIGN line 34
says it "names any value the code no longer gives". Both are true only for config-declared values.

- Fix, before the tag (tooling and text; no arm setting, prompt or hash of a final run changes):
  1. Add to the record a SHA-256 per source file on the arms' path at the freeze commit (at least
     `src/kglab/eval/*.py`, `src/kglab/retrieval/*.py`, `src/kglab/overlap.py`, the scorer, `eval/prompts/*`,
     `eval/templates/POOL.json`, `eval/models.json`), and have `check()` name any that differ. Or, more
     simply, state the rule "after `dev-freeze`, `git diff dev-freeze -- <those paths>` is empty or every
     hunk is listed as post hoc" in section 1 and check it in the test-run guard.
  2. Have `check()` compare `model` with `eval/models.json` and `options` with the runner's defaults, and
     fail when an arm of `arms.ARMS` is missing or its `run` differs from `FINAL_RUNS`.
  3. Have `record()` refuse `limit != null`, `split != "dev"`, differing `questions.sha256`, differing
     `repeat` or differing `server_version` across the final runs.
  4. Add a file-only test: each entry of the committed `eval/dev-freeze.json` equals the values in
     `data/runs/<run>/manifest.json` (I ran this comparison: all four equal).
  5. If none of 1 to 3 is done, say in EVAL_DESIGN line 30-35 what the check does not cover.

### 3. MINOR: two sentences on answer lengths in section 1 are not supported by the committed runs

- `docs/EVAL_DESIGN.md:237`: "The model did write shorter strings, but more of them still copied". The
  strings of withheld items are not kept (the answer is null by design), so this cannot be checked for the
  items it is about. What the committed records do show points the other way or nowhere: among the (e)
  items not withheld, words per answer string (whitespace split) have median 3 in `vector` 07 and 3 in 08
  (117 and 120 strings), 5 and 5.5 in `hybrid_ppr` (53 and 58 strings); the withheld replies got longer
  overall (`output.chars` in the cache: `vector` 07 521 to 792, 08 567 to 2010; `hybrid_ppr` 07 330 to 1108,
  08 330 to 1929). The second half of the sentence is right: 21 against 6 strings in `vector`, 14 against 17
  in `hybrid_ppr` (recounted from the cache's `error` fields).
- `docs/EVAL_DESIGN.md:241`: "the (e) answers' median length was 5 words in `vector` (4.5 in 07) and 7 in
  `hybrid_ppr` (7)". I reproduce 4.5, 5, 7 and 7 only as the median, over items not withheld (24, 24, 19 and
  22 of 30), of the total words of all answer strings in an item. The text defines none of that, and the
  chair asked for "answer-string lengths (07: 1 to 12 words)" (chair.md section 2).
- Fix: replace the first clause with what is measured ("the replies that were withheld held more strings
  that copied: ..."), define the median (per item, all strings summed, withheld items excluded) and add the
  per-string range (1 to 10 words in `vector` 07 and 08, 1 to 12 in `hybrid_ppr` 07 and 08).

### 4. MINOR: two review 3 fixes that triage-3 marks as done are not in EVAL_DESIGN

- Finding 7: `docs/reviews/2026-12-23-step5-review/triage-3.md` says "The freeze record and EVAL_DESIGN say
  that `RetrievalConfig.sha256` hashes a setting added in tuning only when it is not 0." The record does
  (`retrieval_hash_rule`). EVAL_DESIGN does not: `grep -n -i "added in tuning\|hashed only\|keeps the hash"
  docs/EVAL_DESIGN.md` is empty. The frozen `vector` config is exactly the case (the recorded dict holds
  `lexical_first: 0` and `factsheet_all: 0`; the recorded hash `2b3b1e68...` leaves them out).
- Finding 6: review 3 asked to "say so beside the hashes" that `closed_book` 06 and `kg_sparql` 07 ran at
  `9489ad4`, before template 4 and the later commits, and that nothing they read changed since. The record
  gives the commits; no text says why runs from two commits stand together. I checked it:
  `git diff 9489ad4 f4b387a -- src eval` touches, on those two arms' path, only a comment block in
  `src/kglab/eval/prompts.py`; `git diff a7918d9 f4b387a -- src eval` touches only docstrings and comments
  in `vector.py`, `retrieval/config.py` and `retrieval/search.py`, plus a dev-only guard in
  `retrieval/grid.py` (not on an arm's path), the freeze tooling and `eval/models.json`.
- Fix: two sentences in section 1 beside the description of the record.

### 5. MINOR: the committed replays now differ by 2 of 50, not "at most 1"

- `kg_sparql` 08's three repeats score 19, 17 and 17 (recomputed from `score.json`), a spread of 2 between
  identical requests. `CHANGELOG.md:26-27` still says of the three-repeat runs "replays of identical
  requests: they differ by at most 1 of 50", and `docs/EVAL_DESIGN.md:167` says the score differs "by at
  most 1 of 50" (scoped to round 4, true there). Line 253 handles 08 correctly ("within the 3 of 50").
- It matters because D-034 sets the test at one repeat on the ground that repeats are replays; the largest
  replay spread seen is part of that argument.
- Fix: one clause at line 167 or 253 and in the CHANGELOG: the largest spread among committed three-repeat
  runs is 2 of 50 (`kg_sparql` 08).

### 6. MINOR: what `eval/dev-freeze.json` holds, and what a test run must share that it does not name

The record is correct: each of the four entries equals its run's manifest (config hash, template hashes,
schema hash, screen, corpus manifest, model, options, commit, server version), and the template hashes equal
the SHA-256 of the files in `eval/prompts/` at `f4b387a`. D-033 step 6 ("every configuration hash") is met
to the letter. Coverage:

| A test run must share | In the record | How |
|---|---|---|
| Retrieval settings (BM25, dense, fusion, `rerank_n`, fact sheet first) | by hash | inside `arm_config_sha256` (`vector`: the whole dict; `hybrid_ppr`: `retrieval_config_sha256`); values are in the manifests, not the record |
| Dense index identity, embedding and reranker revisions | by hash | `dense_index_manifest_sha256` and the revisions inside the config |
| Corpus (units, fact sheet template 4) | yes | `corpus_manifest_sha` |
| Graph | yes | `kg_sparql`: the store's N-Quads hash; `hybrid_ppr`: a hash of that and the corpus hash (I recomputed it: `corpus_sha(kg, vector) == hybrid_ppr`'s value) |
| Few-shot pool, `k`, exclusion rule, retries, limits, schema text, validator version | by hash | inside `kg_sparql`'s config |
| PPR and linker settings, fact share, budget | by hash | inside `hybrid_ppr`'s config |
| `num_ctx`, `num_predict`, seed, temperature | yes | `options` (recorded, not checked: finding 2) |
| Model digest | yes | `model` (recorded, not checked against `eval/models.json`) |
| Answer schema, screen | yes | |
| `think: false` | no | hard-coded; in the cache keys' `params`, not in the manifest's frozen fields |
| Test repeat count (1) and the repeat-1 `frozen_sha256` | no | D-034 puts them in `acceptance.yaml` (step 9) |
| Source code on the arms' path, the scorer | no | finding 2 |
| Questions file | no, rightly | the test file does not exist yet |

- Fix (optional but cheap, and it removes a later recomputation that depends on local data): add
  `"test_repeat": 1` and each arm's repeat-1 `frozen_sha256` to the record. From the committed manifests
  with `repeat` set to 1, `runner.frozen_sha256` gives `closed_book` `d79f5e15e6e1`, `kg_sparql`
  `a2f0f1f771e2`, `vector` `0392357917b4`, `hybrid_ppr` `31f69fd165c3` (the same as review 3's cross-check).
  Add `think` to the recorded options or say it is fixed in code.

### 7. MINOR: the "independent reader" of B's bundle is the model named as the bundle's co-author

- `docs/reviews/2026-12-24-freeze-council/README.md` names the reader as "Opus 5.5, who did not build the
  bundle". The bundle commit `20b2283` carries `Co-Authored-By: Claude Opus 5.5`. A different session, the
  same model. The README's general line that every member is Claude-family covers the council, not this.
- The reader's work is real (five removals, a corrected count in its own addendum, the verdict test, which I
  reran at `f4b387a`: "queries replayed: 283; same verdict and checks: 283; different: 0"), and the bundle
  was dropped, so nothing frozen rests on it.
- Fix: one clause in the README: the reader was a separate session of the same model as the builder.

### 8. NIT: the council README stops before B's result

- `docs/reviews/2026-12-24-freeze-council/README.md`, last paragraph: A's outcome and commit are given; for
  B it says the bundle was committed before its run and no more. Add "B's run failed its rule (19, 17, 17 of
  50) and the bundle was dropped (`105d71f`)".

### 9. NIT: the round 6 paragraph does not name the declaring commit

- chair.md section 4 gave "Its changes and keep rules were committed in `<hash>` before any run of it".
  `docs/EVAL_DESIGN.md:213-215` says "were committed, with D-034 and the council's papers, before any run of
  it"; the hash appears only in the table rows ("from `f300154`"). The declaring commit could not name
  itself; the results commit could. Add "(`f300154`)".
- The order itself holds on the committed evidence: `f300154` is dated 00:18:41Z; `vector` 08 started
  00:21:37Z and `hybrid_ppr` 08 01:38:44Z, both from `f300154`, clean, `cached` 0; `20b2283` is dated
  02:48:25Z and `kg_sparql` 08 started 02:50:30Z from it, clean, `cached` 0. Commit dates are set by the
  author's machine; a push time is the only outside witness and is not in the repo.

### 10. NIT: "malformed 0" is an item count; `kg_sparql` 07 holds one malformed call

- The keep rules read `counts.malformed` in the manifest (0 in 07 and in all three 08 runs). At call level,
  `kg_sparql` 07's cache holds one record of status `malformed` (the query-writing call that stopped at
  `num_predict`, counted as first-failed check `format`, `length_stops` 1); 08 holds none. The length stop
  is disclosed at `docs/EVAL_DESIGN.md:186`. No decision changes. If the frozen configuration's page is
  summarised anywhere as "no malformed reply", say "no malformed answer".

### 11. MINOR: "below 20 on two repeats" is wrong; all three repeats are below 20

- `docs/EVAL_DESIGN.md:247-248`: "08 answered 19, 17 and 17 of 50, below 20 on two repeats". 19 is below 20
  as well, so the rule ("at least 20 on every repeat") failed on all three. The same words are in the commit
  message of `105d71f`, which cannot be changed. `CHANGELOG.md` words it safely ("the rule asked at least 20
  on every repeat").
- The drop is right either way, but this is the sentence that reports a keep rule's outcome in the
  registered design, and a reader will check it first.
- Fix: "below 20 on every repeat" in EVAL_DESIGN; a line in the CHANGELOG entry noting that the commit
  message's "two" should read "three".

## Checked, nothing found

**1. Keep/drop decisions against D-034 and chair.md (both unchanged since `f300154`:
`git diff f300154 f4b387a -- docs/DECISIONS.md docs/reviews/2026-12-24-freeze-council/chair.md` is empty).**
Recomputed from `items/*/*.json`, the cache records, `score.json` and the manifests:

| Run | (e) withheld of 30 (by repeat) | Withheld on (a)-(d), (f) | Correct (a)-(d) by repeat | (e) abstained | malformed | over | Commit, clean |
|---|---|---|---|---|---|---|---|
| `vector` 07 | 6 (2, 2, 2) | 0 | 30, 29, 29 | 0 | 0 | 0 | `a7918d9`, yes |
| `vector` 08 | 6 (2, 2, 2) | 0 | 27, 27, 27 (median 27) | 0 | 0 | 0 | `f300154`, yes |
| `hybrid_ppr` 07 | 11 (3, 4, 4) | 0 | 35, 35, 35 | 0 | 0 | 0 | `a7918d9`, yes |
| `hybrid_ppr` 08 | 8 (4, 2, 2) | 0 | 35, 35, 35 (median 35) | 0 | 0 | 0 | `f300154`, yes |

Rule A: `vector` 6 > 3 and `hybrid_ppr` 8 > 5, so condition 1 fails in both; conditions 2 and 3 pass. Drop
in both: correct. Every withheld item's recorded reason is the 12-word rule on an `answer` string (cache
`error` fields); none is a name rule or the word cap. `vector` 08 withheld the same 2 questions as 07 on
every repeat; `hybrid_ppr` 08 withheld 4 questions, two on every repeat and two on the first only.

| Run | Correct of 50 by repeat | Valid of 50 by repeat | (f) abstained of 6 | malformed | over | Commit, clean |
|---|---|---|---|---|---|---|
| `kg_sparql` 04 | 20 (one repeat) | 35 | 4 | not rechecked | n/a | `dd1ba5a`, yes |
| `kg_sparql` 07 | 18, 17, 17 | 38, 38, 38 | 4, 4, 4 | 0 | 0 | `9489ad4`, yes |
| `kg_sparql` 08 | 19, 17, 17 | 38, 38, 38 | 4, 4, 4 | 0 | 0 | `20b2283`, yes |

Rule B needs at least 20 on every repeat: it fails on all three (see finding 11 for the text's "two").
Valid, (f), malformed and `over` pass. Drop: correct; 07 is final. First-failed
checks over three repeats (08 against 07): `terms` 21/32, `limit` 18/12, `admissibility` 43/40, `syntax`
6/3, `domain-range` 3/0; retried 88/85, valid after retry 29/29: all as written.

The 08 runs used the declared bytes: the run folders' prompt copies hash to the files at `f300154`
(`vector` `8658695fc28d`, `hybrid_ppr` `60e6ea1b8127`) and `20b2283` (`kg_sparql_generate` `529b5c155280`);
the sentence is byte-identical in both passage prompts and is D-034's wording.

**2. Reverts.** Git blob ids at `f4b387a` equal those at `06dba6d` (the commit before the declaration) for
`eval/prompts/vector.txt` (`52de277`), `eval/prompts/hybrid_ppr.txt` (`f5d9b76`),
`eval/prompts/kg_sparql_generate.txt` (`0832310`), `eval/prompts/kg_sparql_retry.txt` (`f041bd6`),
`src/kglab/eval/kg_sparql.py` (`35b997a`), `tests/test_eval_kg_sparql.py` (`d405355`) and
`eval/prompts/instruction.txt`. Their SHA-256s equal the 07 manifests' template hashes.
`git diff 06dba6d f4b387a --stat -- src eval tests` shows only the freeze tooling, `eval/models.json` and
the five test files that carry the version string: nothing of the bundle is left. `uv run kglab eval freeze`:
exit 0. The listed pytest command: 367 passed.

**3. The record.** See finding 6. The four final runs: complete, clean, no resume, no limit, split dev, one
questions file (`1ddc3a0ba79f`, equal to the committed `data/questions/v1/dev.jsonl`), one model digest, one
set of options, one server version (0.40.25). `score.json` in each: `gold_changed` false.

**4. Text against runs and against the chair's wording.**
- Section 3 bullet (`EVAL_DESIGN.md:394-398`): the chair's text word for word, with X = 6, Y = 11, the
  "dropped" alternative, and "(D-034.)" added. `kg_sparql` 07 and `closed_book` 06 have no withheld item.
- Section 4 "Withheld items" bullet (`:431-433`): word for word, after the C4 and C5 bullet.
- C5 line (`:434-437`): the chair's text with "dropped: 19, 17, 17 of 50", "18, 17 and 17 of 50",
  `hybrid_ppr` 35; configuration 04 is 20 of 50. All correct.
- Section 1 table rows for the three 08 runs, the two result paragraphs (`:232-253`), "configurations tried
  8, 6, 8, 8" (8, 5 plus the benchmark as 01, 8, 8 run folders) and the CHANGELOG entries: every number
  reproduced, except as findings 3, 5 and 11.
- Section 8 runtime (`:607-612`): from `started`/`finished`, 830 s, 4340 s, 4213 s and 3846 s for 198 items:
  4.19, 21.92, 21.28 and 19.42 s an item; 13.8, 72.3, 70.2 and 64.1 minutes; 528 items times the four rates
  is 35,276 s, 9.80 hours. `cached` 0 in all four. Correct, and correctly called an inferred total.
- `eval/models.json`: 0.40.25 with a note that it was 0.40.22 when the digests were recorded; digests
  unchanged; the five test edits are that string only.

**5. Other.**
- No threshold, statistic or scoring rule changed: the range's EVAL_DESIGN diff only adds text (the record,
  the 08 rows, the results, the section 3 and 4 lines, the runtime); section 4's table and section 5 are
  untouched. No scorer, gold or questions file changed (`git diff --name-status 06dba6d f4b387a -- data`
  lists only added files under the three 08 run folders).
- The test split does not exist: `data/questions/v1/` holds `dev.jsonl`, `dev-bench.jsonl` and
  `dev-manifest.json` only, tracked or not; there is no `acceptance.yaml`; no `dev-freeze` tag exists yet.
- Local paths and private data: no drive path, home folder or user name in the three 08 run folders, the
  council papers, the record, `freeze.py` or its test; the reader's note uses `<repo>` and `<scratch>`.
  The 08 item records hold ids, scores and hashes; the cache records hold the capped answers and quotes the
  repo's standing policy allows (not re-argued here; I printed none of it).
- Not rerun by me: the name scans ("0 hits" in the commit messages), the full suite ("2799 passed, 1
  skipped"), and `kg_sparql` 08's config hash against the code at `20b2283` (it would need a checkout).

## Verdict

**Ready after fixes.** The freeze is sound where it counts: the rules were committed before the runs, the
runs are clean and from the declared commits, both round 6 changes failed their rules and were dropped
correctly, the tree is back at the 07 bytes, the record equals the four manifests, and the test split has
not been touched. Nothing found changes a frozen setting, a hash or a final run.

Before tagging `dev-freeze`, in one commit that touches no prompt, template or arm setting:

1. Put D-034's server-version rule into EVAL_DESIGN section 1 (finding 1).
2. Close or disclaim the freeze check's gaps: source hashes or a stated `git diff dev-freeze` rule; model,
   options and arm-set checks; a file-only test binding the record to the manifests (finding 2).
3. Correct the two answer-length sentences (finding 3) and "below 20 on two repeats" (finding 11).
4. Add the hash-rule sentence and the note on the two commits (finding 4), the replay spread of 2 (finding
   5), and, if wanted, the repeat-1 hashes and `think` in the record (finding 6).
5. The README lines (findings 7 and 8) and the hash in the round 6 paragraph (finding 9).

If the record's format changes under item 2 or 4, rerun `kglab eval freeze --write` and confirm the four
entries' existing values are byte-identical to today's. The tag should then go on that commit, not on
`f4b387a`.

## Re-check of 1d966a0

Same rules as the audit: read-only, no model call. `uv run kglab eval freeze` at `1d966a0`: "the code gives
every value of dev-freeze.json", exit 0. `uv run pytest -q -p no:cacheprovider tests/test_eval_freeze.py`: 20
passed. The fix commit touches no prompt, template, arm source or run: `CHANGELOG.md`, `docs/EVAL_DESIGN.md`,
the council README, two new papers, `eval/dev-freeze.json`, `src/kglab/cli.py` (3 lines, the freeze command),
`src/kglab/eval/freeze.py` and its test. In the record, each arm's ten earlier values equal those at
`f4b387a` (compared key by key); `format` and `retrieval_hash_rule` are unchanged. The committed
`freeze-audit.md` is byte-identical to this file as it stood before this section.

| # | Finding | Status | Evidence |
|---|---|---|---|
| 1 | Server-version rule absent from EVAL_DESIGN | fixed | Four sentences after "The test runs once" in section 1: not frozen, digest is; one version across the four test runs; a dev rerun beside the frozen numbers if it differs from 0.40.25, no setting changed; earlier arms rerun if the server updates, the one-version set confirmatory, both committed. Matches D-034 |
| 2 | The check passes when behaviour changed | partly | Done: 44 source hashes in the record (all tracked files), and `check()` names a file changed or gone; the model against `eval/models.json`; the options against the CLI defaults (`cli.py:1397`, the same constants the `run` parser uses); call parameters with `think`; the arm set against `arms.ARMS`; each run against `FINAL_RUNS`. `record()` refuses another split, a limit, and final runs differing in questions file, repeat count, model, options or server version. Each has a test; the files-only test equates every entry with its manifest. Open: the source list is narrower than the text says (new findings A and B) |
| 3 | Answer-length sentences | fixed | "The withheld replies held more strings that copied ... a withheld answer is not kept". Per string 1 to 10 (`vector`) and 1 to 12 (`hybrid_ppr`) in 07 and 08, medians 3, 3, 5, 5.5; per-item sums 4.5, 5, 7, 7: all as I computed |
| 4 | Hash rule and the two commits | fixed | Both in section 1. "Two such settings at 0" is right (`lexical_first`, `factsheet_all`). The two-commit sentence matches my diff reading |
| 5 | Replay spread | fixed | CHANGELOG and section 1 say 2 of 50 for `kg_sparql` 08, the others 1 at most. Checked over all nine three-repeat runs: spreads 0, 0, 0, 0, 1, 2, 1, 1, 0 |
| 6 | Record omissions | fixed | `test.repeat` 1, `test.call_params` (with `think: false` and the schema hash), `test_frozen_sha256` per arm, equal to my values and review 3's (`d79f5e15e6e1`, `a2f0f1f771e2`, `0392357917b4`, `31f69fd165c3`); `score.py` is among the sources |
| 7 | Reader's model | fixed | README: "a separate, read-only session of Opus 5.5, the model that built the bundle in another session" |
| 8 | README lacks B's result | fixed | "the run failed its rule (19, 17 and 17 of 50) and the bundle was dropped (`105d71f`)" |
| 9 | Declaring commit not named | fixed | "(`f300154`)" in the round 6 paragraph |
| 10 | "Malformed 0" counts items | no change needed | Agreed with the triage: no text calls the frozen configurations free of malformed replies; the length stop is at section 1 |
| 11 | "below 20 on two repeats" | fixed | EVAL_DESIGN: "below 20 on every repeat"; the CHANGELOG notes the commit message |

### New findings

**A. MINOR: the question templates are not among the hashed sources, though the design says they are.**
- `freeze.py` `SOURCES` has `"eval/templates/*"`, and `source_hashes` keeps files only. That glob does not
  descend: the record's `sources` hold `eval/templates/POOL.json` and `POOL-log.jsonl` and none of the 124
  tracked files under `eval/templates/a` to `f` and `x` (`git ls-files eval/templates`: 22, 24, 21, 18, 26,
  8, 5). EVAL_DESIGN section 1 and the module comment list "the question templates" among the files hashed.
- They are covered at one remove: `POOL.json` lists a SHA-256 for each of 122 templates (the one I sampled
  equals its file's). But `kglab eval freeze` does not compare `POOL.json` with the files, so an edited
  template passes the freeze check. D-033 step 6's "done" is "No template, surface or prompt changes".
- Fix: `"eval/templates/**/*"` (or `*/*` added), then `--write`; only `sources` grows. Or say in section 1
  that templates are held through the pool file's hash list and name the command that checks it.

**B. MINOR: "every source file on the arms' path" is not every one.**
- Modules imported by the hashed files and run per question, in neither `sources` nor any content hash:
  `src/kglab/feasibility/answers.py` (`kg_sparql.py:111` writes each result cell through `answers.term`, so
  it shapes what the verbaliser is shown) and `src/kglab/chunks.py` (`overlap.py:168, 243`, the screen's
  reading of local-use text). Also outside: `store.py` (`canonical_nquads`, which computes the graph hash the
  arm checks), `paths.py`, and the corpus builders (`build.py`, `enrich.py`, `documents.py`, `tables.py`,
  `organisations.py`, `feasibility/facts.py`, `fetch/`), whose output is covered by the corpus manifest's
  content hash as the text says.
- An edit to `answers.term` changes `kg_sparql`'s prompts and leaves the check silent: the case finding 2
  was about, one import further out.
- Fix: add `src/kglab/feasibility/answers.py`, `src/kglab/chunks.py`, `src/kglab/store.py` and
  `src/kglab/paths.py` to `SOURCES` and rewrite the record; or change "every source file on the arms' path"
  to name the folders hashed and say which imports are outside.

**C. NIT:** the files-only test asserts only that `sources` is not empty. It could also assert that its keys
are exactly the tracked files the globs match, so that a later `--write` from a tree holding a stray
untracked file in `eval/prompts/` is caught. No stray file is in the record today.

Not new problems: `check()` reads the working tree, so it sees uncommitted edits (intended); `test.repeat` is
compared through `call_params`; CRLF is folded to LF before hashing and the prompt files' source hashes equal
their template hashes; `freeze.py` leaves itself out and says so.

A and B are one small commit that changes the record's `sources` and no arm value. After the tag it would be
a marked post hoc change to the record, and the design's sentence about what is hashed would be wrong at the
tag, so do it before.

Re-check verdict: fix first

## Final check of 18fff2d

Same rules: read-only, no model call. `uv run kglab eval freeze` at `18fff2d`: "the code gives every value of
dev-freeze.json", exit 0. `uv run pytest -q -p no:cacheprovider tests/test_eval_freeze.py`: 20 passed. Outside
the review papers the commit touches four files: `docs/EVAL_DESIGN.md` (one sentence), `eval/dev-freeze.json`,
`src/kglab/eval/freeze.py` (the `SOURCES` list and its comment) and `tests/test_eval_freeze.py`. No prompt,
template, arm source or run changes.

| Item | Status | Evidence |
|---|---|---|
| A. Templates not hashed | closed | `SOURCES` has `eval/templates/**/*`; the record holds all 126 tracked files under `eval/templates/` (124 templates, the pool file and its log) |
| B. Modules run per question not hashed | closed | Added: `src/kglab/chunks.py`, `src/kglab/feasibility/answers.py`, `src/kglab/store.py`, `src/kglab/paths.py`, `src/kglab/enrich.py`. Their own `kglab` imports (`namespaces`, `paths`) are hashed too. The corpus and graph builders are left to the corpus manifest's content hash, and the text says so |
| C. Files-only test too loose | closed | It asserts the record's keys equal `git ls-files` over the patterns, less the checker, and that a template under `a/` is present |
| The record against `1d966a0` | unchanged where it must be | `arms` equal, `test` equal, `format` and `retrieval_hash_rule` equal; all 44 earlier source hashes the same; 129 added (5 modules, 124 templates), 173 in all. Each of the 173 equals the SHA-256 of the committed blob at `18fff2d`; the file is `freeze.dumps` of its own body |
| The EVAL_DESIGN sentence on what is hashed | true | It names the harness and arms, retrieval, the per-question modules (overlap rule and chunker, result cells' format, store, graph names, paths, embedding pin), the question builder, the prompts, every question template and the model pins: each is in `sources`. Every `kglab` import of the hashed arm and retrieval files is now either hashed or a corpus or graph builder |
| The committed audit paper | faithful | `freeze-audit.md` at `18fff2d` is byte-identical to this file before this section; no local path in it |

Nothing new is wrong. One remark, no severity: `questions.py` (hashed, "the question builder") imports
`kglab.feasibility` modules that are not in `sources`; they are on the path that materialises questions, not
on an arm's, and `eval/templates/POOL.json` (hashed) carries its own hash list for them. If the test
materialisation at step 8 is meant to be pinned by this record too, say so there; it is not a condition of
this tag.

Across the three commits after `f4b387a`, no arm setting, prompt, template, final run or per-arm frozen value
changed; the tree was clean before and after each check.

Final verdict: tag 18fff2d
