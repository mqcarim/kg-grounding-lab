# Fourth audit: the third-audit fixes (eb326b1, 397e073) against D-027 and D-026 G6, before the pool-complete marker

Read-only on the repository. Scope: `git diff e09bb4d..397e073`, each fix read against its finding in
`<repo>/docs/reviews/2026-12-17-build-audits/third-method.md` and `third-engineering.md`, and against the
rulings (D-027 in `<repo>/docs/reviews/2026-12-17-pool-rulings/resolution.md`, G6 in
`<repo>/docs/reviews/2026-12-17-tool-readings/resolution.md`).

## What I ran

All on scratch copies from `git archive 397e073` (`<scratch>/a4`, `<scratch>/a4c`), with the repository's
existing Python environment and `PYTHONPATH` set to the copy. The repository tree was clean before and after;
no `POOL.json` exists there.

- Eight feasibility test files (`_run`, `_faudit`, `_marker`, `_templates`, `_world`, `_ladder`, `_table`,
  `_doccheck`) in `<scratch>/a4`: **242 passed, 2 skipped**.
- The mutation runner's copy after drops, imitated in `<scratch>/a4c`: `f-wb-dac.toml` and `d-theme-top.toml`
  deleted, a `POOL-log.jsonl` with their two drop lines, no `POOL.json`; then `test_feasibility_templates.py`
  and `test_feasibility_marker.py`: **124 passed, 1 skipped**.
- `<scratch>/scripts4/prop.py`: 400 random made-up (e) deals (1 to 3 families, both splits, shuffled reserve
  ranks), random sequences of lines through `run.apply_replacements` with `run.e_selected`. Checked at every
  step: a line for an anchor not selected is refused; a batch of lines for anchors selected at the same
  moment is accepted in every order and gives one result; what was selected and not rejected stays selected;
  the drawn count never passes the planned count. **0 violations**, and the same result digest under
  `PYTHONHASHSEED=0` and `=123`.
- `<scratch>/scripts4/pat.py`, `pat2.py`: the committed (f) patterns (through `frame_kinds.compiled`) over
  sentences I wrote; each list against `patterns-first.json` (all seven are supersets in order; every pattern
  compiles).
- `<scratch>/scripts4/perf.py`, `timeparse.py`: the cost of one `run.e_selected` call over 700 made-up placed
  instances that carry the public templates' gold queries.
- A byte search for a carriage return over the hashed inputs outside `data/documents` (the normalised
  records, `data/er`, `data/enrich`, `data/census`, `data/feasibility`, `tests/cq`, `eval/templates`, the
  frozen modules), in the archive and in the working tree: none.
- The triggers of the three workflows, and the remote's tag names (`git ls-remote --tags`).

**Not run, not verified.** The whole suite (2,348 claimed); `scripts/logic_mutation.py` (1,080 claimed; I read
the changed mutants only); any census, authoring, heading, document-check or `--complete-pool` command;
whether `document-check.json` is what a rescan with the new patterns gives (its diff changes four
`patterns_sha256` lines and no hit; `--complete-pool` recomputes it and refuses a difference, so M2 guards
this); the marker-present state after a drop (the third engineering audit did that; I ran the no-marker copy
only); CI itself. No file under `data/raw`, `data/interim` or `data/documents` was opened. Docker and Ollama
were not touched.

## The third method audit's findings

1. **Closed.** `<repo>/src/kglab/feasibility/run.py:670-679` (`e_selected`) and `:716` (a line is accepted if
   and only if its anchor is in the ladder's selection over the deal as the earlier lines left it). The
   two-from-one-family case is tested (`tests/test_feasibility_run.py`,
   `test_the_fill_may_select_two_reserve_anchors_of_one_family_and_either_may_be_rejected`) and holds in the
   property run. See the note on item 1 below, and new finding 1 for its cost.
2. **Closed.** `<repo>/docs/FEASIBILITY.md:58-63`: the marker commit goes to `refs/tags/pool-complete` before
   any census. `ci.yml` runs on pushes to `main`, pull requests, dispatch and a schedule; `deposit.yml` on a
   published release; `scheduled.yml` on a schedule: a tag push starts nothing. No code reads tags
   (`git describe` and the like: no hit). D-027's implementation paragraph says the same.
3. **Closed as far as the audit asked; two wordings still miss** (new finding 2). The four appended
   alternatives are the audit's own; every sentence of the audit is in `PLAIN_WORDINGS` and hits; the
   date-range words were taken in and D-027 says so and why.
4. **Closed for the item that cannot be printed.** `faudit.py:358-364`: not asked, `unread` told; `cli.py:977-981`.
   The census does count it stale: an unprintable slot fails `Surfaces.unique` (which requires `printed`,
   `surfaces.py:130-140`), so the binding is not `ok`, is absent from `instances_` in `run.f_audit`, and
   `faudit.report` takes it out of `expected` when it has no verdict. The only `AuditError` `view` can raise is
   `faudit.question`'s, so "not asked" and "stale in the census" are the same set. The second half of the
   finding (two meanings of "stale") is still open for a printable item with no valid instance (new finding 3).
5. **Closed** by 1: a reserve anchor nothing selected is refused (tested, and in the property run).
6. **Closed.** (a) intro paragraph and step 3 ("A run that wrote its files stays committed"); (b) step 7;
   (c) step 6; (d) the last paragraph before section 1's heading. One wording left (new finding 5).
7. **Closed.** Step 5 follows A2.7 (`answerable = "none"` with a reason, logged as a defect fix). The loader
   accepts exactly that (`templates.py:329-332`); the file's patterns are unchanged, so no rescan is needed.
8. **Closed.** `tests/test_feasibility_templates.py:353`.
9. **Closed as described** (notes in step 5 and D-027; the expiry of a partly answered pack is noted, not
   built).

## The third engineering audit's findings

1. **Closed** (as method 8).
2. **Closed.** `scripts/logic_mutation.py:2749` keeps the log; `marker.py:227-244` reads drop lines without
   the marker. Verified in `<scratch>/a4c`: with an (f) drop and a (d) drop logged and no marker, the pinned
   tests pass (124 passed). `dropped()` is read by tests only; `counted` still checks every line where the
   marker is.
3. **Closed** (as method 4), with the same remainder.
4. **Closed.** `cli.py:1014` names the class; the test expects `LadderError: ...`.
5. **Closed.** `tests/test_feasibility_faudit.py`, the last lines of the sitting test (exit 2, one line).
6. **Closed.** `marker.py:125-127`, `:135`, `:168-173`; `world.py:309-311`; each tested and mutated.
7. **Closed by a sentence** (`FEASIBILITY.md`, "Two properties of the log").
8. **Closed, and it refuses nothing legitimate.** `world.py:163-176`. `world.input_files` lists only text:
   JSON and JSON Lines (`data/normalised`, `data/er`, `data/enrich`, `data/census`, the index, the two
   results files, the pack, the verdicts, `gold-dataset.json`), `tests/cq/*.rq` and the TOML templates. No
   gzip, parquet or zip is tracked or globbed. `.gitattributes` (`* text=auto eol=lf`) checks all of them out
   with LF on every system, whatever `core.autocrlf` says. The pack and the verdicts are written as bytes
   with LF. No hashed input holds a carriage return now. Every caller of `world.load` and of
   `_feasibility_design` turns the `ValueError` into one error line.
9. **Closed.** Steps 3, 5 and 6, and the paragraph on the torn last line.

## Notes on the six points I was asked to press

1. **`e_selected` and `apply_replacements`.** Correct for a drawn rejection (the family's lowest-rank reserve
   becomes drawn; if the fill had already taken it, the fill extends by one), for a fill rejection (no
   promotion, the fill moves on by rank), and in sequence. It cannot loop (one pass over the lines, no
   retry). It cannot skip an order: only selected anchors are accepted, and selection is the ladder's own.
   It does not depend on hash order: the selection is used for membership only, `min(spare)` is over unique
   (rank, index) pairs, and two hash seeds gave one digest. Batches are safe: selection only grows apart from
   the rejected anchor, so two lines written from one census are accepted in either order with one result.
   It is consistent with the census's ladder: the same `rows`, the same `world.planned`, and the same
   selection in every scenario, because `instances.evaluate_e` gives an (e) outcome no item, `mark_stated`
   touches (f) families only, and `disjoint` and the whitelist's `dropped` flag do not enter the selection.
   R8's alternative deal is the same deal for (e) (no (e) instance needs an anchor item), so the same lines
   replay there. With no line in the file the loop never runs, so the first counted census does not call it.
2. **`dropped()` and the mutation copies.** Sound; see engineering 2.
3. **The unread item.** Counted stale by the census, consistently with `faudit.report`; see method 4.
4. **`world.hashes`.** Refuses nothing CI or the census legitimately hashes; see engineering 8.
5. **The steps.** Faithful to G6 stage 2 and A2.7, and executable: the push to the tag is plain git, creates
   a lightweight tag, and starts no workflow. Two wordings in new finding 5.
6. **The (f) patterns.** TOML literal strings, valid regular expressions, no literal space (so `compiled`'s
   space rule changes nothing in them), case-insensitive as every pattern is (`[ABC]` therefore also matches
   lower case: wider, which costs only anchors). `PLAIN_WORDINGS` holds every sentence of the third audit.

## New findings, most severe first

No BLOCKER. No MAJOR.

### 1. MINOR: each replacement line re-parses every placed instance's gold query, twice (frozen module)

- Where: `<repo>/src/kglab/feasibility/run.py:677` (`e_selected` calls `_entries` on the whole deal), reached
  from `:716` once per line, and again for R8's alternative deal (`:535-540`).
- `_entries` computes `link_read` for every placed instance of (a) to (f) by `tags.predicates`, which parses
  and translates the query with rdflib each time and is not cached. The ladder then throws all but (e) away.
- Measured on made-up input: one `e_selected` call over 700 placed instances carrying the public templates'
  queries took 3.9 s. So each line of `e-replacements.jsonl` adds about 5 ms per placed instance, twice.
  Thirty lines over a deal of that size add about four minutes to every census, on each of CI's systems and
  Pythons, and to every `--f-audit-draw`. (My first property run, which left a query on its made-up (e)
  templates, did not finish in eight minutes; with `gold=""` it took under two.)
- Nothing is wrong in the result. It matters now because `run.py` freezes: afterwards the repair is a logged
  fix to the tool.
- Fix, before the marker: in `e_selected`, pass only (e) to the ladder:
  `_entries([p for p in placed if p.category == "e"], by_id, ())`. An (e) template has no gold query, so
  nothing is parsed, and `ladder.climb("e", ...)` reads only (e) entries in any case. The existing tests and
  mutants cover the behaviour unchanged.

### 2. MINOR (judgement): two plain wordings still miss, and the marker is the last moment to decide

- Where: `<repo>/eval/templates/f/f-iati-esf-risk.toml:10`; `f-wb-actual-start.toml:10`,
  `f-wb-planned-start.toml:10`, `f-active-actual-end.toml:10`.
- Shown on sentences I wrote:
  - *rating.* The frame asks for the "category or risk rating". `\brated\b` hits; the noun does not unless
    "risk", "E&S" or "environmental and social" stands before it. "Environmental rating: B",
    "ESS rating: Substantial" and "Overall rating: High" miss. Also "Category-B" and "category(B)".
  - *a range with no stem.* "The project ran from 2015 to 2019.", "The project runs from March 2015 to June
    2019." and "From 2015 to 2019." miss in all three date templates (`\bran (until|to|through)\b` needs the
    word directly after "ran"). D-027 says the words of a date range were taken in (`since`, `period`,
    `duration`); a "from ... to ..." range has none of them.
  - Paraphrases I do not ask for: "Kick-off", "Inception", "Entry into force", "until June 2019", "wound up",
    "matured", "phased out", "discontinued".
- Failure scenario: as in the earlier rounds. A description reads "Environmental rating: B"; the gold is
  "absent"; audited it is "stated"; unaudited it stays as wrong gold in the KG arm's favour. Weight is low:
  the owner reads nearly every drawn item.
- Fix before the marker, one appended alternative each, a local rescan and an authoring run: `\brating\w*`
  (E&S); `\bfrom\b.{0,40}\b(to|until|through)\b` (the three dates). Or one line in D-027 that the lists are
  final by choice and that these two wordings were declined. Either is faithful to A2.2; silence is the only
  wrong answer, since after the marker nothing can be appended.

### 3. NIT: "stale" still has two meanings for an item that can be printed

- Where: `<repo>/src/kglab/cli.py:938-941` (the sitting leaves out an item whose template left the pool or
  whose slots changed, and now one that cannot be printed) against `<repo>/src/kglab/feasibility/run.py`
  (`f_audit`: stale is "no valid (f) instance now"); `<repo>/src/kglab/feasibility/table.py:451` ("stale
  before an answer, never asked").
- A packed item that prints but is no valid instance any more (after a logged defect fix to its template,
  say) is out of `expected` in the census and is still asked at the next sitting. An answer of "stated" then
  counts, and can turn "audited" into "failed"; the table's words "never asked" are untrue of it.
- Rare, and in the strict direction. The repair is in `cli.py`, which the marker does not freeze: leave out
  of `asked` every item with no valid (f) instance now. It can follow the marker.

### 4. NIT: leftovers in words

- `<repo>/docs/FEASIBILITY.md:482`: the change note still lists "the 'unsure'-only item" among what was
  added; the item no longer exists.
- `<repo>/src/kglab/cli.py:982-985`: "k of n answered" takes the unread items out of n only if the sitting
  reached them; after an early "q" the n is larger than at the next sitting.
- The new alternatives hold `\b` on both sides (`\bperiod\b`, `\bsince\b`, `\brated\b`), so they do not match
  text that lost its spaces ("implementationperiod2015"), which is the case `compiled` exists for. The older
  alternatives have the same habit.

### 5. NIT: procedure wording

- Step 1 says the tag "is never moved or deleted". Nothing enforces it: a lightweight tag can be forced. A
  tag ruleset on the remote (no update, no deletion for `pool-complete`) would make the public record as
  strong as the sentence. Nothing in the tool checks that the tag exists before a census; that is by design
  (procedure), and worth knowing.
- Step 3 calls the fault "a defect in a template or a frozen file, one of G6's kinds". A bug in a frozen
  module (`run.py`, `ladder.py`) is none of G6's five kinds; it is G6's "fix to the tool", logged the same
  way. The step's mechanics already cover it (a file line with no change kind, a DECISIONS entry naming both
  census commits); only the sentence is narrower than the case.
- Step 5 says what happens to replacement lines of a dropped (e) family. A drop also changes the deal of the
  families that stay, so a line of another family is replayed on a new deal. I could not build a case in
  which such a line is then refused as "not selected"; if one arises the census stops and names it, and the
  step does not say what to do with it.

## Verdict

Safe to write the marker: yes. The third-audit findings are closed faithfully to D-027 and G6, and I found no
defect that corrupts the marker, a count or the first counted census. Two things are cheap today and cost a
log line or are impossible tomorrow: the one-line filter in `e_selected` (finding 1, `run.py` freezes), and a
written decision on "rating" and "from ... to ..." (finding 2, the patterns freeze). Either would change
`run.py` or four templates, so `design.json`, the local rescan and the authoring run would be repeated, as
`--complete-pool` does itself.

Findings: 0 BLOCKER, 0 MAJOR, 2 MINOR, 3 NIT.
