I labelled all 65 items under guide version 2 and wrote them to round-2.jsonl. The checker I wrote and ran prints PASS: 65 lines, the input's concept order, valid JSON, exactly the six keys, only allowed labels, every code found in dac-codes.txt, no grab-bag dac3 (430, 910, 930, 998), UTF-8 with no BOM, and LF line endings.

I opened only the three files in the folder. The only outside source was the IATI sector codelist page (iatistandard.org), which I read for code descriptions, and the notes say "looked up" wherever I used it. I wrote the script that generates the file in a separate folder, `enrich-dev-v2-work`, so the labelling folder holds just the inputs, my output and the checker.

**Counts by label**
| Label | Items |
|---|---|
| dac5 | 39 |
| dac3 | 14 |
| none | 12 |
| unsure | 0 |

**Counts by confidence**
| Confidence | Items |
|---|---|
| high | 25 |
| medium | 28 |
| low | 12 |

**Low-confidence items (12)**
- wb-theme-10 Economic Policy = dac3:151. Macroeconomic policy (15142) and public finance/tax (15111/15155) are both large parts; monetary policy (24020) and green growth are small parts outside 151.
- wb-theme-121 External Finance = dac5:15142. The other choice was 15119.
- wb-theme-122 Monetary and Credit Policies = dac5:15142. The other choice was 24020, but that code covers central banks only.
- wb-theme-241 Entrepreneurship = dac5:25030. The other choice was 32130.
- wb-theme-333 Infrastructure Finance = none. 25010 covers only the public-private partnership part.
- wb-theme-434 Civil Registration and Identification = none. Vital registration is in 13096 (category 130) and ID systems in 15110 (group 150), with no common group.
- wb-theme-442 Institutional strengthening and capacity building = dac5:15110, because its broader theme is Public Sector Management (rule 7).
- wb-theme-636 Adolescent Health = none. It spans 120 and 130.
- wb-theme-721 Rural Markets = dac5:31191 (agricultural marketing).
- wb-theme-723 Rural Infrastructure and service delivery = dac5:43040. The other choice was none.
- wb-theme-727 Land Policy and Tenure = dac5:43041. The other choice was 31164.
- wb-theme-75 Disaster Risk Management = dac5:43060. Response and recovery (720/730) is left out, which I judged a smaller part.

**Rules still ambiguous**
1. **Rule 3, how much is "most".** For broad parent themes it is unclear when the left-out part counts as small. This decided Economic Policy, Disaster Risk Management, Teachers (11130 or dac3:111) and Health (dac3:120, even though reproductive health is in 130).
2. **Rule 3 when the parts span a grab-bag category.** If the next level up is a grab-bag (430), or the parts sit in categories with no common group, the only answer left is none. This decided Nutrition and Food Security and Land Administration, which has urban (43031) and rural (43041) land codes. For land I used the broader theme (rule 7) to pick the rural code instead.
3. **Parent or child code within 430.** Rule 2's example uses the parent 43040 for Rural Development, but the guide doesn't say when to use a child code. I used 43032 for urban infrastructure and municipal finance, 43041 for land, and the parent 43040 for rural infrastructure.
4. **Themes that tag sector projects by place.** For Urban/Rural Infrastructure and service delivery, rule 9 (use the World Bank's meaning) doesn't settle whether the concept is "integrated development" (a 430 code) or a multi-sector span (none).
5. **Macro-financial subthemes.** For external finance and monetary policy, the guide doesn't say whether to prefer 15142 or the finance-sector codes (24020, 15119).
6. **Rule 5 when DAC has no single policy code for sector X.** "Public Administration - Industry, Trade and Services" has three policy codes in different groups, so I gave none. The guide doesn't state that fallback explicitly.

Files are in <scratch>\:
- enrich-dev-v2\round-2.jsonl
- enrich-dev-v2\check-round-2.py
- enrich-dev-v2-work\write_round2.py
