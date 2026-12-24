# Freeze audit: the maintainer's answers

The audit ([freeze-audit.md](freeze-audit.md), Fable 5.2, read-only) read `f300154..f4b387a` and found the
freeze ready after fixes: 0 blockers, 2 major, 6 minor, 3 nits. Every finding is accepted; one nit needs no
change. The fixes are in one commit, which touches no prompt, template, arm setting or final run, and the tag
`dev-freeze` goes on it, not on `f4b387a`. The record was written again; each arm's ten earlier values are
the same, and each gains `test_frozen_sha256`, which equals the audit's own computation (`closed_book`
`d79f5e15e6e1`, `kg_sparql` `a2f0f1f771e2`, `vector` `0392357917b4`, `hybrid_ppr` `31f69fd165c3`).

| Finding | Answer |
|---|---|
| 1 (major) The server-version rule is not in EVAL_DESIGN | Accepted. Section 1, after "The test runs once", now states D-034's rule: the version is not frozen, the digest is; one version across the four test runs; a dev rerun beside the frozen numbers if it differs from 0.40.25; earlier arms run again if the server updates between test runs, the same-version set confirmatory |
| 2 (major) The check passes when behaviour changes outside the configs | Accepted, all five parts. `src/kglab/eval/freeze.py`: the record holds the SHA-256 of every source file on the arms' path (`SOURCES`: `src/kglab/eval/*.py` but the checker, `src/kglab/retrieval/*.py`, `overlap.py`, `namespaces.py`, `questions.py`, `eval/prompts/*`, `eval/templates/*`, `eval/models.json`; line endings read as LF), and the check names a file changed or gone; it compares the model with `eval/models.json`, the options with the run command's defaults and the call parameters (thinking off) with the record, and names a missing arm or a run that is not `FINAL_RUNS`'. `record()` refuses a run on another split or with a limit, and final runs that differ in questions file, repeat count or server version. `tests/test_eval_freeze.py` covers each, and a files-only test binds the committed record to the committed manifests. Section 1 says what the check covers and that a file added later is not named |
| 3 (minor) Two answer-length sentences | Accepted. "The model did write shorter strings" is replaced by what the records show (more copying strings in the withheld replies; a withheld answer is not kept); the lengths are defined (per string 1 to 10 words in `vector`, 1 to 12 in `hybrid_ppr`, in 07 and 08; per item, the strings' words summed, over items not withheld), recomputed by the maintainer to the same values |
| 4 (minor) The hash rule and the two commits are not in EVAL_DESIGN | Accepted. Section 1 states the retrieval hash rule and why runs from `9489ad4` and `a7918d9` stand together (checked again: `git diff` from each to the freeze touches the arms' path in comments and docstrings only, besides a grid guard no arm runs and the recorded server version) |
| 5 (minor) The replays differ by 2 of 50 | Accepted. Section 1 and the CHANGELOG say so (`kg_sparql` 08: 19, 17, 17; the other three-repeat runs by 1 at most) |
| 6 (minor) What the record does not name | Accepted: the test repeat count, the repeat-1 settings hashes, the call parameters (`think` among them) and the source files are now in it. The scorer is in `src/kglab/eval/` and so hashed |
| 7 (minor) The reader is the builder's model | Accepted. The README says the reader was a separate, read-only session of Opus 5.5, the model that built the bundle in another session. The bundle was dropped, so nothing frozen rests on the reading |
| 8 (nit) The README stops before B's result | Accepted: B's run and its drop (`105d71f`) are named |
| 9 (nit) The round 6 paragraph does not name `f300154` | Accepted |
| 10 (nit) "Malformed 0" counts items | No change: no text describes the frozen configurations as having no malformed reply. `kg_sparql` 07's one call stopped at `num_predict` is stated in section 1 (the first repeat, a (d) question), and the 08 runs have no malformed call |
| 11 (minor) "below 20 on two repeats" | Accepted. EVAL_DESIGN says every repeat; the CHANGELOG notes that the message of `105d71f`, which cannot change, says two |

## The re-check of `1d966a0`

The auditor's re-check (appended to [freeze-audit.md](freeze-audit.md)) found nine findings fixed, finding 10
rightly unchanged, and finding 2 partly closed, with two new minor findings and a nit. All accepted, in one
commit that grows the record's `sources` and changes no arm value (`arms` and `test` are unchanged, and every
earlier source hash is the same).

| Finding | Answer |
|---|---|
| A (minor) The question templates are not hashed | Accepted. `eval/templates/**/*`: the record now holds every tracked template file, the pool file and its log |
| B (minor) Modules run per question are not hashed | Accepted. `SOURCES` adds `src/kglab/chunks.py`, `src/kglab/feasibility/answers.py`, `src/kglab/store.py`, `src/kglab/paths.py` and `src/kglab/enrich.py` (the embedding model's pin, also inside the arm configs); the modules that build the corpus and the graph are left to the corpus manifest's content hash, as section 1 now says |
| C (nit) The files-only test checks only that `sources` is not empty | Accepted. It asserts that the record's keys are exactly the tracked files the patterns match (`git ls-files` with glob pathspecs), less the checker |

## The final check of `18fff2d`

The auditor's final check (the last section of [freeze-audit.md](freeze-audit.md)) closed A, B and C with no
new finding: "Final verdict: tag 18fff2d". The tag `dev-freeze` is on `18fff2d`. Its one remark, with no
severity: `questions.py` is hashed but the `kglab.feasibility` modules it imports are not; they are on the
question-materialisation path, not an arm's. They are frozen since `feasibility-v1` (`kglab feasibility
--check --census` reports every file unchanged, and `POOL.json`, hashed here, carries their hashes), and the
test materialisation (D-033 step 8) reruns the census and refuses unless it writes the committed census
files, so the test questions are pinned by that check, not by this record.
