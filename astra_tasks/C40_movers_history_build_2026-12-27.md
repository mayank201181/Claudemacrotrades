# C40 Movers: how rare is this move, and what came next (build, Sun 27 Dec 2026)

This is a BUILD for the live dashboard, not a study. The product is one draft pull request that can go live after review.
Read first: `AGENTS.md`, `seasonality/moves.py`, `moves_extremes.py`, `moves_late.py`, `moves_feeds.py`, `core.py`, `build.py`,
`site/moves.js`, the `.mv-` block of `site/style.css`, `site/history-chart.js`, `site/chart-data.js`, `tests/test_moves.py`,
`tests/moves_browser.cjs`, `.github/workflows/history.yml`, `seasonality.yml`, `moves_late.yml`, `scripts/moves_late.sh`.

## What the owner wants (his words, shortened)
The Movers tab shows today's moves in sigma over 1, 2, 5, 10 and 20 days. He wants to know how rare each one is:
1. A lookback choice above the table: 1Y, 2Y, 5Y, 10Y, 20Y, Max. Each cell also gives the percentile of the move in that lookback.
   A move in the 90th percentile or beyond has its own colour, to catch the eye. So one table holds both readings: sigma (against
   the last month or three months) and percentile (against years).
2. A click on a cell, say USD/CNH 2d, opens a table of ALL past 2-day moves of USD/CNH by sigma band: -5 and beyond, -5 to -4, ... ,
   +4 to +5, +5 and beyond; the number of days and the per cent of days in each; where today's move falls; and the median move
   over the NEXT 2 and 5 days (add the next 1 day).
3. A click on a band of 3 sigma or beyond lists every date in it. A click on a date opens the candlestick chart with that day marked.

## Definitions (fixed)
- Horizons 1, 2, 5, 10, 20 sessions. Every past session is the END of one window per horizon. Sigma is exactly that of `moves.py`:
  the usual day is the mean absolute daily move of the 21 (1, 2, 5) or 63 (10, 20) sessions ending just BEFORE the window starts,
  times 1.2533, times the square root of the sessions. Same MIN_BASE, same "did not move on most days" rule, same rule for missing
  sessions, same count of sessions for swaps (`loose`). Write a vectorised version and TEST that it equals `measure()` on the last
  day, and on at least 200 random earlier end dates (series cut there), for price, yield, points and swap-like series.
- Size percentile = share of the past windows of the same horizon, ending inside the lookback and before today's end date, whose
  ABSOLUTE move (%, bp or points, not sigma) is smaller than today's absolute move. Ties count half. Fewer than 120 past windows: none.
- Lookback = calendar years back from the market's last close; Max = everything held. If the history is shorter than the lookback chosen,
  use what there is and SAY SO with its first date (cell detail and a small mark in the table), never silently.
- Bands on sigma, lower edge included on the positive side and mirrored on the negative: <=-5, (-5,-4], (-4,-3], (-3,-2], (-2,-1],
  (-1,0), [0,1), [1,2), [2,3), [3,4), [4,5), >=5. Band on the unrounded value. Windows without a sigma are counted apart ("no usual day").
- "Next": the move over the 1, 2, 5 sessions AFTER the window's last close, median, and the share of cases that went on in the same direction
  (flat = neither). Recent windows whose next days are not complete are left out of that figure only; n is kept for each. Also give the same
  figures for ALL days in the lookback, so a band can be compared with an ordinary day.
- Windows overlap: a 20-day shock is counted on up to 20 end dates. Beside the days show SEPARATE TIMES: greedy from the oldest, a new one
  starts when its window begins at or after the end of the previous one counted, within the same band.
- NO LOOK-AHEAD in sigma.

## The data
- It runs inside the History job after `moves.build`, from closes already in memory there. You cannot reach that private store. Build against the
  interfaces, test on synthetic series and on public data you fetch (Yahoo, FRED).
- Every row of `moves.json` (about 350) gets a file. Its past is the longest line available, as `long_histories` and
  `extremes.continued` already assemble it: the row's own closes, then History's older ones set level on the overlap. Crosses and the
  dollar index from their dollar legs, slopes and spreads from their two yields. Say per market from when, and from which kind of source when it changes.
- FUTURES are the trap. Today's move is on ONE contract; the past exists only as a front-month series that jumps at each roll. `FRONTS` maps them.
  Never let a roll jump count as a move: take the change of each roll day out of the line (History's `rolls` list; check how it is made, how complete it
  is and whether it is the day of the jump), count the window's sessions without it, and test it with a series that has a 10% roll gap. `build.load_history` keeps only (meta, d, c)
  today; pass the roll dates through without changing what other readers get. Where rolls are not known for a market, find them safely or say in the file
  that rolls are not removed and show it in the detail. Dated contracts (December crude, December fed funds, 90-day bills) have only their own life.
- Funds and extra vol indices: adjusted closes from Yahoo as far back as they go (`years()` stops at ten). LME metals: Westmetall's older years. Credit spreads: FRED
  serves three years, swaps begin in December 2024; that is what there is. A failed load must cost that market its history, never the edition.
- Bad prints would create false 5-sigma days. A day with an UNRESOLVED finding against the close (`doubts`) and quarantined days: no window
  may start or end there; count them in the file. Also mark (do not remove) an event whose next day takes back more than 80% of a 1-day move of 5 sigma or more: "check print".
- Prices at or below zero (WTI April 2020), pegs (HKD, CNY before 2005, MYR 1998-2005), and series whose unit label depends on the minimum of the closes must not
  crash or give nonsense.

## Files published (seasonality-data branch, public: moves, dates, counts only, NEVER a level or anything a level can be rebuilt from, such as a full daily path)
- `moves_history/<slug>.json`, one per row, compact arrays: id, name, group, unit, asof (the close it was built on), first date, source notes, days left out, chart id
  (History series the chart opens, or null); for each horizon and lookback the band table and all-days line; for each horizon the events with |sigma| >= 3 (end date, start date, move, sigma,
  next 1, 2, 5); and a grid of absolute-move quantiles per horizon and lookback that lets a later step rank a new move.
- `moves_rank.json`, one small file for the table: per row, the percentile for 5 horizons x 6 lookbacks, the `last` and `move` they were computed for, and the first date. Under 150 KB.
- `moves_late.py` changes rows after the edition. Their ranks must be recomputed from the quantile grid, or dropped. The page shows a percentile only
  when `last` and the move match the row's; otherwise a dash.
- Keep `moves.json` as it is (other readers use it). Budget: at most 60 KB a file, 12 MB together, 3 minutes of build time. If the build of these files fails, `moves.json` and the Seasonality
  tab still publish, and the old ranks then fail the match above instead of showing as current.

## The page (`site/moves.js`, a new `site/moves-history.js` loaded only when needed, `.mv-` styles)
- Lookback buttons beside the filters, default 10Y, kept for the visit. The sigma stays the main figure in the cell, the move under it, then the percentile ("96th" in small type). 90th and beyond:
  one clear colour of its own that cannot be mistaken for the green and red of up and down (use an existing CSS variable such as `--warn`, with an outline or a badge, not only a tint),
  and a stronger form of it at the 99th. Legend in one short line. Works in light and dark.
- The cell is a real button (keyboard, focus, aria-label with market, horizon, sigma, percentile). It opens a full-height sheet on the phone and a dialog on the desktop: title "USD/CNH, 2-day moves",
  one plain sentence first ("+0.61%, 2.3σ: bigger than 97% of 2-day moves in the last 10 years, since Jan 2017"), lookback and horizon buttons, the band table (largest up at the top, days, % of days with a
  thin bar, separate times, next 1d / 2d / 5d median), today's band marked, the all-days line at the foot.
- Bands of 3 sigma and beyond open their dates in place, newest first: date, move, sigma, what followed after 1, 2, 5 days. Tap a date: the History candlestick chart (`MacroDeskHistoryChart.open`) with
  daily bars from about 60 sessions before to 60 after, a marker on the end date and the start of the window shown, and the other tenors still selectable. Extend `open` with
  optional arguments that leave today's callers unchanged. Read the private series through the existing signed-in reader in `chart-data.js`. A viewer on a share link has no History: say "The chart needs the desk login" and offer no dead button.
  Markets without a History series: "No daily chart for this market". Close-only series draw as a line. The back button closes one layer at a time (chart, then sheet).
- 390 px first: no sideways scroll, nothing cut. Plain English, short labels, no jargon beyond σ. Dates like "24 Aug 2015". Show the edition's close date in the sheet and "stale" when the row says so.
- Say in the notes under the table how the percentile and the bands are measured and that windows overlap.

## Checks to ship
- Unit tests for: parity with `measure()`, no look-ahead, bands at the exact edges, percentile ties and minimum sample, lookback edges and short history, next-days at the end of the sample, separate times, roll days,
  missing sessions, zero and negative prices, pegs, doubtful days, late rows, failed loads, file size, and "no level leaks" (values cannot be chained into the path).
- Browser tests (extend `tests/moves_browser.cjs`) at 390 px and 1280 px, light and dark: colours, sheet, band opens dates, date opens chart on the right day, back button, share viewer, rank mismatch shows a dash.
- `docs/movers_history.md`: definitions, sources and first dates by group, known limits. At most 80 lines.
- A real-data check on public Yahoo data in the pull request text: USDCNH 2d, SPX 1d, USDJPY 5d, US 10Y 1d, WTI 1d: number of windows by band, top five events with dates. Dates, moves and sigma only.
- All existing tests still pass. A second agent that has not read your code recomputes those five tables from the definitions above; report differences.

## Way of working
Up to 30 agents, hard stop 3 hours, finish earlier if done. Get one market right end to end first, then widen. Push early to the draft PR and keep it runnable.
One draft PR against main, branch `astra/c40-movers-history-20261227`. Do NOT mark ready, merge, push to main or a data branch, run workflows, change workflow permissions, run SQL, or ask for a login or key.
In the PR text list every item of this brief as done, partial (why) or not done (why).
