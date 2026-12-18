# Audits of the build before the pool-complete marker (2026-12-17)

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

## Third audits of `e09bb4d`

Both lenses were run a third time, by a model that had not written the code, on `e09bb4d`:
[third-method.md](third-method.md) and [third-engineering.md](third-engineering.md). The engineering audit
found the build safe to write the marker; the method audit found no blocker but asked for changes first. What
was done about each is below. All of it went in before the marker.

### Method, third audit

| # | Finding | What was done |
|---|---|---|
| 1 | The fill can take two reserve anchors of one family, and a line rejecting the second was refused | A line rejects exactly what the ladder selects, with the lines before it applied (`run.e_selected`); any other anchor is refused, so no order is skipped; tested with two fill anchors of one family |
| 2 | The procedure counts before the marker is pushed | Step 1: the marker commit is pushed to the tag `pool-complete` before any census runs (CI runs on `main` and pull requests only, so the tag runs nothing); `main` follows with the census |
| 3 | The patterns still miss inflections, a risk rating, closure, and date ranges | Appended as the audit proposed (begins, beginning; risk, rated, Cat. B, Category 1; closure, closes, concludes, expired; since, period, duration), with its sentences in the test; the date-range words were taken in, not declined, because a wide pattern costs only anchors (A2.2) |
| 4 | The forced "unsure" on an item no arm can read counts against the audit, though the census calls it stale | It is not asked; the sitting prints that the census counts it stale, and it leaves the count |
| 5 | A line may reject a reserve anchor nothing selected | Closed by 1 |
| 6 | The steps leave out three of G6 stage 2's limits | Every census that writes is committed before a fix, and each change's entry names the tables before and after; a rescan that changes candidates goes to a council unless it fixes a named defect; a formatter's rewrite of a frozen module is reverted, not logged as a defect fix; a fix to unfrozen code that moves a count goes to DECISIONS, not the CHANGELOG |
| 7 | Step 5 drops an (f) with its twin; A2.7 gives it `answerable = "none"` | Step 5 follows A2.7: the (f) file takes `answerable = "none"` with a reason naming the drop, logged as a defect fix |
| 8 | The first-pattern test raises `KeyError` after a logged (f) drop | It skips a template the pool no longer holds |
| 9 | Nits | A drop can turn a pass into a fail: FEASIBILITY step 5 says so; "None changes a threshold" now names the stale rule; the expiry of a partly answered pack and the one-item "audited" are noted, not changed (no delivery code exists before the marker) |

### Engineering, third audit

| # | Finding | What was done |
|---|---|---|
| 1 | As method 8 | As method 8 |
| 2 | A mutation copy dropped the log, so a frozen module's drops were empty there | Copies keep `POOL-log.jsonl` and drop only `POOL.json`; the marker module reads the log's drop lines without the marker (a line that is not JSON is refused) |
| 3 | As method 4 | As method 4 |
| 4 | A census `ValueError` gave one line without its kind | The line names the exception's class |
| 5 | The `--f-audit` error path is untested | Tested: a world that cannot load exits 2 with one line |
| 6 | Tracebacks left in the marker module | A POOL.json that is not UTF-8, a template that is not a string, and a missing DECISIONS.md give one refusal each |
| 7 | Lines the log accepts that say nothing | By design (a decision is cited); FEASIBILITY section 1 says what a null line does |
| 8 | The carriage-return guard is not on the hash | `world.hashes` refuses any input holding a carriage return; none of the 164 inputs does; a rules line that is not an object is refused |
| 9 | Procedure wording; the log append is not atomic | Step 6's file line carries no change kind; a defect fix to (f) patterns is rescanned and a twin's frame fix is made in its (f) file; a torn last line is removed by hand in a commit of its own (FEASIBILITY section 1) |

The code, tests, patterns and data are in `eb326b1`; the documents (DECISIONS D-027, FEASIBILITY sections 1, 3
and 7, these reports) in the commit after it. After both, the suite is 2,348 passed and 1 skipped, the census
check reports every file unchanged, the authoring run has all 122 templates done with no `agree` or `guard`
failure, and every module touched kills all its logic mutants (1,080 in all).

## Fourth audit of `397e073`

One audit, by a model that had not written the code, checked the third round's fixes against their findings
and the rulings: [fourth.md](fourth.md). It found all eighteen findings closed and the build safe to write the
marker, with no blocker or major finding. What was done about its own findings, all before the marker:

| # | Finding | What was done |
|---|---|---|
| 1 | Each replacement line re-parses every placed instance's gold query (`run.e_selected`, a frozen module) | It passes the ladder only the (e) instances, the only ones `climb("e", ...)` reads; the result is the same |
| 2 | Two plain wordings still miss: a bare "rating", and a "from 2015 to 2019" range | Appended: `\brating\w*` (E&S risk); "from ... to/until/through/till" and a range of years (both starts and the actual end), with sentences in the test |
| 3 | A packed item that prints but is no longer an instance is stale in the census yet asked at the sitting | Noted; `cli.py` is not frozen, so it can follow the marker |
| 4 | Wording leftovers | FEASIBILITY's "unsure"-only note is corrected; the sitting prints "k of n answered, m not asked" |
| 5 | Procedure wording | A tag ruleset on the remote ("Frozen pool tags") refuses moving or deleting `pool-complete` and `feasibility-v1`; step 3 names a bug in a frozen file G6's "fix to the tool" |
