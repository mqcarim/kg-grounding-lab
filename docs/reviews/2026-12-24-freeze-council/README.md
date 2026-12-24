# Council before `dev-freeze` (D-034): the screen sentence and the `kg_sparql` round, 2026-12-24

Independent review 3 ([review-3.md](../2026-12-23-step5-review/review-3.md)) found the step 5 work ready to
freeze after fixes, and left two decisions that cannot be made after the freeze: its findings 3 (the screen
withholds a fifth to a third of the passage arms' (e) answers, for a rule no prompt states) and 5 (`kg_sparql`
is frozen below its own best, with no round of its own since configuration 04). They went to a council under
the owner's delegation ("any questions.. form council and consult fable"). Every member is a Claude-family
model, as the maintainer is, so their agreement is not independent evidence; each was read-only.

| Paper | What |
|---|---|
| [brief.md](brief.md) | The brief every member read, with the fixed facts and the two decisions |
| [opus.md](opus.md) | Opus 5.5's ruling, condensed by the maintainer from the member's reply |
| [sonnet.md](sonnet.md) | Sonnet 5.5's ruling, condensed the same way |
| [fable.md](fable.md) | Fable 5.2's ruling, condensed the same way |
| [chair.md](chair.md) | The chair's binding ruling (Fable 5.2), as written by the chair: the vote, the sentence, the admissible list, the keep rules, the order and the marking |
| [reader-note.md](reader-note.md) | B's independent reader (a separate, read-only session of Opus 5.5, the model that built the bundle in another session), as written: every changed hunk mapped to the admissible list, five hunks to remove, then a second reading of the narrowed bundle ("may run as is") |
| [verdict_replay.py](verdict_replay.py) | The reader's verdict test: every first and final query of `kg_sparql` 07 through the new checker; lint-formatted only. `uv run python docs/reviews/2026-12-24-freeze-council/verdict_replay.py data/runs` |

The vote was unanimous on both decisions (A: the sentence with a declared rerun, the disclosure either way;
B: one declared round for `kg_sparql`); the members differed on the sentence's wording, the thresholds and the
admissible list, and the chair resolved each with a reason. D-034 adopts the chair's ruling.

A's runs failed its rule and the sentence was dropped (`070ba3f`). B's bundle, as the reader passed it, was
committed with the note before B's run (`20b2283`); the run failed its rule (19, 17 and 17 of 50) and the
bundle was dropped (`105d71f`). The freeze audit (Fable 5.2) read the range and the record before the tag:
[freeze-audit.md](freeze-audit.md), with the maintainer's answers in [freeze-triage.md](freeze-triage.md); `<scratch>` in the note is the maintainer's scratch folder outside the
repo, where the bundle was built in a separate worktree.
