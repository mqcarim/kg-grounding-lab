# Labelling rounds of the ER holdout (D-013)

Recovered on 2026-12-16 from the maintainer's session transcript, after the D-016 audit (finding 7) found
them missing from git. Each `PROMPT.md` is the task as it was sent to the labeller, and each `REPORT.md` the
labeller's final report, both unedited except that local paths are written `<repo>` (the repository),
`<scratch>` (the session's scratch folder) and `<home>`. The model ids are the ones the transcript records for
every turn of each run. These files were committed after the labels, so they show what was sent; they are not
a freeze made before labelling, as the census (D-018) and the addendum (D-019) prompts are.

| Folder | Labeller | When (UTC) | What |
|---|---|---|---|
| `round-1/` | `claude-sonnet-5-5` | 2026-12-15 17:13 to 17:16 | The 443 lines of the holdout (413 pairs and 30 repeats) |
| `round-2/` | `claude-opus-5-5` | 2026-12-15 17:13 to 17:18 | The same lines, blind to round 1 |
