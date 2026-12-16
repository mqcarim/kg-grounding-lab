round-1.jsonl is written and the check passes. I did no web lookups, so no note says "looked up". I opened only the three files in the labelling folder.

**Files**
- Output: <scratch>\enrich-test\round-1.jsonl
- Scripts: make-round-1.py and check-round-1.py in <scratch>\enrich-test-work-1\

**Check result** (check-round-1.py, run with `python -I`)
- 158 lines, UTF-8 with no BOM, LF endings, valid JSON.
- Concept order matches the input.
- Keys are exactly concept, label, confidence, note, labeller, guide_version.
- Every dac5 and dac3 code is in dac-codes.txt, and no dac3 is a grab-bag category.

**Counts**
- By label: dac5 100, dac3 35, none 23, unsure 0.
- By confidence: high 46, medium 77, low 35.

**Low-confidence items (35)**
- Sectors:
  - wb-sector-BZ: dac3:151
  - wb-sector-LC: dac5:32262
  - wb-sector-LP: none
  - wb-sector-YA: dac5:31120
  - wb-sector-YS: none
- Themes:
  - wb-theme-13: none
  - wb-theme-132: none
  - wb-theme-134: none
  - wb-theme-136: dac5:15142
  - wb-theme-142: dac5:33120
  - wb-theme-213: dac5:32182
  - wb-theme-222: dac5:16070
  - wb-theme-24: dac5:25030
  - wb-theme-242: none
  - wb-theme-312: dac5:24010
  - wb-theme-321: dac3:240
  - wb-theme-33: dac3:240
  - wb-theme-331: dac5:43060
  - wb-theme-334: dac5:24030
  - wb-theme-423: dac5:15130
  - wb-theme-435: dac5:15111
  - wb-theme-44: dac5:16062
  - wb-theme-632: dac3:120
  - wb-theme-653: dac3:110
  - wb-theme-659: dac3:110
  - wb-theme-662: dac3:160
  - wb-theme-712: dac5:43030
  - wb-theme-722: dac5:43040
  - wb-theme-726: none
  - wb-theme-821: dac5:41010
  - wb-theme-822: dac5:41010
  - wb-theme-823: dac5:41010
  - wb-theme-83: dac3:410
  - wb-theme-835: dac3:410
  - wb-theme-836: dac3:410

**Ambiguous rules**
- **Rule 3, "most of it":** it gives no threshold. This decided items like Oil and Gas (upstream code 32262 against gas power in 230), Disease Control (12250, though it has a non-communicable diseases child) and Social Insurance and Pensions (16010 against 16012 to 16014).
- **"Narrowest that holds the whole concept" (§2):** it clashes with rule 3. Solar spans 23230, 23231 and 23232, so I gave dac3:232. Water Supply and Sanitation each span the large and basic codes, so I gave dac3:140, even though that category also holds the other water codes.
- **Rule 5 when X spans groups:** "Public Administration - Energy and Extractives" and "- Agriculture, Fishing & Forestry" have no single policy code. I gave none for the first and dac3:310 for the second. The guide only says "where DAC has one".
- **Rule 4 for "Other ...":** the leftover content is unknown. I used the category or group for Other Education (dac3:110), Other Public Administration (dac3:151) and Other Water Supply, Sanitation and Waste (dac3:140). I used none for Other Industry, Trade and Services.
- **Pollution themes:** air quality, water pollution and soil pollution have no DAC pollution code. I used 41010 at low confidence rather than none. The guide does not say whether "no good code" should go to a general policy code or to none.
- **Disaster themes:** it is unclear whether Disaster Risk Finance maps to 43060 or to a finance code. Disaster Response and Recovery spans categories 720 and 730, so I gave none.
