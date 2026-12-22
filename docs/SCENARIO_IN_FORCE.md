# The scenario in force (D-022; D-031)

*Recorded 2026-12-22. The packs were closed as declined on 2026-12-22, on a council's reading of the owner's
message (D-031); D-022 sets the expiry and says what follows from it, and this file records what it fixes. A
written word from the owner before the `prereg-v1` tag reopens the packs (D-031) and replaces this file by a
new marked one. Post hoc in its date only: every outcome below was fixed by D-022 before any template existed.*

## What came back

| Pack (`packs-v1`) | The owner's exports | Verdicts in `gold-links` |
|---|---|---|
| A: merge groups and pairs | none | none |
| Enrichment: whitelist and random 40 | none | none |
| B: anchor organisations | none | none |
| Census: project pairs | none | none |

An AI rater (Claude Sonnet 5.5) answered all four packs; its answers count for nothing here (D-029, D-031).
`data/gold-links/` does not exist. The (f) audit was not done by the owner, and no line was given at the
closing signature.

## What follows

- **Scenario S0** ("nothing verified", [FEASIBILITY.md](FEASIBILITY.md) section 6) is the one in force. In
  [TABLE.md](../data/feasibility/v1/TABLE.md):
  - (a) feasible, 40 of 40 test instances from 13 families;
  - (b) filled, 60 of 60 from 10;
  - (c) filled, 40 of 40 from 16;
  - (d) filled, 60 of 60 from 9;
  - (e) anchors eligible, gold pending: 40 of 40 from 20;
  - (f) not assessed: 24 of 40 from 3 families, short under every scenario as ruled before the marker
    (D-027). H-S2 is not assessed.
- **Gold reads only what needs no verdict:** questions tagged `none` or `registry-exact` (D-022 step 7). No
  gold answer reads a resolved organisation, a DAC link or a cross-source project match, and no table uses the
  word "verified" for those layers (D-020 as amended by D-022).
- **The D-002 trigger fires on both of D-022's rows for packs not returned:** the census pack (0 project pairs
  confirmed; no cross-source stratum) and pack A (not returned, so the trigger fires on D-002's organisation
  condition). The scope is **not widened**: widening happens only on the owner's written yes, and none was
  given. The frozen census runs on the widened scope offline, after the packs, and gates nothing (D-022).
- **The defaults stand.** (f): "absent by rule and by committed patterns; not audited by the owner". The
  trigger rule: "not ratified by the owner". The gate's signature (D-016 item 11): not given.
- **Nothing in the frozen pool changes.** `kglab feasibility --check --census` reports every file unchanged
  (run 2026-12-22, after D-031).

Next: the open items before `prereg-v1` (EVAL_DESIGN, "Open before `prereg-v1`"), which is not tagged before the
owner has read D-031. Still the owner's: the 20 (e) checks (EVAL_DESIGN section 9), which D-031 does not close.
