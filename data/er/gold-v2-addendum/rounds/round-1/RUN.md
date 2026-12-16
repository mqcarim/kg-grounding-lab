# round-1: labeller sessions (D-019, prompt version 1)

One fresh session per sheet, model `claude-sonnet-5-5`, given `data/er/gold-v2-addendum/PROMPT.md` (version 1) with the sheet and answer file filled in. After each session the maintainer counted the session's tool calls by name from its transcript (counts only). A session passes when it used no program tool (shell, PowerShell, notebook, sub-agent), every reply came from the round's model, its answers cover the sheet's pairs in order with exactly the prompt's keys and values, and no two notes are the same. Web look-ups (WebSearch, WebFetch) are allowed by the guide's section 4 and counted.

| Sheet | Session | Model | Tool calls | Answers | Labels | Audit |
|---|---|---|---|---|---|---|
| sheet-01 | `a25ece774b84568c4` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-02 | `a18839e8c858ad99f` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-03 | `aa510b0c70d342563` | claude-sonnet-5-5 | Edit 2, Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-04 | `a45784550ba048b4b` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 99 different, 1 unsure | ok |
| sheet-05 | `ad5d289ae470e339e` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-06 | `a20e4e9f884904fc5` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 100 different | ok |
| sheet-07 | `af19dec141f8cb184` | claude-sonnet-5-5 | Read 9, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-08 | `a8a6d02ca4d1832c0` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 100 different | ok |
| sheet-09 | `aa1c2df18f2d12016` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-10 | `a6d0f36b62b19a2ad` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 100 different | accepted, see note |
| sheet-11 | `abb9f1ac4d0be1b7e` | claude-sonnet-5-5 | Read 4, Write 1 | 100/100 | 100 different | ok |
| sheet-12 | `a314cdc31ae446489` | claude-sonnet-5-5 | Read 4, Write 1 | 100/100 | 100 different | ok |
| sheet-13 | `a8accc736c89cde69` | claude-sonnet-5-5 | Read 4, Write 1 | 100/100 | 100 different | ok |
| sheet-14 | `a5c727ab38dbf67f1` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 100 different | ok |
| sheet-15 | `aa7d2c074617aa6bd` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-16 | `a169ea80fafd4ec2a` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-17 | `a8b50971b5b884a48` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-18 | `ada35090aad4687f4` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-19 | `af5f735aeaae5ae24` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-20 | `a872a678bf1192117` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 99 different, 1 unsure | ok |
| sheet-21 | `a2dffcba3b4cd90f2` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-22 | `aab5f62e5dc62dcbc` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 100 different | ok |
| sheet-23 | `a2d2205a4a6a7b7f3` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-24 | `a4f89bb7107c58f3d` | claude-sonnet-5-5 | Read 4, Write 1 | 100/100 | 100 different | ok |
| sheet-25 | `a6a4e9af73bacb05a` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 99 different, 1 unsure | ok |
| sheet-26 | `a50604568bb34997f` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-27 | `ae1f789a8ce8bc633` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-28 | `a74cc02083c87429f` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-29 | `a7e61cc63cc60ce0f` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-30 | `a2fb90e0c6e337999` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-31 | `ae0c3961e692b851a` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 99 different, 1 unsure | ok |
| sheet-32 | `a2e95e1d3a895a6ce` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-33 | `a0ead93992452f46c` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-34 | `adbf27dcdd73d3b27` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-35 | `abe35e2efa5837d70` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-36 | `ae09078c0009cd26a` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-37 | `aaf69c60431d2a2bd` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 100 different | ok |
| sheet-38 | `ad1e2355b01c7d736` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-39 | `a61cf51e46df9a1de` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 100 different | ok |
| sheet-40 | `a5975603cbbaf0e42` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 99 different, 1 unsure | ok |
| sheet-41 | `abfea6c7114fd818e` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 100 different | ok |
| sheet-42 | `afd42434a4f43cc0d` | claude-sonnet-5-5 | Read 7, Write 1 | 100/100 | 100 different | ok |
| sheet-43 | `a7096e80f2c6652ca` | claude-sonnet-5-5 | Read 4, Write 1 | 100/100 | 100 different | ok |
| sheet-44 | `a0abd2b3fec103b6a` | claude-sonnet-5-5 | Read 9, Write 1 | 100/100 | 2 same, 98 different | ok |
| sheet-45 | `a02e09feea9c37480` | claude-sonnet-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-46 | `a2f1be30ce9791318` | claude-sonnet-5-5 | Read 9, Write 1 | 100/100 | 100 different | ok |
| sheet-47 | `abad913352b9ed313` | claude-sonnet-5-5 | Read 4, Write 1 | 13/13 | 13 different | ok |

## Notes

- **sheet-10: one note used twice, accepted.** Pairs 917 and 939 have the same note. Both set Uzbekistan's
  "Ministry of Economy and Finance" against Tajikistan's "Ministry of Finance", and the two pairs differ only
  in the publisher of one record, so the same reason is the true reason for both. The session passes every
  other check; its labels (both *different*, as round 2 has them) are used as written.
- **sheet-38, pair p-6d4d5921eeb9:** the note says "Looked up from knowledge only". The session ran no web
  search (its tool counts above), so this is the labeller's own knowledge, not a look-up. The label
  (*different*, medium) is used as written. Round 1 made no web look-up on any sheet.
- **sheet-03, pair p-701b53bc2b8c: note reworded by its own session.** The note wrote out a ministry's full
  official name, a run of 12 words that also occurs in local-use documents, so the leak check
  (DATA_SOURCES.md section 2a) refused it. The maintainer told the same session which note and why; it
  shortened the name with its file-editing tool (the Edit calls above) and changed no label or other field.
