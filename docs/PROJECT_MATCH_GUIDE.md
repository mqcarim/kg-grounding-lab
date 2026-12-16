# Rating guide: do these two records describe the same operation?

Guide version 1, for the cross-source project census (decision D-018). Two AI models rate every pair with it,
each blind to the other; the owner then confirms what they accept or disagree on. **Read it once in full before
the first pair.**

## 1. What you are doing, and why

The lab holds development projects from five publishers: the World Bank, the Asian Development Bank (ADB), the
African Development Bank (AfDB), the EBRD and the Green Climate Fund (GCF). One operation is often financed by
two of them, and each publishes its own record of it. The census counts how often that happens in the lab's
scope (13 countries; energy, water and transport). The count decides whether the scope is widened, and the
pairs you confirm let the knowledge graph answer questions across sources.

Each item shows **record A** and **record B**, from two different publishers. An ADB record is one ADB project:
it lists each of its operations (loans, grants, technical assistance) separately. Some pairs were proposed
because the records look related; some were drawn at random. **You are not told which**, and most pairs are
not matches. Judge each pair on what the two records show.

Do not look at any file other than this guide and your batch. In particular, do not open anything else in
`data/census/`, `data/er/` or the source tables.

## 2. The question

> **Do records A and B describe the same financed operation?**

Answer:

- **same**: both records finance one operation, jointly or in parallel: the same physical investment or
  programme, in the same place, with overlapping scope;
- **different**: they are two operations, however closely related;
- **unsure**: what the records show does not decide it. Say why in the reason.

Give a **confidence** from 1 (a guess) to 5 (certain), and **one sentence of reason** naming the evidence.

## 3. Rules

The examples are invented, so that none of them is a pair you will rate.

1. **Same operation, different words.** Publishers title the same operation differently and in different
   detail: "Lakeland–Westport 220 kV Transmission Line" (World Bank) and "Power Transmission Enhancement
   Project" (ADB), both building the Lakeland to Westport line in the same years: **same**.

2. **Evidence that counts.** A financing plan or organisation list that names the other publisher as
   co-financier; the same named works, site, river, road, plant, city or line; amounts that fit a shared
   financing plan; matching dates (approval or first commitment within a year or two); the same borrower or
   implementing agency. Several of these together make a match; one alone rarely does.

3. **Not a match: phases and series.** "Rural Roads Phase I" and "Rural Roads Phase II" are **different**, even
   if one publisher co-financed both phases with the other. A follow-on, a predecessor, a second tranche
   approved as a new project, or another project of the same umbrella programme or multi-phase approach is
   **different** from the operation it follows, unless both records clearly finance the same works.

4. **Not a match: neighbours.** Two projects in the same sector, country and years, even with the same
   ministry, are **different** unless the records show a shared operation. "Urban Water Supply Improvement"
   in two different cities is **different**. A national programme and a project in one region are
   **different** unless the project is explicitly the programme's financing in that region by the other
   publisher.

5. **Components.** If record A is one operation of a larger programme and record B finances exactly that
   operation (the same works, named), that is **same**. If B finances a different component of the programme
   (A builds the dam, B builds the irrigation canals), that is **different**.

6. **Additional financing.** A World Bank "additional financing" record is its own record. It matches the other
   record if it finances the same operation as that record; it does not match just because its parent
   project does.

7. **Technical assistance and studies.** A technical-assistance grant that prepares or supervises an operation
   is **different** from the investment it prepares, unless both records describe the same grant.

8. **GCF.** A GCF record names the accredited entity that implements it. A GCF project implemented by a bank
   matches that bank's record only if the bank's record is the same operation (often it is the bank's own loan
   that the GCF co-finances); the GCF naming the bank is evidence, not proof.

9. **Countries.** A regional or multi-country record can match a single-country record only if the single-country
   record is that operation's part in its country, financed by the other publisher.

10. **When in doubt.** If the records are consistent with one operation but nothing specific ties them (no
    shared works, no co-financier named, only the sector, country and years), answer **different** with low
    confidence, not same. Answer **unsure** only if there is specific evidence both ways.

## 4. What to write

One JSON object per line, in the order of the batch, nothing else:

```json
{"item": "c-0123456789abcdef", "label": "same", "confidence": 4, "reason": "Both build the Lakeland-Westport 220 kV line; the World Bank plan names ADB."}
```

`label` is `same`, `different` or `unsure`; `confidence` is an integer from 1 to 5; `reason` is one sentence.
Every item in the batch gets exactly one line.
