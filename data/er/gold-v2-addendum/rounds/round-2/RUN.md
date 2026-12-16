# round-2: labeller sessions (D-019, prompt version 1)

One fresh session per sheet, model `claude-opus-5-5`, given `data/er/gold-v2-addendum/PROMPT.md` (version 1) with the sheet and answer file filled in. After each session the maintainer counted the session's tool calls by name from its transcript (counts only). A session passes when it used no program tool (shell, PowerShell, notebook, sub-agent), every reply came from the round's model, its answers cover the sheet's pairs in order with exactly the prompt's keys and values, and no two notes are the same. Web look-ups (WebSearch, WebFetch) are allowed by the guide's section 4 and counted.

| Sheet | Session | Model | Tool calls | Answers | Labels | Audit |
|---|---|---|---|---|---|---|
| sheet-01 | `ac81ff13631adbddf` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-02 | `a78b1e0173df37b68` | claude-opus-5-5 | Read 2, ToolSearch 1, WebSearch 1, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-03 | `a0df9d22cf16657df` | claude-opus-5-5 | Read 4, Write 1 | 100/100 | 100 different | ok |
| sheet-04 | `a3ef8a6aa3fb8d403` | claude-opus-5-5 | Read 7, ToolSearch 1, WebSearch 1, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-05 | `a1c02987c01ee1bf4` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-06 | `ad9e2b54b321c5c54` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-07 | `a8045885709b8a8bf` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-08 | `aabbdee445ce0fcf6` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-09 | `a1bc40e2bff6c473c` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-10 | `afaab52d6a151e3ad` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-11 | `a7fa36c08543d1f23` | claude-opus-5-5 | Read 7, Write 1 | 100/100 | 100 different | ok |
| sheet-12 | `a00dce00cab6ac81b` | claude-opus-5-5 | Edit 2, Read 5, Write 1 | 100/100 | 100 different | ok |
| sheet-13 | `ac82cfb492eeb450c` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-14 | `a0059702e385b462e` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-15 | `afdf6febf82f2ae59` | claude-opus-5-5 | Edit 2, Read 2, ToolSearch 1, WebSearch 1, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-16 | `ada3f98c2a69adaca` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-17 | `a69d637db29361e70` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 1 same, 98 different, 1 unsure | ok |
| sheet-18 | `a773148d811fb7f6b` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-19 | `acc0c1a7ce5af8195` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-20 | `a56b9cbcdcbe1b778` | claude-opus-5-5 | Read 2, ToolSearch 1, WebSearch 1, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-21 | `a64462b2301f5d1d2` | claude-opus-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-22 | `ad5d2871304ce4b02` | claude-opus-5-5 | Grep 1, Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-23 | `a7a7d80f1d0bdeb61` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-24 | `ae638dd2d2a3a4e1d` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-25 | `a0ef262f223ce7c14` | claude-opus-5-5 | Read 6, ToolSearch 1, WebSearch 1, Write 1 | 100/100 | 100 different | ok |
| sheet-26 | `a7956ae9e79c084e0` | claude-opus-5-5 | Edit 2, Read 2, Write 2 | 100/100 | 100 different | ok |
| sheet-27 | `ab28440af93f556cb` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-28 | `a956a0a87bbb13376` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-29 | `a3fa5a2cd76df10b3` | claude-opus-5-5 | Read 8, Write 1 | 100/100 | 100 different | ok |
| sheet-30 | `a5fc00895eeb6b18a` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-31 | `a9e33f89af51eda06` | claude-opus-5-5 | Read 2, ToolSearch 1, WebSearch 1, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-32 | `a1fadd070b0dcc1a9` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-33 | `af0b7050d336bbcb5` | claude-opus-5-5 | Read 4, Write 1 | 100/100 | 1 same, 99 different | ok |
| sheet-34 | `ac70e7fd11c08346a` | claude-opus-5-5 | Read 5, Write 1 | 100/100 | 100 different | ok |
| sheet-35 | `abe2d11abf1afaa70` | claude-opus-5-5 | Read 3, Write 1 | 100/100 | 100 different | ok |
| sheet-36 | `a6714c3f31e06886f` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-37 | `ad57397d653bc62fa` | claude-opus-5-5 | Read 3, Write 1 | 100/100 | 100 different | ok |
| sheet-38 | `a9100b0378eeb1909` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-39 | `aabb090b71d276a83` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-40 | `a6d3004718d69df6f` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-41 | `a2e28cf306c10005b` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-42 | `a41fe7885ddf31e0a` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-43 | `a4f3a47ebb22fc770` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-44 | `accec4220f2c1c608` | claude-opus-5-5 | Read 2, ToolSearch 1, WebSearch 2, Write 1 | 100/100 | 2 same, 98 different | ok |
| sheet-45 | `a60b06461ac0148e6` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-46 | `ac7a43c675f05c701` | claude-opus-5-5 | Read 2, Write 1 | 100/100 | 100 different | ok |
| sheet-47 | `a0010961fba052073` | claude-opus-5-5 | Read 2, Write 1 | 13/13 | 13 different | ok |

## Notes

- **sheet-12: one pair id corrected by its own session.** Line 26 carried `p-5c5d739a7210` for the sheet's
  `p-5c6d739a7210` (one character mis-copied). The maintainer told the same session which id was wrong, and
  nothing else; it corrected that id with its file-editing tool (the two Edit calls above) and changed no
  label or note.
- **Sessions stopped by the API usage limit (2026-12-16).** The round 2 sessions of sheets 07 to 12 were
  running when the account's usage limit stopped them. Each had already written its complete answer file,
  which passes the audit, so every file is used as written and none was resumed.
- **Web look-ups.** Round 2 made 8 web look-ups (WebSearch or WebFetch) across its sessions, as the guide's
  section 4 allows; each looked-up fact is written in that pair's note.
- **sheet-15, pair p-af6754de3c33: note reworded by its own session,** for the same reason as round 1's
  sheet-03: the note wrote out a ministry's full official name, which the leak check refused. The same
  session shortened it (the Edit calls above); no label or other field changed.
