# The maintainer's checks after the votes, given to the chair

Date: 2026-12-17. State: HEAD `ceba4e1`, with the members' two vote files. The maintainer checked the factual
claims each vote rests on; opinions are left to the chair.

## Claims checked
- **88 exposed census units (methodology, R2).** Recounted from `data/census/labels.jsonl`,
  `candidates.jsonl` and `summary.json`: 45 units are touched by an accepted pair (D-018's 45), 92 by a review
  pair or a near miss, and 88 of those 92 by no accepted pair. Holds.
- **`Links.matches` logs nothing on a miss (both, R2).** `links.py`, `matches`: a lookup is appended only inside
  the loop over accepted pairs that contain the record. Holds.
- **Counts and sums of organisations need no item (methodology, G3).** `tags.py`, `derive`: a resolver lookup
  to an organisation outside the merge groups adds an item only when the answer type is `value`
  (`SINGLE_ANSWERS`). So a set, a count or a sum of organisations names no item for an unmerged member. D-024
  Q3's text says "a set of organisations as the answer"; FEASIBILITY section 6 says "a set or count". The count
  is the tool's extension. Holds as a gap.
- **R1 is close to a refusal (reviewer).** `run.py`, `eligible_anchors`: an organisation is an eligible pack B
  anchor only if a valid instance binds it in an *organisation slot*. An organisation that appears only as a
  single answer can still be drawn, if some organisation-slot template also binds it. With 30 anchors drawn of a
  frame of 147, most single answers on unmerged organisations need an anchor that was not drawn and are
  discarded under R8. Holds; "never eligible" is too strong.
- **R8's discard happens before the deal (reviewer).** `run.py`, `census`: instances needing an undrawn or cut
  anchor are dropped from `by_family` before `_deal`, so they never take a drawn place. The dossier's "same
  availability" was wrong: under (b) they would take drawn places and be unavailable, so (b) gives fewer
  available drawn instances. Holds; the dossier's wording is an error.
- **R9's check runs before the anchor discard (methodology, G4).** In `census`, the `seen` check and the R8
  discard are in the same loop, per template in id order; an instance of an earlier template that is then
  discarded for its anchor still holds the slot values in `seen`, and a later template's identical binding is
  listed as unplaced. Holds.
- **`lost_to_unmerged` and `answerable_twins` are never filled (reviewer, G2).** `world.load` builds
  `run.World` without them, so the table prints "none". Holds; known, listed for step 4.
- **`over_cap` is not in the table (reviewer, G4).** `whitelist.json` has the field; `TABLE.md` does not print
  it. Holds.
- **`disjoint` is always True (reviewer, G5).** `run.py` passes no `disjoint` to `ladder.climb`; the default is
  True. Holds. F5's "disjoint" is checked per instance (check 7), so the ladder's flag only reports it.
- **F4 is not enforced (methodology, G1).** Neither `ladder.py` nor `table.py` sets `census-verified` instances
  apart from C1 to C5. Holds.
- **Separate surface universes would pass 2 more records (methodology, R5).** Not recounted; the methodology
  member reproduced the 329 of 1,404.

## Known to the maintainer, not yet before the council
Found while starting step 4, after the dossier was written. Each will get its own dossier when its design is
concrete, before any template of that category is counted:
- (e) has no path through the census yet: no gold query, so `instances.evaluate` cannot run it. An (e)
  instance would be an eligible (document, kind) anchor, checked for its surface, its section and its split.
- (f)'s "document check pending" and its answerable twins have no implementation.
- CQ05 (chunks) and CQ06 (provenance by source file) need chunk text or `GRAPH`, which no gold query may read;
  no template can carry their full-graph instance.

## The authoring discipline meanwhile (the reviewer's G6)
Until the chair rules, the maintainer's authoring runner prints, per template, only the number of bindings
that pass every check but the split and the first failed check of the others. It prints no split, family
count, ladder status, scenario or pack figure. Templates are run to find defects (a twin that disagrees, a
surface that fails), as step 4's "done when" requires.
