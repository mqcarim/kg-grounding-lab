I labelled all 255 pairs under guide version 2 and wrote both files. A check script confirmed the labels file is correct: 255 lines, every `pair_id` matches `candidates.jsonl` in order, every label is same, different or unsure, and the file is UTF-8 with no BOM and LF line ends.

Files:
- <repo>\labels\ai-labels-round2.jsonl
- <repo>\labels\ai-labels-round2-README.md

**Counts**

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

**Repeat agreement:** 30 of 30 repeated pairs got the same label both times. I worked this out only after the labels file was written, matching each repeat to its swapped earlier pair, and changed nothing afterwards.

**Lookups (5 pairs):** none were blocked.
- **Pair 120:** Uganda's water ministry line.
- **Pair 171:** the carbon fund behind Rwanda's CFL project. It was the Community Development Carbon Fund, so the pair is different.
- **Pair 184:** whether Rwanda had a separate road infrastructure ministry. None was found, so it is the Ministry of Infrastructure: same.
- **Pair 213:** whether Sri Lanka has a "Department of External Affairs". None was found.
- **Pair 254:** Ethiopia's 2013 power utility split. It was confirmed.

**Unsure pairs**
- **Pair 120:** Ministry of Water and Environment vs Ministry of Water, Energy and Minerals (Uganda, same reference). I could not confirm that one is the direct successor of the other.
- **Pair 135:** a Planning & Development Department with no province vs P&D Sindh. The project title does not show Sindh, so rule 3 says unsure.
- **Pair 213:** External Resources Department vs "Department of External Affairs" (Sri Lanka). The second may be a garbled form of the first, but nothing confirms it.
- **Pair 254:** Ethiopian Electric Power Corporation vs Ethiopian Electric Power. The corporation was split into two companies, and side A's projects cover both rural electrification (which went to the distribution company) and transmission (which stayed with Ethiopian Electric Power).

**Main judgement calls** (all in the README)
- "ADB" from the registry: different from the African Development Bank, same as the Asian Development Bank.
- "African Development Bank / AFD Co-financing" vs AFD: different, treating it as a list of two bodies.
- Pakistan's Economic Affairs Division vs Ministry of Economic Affairs: different under rule 2.
- Renamed ministries judged same under rule 5: Uzbekistan's investment ministry, Ethiopia's water ministry, Tanzania's finance ministry.
- Credit vs grant lines of one fund, and IFC lines with extra wording: same.

**Rules I found ambiguous**
- **Rule 1:** "A short form alone is the same organisation if it is clearly its short form." It does not say what to do when a short form fits two organisations (ADB was long used for the African Development Bank too), or what weight the registry's own short forms carry. It is unclear whether that case is "different" or "unsure".
- **Rule 4:** "A comma between two named bodies lists them, even when one is part of the other." It is silent on "/" (as in "African Development Bank / AFD Co-financing" and "IFC / World Bank Group"). It is also silent on whether a funding instrument or a parent group after the name is a gloss or a second body. I read "/ World Bank Group" as a gloss but "AfDB / AFD" as a list.
- **Rule 2 vs rule 5:** "A ministry and a department, directorate, division ... inside it are different." Pakistan's ministries are made up of divisions, and the Ministry of Economic Affairs has only the Economic Affairs Division. Rule 2 says different, but they may be one body under two names.
- **Rule 5:** "Same, if one name is the direct successor..." and "Unsure, only when the projects do not show which portfolio matters." It does not cover a utility split where one side's projects fall on both sides of the split (pair 254). It also does not cover a successor reached through several renamings rather than one direct step (pair 120).

**Independence:** I opened only `docs/LABELLING_GUIDE.md` and `data/er/gold/candidates.jsonl`, and wrote only the two output files. I did not open any other repository file, list a folder or search the repository. I did not use the `repeat` field while labelling. Helper scripts ran from the session scratch folder outside the repository. Nothing was committed or pushed.
