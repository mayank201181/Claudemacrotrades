# C47 Watch: every past release and what its markets did (build, Sun 27 Dec 2026)

This is a BUILD for the live dashboard, not a study. The product is one draft pull request that can go live after review.
Read first: `AGENTS.md`, `docs/next2days.md`, `nextdays/` (all of it), `site/nextdays.js`, the `.nd-` block of `site/style.css`, `.github/workflows/nextdays.yml`, `tests/test_nextdays.py`, `tests/nextdays_browser.cjs`, and `research/c47_inputs/README.md` with
its files (the past dates and the scripts of the study behind the page). Copy the pattern of `docs/movers_history.md`, `site/moves-history.js`, `site/history-chart.js` (live since this morning).

## What the owner wants
In Watch > Next 2 days, tapping an event shows its past release dates and how much its markets moved before and after each one. His rules for release studies: a surprise is the distance from CONSENSUS, not from the previous figure; the
reaction is the same day's move, intraday where it exists, else the next day, at most two days after. Twenty sessions is of no use, because other data comes in between.

## Definitions (fixed)
- The 92 kinds in `nextdays/study.json`. Markets: first the up to three the page names, then the kind's other candidates (`CAND` in `types_.py`) behind a chooser.
- For each past release and market: BEFORE = the move over the 1 and the 5 sessions that end at the last price before the release. AFTER = first 4 hours, 24 trading hours (where hourly prices exist, about December 2024 on), and in daily closes the first close after the
  release against the last close before it (`day 1`), and two closes after against the same base (`2 days`). Clocks exactly as in `study.py`, `run2y.py` and `long.py`; closes that come before the release on the same day belong to "before". Signed: % for prices, bp for yields.
- SIZE = absolute move over the market's own ordinary move of that length at the time (mean absolute over the 42 sessions before). Also the share of ordinary days (same market, same calendar year or the 250 sessions around, without this release) with a move at least as large.
- SURPRISE = actual minus consensus, with its unit and its direction in words (above, in line, below). Sources: ForexFactory's public history csv (from 2007, see the README), the calendars in `nextdays/calendar.py`, and the release tables on the public branches of C03, C21, C22, C33 and C45.
  "In line" is an exact match at the published precision. No consensus on record: say "no consensus on record", never fill it with the previous figure. For central bank decisions show the change made and what was expected if known.
  Rescaled, renamed or rebased series, wrong units (K, M, %) and values that appear only as revisions must be caught; list what you corrected.
- SUMMARY per market: n, median size, times larger than an ordinary day, largest with its date; and by above / in line / below consensus: n, median signed day-1 and 4-hour move, share up. Fewer than 8 cases in a group: print it in grey with "few cases".
- When two of the 92 kinds, or a payrolls-class release, fall inside the same window, mark the row "same day as US CPI". The summary gives the figure with and without those rows.
- Weekly releases (claims, crude stocks): the last 260 only.

## The data
- `research/c47_inputs/events.csv` is the starting list. Check it: at least three random past dates per kind against the publisher's or a second calendar, missing months, doubles, holiday shifts, dates with an impossible hour (US 13:30 v 12:30 UTC across summer time). Fix and list. If a kind has a gap you cannot fill, say so on its sheet.
- Prices: Yahoo hourly (about 730 days) and daily, Fed H.10, ECB, and the yield publishers of `yields.py`. Yahoo's DAILY currency rows sit a day late: never use them for a dated move. Futures jump at the roll: take the change of the roll day out (`seasonality/moves_rolls.py` has the expiry rules) or use the cash index.
  Clean bad prints as `study.py` does, and mark an isolated spike that reverses "check print".
- The past is fixed once and committed: `nextdays/history/<KIND>.json` (dates, moves, ratios, surprise, actual, consensus, previous). The daily job adds each release after its two days are complete, first as "day 1 only", from the closes and hourly bars it can read; new module `nextdays/history.py`, called in
  the same workflow after `nextdays.build`, at most 2 more minutes. The additions are carried on `nextdays-data` (read the previous file first; if it cannot be read, publish the committed past and say so, never lose additions silently). A rerun on the same day changes nothing that is complete.

## Files published (nextdays-data branch, public: dates, moves, ratios, published statistics; NEVER a price or yield level, nor a daily path a level can be rebuilt from)
- `events_history/<KIND>.json`, compact arrays, at most 100 KB each, 5 MB together: past rows newest first, the summaries, first dates, sources, gaps, same-day marks, the chart id of each market (History series or null).
- Keep `nextdays.json` as it is. Add the new files to the workflow's `git add`; its push replaces the branch, so everything must be there each time.

## The page (`site/nextdays.js`, new `site/nextdays-history.js` loaded only when needed, `.nd-` classes)
- The event's name, and a small "Past releases" button in its head, open the sheet (phone: full height; desktop: dialog). Also from the names in the closed fold when the kind was tested. A market's row opens the sheet on that market. The smaller, untested releases stay plain text: no dead buttons.
- (Numbers in these sentences are made-up examples of the form.) First one plain sentence: "US CPI, 202 releases since Jan 2010: USD/JPY moved 0.62% on the median day, 1.8x an ordinary day, and more than ordinary on 141 of 202." Second, the direction by surprise: "Above consensus (61): up 0.35%, higher on 43. Below (58): down 0.41%, lower on 44."
  Then the market chooser and 2Y / 5Y / 10Y / All, the before and after summary, and the table: date (Singapore), actual, consensus, surprise, 5 days before, first 4 hours, day 1, 2 days, size. Sort by date, by surprise and by size. Today's coming release on top with its consensus.
- A tap on a date opens the daily chart at that day through `MacroDeskHistoryChart.open` for the chosen market; share viewers read "The chart needs the desk login"; markets without a series say so.
- Movements are descriptions of the past, not forecasts: one line at the foot, with the study's own finding that the tier of a release is firm and the order of its three markets is not. Do not write "signal" or "edge".
- 390 px first: no sideways scroll, nothing cut (rows may fold into two lines); light and dark; plain English; times in Singapore; back closes one layer at a time; the span, order and country choices stay when the sheet closes.
- Do NOT touch the row of sub-tabs in Watch (`site/index.html`, `site/app.js` navigation): another thread adds a button there today. If you must load a script, do it from `nextdays.js`. Nothing changes in Asia flows, Movers or `seasonality/`.

## Checks to ship
- Unit tests: before and after clocks around a release (Asia morning, US 08:30 and 14:00 New York, a Friday payrolls, a release on a local holiday), no price after the release in "before", summer time, surprise parsing (K, M, B, %, minus signs, blank), in line, same-day marks, short groups, append once, unreadable carry,
  roll days, bad prints, file sizes, no level leaks.
- Reproduce the study: for the pairs of `study.json`, your 24-hour ratios since December 2024 and your 2010-2024 day ratios should agree with `r24`/`n24` and `rL`/`nL`. Report the correlation, the median difference and every pair more than 0.3 apart, with the reason.
- Browser test at 390 and 1280 px, light and dark: sheet from an event, from a market, from the fold; sorting; chart on the right day; back button; share viewer; a kind with no consensus; missing file.
- `docs/next2days_history.md`, at most 80 lines: definitions, sources, first dates, corrections, limits.
- In the pull request: US CPI, US payrolls, Fed decision, Bank of Japan decision and Korean CPI, each with its first market: n, median size, larger-than-ordinary count, the three groups by surprise and the five largest days. A second agent that has not read your code recomputes these from the definitions above; report every difference.
- All existing tests still pass.

## Way of working
Up to 20 agents, hard stop 3 hours, finish earlier if done. One kind right end to end first (US CPI), then widen. Push early to the draft PR and keep it runnable.
One draft PR against main, branch `astra/c47-watch-event-history-20261227`. Do NOT mark ready, merge, push to main or a data branch, run workflows, change workflow permissions, run SQL, or ask for a login or key.
Stage files by name; never commit downloaded prices. In the PR text list every item of this brief as done, partial (why) or not done (why).
