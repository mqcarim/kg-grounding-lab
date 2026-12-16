# AI labels for the organisation entity-resolution gold set

- **Labeller:** Claude Sonnet 5.5 (`claude-sonnet-5-5`), run in Claude Code (VS Code extension), on 2026-12-15.
- **Guide used:** `docs/LABELLING_GUIDE.md`, version 2, read in full first. Its rules were applied as written.
- **Input:** `data/er/gold/candidates.jsonl` (255 pairs, including 30 repeats). Labels are in `labels/ai-labels.csv`, one row per line of that file, in file order.

## Counts

| label | pairs |
|---|---|
| same | 88 |
| different | 164 |
| unsure | 3 |
| **total** | **255** |

Confidence: 230 high, 23 medium, 2 low.

- **Needed web research:** 17 rows have a "looked up" note. They cover about 11 distinct questions, such as the Tanzanian, Ethiopian, Pakistani, Ugandan and Uzbek ministry renamings, EEPCo's 2013 split and IFC B loans. Several repeated pairs share one lookup.
- **Stayed unsure:** 3 (the Rwandan "Ministère des infrastructures routières" pair, the Sri Lankan "Department of External Affairs" pair, and the EEPCo versus EEP pair). Each has a note saying what is missing.
- **Repeats:** the 30 repeated pairs were decided again from the records each time. I did not compare them while labelling. A check after the file was written found all 30 agree.

## Judgement calls

- **"African Development Bank / AFD Co-financing"** lines are labelled different from AFD alone, by the guide's rule 4 (a name listing two bodies). Medium confidence. The line may in practice mean AFD's co-financing.
- **"Ec: European Investment Bank"** is treated as the EIB, with "Ec:" as a funding-source label (rule 9). Medium confidence.
- **"ADB" in the Lab registry** is read as the Asian Development Bank, not the African one.
- **Strategic Climate Fund Credit and Grant** are treated as one fund. **"IFC - Syndicated Loan-Private"** is treated as IFC.

## Independence

- **Authorised exception.** The task's hard rule 1 forbids opening `data/er/`. The user explicitly allowed an exception for this session, because the pairs file lives there.
- **What I opened in `data/er/`.** Only `data/er/gold/candidates.jsonl`. I checked its keys first: `pair_id`, `repeat`, `sample_id`, and for each side `name`, `publisher`, `country`, `roles`, `ref`, `mentions`, `projects`. It holds no model scores, clusters or proposals. I did not open `pairs.jsonl`, `clusters.jsonl` or `gold/design.jsonl`. A directory listing showed the file names and sizes of `candidates.jsonl` and `design.jsonl` only.
- **The `repeat` field.** I did not use it to look up or copy earlier answers.
- **One other read.** To check what "ADB" means in the registry, I read a docstring in `src/kglab/er.py` (about lines 518 to 533). It describes the clustering rule only and shows no scores or proposals.
- Nothing else was modified, committed or pushed.
