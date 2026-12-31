# Studies tab (top row, after Deep dives; until 31 Dec 2026 inside Sources, Research)

Owner's ask, 27 Dec 2026: one place for every study done by Codex, Gemini and Opus, each with what was studied in simple
language and its main takeaway. "No particular relationship" is a takeaway. It replaced the Research tab of 19 Dec 2026;
everything that tab held opens under "Full findings" of the study it belongs to. The tab id in the code is still
`research`, so a remembered tab still opens.

- Page: `site/studies.js`. Test: `node tests/studies_browser.cjs [SCREENSHOT_DIR]` (made-up data).
- Data: Supabase `dash.config`, key `research_tab`, read through `dash_research()` (migration 047, signed-in desk users
  only). Never in this public repo.
- `runs` and `scans`: the full findings, from `scripts/research_tab/build.py`.
- `studies`: the plain summaries, one per study:

| Field | Meaning |
|---|---|
| `id` | short name, such as the run id; unique within its maker |
| `by` | `codex` (with the older Astra chats), `gemini` or `opus` |
| `d` | date, yyyy-mm-dd |
| `title` | what it was about, in plain words |
| `what` | what was studied, in simple language |
| `take` | the main takeaway, with the number that carries it |
| `tag` | `No link`, `Weak lead`, `Useful`, `Reference` or `Web research` |
| `runs` | ids of the `runs` and `scans` that belong to it, when they are not just `id` |
| `more`, `links`, `pr` | extra lines; links `{t, u}` (https only); pull request numbers |

A run or a scan with no entry in `studies` still shows, marked New, so a new result is never missing. The daily research
task writes the entries for the day's Codex runs, the night's two Gemini Docs and any Opus study (project file
`codex/daily_procedure.md`, section 5). Add to `studies`; never replace the whole JSON, because several threads write it.
