Round 1 is written and passes the check. The output is <scratch>\enrich-dev\round-1.jsonl. I did not do any web lookups.

The check script is <scratch>\enrich-dev\check-round-1.py. It confirms 65 lines, UTF-8 with no BOM, LF endings, valid JSON, the same concept order as items-dev.jsonl, exactly the six required keys, and allowed labels. It also confirms every dac code appears in dac-codes.txt. The helper that wrote the file, make-round-1.py, is in the same folder.

**Counts by label**
- dac5: 37
- dac3: 14
- none: 14
- unsure: 0

**Counts by confidence**
- high: 22
- medium: 35
- low: 8

**Low-confidence items**
- wb-theme-12, Macro-financial policies: `none`. It spans macroeconomic policy (15142), monetary (240) and external finance.
- wb-theme-121, External Finance: `dac5:15119`. Weak fit.
- wb-theme-223, Youth Employment: `dac5:16020`. See the first ambiguity below.
- wb-theme-241, Entrepreneurship: `dac5:25030`. 32130 (SME development) also partly fits.
- wb-theme-434, Civil Registration and Identification: `dac5:15126`. There is no exact code. 13096 (population statistics and data) is the alternative.
- wb-theme-636, Adolescent Health: `none`. It spans reproductive health (130) and health (120), which are different categories.
- wb-theme-721, Rural Markets: `none`.
- wb-theme-723, Rural Infrastructure and service delivery: `dac5:43042`. See the second ambiguity below.

**Guide rules I found ambiguous**
1. **Jobs.** Section 2 lists "jobs" as a cross-cutting `none` case "unless DAC has a purpose code for that very activity". DAC does have 16020 (Employment creation), so it is unclear whether Youth Employment is `none` or 16020. I chose 16020.
2. **Rural development.** The guide says "Rural Development" is `none` because it spans groups, but DAC has 43040 and 43042 (Rural development). For the rural-infrastructure theme I chose 43042, while Rural Markets stayed `none`. A clearer rule is needed.
3. **Rule 5 across categories.** Rule 5 says to give the category when two codes each cover part. It does not say what to do when the codes sit in different categories (Nutrition and Food Security, Migration and Remittances, Macro-financial policies). I used `none` for these.
4. **Category 430.** Category 430 ("Other Multisector") mixes unrelated codes. It is unclear whether it counts as a valid dac3 cover for food security. I used 43071 for Food Security instead.
5. **Policy versus delivery for "Public Administration - X".** Rule 3 doesn't settle this case. I used the policy code for the sector (16011 for social protection, 24010 for the financial sector), which differs slightly from the guide's own example that Social Protection is 16010.
6. **Broad governance.** It is unclear whether Transparency, Accountability and Good Governance should be 15110 or dac3:151. I chose 15110.
7. **Rule 2 residuals that span groups.** For "Other Energy and Extractives" I chose `none` because it spans groups 230 and 320.
