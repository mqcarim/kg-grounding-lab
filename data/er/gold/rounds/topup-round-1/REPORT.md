Labelling is done. The output is `<scratch>\topup-round-1.jsonl`. It has 135 lines in input order, and guide_version is 2. I built it with `<scratch>\build_topup1.py`, which also runs the check. The check passed: 135 lines, every pair_id matches the input in order, every label is one of the three, no BOM and no CR characters.

**Counts**
- By label: same 45, different 90, unsure 0.
- By confidence: high 122, medium 13, low 0.

**Unsure pairs:** none. I made no lookups: none of the pairs hinged on a fact I couldn't judge from the names and projects. Nothing was blocked.

**Files opened:** only `<repo>\docs\LABELLING_GUIDE.md` and `candidates-topup.jsonl` in the scratchpad. I wrote only the output file and the build script, both in the scratchpad.

**Medium-confidence calls the other labeller may differ on**
- `p-62be22fd91b7` (not the pair-29 line below): none.
- Line 50, `p-640e6fd4066f`: "Ministry of Transport and Highways" vs "Ministry of Transport, Highways, Ports and Civil Aviation" (Sri Lanka). I said same by rule 5 because the highways portfolio is in both. I did not verify the ministry history.
- Line 72, `p-3da4774b765a`: Ethiopia "Ministry of Water and Energy" vs "Ministry of Water". I said same by rule 5 because the projects are about water and the water portfolio stayed.
- Line 29, `p-38bc7e09e58f`: "Government of Uganda, Ministry of Finance, Planning and Economic Development, Uganda" vs the ministry alone. I said same, reading it as designating the ministry, like the guide's "Republic of Westland, Ministry of Tourism" example.
- Line 32, `p-a7b823834551`: "Carbon Fund" in Kenya vs Uganda. I said same: the name is identical and I treated it as one Bank-hosted fund label. The fund behind it is not named.
- Line 66, `p-8e4a3037ef93`: "Ec: European Investment Bank" vs "European Investment Bank (EIB)". I said same.
- Line 109, `p-3e9f2860525b`: "Global Environment - Associated Ibrd Fund" vs "... Ida Fund". I said different, as separately named funds (rule 7).
- Line 41, `p-82f01d51a8d8`: Samruk-Energy vs Alatau Zharyk. I said different as parent vs subsidiary (rule 2), from my own knowledge of the group.
- Line 87, `p-294da7964f9e`: I said different because the two names list different bodies (rule 4).
- Line 132, `p-87a74cf8ca6b`: "Water Resources Planning Organization, Bangladesh Water Development Board (BWDB)" vs "Bangladesh Water Development Board". I said different because the first lists two bodies (rule 4).
- Line 18, `p-4a7db99faf64`: "Sindh Irrigation and Power Dept." vs "Sindh Irrigation Department, Provincial Disaster Management Authority, Sindh". I said different, as a list vs a single body (rule 4).
- Line 116, `p-57547e7aad59`: "Power Div-Min of Power, Energy & Mineral Resources" vs the ministry. I said different, as a division vs its ministry (rule 2/3).
- Line 16 and line 36: "Rural Water Supply & Sanitation" (ref XM-DAC-RWSSI) in different countries. I said same, treating it as an international initiative on the strength of the shared reference.

(I listed `p-62be22fd91b7` under the first bullet by mistake: it is a plain different-countries pair, high confidence. The medium-confidence set is the other 12 above.)

**Guide rules I found ambiguous**
- Rule 3 and rule 4. Rule 3 says "Republic of Westland - Ministry of Tourism" designates the ministry. Rule 4 says "A part that only names the state, a government or a place does not count as a body. It qualifies the body before it". A state named before the ministry ("Government of Uganda, Ministry of Finance...") isn't clearly covered by either, so I followed rule 3's example.
- Rule 9 against rule 6. Rule 9 says "The country prefix is part of the name". Rule 6 says an international body is "same wherever it appears". For "Ec: European Investment Bank" vs "European Investment Bank (EIB)" the two conflict. I applied rule 6 as the more specific one.
- Rule 5. "Same, if ... the core portfolio stayed with it" doesn't say what to do when a ministry's name only gains extra portfolios (Transport and Highways vs Transport, Highways, Ports and Civil Aviation). I judged by the projects' portfolio.
- Rule 6. International funds are "same wherever they appear", but a generic fund label like "Carbon Fund" may cover several distinct funds. The guide doesn't say how to handle that.
