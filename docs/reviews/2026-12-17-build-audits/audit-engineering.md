# Engineering audit before the pool-complete marker (HEAD 6dec852)

Scope: `src/kglab/feasibility/{marker,faudit,doccheck,headings,run,table,world,templates,instances}.py`, the feasibility wiring in `src/kglab/cli.py`, `tests/test_feasibility_*.py`, `docs/FEASIBILITY.md`, against `docs/reviews/2026-12-17-pool-rulings/resolution.md`.

What I ran (read-only on the repository; nothing counted over the corpus or the pool):
- `ruff check`: clean. `mypy` (all groups): clean, 159 files. `pytest -n 6`: 2292 passed, 1 skipped.
- `scripts/logic_mutation.py --only feasibility/{marker,faudit,doccheck,headings}.py`: every listed mutant killed (marker 22/22).
- A scratch copy (`git archive HEAD`, LF bytes, since deleted) in which I wrote a `POOL.json` from `marker.text` and ran the whole test suite, plus eight ad-hoc mutants. No `kglab` command was run. The working tree is still clean.

## Findings, most severe first

### 1. BLOCKER: five tests fail the moment `POOL.json` exists, so CI is red on the marker commit
- `src/kglab/feasibility/marker.py:52-54`, `src/kglab/cli.py:667-670`.
- `frozen_files` reads `feasibility.FEASIBILITY_DIR` at call time and takes `relative_to(paths.REPO)`. Five CLI tests monkeypatch `FEASIBILITY_DIR` to a temp folder. Before the marker `counted` returns early, so nobody sees it. After the marker `counted` reaches `frozen_files`, which raises a bare `ValueError` ("…\v1\design.json is not in the subpath of …"). The CLI catches only `MarkerError`.
- Verified in the scratch copy with a marker present: `5 failed, 2223 passed`.
  - `tests/test_feasibility_countries.py::test_cli_writes_and_checks_the_draw`
  - `tests/test_feasibility_frame_kinds.py::test_the_command_fails_when_design_json_changes`
  - `tests/test_feasibility_world.py::test_the_census_needs_the_build`
  - `tests/test_feasibility_world.py::test_write_never_redraws_the_countries_nor_changes_the_frame_kinds`
  - `tests/test_feasibility_marker.py::test_complete_pool_prints_the_authoring_run_and_writes_nothing_when_refused` (line 210 asserts the real `eval/templates/POOL.json` does not exist).
- Consequence: M7 wants the first counted census "on the marker commit with no other change". That commit cannot be green as the tests stand.
- A second time bomb, same cause (tests reading the real repository's state): `tests/test_feasibility_faudit.py:213-221` patches `read_pack` to `[]` but lets `read_verdicts` read the real `f-audit-verdicts.json`. Once the owner's verdicts are committed, `read_verdicts([])` raises "not a verdict on an item of the pack" and the assertion on "run --f-audit-draw first" fails.
- Fix: make the tests independent of the real marker, pack and verdicts (patch `marker.counted` or `TEMPLATES_DIR`); compute the design path in `frozen_files` from `root`, not from the patched module attribute; bind paths one way throughout (today `DESIGN` is dynamic while `headings.RESULTS`, `doccheck.RESULTS`, `faudit.PACK`, `faudit.VERDICTS` and `world.REPLACEMENTS` are fixed at import).

### 2. MAJOR: `--complete-pool` overwrites an existing marker and ignores an existing log
- `src/kglab/cli.py:836-868`.
- There is no check that `POOL.json` or `POOL-log.jsonl` already exists. Running the command a second time, after any change to a frozen file, silently re-baselines every hash with no log line and no DECISIONS entry. That defeats G6 stage 2, and nothing in CI can see it (no hash pins the marker itself).
- A leftover `POOL-log.jsonl` is then applied on top of the new marker ("the last line holds"), giving a false mismatch or a false match.
- Fix: refuse when either file exists, as `write_pack` already does for the pack. Add a test and a mutant.

### 3. MAJOR: every legitimate change after the marker costs hand-computed hashes and two log lines, through `design.json`
- `src/kglab/feasibility/world.py:137-160`, `src/kglab/feasibility/marker.py:98-117`.
- `design.json` is frozen and hashes every census input: the templates, `f-audit-pack.json`, `f-audit-verdicts.json`, `e-replacements.jsonl`, and also `data/normalised`, `data/er`, `data/enrich` and `data/census`, which M1 does not list. So:
  - drawing the pack changes `design.json` and needs a log line;
  - every committed sitting of the owner's audit needs another;
  - every (e) replacement line needs another;
  - a logged template fix needs two (the template, then `design.json`);
  - any change to normalised, ER, enrichment or census data trips the marker through `design.json` with a message that names only `design.json`.
- The order works (no deadlock; I traced it): change the file, add its log line, run `--write`, add the log line for `design.json`. But each step is a manual `sha256sum` plus hand-written JSON. The refusal message (`marker.py:115`) lists the differing files and not their new hashes.
- Fix: a command that appends the log line with the computed hash and a required decision id; print the found hash in the refusal; say in FEASIBILITY.md that `design.json` freezes the other inputs too.

### 4. MAJOR: the marker can freeze stale local results
- `src/kglab/feasibility/marker.py:144-148`, `src/kglab/feasibility/doccheck.py:165-234`, `src/kglab/cli.py:836-868`.
- `refusal` checks only that `document-check.json` and `headings.json` cover the index's ids and hashes and the (f) pattern hashes. It does not recompute them, although `--complete-pool` runs on the one machine that holds the texts.
- `document-check.json` does not record which records were scanned for (`doccheck.unlisted`), nor anything about the chunker (`src/kglab/chunks.py` is outside the frozen set, yet the hits are chunk ids). A scan made before a change to the normalised records, to `Namer`, to `chunks.py` or to the heading rule still loads cleanly and is frozen.
- State today: both results files were last committed with their code (36c6beb and 044b826), and the normalised data and chunker are older, so they look fresh. Nothing enforces it.
- Fix: have `--complete-pool` run both scans and refuse on a difference (the `--local-check` paths exist); add a hash of the scanned identifiers to the results file.

### 5. MAJOR: the paths that first run live at or after the irreversible step have no test
- `src/kglab/cli.py:871-935` and `:862-868`.
- Untested: the success path of `--complete-pool` (the write), the success path of `--f-audit-draw`, and all of `--f-audit` past its two refusals.
- Ad-hoc mutants that survive:
  - `cli.py:917` `{a: printed[a] for a in wanted if a in printed}` replaced by `{}`: the owner would be shown no local chunk, and the one human check of the ruling would be silently incomplete. All 49 tests pass.
  - `cli.py:883` `faudit.draw(faudit.drawn(...))` replaced by `faudit.draw([])`: passes.
  - `marker.py:90` iterating the log reversed (first line wins instead of the last): passes; "the last line for a file holds" is untested.
  - `headings.py:57` dropping `sha256` from the row-disagreement check: passes.
- I read the audit wiring and found no bug in it (record ids and slot values share one id space, `wb-…` and `iati-<slug>`). It is correct only by inspection.
- The first counted census has never run on the real pool on any OS (M3 forbids it), and the authoring run is on ubuntu/3.12 only. The four-way matrix will run it for the first time after the marker, and a fix to a frozen module is then a logged change. Unverified by me: whether a full pool evaluation fits the 45-minute job timeout, twice on ubuntu/3.12 (census, then authoring). Check the current authoring step's duration before the marker.

### 6. MAJOR: (e) replacements are reported but change nothing in the census (A1.6)
- `src/kglab/feasibility/run.py:483-488`, `:632-656`; `src/kglab/feasibility/world.py:286-306`.
- A rejected anchor stays `"drawn": true` in `instances.jsonl`; its replacement stays a reserve row. The ladder and `table.statuses` never see a replacement, so "a family with none left does not count toward the floor when the ladder runs again" is not implemented.
- `offered` accepts any placed anchor. Rejecting reserve item 3 of a family whose drawn items are intact passes, although "no order is skipped".
- The same (document, kind) listed twice is counted twice in `replaced` and can flip `thin`. `world.replacements` refuses neither a duplicate nor an empty justification; a missing `justification` key is a `KeyError`.
- `stratum` is taken from the first index row of a document, trusting a comment ("any row will do").
- If this is meant for gold-writing time, say so in FEASIBILITY.md now: after the marker it is a logged change to `run.py`, `ladder.py` and `table.py`.

### 7. MAJOR (latent): the hashes are of working-tree bytes, and this checkout can hold CRLF
- `src/kglab/feasibility/marker.py:59-61`, `src/kglab/feasibility/templates.py:468-470`.
- This machine has `core.autocrlf=true`. `git ls-files --eol` shows five tracked files that are LF in the index and CRLF in the working tree (for example `scripts/profile_iati.py`). So it does happen here.
- Scenario: an editor saves a template or a feasibility module with CRLF. Git commits LF. `--complete-pool`, or a hand-made log line, hashes the CRLF bytes. Linux CI hashes LF and fails on the marker commit. `refusal` cannot catch it: it compares with `read_text`, which folds CRLF.
- State today: fine. All 168 frozen and template files are `w/lf`, and `marker.text` gives the same SHA-256 on the working tree and on the LF archive (9b59b2ca…2357). Every tool writer uses `newline="\n"` or `write_bytes`.
- Fix: refuse a `\r` in any hashed file, in `text()` and in `counted()`, with a message that says to renormalise.

### 8. minor: the R8 sensitivity block deals the audit's stated items back in
- `src/kglab/feasibility/run.py:535`. `_choose(valid, …)` uses every valid instance, including the (f) items set aside at lines 455-458. After the audit, (f)'s sensitivity status counts gold errors. No test notices (an ad-hoc change to exclude them passes all 21 run tests).

### 9. minor: a partial audit reads as a finished one, and its status can flip
- `src/kglab/feasibility/faudit.py:165-186`, `src/kglab/feasibility/table.py:431-446`.
- `sit` saves after every answer. One "unsure" and a quit gives 1 of 1 stated, status "the document check failed its audit". Finishing the other 29 as "not stated" flips it to "audited".
- `not_audited` lists only drawn instances outside the pack. Pack items with no verdict yet are in neither count.
- "Failed" is one bullet in `TABLE.md`, not a heading over the (f) tables as A2.4 words it.

### 10. minor: a stated anchor comes straight back under a sibling template, with the same instance id
- `src/kglab/feasibility/run.py:455-474`.
- The audit id is `template|slots`; R9 keeps one template per (family, slots). The `absent-from-corpus` date family holds three templates. Setting aside `f-wb-planned-start|P` lets `f-wb-actual-start|P` win the same binding, in the same queue place, with the same `Placed.id` (family and slots). The "fill" is then the anchor the owner just judged, under a different question, marked "not audited". Rule on it before the audit rather than discover it in the table.

### 11. minor: error paths that crash with a traceback instead of one `error:` line
- `cli.py:667-670`: a malformed `POOL-log.jsonl` line (`JSONDecodeError`), a marker without `templates` or `files` (`KeyError`, verified), a log row that is not an object.
- `cli.py:945-960` and `:755-758`: `world.load` raising `DocumentCheckError`, `HeadingsError`, `AuditError`, or the `ValueError` of `world.replacements`; `evaluate_pool` raising `InstanceError` (the A1.2 stratum mismatch, which the docs say "stops the run").
- `cli.py:854`: `templates.e_dropped()` (`TemplateError`, or `KeyError` on a row without `log`).
- `cli.py:905-925`: a pack item whose template was dropped after the draw (`KeyError`); `faudit.question` raising `AuditError` in the middle of a sitting. Verdicts already given are saved.
- `faudit.read_verdicts`: a file without `verdicts` is a `KeyError` (verified). `faudit.wilson(5, 3)` is a `math domain error` (verified); k > n is unguarded.

### 12. minor: the pack is not checked for duplicates, id collisions or against the pool
- `src/kglab/feasibility/faudit.py:62-64`, `:109-128`.
- Ids join values with `|`. `("a|b", "c")` and `("a", "b|c")` give one id (verified). Unlikely with today's slot values; unguarded.
- `write_pack` and `read_pack` accept two items with one id (verified); `drawn` then counts 2 and the verdicts 1.
- `read_pack` does not check that each template is an (f) template of the pool with those slot names.
- `_feasibility_audit_draw` trusts the `instances.jsonl` on disk without checking that it is what a fresh census gives. The draw is never redone, so a stale local file would be permanent.

### 13. minor: gaps in the log's rules
- `src/kglab/feasibility/marker.py:38`, `:73-95`.
- `D-\d{3}\b` refuses `D-1000` (verified). Nothing checks that the cited entry exists in DECISIONS.md.
- A non-string `sha256` (for example `5`) is accepted (verified) and then simply mismatches.
- A log line may name a template id the marker never held, so the log can add a template. The docstring allows only a drop or a defect fix.
- The marker's `"complete": true` is never read. There is no schema version.
- `write_verdicts` and the marker write are not atomic.

### 14. minor: a stated verdict on an item that later stops being valid blocks the census for good
- `src/kglab/feasibility/run.py:451-454`. After a logged (f) template drop or fix, a "stated" or "unsure" verdict on one of its former items raises "verdicts on no valid (f) instance" on every run. The pack cannot be redrawn, so the only way out is to hand-edit the owner's verdicts. "Not stated" verdicts on the same items are ignored without a word.

### 15. minor: pack B's eligible anchors still count stated (f) instances
- `src/kglab/feasibility/run.py:433-435` runs before the exclusion at 455. It has an effect only if an (f) template ever has an organisation slot.

### 16. nits
- `doccheck.py:52`: a token boundary is ASCII only (`éP123456é` names P123456; a test holds this). An id that is a prefix of a longer hyphenated id is "named" by it (`GB-1-2034` by `GB-1-2034-7`). Both lean strict, which is principle 2; say so in the docs.
- `marker.py:55`: `glob("*.py")` is top level only; a later sub-package would not be hashed.
- `eval/templates/e/dropped.json` and `f/patterns-first.json` are not hashed. After the marker the first lists could shrink unnoticed (the template files themselves are frozen).
- `cli.py`: `--census`, `--only` and `--local-check` are silently ignored in the modes that do not read them.
- `--f-audit` cannot revise an answer; a correction is a hand edit. Not documented.
- With the build present, `test_the_committed_census_reproduces` will run the full counted census inside the unit tests after the marker.
- `refusal`'s (f) field check (`marker.py:155-157`) cannot fire through `load_pool`, which already requires those fields. Harmless.

## Checked and found sound
- `marker.counted` before and after the marker; drops logged as null; a module added or removed; a typo in a logged file name fails loudly.
- `__pycache__` and non-`.py` files are not hashed; paths are POSIX on every OS.
- Cross-platform bytes today: the marker text is identical on the Windows working tree and the LF archive.
- M2's refusals and their order; each has a test and a mutant; `--complete-pool` writes nothing when refused.
- `faudit.draw`: order, one per template per turn, the cut at 30, independent of input order; the digests match the ruling's strings.
- The Wilson interval (checked against known values) and the threshold `stated * 10 > audited` at 3/30, 4/30, 1/10, 2/15.
- `sit`: saves after each answer, re-asks on bad input, stops on `q` or EOF, never re-shows an answered item.
- `local_naming` reads each document once and only with the index's hash; it uses the same chunking and naming as `doccheck.scan`.
- `doccheck`: check order, per-field matching, own field excluded from "naming", local hits scoped to template and anchor, results file holds ids only.
- `headings`: strata from committed fields, the every-project rule for shared documents, `load`'s coverage, hash and kind checks, the candidates check.
- `templates`: (e) and (f) field rules, twin check, computed part and side, `check_e_pairs`, `e_dropped`.
- `run`: `f_families`, `late_failures`, the `thin` formula (also right when a replacement is itself rejected), the stray-verdict refusal, sorted and deterministic output in all new report blocks.
- `instances`: check order for (f) and (e) as ruled; `study-country` before `split`.
- FEASIBILITY.md agrees with the code on the marker, the log, the audit and the replacements report (apart from the points above).
- Every tool that writes a frozen file writes LF.

## Verdict
Not ready as it stands: finding 1 breaks CI on the marker commit itself and finding 2 leaves the marker rewritable. With 1 and 2 fixed, 4, 5 and 7 guarded, and 3 and 6 decided and documented, the code is fit for the marker.
