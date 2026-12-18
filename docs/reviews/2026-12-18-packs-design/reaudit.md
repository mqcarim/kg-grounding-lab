Verdict: ready to tag

*Re-audit of ba9266c for `packs-v1`, 2026-12-18. Auditor: Fable 5.2 (Claude family, like the authors: not
independent evidence). No repo file changed; scratch work in `<scratch>/reaudit/` (h.py, c1–c4.py, probe*.mjs).*

Conditions on the verdict: (1) CI on ba9266c was still **in progress** when I looked (`gh run list`), and
PACKS.md §8 says "CI green, tag": wait for it. (2) Every new finding below is minor or a nit; none needs a pack
file to change, and the ingest-side ones can be fixed after the tag because `verified.jsonl` and the log are
recomputed from the raw verdict files. The two page-side minors (N1, N2) are the only ones that can spoil a raw
verdict during the 4.5 hours; they are a few lines each and are worth fixing before tagging, but neither is the
page telling the owner to do the wrong thing, as B1 was.

## What was run

- `uv run kglab packs --check`: unchanged. `pytest tests/test_packs.py`: 58 passed, none skipped (Chrome ran).
- ~30 constructed exports ingested with `packs.ingest(..., out=<scratch>)` against the committed packs and key.
- The page driven in headless Chrome (the repo's pinned Playwright) with my own scripts.
- Not checked: the 37 mutants (counted in `scripts/logic_mutation.py`, not run); Firefox/Safari; the sdist
  build (only `pyproject.toml:73` read); the delivery note (not written yet).

## Previous findings

- **B1 (N overwrites a row while the page says press N): fixed.** `pack.html:158,442,511`. Chrome, first
  anchor (11 rows): after 11 Y the status reads "Every row marked. Next: Enter (or →).", the button shows
  `Enter`, Enter moves to item 2. Residual hazard: N1.
- **M1 (unfinished "not one" refuses the file): fixed.** `packs.py:884-885`. Constructed: a group *not-one*
  with no name ticked, and with every name ticked: ingested, `answered 153, unfinished 1`, no line in
  `verified.jsonl`, trigger 568 (574 less that group's 6).
- **M2 (pairs counted for unverified groups; stale count): fixed.** `packs.py:1105-1126,1247`. A miss called
  *same* against a group of 3 called *one*: group `unverified`, trigger 571 not 574. Pack A all *one* (574),
  then a pack B export rejecting a cluster member: the pack B log line gives 573 and both lines are unverified.
  Ingest order does not matter (packs ingested forwards and backwards: identical `verified.jsonl`).
- **M3 (cross-check narrower than B3): fixed, with one documented narrowing.** (a) pair *unsure* and pair
  unanswered touching a group called *one*: group `unverified` ("left open"). (b) an anchor taking one record of
  a pack A group that is unsure / unanswered / unfinished: `unverified`; group called *one*: both unverified.
  A singleton record taken by two anchors: both unverified. Anchor taking a row of another anchor's cluster:
  unverified. Several-record anchor rejecting a cluster member: unverified. Narrowing (stated in PACKS.md §5):
  a group called *unsure* in pack A does not block its own anchor when pack B marks every name *is it*
  (constructed: anchor `verified`). Defensible (the later, row-by-row word wins) but it is not the audit's
  "an unsure group that touches the item leaves it unverified". No over-blocking at scale: everything answered
  as the AI proposes gives 347 verified, 6 unverified (the confirmed misses), trigger 553.
- **Minor 1 (double key press): fixed for keys only.** Y at once after Enter: "Shown just now". Mouse: N2.
- **Minor 2 (guide names items): fixed.** 9 concepts, 11 items, 2 decoys confirmed; log reports
  `named_in_guide` apart (decoys 8 + 2, AI compared 112 + 9).
- **Minor 3 (pack B log line): fixed.** One partial and one unsure-row anchor: `answered 29, unfinished 1,
  unsure 1, rows {marked 271, unsure 1}`, compared 24.
- **Minor 4 (operations formed): fixed.** 34 pairs, 45 units, 17 operations: equals D-018's figure. See N4.
- **Minor 5 (two tabs; export name): fixed in the main.** Second tab goes stale and refuses verdict keys; the
  first is unaffected by switching tabs. Names carry date and count. Gaps: N3.
- **Minor 6 (tests): fixed** (the round trip ingests an unfinished page export; trigger follows
  `verified.jsonl` across packs, `tests/test_packs.py:642,903`).
- **Nits: fixed.** "hello", `[1,2]`, `{"pack":["x"]}`, empty file, an item that is a list: each a `PackError`,
  no traceback. Local date; buttons blur (pack A: click Next, Enter, Space moves 1).

## New findings

**minor N1. On an anchor whose rows are all marked, N still overwrites the current row, with no sign.**
`pack.html:569-572,511`. N is the Next key on every other kind of item and on pack B's five no-row anchors
(the button shows `N` there, `pack.html:158`). Chrome: 11 rows *is it*, then N: marks become 10 yes / 1 no, the
item does not move, and the status still reads "Every row marked. Next: Enter (or →)." If the flipped row was
*unsure* or a non-cluster *is it*, the anchor now settles `verified`, `as_proposed: true`: the slip moves the
answer towards the AI label and nothing downstream can see it. (A flipped cluster member of a several-record
anchor is caught by `_anchor_conflict`.) Fix: when a key changes an existing mark say so ("Row 11 changed:
is it → is not"), or ignore N on an already-marked row once every row is marked unless the row was chosen
with J/K or the mouse; add it to the browser test.

**minor N2. The 0.4 s lockout guards keys, not the mouse: a double-click answers two items.**
`pack.html:431` calls `choose` with no lockout (it is only in the keydown handler, `:583`). Chrome, 12
double-clicks on a verdict button per pack: two items answered in 6 of 12 (census, both buttons), 5 of 9
(pack A), 1 of 12 (enrichment); in the rest the second click fell elsewhere after the layout moved (sometimes
on Back). PACKS.md §2's "a double press answers nothing unseen" holds for keys only. Fix: apply the same
lockout inside `choose`/`markRow`/`tick` (or in the click handlers).

**minor N3. A stale tab still exports, and says "return it (the latest one)".** `pack.html:520-533`.
Chrome: tab 2 stale holding 2 verdicts while storage holds 3; E in tab 2 downloads
`pack-a-verdicts-<date>-2.jsonl` and replaces the stale warning with the normal export status. Returned first,
that file passes the ingest (the drop guard needs an earlier ingest). Also: `stale` is never reset
(`openPack`, `:300-319`), so opening another pack in that tab refuses every verdict until F5 (seen: census
opened in the stale tab, S refused, 0 verdicts); and Import in a stale tab reports "added" while `save()`
writes nothing (`:535-540`). Fix: refuse export and import when stale; reset or re-evaluate `stale` in
`openPack`.

**minor N4. The census has no consistency check, and the committed pack already holds a triangle.**
`packs.py:1059-1063,1116-1121`. Item `C-f60a11175d` (a review pair, AI label none) joins two units that the
34 accepted pairs already put in one operation. An owner who confirms the accepted pairs and calls that pair
*different* gets all of them `verified`, and `operations_formed` counts as one operation two units the owner
called different (constructed: 34 same, 17 operations, the *different* line verified beside them). The chair's
B3 was about name records, so this is not a regression; but the trigger line and the gold step will read it.
Fix (can follow the tag): leave unverified, with the reason, a *different* pair whose units the owner's *same*
pairs join, and the *same* pairs of that component.

**nit N5. PACKS.md §5: "575 if all 115 are" is unreachable.** One of the 115 groups (two registry records, no
stand-in, `packs.py:258-260`) never gets a settled line, so the most `organisation_pairs_verified` can be is
574 (constructed: everything as proposed gives 574). Far above the threshold of 100; say "574 from the 114
groups that stand in".

**nit N6. PACKS.md §5 and the reviews README: "5 inside another anchor's cluster" is the chair's 13.**
By the code's own `_cluster` (`packs.py:975-977`) 13 non-cluster rows (8 distinct records) sit in another
anchor's cluster; 5 is the number of anchors that show such rows. The README's "the chair's 13 ... is 5 by the
key's reading" is the wrong way round. The other figures check: 231, 86, 41, 3 records, 16 pairs touching a
group, 17 + 13 anchors, 5 without rows, 272 rows to mark, 81 + 10 + 40, 34/24/30/10.

**nit N7. "59 tests" in CHANGELOG.md:329 and the commit message; pytest collects 58.**

**nit N8. The ingest stores an unfinished group's verdict as `"unfinished"`, not as given.**
`packs.py:885`, `Verdict.as_row`. `data/gold-links/v1/pack-a.jsonl` then no longer says the owner pressed
*not one* (the ticks are kept). PACKS.md says "kept as given". Harmless to settling; keep the raw verdict and
derive completeness, or reword.

## What holds (re-checked)

Blinding and pack bytes (unchanged, `--check`); every refusal; the drop guard and `--allow-drop`; decoy
catch counting (unsure and unfinished decoys not caught); pack B alone, with pack A never returned, verifies 29
of 30 anchors and counts 0 organisation pairs, as D-022's table needs; page and ingest agree on what is
complete (`isDone` against `complete`); no pack B row sits in a multi-record cluster that is not a pack A group,
so the group doubts cover every such row; `pyproject.toml:73` carries `/data/packs`.
