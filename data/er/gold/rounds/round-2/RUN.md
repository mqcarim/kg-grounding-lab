# AI labels, round 2

- Labeller: claude-opus-5-5 (independent AI labeller)
- Date: 2026-12-15
- Guide: `docs/LABELLING_GUIDE.md`, guide version 2
- File: `ai-labels-round2.jsonl`, 255 lines, same order as `data/er/gold/candidates.jsonl`

## Counts

| Label | Pairs |
|---|---|
| same | 86 |
| different | 165 |
| unsure | 4 |

| Confidence | Pairs |
|---|---|
| high | 231 |
| medium | 23 |
| low | 1 |

Repeated pairs: 30. After the labels file was written, 30 of 30 got the same label both times. No label was changed after this check.

## Lookups (5 pairs)

- Uganda: whether the Ministry of Water and Environment follows on directly from a "Ministry of Water, Energy and Minerals" (pair 120). Only the 2007 step from the Ministry of Water, Lands and Environment was confirmed.
- Rwanda CFL project: which carbon fund financed it (pair 171). It was the Community Development Carbon Fund, not the Prototype Carbon Fund.
- Rwanda: whether there was a separate "ministry of road infrastructure" (pair 184). None was found. MININFRA covers roads and water.
- Sri Lanka: whether there is a "Department of External Affairs" (pair 213). None was found. The External Resources Department is the usual borrower contact.
- Ethiopia: the 2013 split of EEPCo into EEP and EEU (pair 254). The split was confirmed.

No site blocked a lookup.

## Unsure pairs and what is missing

- Pair 120: Ministry of Water and Environment vs Ministry of Water, Energy and Minerals (Uganda, same ref). The water projects keep the water portfolio, but the lookup could not show that one is the direct successor of the other.
- Pair 135: "Planning & Development Department (P&D)" vs "Planning & Development Department, Sindh". The first gives no province, and its project title (Flood Emergency Reconstruction and Resilience Project) does not show Sindh (rule 3).
- Pair 213: External Resources Department vs "Department of External Affairs" (Sri Lanka, borrower). The second may be a garbled form of the first. Nothing in the records or the lookup confirms it.
- Pair 254: Ethiopian Electric Power Corporation vs Ethiopian Electric Power. EEPCo was split into EEP and EEU. Side A's projects cover both rural electrification (which went to EEU) and transmission (which went to EEP), so rule 5 does not decide the pair.

## Main judgement calls

- "ADB" (registry) was judged **different** from the African Development Bank and **same** as the Asian Development Bank. ADB is the usual short form of the Asian Development Bank, and AfDB is the African Development Bank's (rule 1, "clearly its short form").
- "African Development Bank / AFD Co-financing" vs AFD was judged **different** (medium). Rule 4 was read as treating the "/" as a list of two bodies.
- Economic Affairs Division vs Ministry of Economic Affairs (Pakistan) was judged **different** (medium) under rule 2 (division vs ministry), although in practice the ministry has only that division.
- Uzbekistan's Ministry of Investment and Foreign Trade vs Ministry of Investment, Industry and Trade was judged **same** (medium) under rule 5. It is the direct successor, and the projects are the same solar PPP tranches.
- Ethiopia's Ministry of Water, Irrigation and Energy vs Ministry of Water / Ministry of Water and Energy was judged **same** (medium) under rule 5. The water portfolio stayed with the successor, and the projects are water supply.
- Tanzania's Ministry of Finance vs Ministry of Finance and Planning was judged **same** (medium) under rule 5.
- Funding lines naming the instrument of one fund were judged **same** (medium): "Strategic Climate Fund Credit" vs "Grant", "IFC - Syndicated Loan-Private" vs IFC, and "IFC / World Bank Group" vs IFC. The instrument or group was read as a gloss on the body.
- Names with a "(formerly ...)" gloss were judged as the current body (rules 1 and 3).

## Independence statement

I opened only these files in the repository:

1. `docs/LABELLING_GUIDE.md`
2. `data/er/gold/candidates.jsonl`

I also wrote the two output files in `labels/`. I did not list, open or search anything else in the repository: not other files in `labels/`, `design.jsonl`, `pairs.jsonl`, `clusters.jsonl`, `src/`, `site/`, the README or git history. I did not use the `repeat` field while labelling. It was used only afterwards, to compute repeat agreement. The web lookups were about the organisations only, never about this project or its model output. Helper scripts ran from a scratch folder outside the repository.
