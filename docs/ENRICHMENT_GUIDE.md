# Labelling guide: World Bank sectors and themes to DAC purpose codes

Guide version 2. For whoever labels the gold set of the semantic enrichment (decision D-014). Version 1 was
used only on the development split; both of its raters' questions are settled here (§5), before any test item
was labelled.

## 1. The task

The World Bank classifies its projects by its own **sectors** (such as "Transmission and Distribution") and
**themes** (such as "Climate change: Adaptation"). The other banks in this lab use the **OECD DAC purpose
codes** (such as 23630 "Electric power transmission and distribution (centralised grids)"). For each World Bank
concept you are shown, say which DAC code covers it, if any. The links you give are the answer key against
which an automatic matcher is measured. You do not see the matcher's answers; do not look for them
(`data/enrich/predictions.jsonl`).

Each item shows the concept's name, the broader themes it sits under (for a theme), how many projects use it,
and up to three project titles, as context. The DAC list (`dac-codes.txt`) gives every active 5-digit code by
its name, under its category, and every category under its group where it has one.

## 2. The answer

Give exactly one of:

- **`dac5:<code>`**, a 5-digit purpose code, when one code covers the concept (rule 3).
  "Primary Education" is `dac5:11220` (Primary education).
- **`dac3:<code>`**, a 3-digit category or group, when no single code covers the concept but one category
  holds all of it, or one group (such as 230 Energy or 120 Health) holds all of it. Take the narrowest that
  holds the whole concept: "Health" as a whole is `dac3:120`, not `dac3:121`.
- **`none`**, when no single code, category or group covers it. Typical cases:
  - a cross-cutting objective or population that DAC has no purpose code for: gender, social inclusion,
    climate change as a whole, fragility, private sector development as a whole;
  - a concept whose parts lie in different groups, or in categories that sit in no common group: "Human
    Development and Gender" spans education, health and more; a health concept that also covers reproductive
    health spans 120 and 130, which no group holds together.
- **`unsure`**, only when you cannot tell what the concept covers from its name, its broader themes and its
  projects.

## 3. Rules

1. **Cover, not mention.** The code must cover what the concept is about, not just share a word with it.
   "Public Administration" (a theme on how the state is run) is `dac5:15110` (Public sector policy and
   administrative management); "Social Protection" is `dac5:16010` (Social protection).
2. **DAC has a code for more than it seems.** Where DAC has a purpose code for the very activity, use it, even
   for a theme that sounds cross-cutting: "Jobs" and "Youth Employment" are `dac5:16020` (Employment
   creation); "Rural Development" is `dac5:43040` (Rural development); "Gender-based violence" is
   `dac5:15180`.
3. **One code covers a concept when it covers most of it**: the code's activity is the concept's core, and
   whatever the code leaves out is a small part of what projects under the concept do. When two or more codes
   each cover a large part, go up a level (§2): their category, else their group, else `none`.
4. **"Other ..." sectors** ("Other Transportation", "Other Energy and Extractives") are residuals: map them to
   the category or group that holds what is left of that sector, or `none` if what is left spans groups.
5. **"Public Administration - X" sectors** are the public administration of sector X: map them to X's
   "policy and administrative management" code where DAC has one ("Public Administration - Financial Sector"
   is `dac5:24010`; "Public Administration - Social Protection" is `dac5:16011`).
6. **Policy versus delivery.** DAC separates policy and administration codes (23110 Energy policy) from
   delivery codes (23630 distribution). A World Bank concept that names the delivery ("Transmission and
   Distribution") takes the delivery code; one that names the sector as a whole takes the category or group.
7. **A theme's broader themes set its meaning.** "Fiscal Policy: Fiscal sustainability" is about public
   finance, `dac5:15111` (Public finance management); it is not about the environment.
8. **No grab-bag categories.** 430 (Other multisector), 910, 930 and 998 hold unrelated codes: never give
   them as a `dac3` cover. Their 5-digit codes are fine where one fits.
9. **Use the World Bank's meaning, not the projects'.** The project titles are context for an unclear name;
   do not label by what one project does.
10. **Confidence**: high, medium or low. **Note**: a short reason naming the rule ("rule 6: delivery").

You may look a concept or a code up (a quick web search; the IATI Sector code list gives each code's
description). Write "looked up: <what you found>" in the note. Do not look up this lab's matcher or its
results.

## 4. The output

One JSON line per item, in the order given:

```json
{"concept": "wb-sector-TD", "label": "dac5:23630", "confidence": "high", "note": "rule 6: delivery",
 "labeller": "<model id>", "guide_version": 2}
```

## 5. What changed from version 1

The two development rounds asked about: codes for jobs and rural development (rule 2; version 1's example
wrongly called rural development a concept that spans groups); how much of a concept one code must cover
(rule 3); categories in no group (§2, `none`); the "Public Administration - X" sectors (rule 5); grab-bag
categories (rule 8); the fiscal example (rule 7); and 7-digit codes, which are no longer in the list.

## 6. The owner's spot-check

Added after both labelling rounds were done; it changes no rule above.

The graph gets one link per concept from the two rounds (decision D-014): the label both rounds gave;
else the DAC category, or group, that both rounds' labels fall in, as a broad match; else no link. A
seeded random 30 of the written links are drawn to `data/enrich/spot-check/sample.jsonl` by
`kglab enrich --evaluate` once every concept is labelled.

1. Open `tools/labelling/spot-check.html` in a browser (double-click it). It works offline and cannot send
   anything anywhere. Open the sample file.
2. For each link, answer the question the page asks:
   - a **close match** (`dac5`) is **correct** if the DAC code means what the World Bank concept means, for
     most of the projects that use it;
   - a **broad match** (`dac3`) is **correct** if the concept falls inside the DAC category or group: most of
     its projects are about one of the codes listed under it.

   Mark it **wrong** if a reader of the graph would be misled by it: the code means something else, or the
   concept mostly falls outside it. A link that is right but could have been narrower is correct. Mark it
   **unsure** when you cannot tell; say why in the note. Rules 2 to 9 above say how DAC words its codes.
3. Export (E) and save the file as `data/enrich/spot-check/checks.jsonl`, then run `kglab enrich --evaluate`.
   It reports the share of the judged links that are correct, with a 95% interval, and refuses verdicts for
   a link that has since changed.
