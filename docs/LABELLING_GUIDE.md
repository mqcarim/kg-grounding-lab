# Labelling guide: are these two names the same organisation?

Guide version 1. For the owner, who labels the organisation entity-resolution gold set (decisions D-007 and
D-010). **Read it once in full before the first pair**, and keep it open while labelling.

## 1. What you are doing, and why

The graph names about 2,000 organisations, as the five publishers wrote them: borrowers, implementing
agencies and co-financiers. The same organisation is often written in several ways ("Tanzania Electric Supply
Company LTD (TANESCO)", "Tanzania Electric Supply Company Limited (TANESCO)"), and different organisations
often look alike ("Ministry of Finance" in Kenya and in Uganda). A model (Splink) proposes which names belong
together. Your labels are the ground truth that model is measured against. They are not used to train it.

You will see **296 pairs** of names, then **30 of them again** (in a different order, with the sides swapped)
to measure how consistent the labels are. At about 15 seconds a pair, that is about 80 minutes. You can stop and
resume at any time.

The pairs were drawn at random from every level of the model's confidence, plus pairs the model never looked
at. **The tool does not show the model's score, and you should not look at the model's output
(`data/er/pairs.jsonl`, `clusters.jsonl`) before you finish.** Otherwise the labels would measure agreement with
the model, not the truth.

## 2. The question

> **Do records A and B name the same organisation?**

An *organisation* here is one body with its own identity: a ministry, an agency, a company, a fund, a
development bank, a state. Answer:

- **Same**: both names designate that one body;
- **Different**: they designate two bodies, however closely related;
- **Unsure**: you cannot decide from what the tool shows and a minute's thought. Add a note saying why.

Judge the organisation **as it was when the projects ran** (the tool lists up to three project titles for each
side). The publisher, country and role are context, not proof: the same organisation can be named by two
publishers, in two roles.

## 3. Rules

Each rule has an example from the data. Where two rules seem to conflict, the more specific one wins.

1. **Spelling, case, punctuation, legal suffixes and abbreviations do not matter.**
   "Tanzania Electric Supply Company LTD (TANESCO)" and "Tanzania Electric Supply Company Limited (TANESCO)":
   **same**. "Department of Public Health Engineering" and "Department of Public Health Engineering (DPHE)":
   **same**. An abbreviation alone is the same organisation if it is clearly its short form ("NDF" and
   "Nordic Development Fund").

2. **A body and a part of it are different.** A ministry and a department, directorate or project unit inside
   it are **different**: "Ministry of Energy" and "Rural Electrification Agency (under the Ministry of Energy)".
   A company and its subsidiary are **different**. A project company and its sponsor are **different**.

3. **A name designates the most specific body it names.**
   - "Federal Democratic Republic of Ethiopia - Ministry of Finance" designates that **ministry**, so with
     "Federal Democratic Republic of Ethiopia" it is **different** (a ministry and the state).
   - "Republic of Kenya", "Government of Kenya" and "Kenya" all designate the **state**: **same**.
   - "Ministry of Economic Affairs" and "Ministry of Economic Affairs, Economic Affairs Division" (Pakistan):
     the second designates the **division**, so **different** by rule 2.

4. **A record that names several organisations** (some World Bank records list every implementing agency in
   one string, such as "Investment Board of Nepal, Ministry of Energy, Water Resources and Irrigation") is the
   same as another record **only if the other names exactly the same organisations**. Otherwise it is
   **different**. A comma does not by itself mean several organisations: "Ministry of Finance, Planning and
   Economic Development" is one ministry.

5. **Renamed or restructured bodies.**
   - The same body under a new name, with the same remit, in the same country, is **same**: for example, a
     ministry whose name changes when its portfolio is reworded ("Ministry of Finance and Planning" and
     "Ministry of Finance and Economic Planning", Rwanda), if the projects make it plausible that one body
     continued.
   - If the remit clearly changed (two ministries merged, or one split), or you cannot tell, answer **unsure**
     and say so in the note.

6. **Same name, different countries.**
   - A **national** body of one country is **different** from a body of the same name in another country:
     "Ministry of Finance" (Kazakhstan) and "Ministry of Finance" (Tanzania).
   - An **international** body (a development bank, a UN agency, a bilateral donor agency, an international
     fund or programme) is **same** wherever it appears: "Nordic Development Fund (Ndf)" in Rwanda and in Kenya;
     "France: French Agency For Development" in Rwanda and in Kenya.
   - A national body named on another country's project (a regional project) is still that country's body: a
     Tajik agency named on a Kyrgyz project is the Tajik agency.

7. **Funds, programmes and trust funds are organisations of their own.** "Energy Sector Management Assistance
   Program" is **different** from the World Bank, which hosts it. "Japan: Ministry Of Finance - Phrd Grants" and
   "Japan: Gov. Of (Excl. Ministry Of Finance - Phrd Grants)" are **different**: the second explicitly excludes
   the first.

8. **Donor-country labels.** World Bank co-financier lines read "Country: Body". The country prefix is part of
   the name: "Netherlands: Min. Of Foreign Affairs / Min. Of Dev. Coop" is the Dutch ministry, the same in every
   project.

9. **IATI references.** A side may show an IATI organisation reference (`XM-DAC-46003` is the African
   Development Fund; `XI-IATI-EBRD` is the EBRD). Two sides with the **same reference** are the same organisation
   unless the names plainly contradict it (then answer **unsure** with a note: a publisher may have reused a
   reference by mistake). Different references usually mean different organisations, but publishers' references
   are not always consistent, so let the names decide.

10. **A side with no name** shows only its reference. Decide from the reference and the other side's name; if
    you cannot, answer **unsure**.

## 4. Looking things up

You may look an organisation up (a quick web search) when the pair turns on a fact you do not know, for example
whether "EWSA" and "EWASA" are the same Rwandan utility. Keep it short, and write "looked up: <what you found>"
in the note. Do not look up the model's output.

## 5. Notes

The note is optional for **same** and **different**, and expected for **unsure**. Useful notes say what decided
the pair ("rule 3: ministry vs state"), or what is missing. Notes are committed with the labels, so do not
write anything personal in them.

## 6. Consistency check

The last 30 pairs repeat earlier pairs, with A and B swapped. Label them afresh, without scrolling back. The
agreement between the two labels of each repeated pair (Cohen's kappa) is reported beside the results as a
measure of how reliable the gold set is.

## 7. Using the tool

1. Open `tools/labelling/label.html` in a browser (double-click it; it works offline and sends nothing
   anywhere).
2. Click **Open candidates…** and choose `data/er/gold/candidates.jsonl`.
3. Answer with the buttons or the keys **S** (same), **D** (different) and **U** (unsure). **B** goes back, **N**
   skips, **F** jumps to the first unlabelled pair, and **/** opens the note (**Esc** leaves it).
4. Progress is saved in the browser as you go. To move to another machine or browser, **Export labels.jsonl**,
   then **Import labels…** there.
5. When every pair is labelled, click **Export labels.jsonl**, save the file as `data/er/gold/labels.jsonl`, and
   commit it.

Once `labels.jsonl` exists, the sample is frozen: `kglab er --resample` is refused, so the labelled pairs can never
be silently replaced.

## 8. What happens next

- Each label is weighted by the inverse of its pair's chance of being drawn. From the weighted labels come the
  model's pairwise precision, recall and F1 at the threshold fixed before labelling (match probability 0.95),
  with confidence intervals from a bootstrap over pairs within strata.
- **Unsure** pairs are left out of the scores, and their number is reported.
- If the sample yields fewer than 100 *same* or 150 *different* labels (D-007), a top-up sample is drawn from
  the same strata with a new seed, labelled the same way, and reported as a top-up.

The method for the scores is fixed by this guide and D-010 before any label exists. Any later change will be
marked as post-hoc.
