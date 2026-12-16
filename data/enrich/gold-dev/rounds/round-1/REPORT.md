Round 1 is labelled and the check passes. I wrote `<scratch>\enrich-dev-v2\round-1.jsonl` (65 lines, UTF-8 without BOM, LF). `<scratch>\enrich-dev-v2\check-round-1.py` ran clean. It confirms:
- 65 lines in the input's concept order;
- valid JSON with exactly the required keys;
- allowed labels, and every code is in dac-codes.txt;
- no grab-bag dac3 (430, 910, 930, 998).

I did no web searches and opened no other files. I also wrote the generator script at `<scratch>\gen\make1.py`, outside the folder.

**Counts**
- By label: dac5 42, dac3 12, none 11, unsure 0.
- By confidence: high 26, medium 32, low 7.

**Low-confidence items**
- wb-sector-YF (Public Administration - Industry, Trade and Services): `none`. Rule 5 applies, but X spans industry 32110, trade 33110 and services 25010.
- wb-theme-121 (External Finance): `dac5:15119`. The name is weak; I read it as debt and aid management.
- wb-theme-434 (Civil Registration and Identification): `dac5:15126`. It is a general public service and no code is exact.
- wb-theme-442 (Institutional strengthening and capacity building): `dac5:15110`. It could be cross-sector, and the sector isn't stated.
- wb-theme-636 (Adolescent Health): `none`. It spans general health 120 and reproductive health 130.
- wb-theme-672 (Food Security): `dac5:43071`. I chose it over 43072 and the policy-versus-programme split is a guess.
- wb-theme-721 (Rural Markets): `dac5:43040`. It could equally be an agriculture or trade concept.

**Rules still ambiguous**
1. **Rule 3 ("most of it")** has no threshold. This affected Health Facilities (dac3:120 versus 12230), Reproductive and Maternal Health (13020 versus none), Crops (dac3:311 versus a single code) and Disaster Risk Management (43060 versus none).
2. **Rule 5** doesn't say what to do when X is itself a multi-group sector, as in YF.
3. **Rule 2 and rule 8** leave the 430 codes without a way to choose between 43071 and 43072 for Food Security. The same gap affects the choice between 43040 and 43042, which share the name "Rural development", and between 43041 and 43031 for land themes.
4. **Rule 2 (cross-cutting objectives)** leaves Economic Policy, Macro-financial Policies and Institutional Strengthening unclear. I used 15142 for the first two and 15110 for the last, and a stricter reading would give `none` for all three.
5. **Rule 3** also doesn't say how to treat a concept whose parts fall in different categories of one group. I gave Financial Infrastructure, Financial Inclusion and Finance as a whole the category `dac3:240`, though they are not clearly confined to it.
