I labelled all 65 items in <scratch>\enrich-dev\round-2.jsonl. The check script <scratch>\enrich-dev\check-round-2.py passes: 65 lines, UTF-8 without a BOM, LF line endings, valid JSON, exactly the required keys, the same concept order as items-dev.jsonl, allowed labels and confidences, and every dac code found in dac-codes.txt.

I opened only the guide, items-dev.jsonl and dac-codes.txt. For the code descriptions I fetched the public IATI sector codelist page (iatistandard.org), and each note that relied on it says "looked up". I hit no blocks or workarounds. I wrote a one-off generator script in the folder to produce the file, then deleted it.

**Counts by label:** 32 dac5, 16 dac3, 17 none, 0 unsure.

**Counts by confidence:** 20 high, 37 medium, 8 low.

**The 8 low-confidence items:**
- wb-sector-LZ "Other Energy and Extractives" = none. Rule 2: what is left could cover both energy (230) and mining (322), so it spans groups.
- wb-theme-12 "Macro-financial policies" = dac5:15142.
- wb-theme-121 "External Finance" = dac5:15142 (15119 Debt and aid management is a close alternative).
- wb-theme-122 "Monetary and Credit Policies" = dac3:240 (24020 Monetary institutions plus 24010 Financial policy; 15142 is close).
- wb-theme-241 "Entrepreneurship" = dac5:25030 (32130 SME development overlaps).
- wb-theme-434 "Civil Registration and Identification" = none. Vital registration is under 13096, but ID systems belong in 151.
- wb-theme-636 "Adolescent Health" = none. It spans 122 and 130, which no group holds together.
- wb-theme-721 "Rural Markets" = none. Its meaning is unclear, so I spread it over agricultural marketing (31191), rural roads and non-farm activity.

**Guide rules I found ambiguous:**
1. **Rule 5 against near-complete single codes.** Taken literally, "two codes each cover part" pushes many items up to a category. Examples: "Health Facilities and Construction" (12230 plus 12191, so dac3:120) and "Teachers" (11130 plus 11110, so dac3:111). It is unclear how small a second code's share must be before it counts as one of the "small differences in scope" that allow a dac5. I used dac5 when one code's description clearly held most of the concept: Sewerage = 14022, Food Security = 43071, Workforce Development/Skills = 11330, Rural Water and Sanitation = 14030.
2. **The rule 4 example "dac5:15111 or near".** It is unclear whether 15142 (Macroeconomic policy) counts as "near". The 15142 description itself sends fiscal policy to 15111, so I used 15111 for Fiscal sustainability. 15142 is my label for Macro-financial policies and External Finance.
3. **Categories that sit in no group.** 130 (reproductive health) and 140 (water) sit outside group 120. 240, 250 and 430 also have no parent group. So health concepts that touch reproductive health cannot roll up to 120, and they become none (for example Adolescent Health).
4. **Category 430 Other Multisector.** It is a grab-bag, so "the narrowest category that holds both" can land on a category that means very little. I avoided relying on it.
5. **Rule 4 against the DAC code's own scope for urban themes.** Municipal Finance could be 43032 (its description lists "municipal finance" and it matches the Urban Development parent) or 15128 (Local government finance). I chose 43032.
6. **Codes listed as dac5 with 7 digits.** dac-codes.txt lists codes such as 1513010 under dac5. The guide says "5-digit". I did not use any of them.
