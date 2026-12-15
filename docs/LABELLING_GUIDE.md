# Labelling guide: are these two names the same organisation?

Guide version 2. For whoever labels the organisation entity-resolution gold set (decisions D-007 and D-010).
It was written for the owner; the gold set was in the end labelled by two AI models that followed it as
written, each blind to the other and to every score (D-012). **Read it once in full before the first pair**, and keep it open while labelling.

## 1. What you are doing, and why

The graph holds 953 distinct organisation names (2,080 mentions), as the five publishers wrote them:
borrowers, implementing agencies and co-financiers. The same organisation is often written in several ways,
and different organisations often look alike. A model proposes which names belong together. Your labels are the
ground truth it is measured against. They are not used to train it.

You will see **255 pairs**. 30 of them are pairs you have already seen, shown again later with the sides swapped,
to measure how consistent the labels are. They are mixed in, at least 100 pairs after the first showing, and
the tool does not say which they are. At about 40 seconds a pair, allow **2.5 to 3 hours**, in as many
sittings as you like.

The pairs were drawn at random from every level of the model's confidence, and from pairs the model never
scored. **The tool does not show the model's score. Do not look at the model's output (`data/er/pairs.jsonl`,
`clusters.jsonl`, `gold/design.jsonl`) before you finish.** Otherwise the labels would measure agreement with
the model, not the truth.

## 2. The question

> **Do records A and B name the same organisation?**

An *organisation* here is one body with its own identity: a ministry, an agency, a company, a fund, a
development bank, a state. Answer:

- **Same**: both names designate that one body;
- **Different**: they designate two bodies, however closely related;
- **Unsure**: the rules below and what the tool shows do not decide it. Add a note saying why.

Judge the organisation **as it was when the projects ran** (the tool lists up to three project titles for each
side). The publisher, country and role are context, not proof: the same organisation can be named by two
publishers, in two roles.

Some records come from the **Lab registry**: the lab's own list of the institutions it knows, with their usual
names and short forms. A registry record shows "any country", because an institution is not tied to one
country. Judge it like any other name.

## 3. Rules

The examples are invented, so that none of them is a pair you will label. Where two rules seem to conflict, the
more specific one wins.

1. **Spelling, case, punctuation, legal forms and short forms do not matter.**
   "Lakeland Power Distribution Company Ltd (LPDC)" and "LAKELAND POWER DISTRIBUTION CO. LIMITED": **same**.
   A short form alone is the same organisation if it is clearly its short form ("LPDC" beside the full name).
   A gloss or a repeat inside one name changes nothing: "Coastal Roads Board, Coastal Roads Board (CRB)" is one
   board.

2. **A body and a part of it are different.** A ministry and a department, directorate, division or project
   unit inside it are **different**: "Ministry of Fisheries" and "Fisheries Research Unit (under the Ministry of
   Fisheries)". A company and its subsidiary are **different**. A project company and its sponsor are
   **different**.

3. **A name designates the most specific body it names.**
   - "Republic of Westland - Ministry of Tourism" and "Republic of Westland, Ministry of Tourism" both designate
     the **ministry**. With "Republic of Westland" each is **different** (a ministry and the state).
   - "Republic of Westland", "Government of Westland" and "Westland" all designate the **state**: **same**.
   - "Republic of Westland, represented by its Ministry of Finance" designates the party named first, the
     **state**: the ministry only acts for it.
   - A department named without its province ("Forestry Department") is the same as a provincial one
     ("Forestry Department, Government of Northshire") only if the projects show that province; otherwise
     answer **unsure**.

4. **A name that lists several bodies.** World Bank records often list every implementing agency in one string,
   separated by commas or semicolons, such as "Coastal Roads Board (CRB), Ministry of Tourism, Harbour Authority".
   - Such a name is the same as another **only if the other lists exactly the same bodies**. Against any single
     body, even one it lists, it is **different**.
   - A comma between two named bodies lists them, even when one is part of the other: "Planning Division,
     Ministry of Tourism" lists two bodies.
   - A part that only names the state, a government or a place does not count as a body. It qualifies the body
     before it: "Forestry Department, Government of Northshire" is one department (rule 3).
   - A comma inside one body's name does not split it: "Ministry of Tourism, Culture and Antiquities" is one
     ministry.

5. **Renamed or restructured bodies.** Decide by the portfolio:
   - **Same**, if one name is the direct successor or a short form of the other and the core portfolio stayed
     with it: "Ministry of Energy and Mines" and "Ministry of Energy, Mines and Petroleum" in the same country,
     when the projects are about energy.
   - **Different**, if the portfolio the projects concern went to, or came from, a separately named ministry or
     agency: "Ministry of Harbours and Energy" and a later "Ministry of Harbours", when the projects are about
     power plants (energy moved elsewhere).
   - **Unsure**, only when the projects do not show which portfolio matters. Unsure pairs are reported both ways
     (once as same, once as different), so an honest "unsure" costs nothing.

6. **Same name, different countries.**
   - A **national** body of one country is **different** from a body of the same name in another country:
     "Ministry of Tourism" (Westland) and "Ministry of Tourism" (Eastmark).
   - An **international** body (a development bank, a UN agency, a bilateral donor agency, an international
     fund or programme) is **same** wherever it appears.
   - A national body named on another country's project (a regional project) is still that country's body.

7. **Funds, programmes and trust funds are organisations of their own.** A trust fund or programme is
   **different** from the bank or agency that hosts it, and a fund is **different** from its umbrella. A donor
   line that excludes a body ("Gov. Of Westland (Excl. Ministry Of Finance)") is **different** from that body.

8. **The World Bank Group.** Here, the **International Bank for Reconstruction and Development (IBRD)**, the
   **International Development Association (IDA)** and "the **World Bank**" count as **one** organisation, the
   World Bank, because the sources use the three names interchangeably. The **International Finance Corporation
   (IFC)** and **MIGA** are separate organisations. Trust funds the Bank hosts follow rule 7.

9. **Donor-country labels.** World Bank co-financier lines read "Country: Body". The country prefix is part of
   the name: "Westland: Min. Of Foreign Affairs" is that donor's ministry, the same in every project.

10. **IATI references are weak evidence.** A side may show an IATI organisation reference. Publishers reuse
    references, especially generated ones such as `XX-COA-115`, for different bodies.
    - The same reference and names that fit (rule 1 to 3): **same**.
    - The same reference and plainly different names: **different**. The names win.
    - Different references do not decide anything: let the names decide.

11. **A side with no name** shows only its reference. Decide from the reference and the other side's name; if
    that is not enough, answer **unsure**.

## 4. Looking things up

You may look an organisation up (a quick web search) when the pair turns on a fact you do not know, for example
whether two short forms belong to one utility. Keep it short, and write "looked up: <what you found>" in the
note. Do not look up the model's output.

## 5. Notes

The note is optional for **same** and **different**, and expected for **unsure**. Useful notes say what decided
the pair ("rule 3: ministry vs state"), or what is missing. A note is kept as you type it. Notes are committed
with the labels, so do not write anything personal in them. The tool records the date of each label, never the
time.

## 6. Consistency check

30 pairs come back later, with A and B swapped. Label each one afresh, without going back to look. The agreement
between the two labels of each repeated pair, over the three answers (Cohen's kappa), is reported beside the
results as the intra-rater reliability of the gold set.

## 7. Using the tool

1. Open `tools/labelling/label.html` in a browser (double-click it). It works offline and cannot send anything
   anywhere.
2. Click **Open candidates…** and choose `data/er/gold/candidates.jsonl`.
3. Answer with the buttons or the keys **S** (same), **D** (different) and **U** (unsure). **B** goes back (to
   change a label), **N** skips, **F** jumps to the first unlabelled pair, **/** opens the note (**Esc** leaves
   it) and **E** exports.
4. Progress is saved in the browser as you go. Every 50 labels the tool asks you to export a copy: do, and keep
   the latest copy. To move to another machine or browser, export, then **Import labels…** there. An import
   changes nothing unless every line in it is valid; where both hold a label for a pair, the later date wins.
5. When every pair is labelled, export, save the file as `data/er/gold/labels.jsonl`, and commit it.

Once `labels.jsonl` exists, the sample is frozen: `kglab er --resample` is refused, so the labelled pairs can never
be silently replaced.

## 8. What happens next (fixed now, before any label exists)

`kglab er --evaluate` computes everything below from the labels, the design file and nothing else.

- **What is scored.** For each pair, the prediction is whether the two records were in the same cluster when the
  sample was drawn: what the graph uses, chains and cluster rules included.
- **Weights.** Each label stands for N/n pairs of its stratum (N pairs in the stratum, n labelled), so the
  estimates cover every pair the evaluation can see, not just the sample.
- **Scores.** Precision, recall and F1, each with a 95% interval from 2,000 stratified bootstrap resamples. The
  **headline leaves out exact-name pairs**, which are nearly always right and would flatter the result; the
  estimate over all strata is reported beside it.
- **Recall is conditional.** The evaluation sees pairs whose names share at least one word. Recall among pairs
  sharing no word (an acronym and its full name, say) is not measured, and the report says so. Recall over the
  strata the model scored is reported separately, and so is a floor for recall: in each stratum where no miss is
  seen, the rule of three allows up to 3/n of its pairs to be misses.
- **Unsure** pairs are left out of the scores, and the scores are also reported with every unsure pair counted
  as same, then as different.
- **Top-up.** If the labels hold fewer than 100 *same* or 150 *different* (D-007), `kglab er --topup` draws 20
  more pairs from each stratum with the next seed, never a pair already drawn, and they are labelled the same
  way.

Any change to this method after the first label will be marked as post-hoc in D-010.
