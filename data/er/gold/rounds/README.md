# Labelling rounds of the first ER gold sample (D-012, D-013 development)

Recovered on 2026-12-16 from the maintainer's session transcript, after the D-016 audit (finding 7) found
them missing from git. Each `PROMPT.md` is the task as it was sent to the labeller, and each `REPORT.md` the
labeller's final report, both unedited except that local paths are written `<repo>` (the repository),
`<scratch>` (the session's scratch folder) and `<home>`. The model ids are the ones the transcript records for
every turn of each run. These files were committed after the labels, so they show what was sent; they are not
a freeze made before labelling, as the census (D-018) and the addendum (D-019) prompts are.

| Folder | Labeller | When (UTC) | What |
|---|---|---|---|
| `round-1/` | Claude Sonnet 5.5 | 2026-12-15 | 255 pairs. Run by the owner in a separate Claude Code session; its prompt was not kept. `RUN.md` is the labeller's own notes, unedited. |
| `round-2/` | `claude-opus-5-5` | 2026-12-15 13:52 to 13:57 | The same 255 pairs, blind to round 1. `RUN.md` is the labeller's notes file. |
| `topup-round-1/` | `claude-sonnet-5-5` | 2026-12-15 14:45 to 14:47 | The 135 pairs of the top-up (D-010) |
| `topup-round-2/` | `claude-opus-5-5` | 2026-12-15 14:45 to 14:49 | The same 135 pairs |
