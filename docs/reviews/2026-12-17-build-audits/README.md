# Two audits of the build before the pool-complete marker (2026-12-17)

Before the irreversible marker (D-027, step 15), two independent audits read the code at HEAD `6dec852`. Each
was run by a model that had not written the code, under the lab's rule that a phase moves on only after an
independent audit. Both were read-only. Neither counted anything over the pool or the corpus (D-026, G6); the
method audit tested the (f) patterns on synthetic sentences only.

- [audit-method.md](audit-method.md): whether the build does what D-027 rules.
- [audit-engineering.md](audit-engineering.md): whether the build is safe at and after the marker.

The reports are kept as written. What was done about each finding is below; the commits are `fb4ec48`
(marker and audit), `8b052b8` ((e) replacements, reference surface, C3 sides) and `d27bbf4` ((f) patterns). "Before the marker" means the change
went in before `POOL.json` existed, so no log line was needed.

## Method audit

| # | Finding | What was done |
|---|---|---|
| 1 | The (f) patterns miss the plainest wordings of the asked field | Widened before the marker, as A2.2 allows; reasons in the commit; tested on synthetic sentences only |
| 2 | A stated item is set aside before the deal, so an R9 sibling returns the same question beyond the cap | The stated item stays dealt with the item `audit:stated`, as do its R9 siblings; the ladder's fill applies (DECISIONS D-027, "Implementation") |
| 3 | `--complete-pool` overwrites the marker | The marker is written once; a marker or log already there is refused |
| 4 | (e) replacements are counted, not computed | The census computes them in order (FEASIBILITY section 3) |
| 5 | The `reference` surface prints the bare id | It prints the id, the project ids and the date; check 1 still reads the id |
| 6 | A partial audit is scored | "audit incomplete: k of n answered", never scored |
| 7 | Every pack, verdict or replacement changes `design.json`, and the procedure was unwritten | `--log-change` writes the line; the procedure is in FEASIBILITY section 1 |
| 8 | The log takes any decision string; some inputs are not hashed | Each log line is checked against DECISIONS.md and the marker; four more files are hashed |
| 9 | `--complete-pool` does not recompute the local results | It reruns both local checks first |
| 10 | The log omits what the ruling asked it to say | Added to DECISIONS (D-022's list, D-027), EVAL_DESIGN section 3 and RESEARCH_NOTES |
| 11 | Nits | Table sides follow R6; FEASIBILITY's reference wording and answer list; ONTOLOGY marks CQ05 and CQ06 fixture only; the draw checks `instances.jsonl` is fresh; the marker and the census are pushed together |

## Engineering audit

| # | Finding | What was done |
|---|---|---|
| 1 | Five tests fail once `POOL.json` exists | The marker's file list is fixed by path. In a copy of `d27bbf4` with `POOL.json` written, the marker counts all 122 templates and the whole suite passes (2,272 passed; the skips are those of a copy with no git, build or site engine) |
| 2 | `--complete-pool` overwrites | As method 3 |
| 3 | Log lines need hand-computed hashes | `--log-change`; refusals print each file's hash now |
| 4 | The marker can freeze stale local results | As method 9 |
| 5 | The success paths of the audit commands have no test | Tests for `--f-audit-draw` and `--f-audit` with stubs |
| 6 | (e) replacements change nothing | As method 4 |
| 7 | CRLF checkouts hash differently | A file holding a carriage return is refused, not hashed |
| 8 | R8's sensitivity deals stated items back in | Resolved by item 10's fix: the instance stays, unavailable |
| 9 | A partial audit reads as finished | As method 6; a failed audit heads `TABLE.md` and labels (f) |
| 10 | A stated anchor returns under a sibling | As method 2 |
| 11 | Tracebacks instead of one error line | The census, `--complete-pool` and both audit commands give one `error:` line |
| 12 | The pack is not checked | Duplicates, `|` in a value, malformed items and stale items are checked |
| 13 | Gaps in the log's rules | As method 8 |
| 14 | A stated verdict on an item that became invalid blocks the census | Reported "stale"; its verdict still counts |
| 15 | Pack B's eligibility counts stated (f) items | No change: (f) has no organisation slot, so it adds no anchor; stated here |
| 16 | Nits | The strict ASCII name match and the one-way sitting are documented |

## Re-audits of `5ef1fc2`

Both audits were run again, by the same kind of independent model, on the fixed build: the method's
[reaudit-method.md](reaudit-method.md) and the engineering's [reaudit-engineering.md](reaudit-engineering.md).
Neither found a blocker; both asked for changes before the marker. What was done about each is below; the
commits are listed at the end of this section. All of it went in before the marker.

### Method re-audit

| # | Finding | What was done |
|---|---|---|
| 1 | A thin (e) family's fill anchor, another family's reserve, cannot be rejected | A line may reject its family's next reserve instance: it leaves the deal, nothing is promoted, the fill moves on; one behind it is still refused (no order skipped) |
| 2 | The widened patterns still miss plain wordings | Widened again, to each field's bare stems (start, begin, commence, launch, effective; end, finish, cancel, ran until; categorised, Category FI or I-n, classified; board, endorsed), with the audit's sentences added to the test; disbursement and DAC unchanged (the misses were paraphrases) |
| 3 | A certain failure is not labelled; a stale item never answered keeps the audit unscored | A stale item with no verdict leaves the count expected; "the document check failed its audit" as soon as the stated pass a tenth of those expected, never scored before every answer is in |
| 4 | A stated item is `drawn: true` with no flag | The row carries `stated_in_audit`; FEASIBILITY says the question set is the ladder's under the frozen scenario, never the `drawn` flag |
| 5 | Documents against the code | DECISIONS D-027's implementation paragraph lists every change of both rounds and says which changes which bindings pass; the reports are committed here; "thin" has one wording (fewer drawn than dealt); the (e) line prints "as first dealt"; `run.py`'s steps name both new steps |
| 6 | Nits | Two (e) templates of one kind on one document are refused loudly; an (e) drop takes its replacement lines with it (procedure, FEASIBILITY section 1); the dateless reference, a sibling unmarked after a later defect fix, the JSON's (f) label and the design.json line's cite are noted, not changed |

### Engineering re-audit

| # | Finding | What was done |
|---|---|---|
| 1 | A logged drop turns CI red | An id begins with its category, so the log's dropped ids say what left; the pinned tests (first pattern lists, plain wordings, (e) pairs, (d) six-six-six) excuse exactly the logged drops; an (f) drop is followed by a local rescan and its log line (procedure) |
| 2 | A stale unanswered item, or one item that cannot be shown, blocks the audit | As method 3; an item whose question cannot be printed is offered only "unsure" and the sitting goes on |
| 3 | The written procedure after a pack, a sitting or a replacement leaves CI red | FEASIBILITY section 1 has the steps in order: change, log it, `--write --census`, log `design.json`, commit; the marker and census commits are pushed together |
| 4 | CRLF in `design.json`'s hand-written input | `e-replacements.jsonl`, the pack and the verdicts are refused if they hold a carriage return (read as bytes) |
| 5 | The first counted census has never run | The protocol is written: a second hash seed and Python 3.13 before the push; if it fails, the marker stays, even unpushed, and the fault is a logged defect fix |
| 6 | No CLI test of `--complete-pool`'s success path or `--log-change` | Both tested through the CLI, with what reaches `Ready`, the marker text and the log call checked (the audit's ad-hoc mutants A to C and E to L are killed) |
| 7 | The mutation gate is vacuous after the marker | Each mutant copy drops `POOL.json` and its log: a copy is the pool before its marker |
| 8 | Tracebacks | `world.load` in `--authoring` and `--f-audit`, the ladder's and the table's refusals in the census, and a log that is not UTF-8 give one `error:` line |
| 9 | Nothing re-verifies the local results after the marker | Procedure step 7: a change to what the local checks read is followed by both `--local-check` runs |
| 10 | Holes in the log and the marker | A dropped template never returns; a null line takes away only a hashed file; a line is appended after a torn last line on its own line; the marker and the pack are written through a temporary file. Pinning `POOL.json` in CI was declined: the checkout is shallow, and the tag and the archive pin it |
| 11 | Nits | Tool upgrades and unfrozen code are covered in the procedure; the rest are noted, not changed |

The code, tests, patterns and data are in `9328e4e`; the documents (DECISIONS D-027, FEASIBILITY sections 1, 3
and 7, these reports) in the commit after it. After both, the suite is 2,346 passed and 1 skipped, the census
check reports every file unchanged, and every module touched kills all its logic mutants (1,075 in all).
