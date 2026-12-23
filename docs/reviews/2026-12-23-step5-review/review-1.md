# Step 5 code review 1 (D-033), 2026-12-23

An independent reviewer (a Claude Fable subagent, Claude-family: disclosed as the chair's plan asks) read the
evaluation harness at `dd1ba5a`, before any `vector` or `hybrid_ppr` dev run. Its report follows as written;
the triage is in [triage-1.md](triage-1.md).

---

## Review of the eval harness at HEAD (dd1ba5a): nothing catastrophic, but six findings to fix before the freeze

No cache-key collision and no direct path for local-use text into a record; the committed dev numbers for `kg_sparql` and `closed_book` are scored as designed. I read every module in scope except `kg_schema.py` and `bench.py` (not read) and `sparql_check.py` (skimmed). 132 tests in nine of the test files pass; the rest were not run. Nothing was modified.

### Findings, most severe first

**1. Mean set-F1 leaves out failed items, which favours `kg_sparql`.** `src/kglab/eval/score.py:104-105, 161-167`
- A failed item (`malformed`, `refused`, `invalid`) gets `f1=None`; an abstention gets `0.0`; `set_f1_mean` averages only the non-None values.
- So `kg_sparql`'s invalid queries (15 of 50 in run 03) drop out of its mean, while an abstaining vector answer counts as 0.
- Fix: `f1=0.0` for failed items on (a)–(d), plus a test.

**2. Abstention is defined two ways.** `score.py:107-113`
- On (f), `{"answer":["x"],"abstain":true}` is an answer (wrong, hallucination). On (a)–(d) the same output is "abstained", not a hallucination, even when the value is correct.
- Section 3 defines abstention by the answer field alone. The flag-based reading deflates (a)–(d) hallucination rates and biases the "(f) beside its twins" comparison.
- No committed run has such an output yet. Fix: abstained means no value, everywhere; add a test.

**3. `kglab eval score` scores whatever is in the folder.** `src/kglab/cli.py:1325-1340`, `score.py:123-149`
- It does not check that the manifest is `complete`, that `--questions` has the manifest's SHA, or that every question and repeat has an item.
- A crashed or running run is scored over a smaller denominator: run 04 is `running` with 9 items and would score as 9. A regenerated gold file is accepted silently; an unknown id is a `KeyError` traceback.
- Fix: refuse on any of the three.

**4. The test guard does not enforce the frozen configuration.** `src/kglab/eval/guard.py:228-272`
- It checks the tag, the seal and the ledger only. A dirty tree is allowed, and arm config and template hashes are never compared with `acceptance.yaml`.
- Both committed closed-book runs record `dirty: true`.
- A resume after a code change is accepted whenever the hand-written `config` dict is unchanged; `VALIDATOR_VERSION` and `SOURCE_BLOCK` are bumped by hand (`runner.py:340-348`).
- Fix: on test, refuse a dirty tree and any hash that differs from `acceptance.yaml`; refuse a resume at another commit.

**5. Local-use text: `answer` and `citations` have no cap when a record is written.** `src/kglab/eval/cache.py:118-130, 183-194`
- Only `quotes` is capped. A vector or hybrid (e) answer can hold verbatim document text; the only barrier is the local pre-commit overlap hook, which `--no-verify` skips.
- Seven closed-book bench answers already exceed 11 words, so sentence-length answers do occur.
- `names.py` says a hit is "withheld", but no code withholds, and no rule says how a withheld answer scores. On the run-once test split the only remedy is hand-editing a record.
- Fix: run the overlap and name checks at write time, with a registered status and score.

**6. `hybrid_ppr` re-retrieves on every repeat and resume, with no run file.** `src/kglab/eval/hybrid_ppr.py:747` against `vector.py:217-240`
- Dense and reranker scores are floats from BLAS and ONNX. A near-tie that flips changes `chunks`, so the key changes, a second model call is made, and `write_item` overwrites the item silently (`runner.py:260-271`).
- The hybrid item holds only the retrieved ids and hashes; no stage rankings or scores are kept, which D-001 item 3 asks for.
- Its config omits the dense index manifest SHA, which vector records.
- Fix: share vector's run files; make `write_item` refuse a non-timing difference.

**7. A competency-question fixture can be a few-shot example for the template written from it.** `src/kglab/eval/fewshot.py:198, 217-236`
- 14 templates name a `cq`, 7 of them in (c), which is C1. The fixture's family is `cq:<stem>` and is never excluded.
- No dev question was shown its own fixture (0 of 5); the hash decides on test.
- Fix: exclude `cq:<n>` for templates that name it.

**8. Validity and the floor.**
- `LIMIT 0` passes (`sparql_check.py:457-466`), and constants inside `FILTER` are not checked by admissibility (`:485`). Both give "valid and empty": floor credit and (f) credit.
- The 10 s limit is wall-clock on a shared machine, and an abandoned query keeps running (`kg.py:115-145`). Validity, the retry's key and the item are therefore not reproducible. No timeout has occurred in the committed runs.

**9. No check for context overflow.** `runner.py:231-233`
- Ollama truncates silently past `num_ctx`. The 12,000-character budget is not a token budget, and IRI-heavy facts cost more tokens per character.
- Fix: refuse or flag when `prompt_eval_count + num_predict > num_ctx`, and report `done_reason == "length"`.

**10. Smaller gaps between design and code.**
- Traceability, coverage, selective accuracy and Wilson intervals (section 3) are not in `score.py`.
- (e) failures are "unscored", not 0.
- The 0.5% tolerance also applies to counts.
- Greedy set matching fails when two gold values share a label, and duplicate answers count as wrong.
- A non-set gold with more than one value can never be correct; assert against this at materialisation.
- `kg_sparql.py:356` records `rows_shown` before the budget cut.

### Test gaps
None of findings 1, 2, 3, 6 or 7 is tested, nor a dirty-tree test run, nor `LIMIT 0`.

### Checked and sound
- **Cache keys:** within a run every prompt dependency is in the key or in the resume-checked manifest (stage, repeat, schema hash, example ids, feedback hash, rows and facts hashes, chunk pairs, corpus SHA).
- **Text in records and messages:** records, items, run files and error messages hold ids, hashes and counts only; malformed output is stored as a hash.
- **Templates:** LF-only, filled in one pass.
- **Budget and instruction:** all three grounded arms pass through `context.fit` at 12,000 characters and share `instruction.txt`; vector and hybrid load the same corpus and `RetrievalConfig`.
- **Category hints:** no prompt carries one.
- **Rankings:** BM25, RRF and rerank tie-breaks are deterministic; PPR uses sorted nodes.
- **Labels:** fact-sheet labels match the gold labels for all 34 dev values checked.
- **Integrity checks:** the store hash, model file hashes and Ollama digest are verified before use.
