# An AI rater on the verification packs (D-029, post-hoc)

**This is not the owner's verification.** On 2026-12-20 the owner had an AI model answer the four packs of
`packs-v1`, from the prompt in `labels/packs-ai-rater/PROMPT.md` (local; `labels/` is git-ignored). Its
answers do not go through `kglab packs --ingest`, do not enter `gold-links`, and do not count toward the D-002
trigger. The packs stay open for the owner until the expiry of [PACKS_DELIVERY.md](../../PACKS_DELIVERY.md)
(2027-01-18). This paper reports how the rater compares with the AI labels the packs carry. It is descriptive
only and was added after the packs were tagged. No pack, key, rule or date changed.

**The rater.** Claude Sonnet 5.5, in Claude Code, one fresh agent per pack. **It is not independent:** Sonnet
5.5 was one of the two models (with Opus 5.5) whose labels the packs check: the organisation pairs (D-012,
D-019), the enrichment links and the census pairs (D-018). The resolver behind pack A's merge groups and pack
B's rows was scored against those labels. In part, then, the rater checks its own answers. Each agent's starting context also held the project's memory index, which
says that AI labels are the answer key. The agents reported that they read no `key.json`, no other pack and
nothing under `data/er/`. Lookups often rest on search-result summaries rather than pages opened.

**The measure.** `scripts/packs_ai_rater.py` checks each file against its pack. Every item or row must be
answered once, in no other pack, with a verdict its item allows. A group's ticks must be its own names, at
least one and not all. The script then measures the answers with `kglab.packs.summary`, the function that
writes the owner's verification log, so the rule is the same one the owner's answers will meet. Every file
passed. [measure.json](measure.json) is its output; it names each CSV file by SHA-256. The CSV files stay
local until the owner has sat the packs, or until the expiry, because they answer the packs item by item.
`tests/test_packs_ai_rater.py` covers the script: a rater that answers as the key does agrees everywhere and
catches every decoy, one changed answer is one disagreement, and each kind of faulty file is refused.

| Pack | Answered | Decoys caught | Disagrees with the AI label | Unsure |
|---|---|---|---|---|
| A | 154 of 154 | 10 of 10 | 0 of 137 | 3 (all D-019 split pairs) |
| B | 30 of 30 (272 rows, 5 *seen*) | none (D-020) | 2 of 25 organisations | 4 rows |
| Enrichment | 131 of 131 | 8 of 8 (2 more of 2 named in the guide) | 6 of 112 (0 of 9 named in the guide) | 0 |
| Census | 98 of 98 | 10 of 10 | 3 of 64 | 0 |

- **Pack A.** Every merge group is *one organisation*, and every D-013 and D-019 miss is *same*. On the seven
  D-019 split pairs, which have no single AI label, the rater says *same* 3 times, *different* once and
  *unsure* 3 times.
- **Pack B.** Both disagreements are among the 17 anchors of several records, which are also pack A groups
  (D-028's M2). Row by row: 41 of 41 members marked *is it*; of 231 non-members, 224 marked *is not*, 3 *is it*
  and 4 *unsure*. It never rejected a member; both disagreements add a record the resolver left out.
- **Enrichment.** All 6 disagreements call a link *wrong* that the labellers decided *correct*. Every decoy
  was called *wrong*.
- **Census.** Of the 34 accepted pairs, 2 were called *different*. Of the 30 near misses, 1 was called *same*.
  The 24 review pairs, which have no AI label, split 6 *same* and 18 *different*.

**What it shows.** The rater found every decoy. It disagrees with the labels on 11 of 338 compared items: 8
reject what the labels accept (6 links, 2 census pairs), and 3 accept what they reject (2 pack B organisations,
1 census pair). Because the rater is partly the model that made the
labels, high agreement is expected and is no evidence that the labels are right. It cannot stand in for the
owner's check, and no figure of the lab uses it. A rater from another family (GPT or Gemini) would be a less
dependent comparison. It remains optional, at no cost (D-016).
