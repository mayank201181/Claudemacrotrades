# Studies tab (top row, after Deep dives; until 31 Dec 2026 inside Sources, Research)

Owner's ask, 27 Dec 2026: one place for every study done by Codex, Gemini and Opus, each with what was studied in simple
language and its main takeaway. "No particular relationship" is a takeaway. It replaced the Research tab of 19 Dec 2026;
everything that tab held opens under "Full findings" of the study it belongs to. The tab id in the code is still
`research`, so a remembered tab still opens.

- A link `?tab=research&study=C77` opens that study alone, under whoever made it (his words, 1 Jan 2027, 16:09 SGT); `&by=` only decides
  between two studies of one name. A run without an entry of its own (D11b) opens the study it belongs to. An unknown name says so.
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

## Tested odds on Seasonality and Hybrid (31 Dec 2026)

`site/odds.js` reads the key `calibration` of the same `research_tab` value (`season10`: count out of ten -> wins, cases, ordinary %; `cond`: by
past anchor hits, then by shown % -> hits, cases, ordinary %). Seasonality prints "next time / normal" under ten-year counts of 7 or more
(Briefing, Upcoming, Deep dive, Attention, Stories). Hybrid Cond Prob prints "Came true in test". The conditional figures were tested on 10-session
windows only. No figure, no line: share views and a failed read look as before. When rewriting `research_tab`, keep this key. Test: `tests/odds.test.cjs`.
To switch it off, remove the key.
