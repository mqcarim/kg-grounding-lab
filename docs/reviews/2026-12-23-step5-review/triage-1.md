# Step 5 code review 1: triage

Each finding of [review-1.md](review-1.md), with what was done. The fixes are in `c53c639` unless named.

| # | Finding | Decision | Where |
|---|---|---|---|
| 1 | Mean set-F1 leaves out failed items | Accepted: a failed item scores F1 0 on (a)–(d) | `kglab.eval.score`; test |
| 2 | Abstention defined two ways | Accepted: abstaining means giving no value, everywhere; the flag is ignored | `kglab.eval.score`; test |
| 3 | `kglab eval score` scores whatever is in the folder | Accepted: it refuses an incomplete run, a questions file other than the one asked (`asked_sha256`; `--gold-changed` for runs older than the hash), unknown ids, and missing or extra items | `kglab.eval.score`, `kglab.cli`; tests |
| 4 | The test guard does not enforce the frozen configuration | Accepted: on test the tree must be clean outside `data/runs`, and `acceptance.yaml` must give `frozen.<arm>.<model>`, the hash of the run's frozen settings; a resume at another commit is refused on every split | `kglab.eval.guard`, `kglab.eval.runner`; tests. Step 9 writes the hashes |
| 5 | No cap on `answer` and `citations` when a record is written | Accepted: the write-time screen withholds an answer or citation over 25 words, one sharing 12 words in a row with the local-use text the call showed, and one breaking a name rule; withheld scores 0 everywhere | `kglab.eval.screen`; EVAL_DESIGN section 3; tests |
| 6 | `hybrid_ppr` re-retrieves on every repeat and resume | Accepted: it shares the `vector` arm's run files, records the dense index manifest's hash, and `write_item` refuses a difference other than timings | `kglab.eval.rankings`, `kglab.eval.hybrid_ppr`, `kglab.eval.runner`; tests |
| 7 | A competency-question fixture can be a few-shot example for its own template | Accepted: excluded | `kglab.eval.fewshot`; test |
| 8 | `LIMIT 0` and `FILTER` constants; the 10 s limit is wall-clock | Accepted: `LIMIT 0` refused and a required `FILTER` equality's constants checked (validator 3); the limits of the 10 s rule written down, timeouts counted as the failed check `timeout` | `kglab.eval.sparql_check`; EVAL_DESIGN section 5; tests |
| 9 | No check for context overflow | Accepted: each manifest records calls short of reply room and replies stopped for length; a bug that always read 0 length stops was found and fixed in `b5e97a9`, and the answer schema now caps the reply | `kglab.eval.runner`; `b5e97a9` |
| 10a | Traceability, coverage, selective accuracy, Wilson intervals not in `score.py` | Deferred to the analysis stage, which section 3 describes; no dev decision depends on them | – |
| 10b | (e) failures are "unscored", not 0 | Deferred with 10a: dev (e) has no gold (step 4); section 3 scores a failed (e) item 0 | – |
| 10c | The 0.5% tolerance also applies to counts | Rejected: section 3 applies it to numbers, and a count is a number | – |
| 10d | Greedy set matching; duplicate answers counted wrong | Accepted: answers deduplicated by normalised form; maximum bipartite matching | `kglab.eval.score`; tests |
| 10e | A non-set gold with more than one value can never be correct | Accepted: scoring refuses such a gold | `kglab.eval.score` |
| 10f | `rows_shown` recorded before the budget cut | Accepted: the rows actually shown | `kglab.eval.kg_sparql` |
