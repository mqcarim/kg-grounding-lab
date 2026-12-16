I labelled all 158 items in input order and wrote round-2.jsonl. check-round-2.py passes every check you listed: 158 lines, input concept order, valid JSON, exactly the six keys, allowed labels, every code in dac-codes.txt, and no grab-bag dac3. It also confirmed UTF-8 with no BOM, LF-only line endings, and labeller "claude-opus-5-5" with guide_version 2 on every line. I only opened the three files you named and the IATI Sector code list page (iatistandard.org, a single page, not blocked). Notes say "looked up: IATI sector list" where it decided the label.

**Counts**
- **By label:** dac5 90, dac3 32, none 36, unsure 0.
- **By confidence:** high 58, medium 79, low 21.

**Low-confidence items (21)**
- **none (14):**
  - wb-sector-YS Services
  - wb-theme-132 Structural Transformation and Economic Diversification
  - wb-theme-142 Trade Logistics
  - wb-theme-213 Innovation and Technology Policy
  - wb-theme-242 Global value chains
  - wb-theme-334 Housing Finance
  - wb-theme-423 Personal and Property Rights
  - wb-theme-653 Science and Technology
  - wb-theme-726 Geospatial Services
  - wb-theme-822 Water Pollution
  - wb-theme-823 Soil Pollution
  - wb-theme-836 Coastal Zone Management
  - wb-theme-837 Watershed Management
- **dac5 (8):**
  - wb-theme-222 Job Quality: 16070
  - wb-theme-24 Enterprise Development: 32130
  - wb-theme-312 Financial Sector Integrity: 24010 (the IATI text for 24010 does not mention anti-money laundering)
  - wb-theme-422 Legal Institutions for a Market Economy: 15130 (25010 also fits)
  - wb-theme-532 Post-conflict reconstruction: 73010
  - wb-theme-652 Education Financing: 11110
  - wb-theme-712 Services and Housing for the Poor: 43030 (16040 also fits)
  - wb-theme-753 Disaster Preparedness: 74020 (43060 also covers early warning)

**Rules I found ambiguous**
1. **Rule 3, "most of it".** This is the boundary behind most of the medium and low calls: one code versus going up a level. Examples:
   - **Energy Transmission and Distribution (LT):** dac5:23630 by following the guide's TD example, rather than dac3:236.
   - **MSME Finance:** dac3:240 rather than 24030.
   - **Public Administration - Agriculture, Fishing & Forestry and Public Administration - Energy and Extractives:** 31110 and 23110 rather than group 310 or none.
2. **The §2 example about reproductive health.** It conflicts with rule 3's "a small left-out part is fine". I applied the example and gave none to Disease Control (it includes HIV/AIDS, 13040) and Health Systems and Policies (it includes reproductive and maternal health). The second rests on my memory of the World Bank theme tree, not on anything in the item file.
3. **Rule 6 for single-sector production sectors.** Fisheries, Forestry and Livestock each have their own public-administration sector at the Bank. I treated what is left as delivery (31320, 31220, 31163) rather than the whole category.
4. **Tourism.** Category 332 has only 33210, which is a policy code with no description. Rule 2 or 3 would allow dac5:33210, while rule 6 points to the category. I chose dac3:332.
5. **Duplicate or overlapping codes in the list.** Several pairs could each be argued:
   - 16061 and 16066 (I chose 16061 for Cultural Heritage);
   - 22010 and 22011, 21010 and 21011, 23110 and 23111 (I used the "policy and administrative management" code);
   - 15112 and 15185 (Sub-National Government 15112; Municipal Institution Building 15185).
6. **The 25010 description.** The IATI text explicitly includes PPPs, property rights and competition policy. Under rule 2, I labelled Public Private Partnerships 25010 rather than none.

Files are in <scratch>:
- enrich-test\round-2.jsonl
- enrich-test-work-2\check-round-2.py
- enrich-test-work-2\write-round-2.py (holds the labels and writes the output)
