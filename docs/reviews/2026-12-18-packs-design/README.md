# The verification packs' design (D-028)

The draft design of the four packs of D-020 (D-022 plan step 6), reviewed before anything was built by a
reviewer (Sonnet 5.5) and a chair (Fable 5.2), each blind to the other. The chair ruled on the draft's open
choices; every ruling and finding the maintainer accepted is applied in [PACKS.md](../../PACKS.md), recorded as
D-028 in [DECISIONS.md](../../DECISIONS.md). The papers are kept unedited (line endings aside).

| File | What |
|---|---|
| [draft.md](draft.md) | The draft as both read it (the maintainer) |
| [reviewer.md](reviewer.md) | Member: sceptical reviewer (Sonnet 5.5) |
| [chair.md](chair.md) | The chair's rulings and findings (Fable 5.2) |
| [audit.md](audit.md) | The audit of the build before the tag `packs-v1` (Fable 5.2), on commit `57372ca` |
| [reaudit.md](reaudit.md) | The re-audit of the fixes (Fable 5.2), on commit `ba9266c`: ready to tag, with conditions |

Where the maintainer's counts differ from a paper's, PACKS.md gives both: the chair's "two D-019 misses among
pack B rows" is 3 records. (The chair's "13 rows inside another anchor's cluster" holds: 13 rows, 8 records,
under 5 anchors. An earlier version of this paper had it the wrong way round; the re-audit's N6.) The
reviewer's "65 of the 102 left" was the draft's figure for theme decoys, which the chair's ruling 2 replaced.

Every member and the chair is a Claude-family model, and so is the maintainer; their agreement is not
independent evidence.

## The pre-tag audit, triaged

The audit found `57372ca` not ready to tag; it was not tagged. Each finding, and what was done (the commit that
follows this paper holds every change; PACKS.md marks each one "after the pre-tag audit"):

| Finding | Done |
|---|---|
| B1: N, named as the key to move on, marks a pack B row *is not* | Accepted. The page names Enter (or →) on an anchor with rows, on the button and in the status line. The browser test presses the key the status line names, requires the item to move on and the exported rows to be the keys pressed; with N named again it fails. |
| M1: one unfinished *not one* refuses the whole export | Accepted. Kept (as the verdict `unfinished`, with its ticks), counted unfinished, settles nothing; a page export with one is ingested in the browser round trip. |
| M2: the organisation-pair count includes unverified groups, and goes stale | Accepted. D-022's trigger counts are recomputed from every pack's settled items at each ingest, verified items only; a test shows a pack B ingest lowering pack A's count. |
| M3: the cross-check is narrower than the chair's B3 | Accepted, and widened further than the audit named: while writing the mutants the maintainer found B3's anchor rules (a row in another anchor's cluster; a several-record anchor rejecting its own cluster or with its group called *not one*) also missing. All of B3 is implemented, unanswered pack A items treated as unsure ones, each case tested; the "covers every case" sentence is gone. |
| Minor 1: a double key press answers unseen | Accepted. A verdict key within 0.4 seconds of an item appearing does nothing; tested in Chrome, and the test fails with the lockout set to 0. |
| Minor 2: the enrichment guide names pack items | Accepted, and counted in full: 9 concepts, 11 items, 2 decoys (the audit named four). Disclosed in PACKS.md and the delivery note; the log reports them apart; a test derives the set from the guide and finds no such names in the other guides. |
| Minor 3: pack B's log line misstates | Accepted. `answered` counts complete verdicts; `unfinished`; pack B reports anchors with an unsure row and rows marked and unsure; partial verdicts are not compared with the AI. |
| Minor 4: the operations the census pairs form | Accepted. In the trigger counts. |
| Minor 5: two tabs lose verdicts; one file name for every export | Accepted. A tab that sees another give a verdict on its pack stops and writes nothing; tested in Chrome. Exports are named with the date and count. |
| Minor 6: test gaps | Accepted: both added. |
| Nits | A file that is not an export, or an item that is a list, is refused, not crashed on (tested). PACKS.md's decoy sentence corrected. The local date. A clicked button keeps no focus. The census decoys' dates: no change (the audit found the rule holds on the dates shown). |

## The re-audit, triaged

The re-audit found `ba9266c` ready to tag once CI was green, and advised fixing N1 and N2 first. All were
fixed before the tag (PACKS.md marks each "after the re-audit"):

| Finding | Done |
|---|---|
| N1: N on a fully marked anchor changes a row unseen | Accepted. Once every row is marked no row is selected, so Y, N and U change nothing until J, K or a click selects one; a row marked again is named in the status line. The browser test presses N on each fully marked anchor and requires no row to change, then changes a row after K and requires it named; each check fails with its fault put back. |
| N2: the 0.4 s guard misses a double click | Accepted. The guard sits in the verdict functions, for keys and clicks alike; the browser test double-clicks a pair before an open pair and fails when a click skips the guard. |
| N3: a stale tab still exports and imports; opening a pack keeps it stale | Accepted. Export and import refuse in a stale tab; opening the pack again reads the current verdicts and clears it. Each tested in Chrome, each test shown to fail with its fault put back. |
| N4: no census consistency check; the committed pack holds a triangle | Accepted before the tag. A pair called *different* whose projects the owner's *same* pairs join, and every *same* pair of that operation, stay unverified with the reason; the trigger counts neither. Tested on the pack's own triangle; three more logic mutants. |
| N5: "575" is unreachable | Accepted: at most 574 (the group of two registry records has no stand-in). |
| N6: the 13 and the 5 the wrong way round | Accepted: 13 rows (8 records) under 5 anchors, in PACKS.md and above. |
| N7: "59 tests" where pytest collected 58 | Accepted. With the census test the count is 59, collected. |
| N8: an unfinished group is stored as `unfinished`, not as given | Accepted as a wording fix: PACKS.md now says it is stored as `unfinished`, with its ticks. |
