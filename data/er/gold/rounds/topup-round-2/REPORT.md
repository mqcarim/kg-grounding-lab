I labelled all 135 pairs and wrote them to <scratch>\topup-round-2.jsonl, with guide_version 2. The check script passed: 135 lines, every pair_id in input order, every label valid, UTF-8 with no BOM, LF line ends. The script is <scratch>\check_topup_round2.py.

**Counts**
- By label: same 46, different 89, unsure 0.
- By confidence: high 131, medium 4, low 0.

**Unsure pairs:** none. Four of my labels are less certain (all medium):
- **p-a7b823834551** ("Carbon Fund", Kenya vs Uganda): labelled same under rule 6, an international fund with the same name. "Carbon Fund" is a generic World Bank co-financier name and could stand for more than one hosted carbon fund.
- **p-640e6fd4066f** (Sri Lanka, "Ministry of Transport and Highways" vs "Ministry of Transport, Highways, Ports and Civil Aviation"): labelled same under rule 5. The later ministry is the renamed successor, it kept highways, and both sides' projects are roads.
- **p-3f4735fa6c6b** (Sri Lanka, "Ministry of Transport, Highways, Ports and Civil Aviation" vs "Ministry of Transport Services Management"): labelled different under rule 5. The link is several renames back, not a direct succession. Side A's road projects belong to the highways portfolio, which came from a separately named Ministry of Highways. Side B's projects are rail.
- **p-3e9f2860525b** ("Global Environment - Associated IBRD Fund" vs "... IDA Fund"): labelled same under rules 7 and 8. Both are the Global Environment Facility (GEF) fund paired with World Bank lending, and IBRD and IDA count as one. This is an inference, not a rule that says so outright.

**Lookups** (web search only, none blocked)
- **p-82f01d51a8d8:** Alatau Zharyk Company is a subsidiary of Samruk-Energy, so the pair is different under rule 2 (https://samruk-energy.kz/en/company/group-of-companies/ao-alatau-zharyk-kompaniyasy).
- **p-3da4774b765a:** the AfDB Borana programme, Phase II, is executed by Ethiopia's Ministry of Water and Energy. "Ministry of Water" is therefore its short form, and the two sides also share the ref ET-COA-221: same, high (https://ewsdata.rightsindevelopment.org/projects/AFDB-P-ET-E00-015).
- **p-640e6fd4066f:** the 2024 name is Ministry of Transport, Highways, Ports and Civil Aviation, under the Ministry of Transport and Highways article (https://en.wikipedia.org/wiki/Ministry_of_Transport_and_Highways). The search did not confirm the exact date of the rename.

**Files opened:** only <repo>\docs\LABELLING_GUIDE.md and <scratch>\candidates-topup.jsonl. I wrote only the output file and the check script.

**Guide rules I found ambiguous**
- **Rule 5** with a chain of renames: "Same, if one name is the direct successor ... Different, if the portfolio the projects concern went to, or came from, a separately named ministry". It doesn't say what to do when the two sides' projects concern different portfolios, or when the link is several renames back (p-3f4735fa6c6b).
- **Rule 4** with separators other than commas: "A comma between two named bodies lists them". It doesn't cover "/" ("International Finance Corporation (IFC) / World Bank Group") or a leading government part ("Government of Uganda, Ministry of Finance, ..."). The rule says a government part "qualifies the body before it", but here nothing comes before it. I treated both as naming one body, using rule 3: IFC in the first case and the ministry in the second.
- **Rules 7 and 8** with fund lines tied to a lending arm (the GEF "Associated IBRD/IDA Fund" pair above): neither rule says whether such lines are one fund or two.
- **Rule 3** with a hyphen joining a division and its ministry: "Power Div-Min of Power, Energy & Mineral Resources". I read it as naming the Power Division, the most specific body, so the pair with the ministry is different under rule 2.
