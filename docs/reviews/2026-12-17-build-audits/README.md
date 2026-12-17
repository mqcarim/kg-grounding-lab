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
