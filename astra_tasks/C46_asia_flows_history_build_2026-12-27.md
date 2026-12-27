# C46 Asia flows: how unusual is this flow, and what came next (build, Sun 27 Dec 2026)

This is a BUILD for the live dashboard, not a study. The product is one draft pull request that can go live after review.
Read first: `AGENTS.md`, `docs/asiaflows.md`, `asiaflows/build.py`, `sources.py`, `context.py`, `site/asiaflows.js`, the `.asf-` block of `site/style.css`,
`.github/workflows/asiaflows.yml`, `tests/test_asiaflows*.py`. Copy the pattern of `docs/movers_history.md`, `seasonality/moves_history.py`, `site/moves-history.js`,
`site/history-chart.js` (live since this morning). The data work exists: draft PR #1113, branch `astra/c31-asia-flows-20261227`, folder `research/c31/`: read `verdict.md`,
`lines.md`, `coverage.csv`, `completeness.md`, `match.py`, `observations.py`, `prices.py`, `build_flows_stats.py`.

## What the owner wants
Tapping a flow in the Asia flows tab shows how unusual its size is against its own history, the past days like it, and what the currency and the
index did over the next 2 and 5 days, compared with ordinary days on which the market moved just as much. He wants known flows
shown even when they do not move the price, and he wants to know honestly when they do not.

## Definitions (fixed)
- All 15 lines of `asiaflows.json`. Windows: 1, 5, 20, 60 sessions; Japan's weekly lines 1, 4, 13 weeks. A sum that spans a missing session does not exist (the tab's rule).
- Two sizes, because dollar flows have grown many times over since 2005:
  a) SIZE FOR ITS TIME (the main one): the window's sum divided by the mean absolute same-length sum over the 250 sessions (52 weeks) that end just BEFORE the window starts. At least 120 (30) of them,
     otherwise none. "3.1x its usual size of the past year".
  b) DOLLARS: the sum itself.
  For each give the percentile among past windows of the same length AND SAME SIGN inside the lookback, on absolute size, ties half, minimum 60 of that sign. Buying is ranked against buying, selling against selling.
- Lookbacks 1Y, 2Y, 5Y, 10Y, 20Y, Max. When a line's history is shorter than the lookback, use what there is and say from when.
- Bands on size for its time, selling and buying apart: 0-0.5x, 0.5-1x, 1-2x, 2-3x, 3x and more (lower edge included). For each: days, % of days, SEPARATE TIMES (greedy from the oldest, no shared session), median next moves below.
- What came next: from the first local close AFTER the figure was published (C31's `known` dates; never the same day's close when the print comes after it) to 2 and 5 sessions later: the local currency against the dollar, the line's index (yield in bp for
  the bond lines), and the flow itself over its next 5 reports (share of cases still with the same sign). Medians, share up, n. Also what the index and currency did DURING the window.
- Compared with ORDINARY DAYS: for each case an earlier day whose flow was in the middle half of its past (25th to 75th percentile) and on which the index had made a similar move over the same window, C31's matching rule.
  Print the matched median and n beside the figure. A band with fewer than 10 separate times prints its numbers in grey with "few cases".
- NO LOOK-AHEAD in size, percentile or matching. For the currency use the clocks C31 established: 17:00 New York from March 2024, noon fixings before, never a mix inside one move. State the first date of each.

## The data
- `research/c31` holds longer histories than the live job (Korea's foreigners from 2005, Taiwan 2004, India 2009; Hong Kong and Vietnam 2019; Philippines 2023; Korean buying of US stocks only 2026, so mostly "history too short"). Turn what the
  live job lacks into a compact committed seed (`asiaflows/history_seed/`, dates and flow amounts with source per stretch, under 1.5 MB together), after checking it equals the live state on the overlap; report every difference. The flow amounts are public already.
- The daily job extends it: new module(s) `asiaflows/history.py`, called after `asiaflows.build` in the workflow. Prices are read again in the job from public sources; only moves are published. Four runs a day, at most 4 extra minutes; a price source that
  fails costs its line the "next" figures, never the edition, and the old file stays with its own date.
- Every live row's last window must equal the tab's own number: `last`, `sum_short`, `sum_mid`, `sum_long`. Test it.

## Files published (asiaflows-data branch, public: flow amounts, moves, ratios, dates; NEVER a price, index or yield level, nor a daily path a level can be rebuilt from)
- `flows_history/<line id>.json`: per window and lookback the percentile of both sizes and the band table; the events of 2x and more for its time (start, end, amount, size, move during, next 2 and 5 for currency and index, matched figure);
  the all-days line; first dates, sources, gaps. At most 100 KB each. For overlapping windows list separate episodes with their peak day, and say how many days each had.
- `flows_rank.json`: one small file for the table (percentile for its time by window and lookback, with the `as_of` and the sum they belong to). The page shows a figure only when both match the row's.
- Keep `asiaflows.json`, `_state.json` and `_summary.txt` as they are. Add the new files to the workflow's `git add`.

## The page (`site/asiaflows.js`, new `site/asiaflows-history.js` loaded only when needed, `.asf-` classes, never `.af-`)
- Each sum in the table becomes a real button (keyboard, focus, aria-label). Under it, small: "3.1x usual, 97th". From the 90th an eye-catching colour of its own, stronger from the 99th, like Movers; it must not be confused with green and red.
  The present percentile (`pct`, since the shorter live history) is replaced only if the new one is at hand; never two unexplained percentiles side by side.
- The tap opens a sheet (phone: full height; desktop: dialog). (Numbers in these sentences are made-up examples of the form.) First one plain sentence: "Foreigners sold $4.2bn of KOSPI shares in 5 days: 3.1x the usual size of the past year, bigger than 97% of selling spells since 2005."
  Second sentence, what followed: "After 41 separate times like it, KOSPI was +0.12% after 5 days (median) against +0.32% on ordinary days with the same fall. No edge." Then window and lookback buttons, the band table, today's band marked, and the past dates of
  2x and more, newest first. Tap a date: the daily chart at that day through `MacroDeskHistoryChart.open` (index, or currency on a switch); share viewers read "The chart needs the desk login"; no dead buttons.
- Words: call it what it is. C31 tested these patterns: nothing passed the 10% false-discovery cut. One line at the foot says so, with what did hold (heavy foreign selling in Korea tends to persist: 548 of 695 against 340 matched). Never "signal" or "edge" for these figures.
  The verdict word after the second sentence comes from a fixed rule you define and test (difference to matched days inside the round-trip cost, or its 90% interval, resampled by separate times, includes zero: "No difference that stands out").
- 390 px first: no sideways scroll, nothing cut; light and dark; plain English, dates like "24 Aug 2015". Back closes one layer at a time. Nothing changes in the row of tabs, in Watch, in Movers or in `seasonality/`.

## Checks to ship
- Unit tests: parity with the tab's sums, no look-ahead, same-sign percentile, ties, minimum sample, band edges, separate times, missing sessions, publication delay (a print after the close may not use that close), weekly lines, seed and live overlap,
  failed price source, file sizes, no level leaks.
- Browser test at 390 and 1280 px, light and dark: figures, sheet, dates, chart on the right day, back button, share viewer, mismatch shows a dash, line with short history.
- `docs/asiaflows_history.md`, at most 80 lines: definitions, first date and source by line, limits.
- In the pull request: for KOSPI foreigners 5d, Taiwan foreigners 5d, Hong Kong southbound 20d, India equity 20d and Japan foreign equity 4 weeks, the present reading, band counts and five largest episodes. A second agent that has not
  read your code recomputes these from the definitions above; report every difference.
- All existing tests still pass.

## Way of working
Up to 20 agents, hard stop 3 hours, finish earlier if done. One line right end to end first (KOSPI foreigners), then widen. Push early to the draft PR and keep it runnable.
One draft PR against main, branch `astra/c46-asia-flows-history-20261227`. Do NOT mark ready, merge, push to main or a data branch, run workflows, change workflow permissions, run SQL, or ask for a login or key.
Stage files by name; never commit downloaded prices. In the PR text list every item of this brief as done, partial (why) or not done (why).
