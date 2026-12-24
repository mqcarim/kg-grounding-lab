# Step 5 reviews (D-033): the arms on dev, 2026-12-23

Step 5's gate is an independent code review. Every reviewer is a Claude-family model, as the maintainer is,
so their agreement is not independent evidence; each was read-only.

| Paper | What |
|---|---|
| [review-1.md](review-1.md) | Review 1: the evaluation harness at `dd1ba5a`, before any `vector` or `hybrid_ppr` run |
| [triage-1.md](triage-1.md) | What was done with each of its findings |
| [review-2.md](review-2.md) | Review 2: `c53c639..58762c2`, tuning rounds 1 to 3 |
| [triage-2.md](triage-2.md) | What was done with each of its findings, and two fixes later measured and found wanting |
| [consult-round5.md](consult-round5.md) | The adviser's reading after the three-repeat runs, and round 5 |
| [review-3.md](review-3.md) | Review 3: `280766a..8dffb8e`, rounds 4 and 5, before `dev-freeze` |
| [triage-3.md](triage-3.md) | What was done with each of its findings; findings 3 and 5 went to a council ([D-034](../2026-12-24-freeze-council/README.md)) |

`consult-round5.md` was committed in `8dffb8e`, after the round 5 runs it governs; the code of its decisions
(fact sheet template 4, `factsheet_all`, the prompt sentence) was committed in `7244640`, before them.
