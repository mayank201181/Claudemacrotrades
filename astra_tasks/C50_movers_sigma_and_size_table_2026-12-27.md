# C50 Movers: sigma from the real moves of the months before, and a second table by size (build, Sun 27 Dec 2026)

This is a BUILD on code that went live this morning, not a study. The product is one draft pull request that can go live after review.
Read first: `AGENTS.md`, `docs/movers_history.md`, `astra_tasks/C40_movers_history_build_2026-12-27.md`, `seasonality/moves.py`, `moves_history.py`, `moves_sources.py`, `moves_late.py`, `moves_feeds.py`,
`moves_swaps.py`, `site/moves.js`, `site/moves-history.js`, the `.mv-` block of `site/style.css`, `tests/test_moves*.py`, `tests/moves_browser.cjs`.

## What the owner wants (his words, shortened)
- "When $CNH moves down by 4 sigma, the subsequent reaction, whether it was 2012 or now, might be similar. But when it moves 1%, today it is a massive move; in August 2015 that was only 1.5 sigma." So sigma must measure every past day
  against the period just before it, on a rolling basis through all of history.
- "Take the average daily move of that 3 month, average 2 day move, average 5 day move, average 10 day move ... absolute average ... you can take overlapping 10 days ... compare today's net move." Close to close, never ranges.
- "One table beneath based on the percentage move, which should show where today's percentage sits in the whole scheme."

## Part 1: the new sigma (one function, used for today's table and for all of history)
- For horizon h and a move from close i to close i+h: BASE = the mean ABSOLUTE h-session move over the N windows of h sessions that END on the N sessions up to and including close i (overlapping). Nothing inside the measured move enters.
  CHANGED 27 Dec 2026, 11:07 SGT, his words: h = 1 and 2: one month, N = 21, at least 15 valid. h = 5 and 10: three months, N = 63, at least 45. h = 20: six months, N = 126, at least 90.
- sigma = move / (1.2533 x BASE). The 1.2533 stays, so 2 still means two standard deviations. There is NO square root of h any more.
- Windows of irregular tapes (`loose`) or with one missing session: scale each base window by sqrt(h / its sessions), and the measured move likewise. This is the only place a square root remains.
- Keep the rule for pegs and administered rates: more than half of the ONE-session steps in those N sessions must have moved, else "no usual day". Keep roll, doubt, quarantine, unit and barrier handling exactly as they are: a base window that crosses an
  unusable close or roll is invalid and is not counted.
- `moves.measure` and `moves_history.measure_all` must agree on every prefix, as they do now. Update the constants, `__doc__`, notes on the page and `docs/movers_history.md`. Percentiles do not change (they rank the move, not sigma).
- 20 days now needs up to 126 + 20 + 20 sessions. Check every feed that reads only a short past (`outside_rows` starts 250 calendar days back, SGX, swaps, bond futures in `moves_kept.json`, funds) and lengthen its reading where the source allows. Report in the PR every row that has a sigma
  in today's live `moves.json` and would lose it, by horizon, and why. No row may lose its MOVE.
- `moves_late.py` re-measures rows after the edition: same function, enough past.

## Part 2: the second table, by size of the move, UNDER the sigma table in the sheet
- Unit of the row: %, bp or points. Same lookback, horizon and "next move" buttons as the sigma table, same columns (Days, Share, Times, Next 1d, 2d, 5d), largest rise on top, today's row marked "Today".
- Bands: six each side of zero with one round step: 0 to 1 step, 1 to 2, 2 to 3, 3 to 4, 4 to 5, 5 steps and more (lower edge included, mirrored). Step = the 99th percentile of absolute moves of that market and horizon over the ten years to the last 31 December (all there is if shorter), divided by 5, set to the nearest of
  1, 2, 2.5, 5 x 10^k. It then stays fixed for a year and is the same for all lookbacks, so tables can be compared. Never finer than the market's tick or rounding allows. If fewer than 250 windows exist, use what there is.
  Labels are the real numbers: "-0.4% to -0.6%", "5bp to 10bp". If more than 90% of days would fall into the two middle bands, or fewer than 0.2% into both outer ones, show it in the PR and propose a better rule, do not patch single markets by hand.
- Bands from the third step outwards open their dates like the sigma bands, newest first, 60 at a time with "Show more". EACH DATE SHOWS BOTH: the move and its sigma at the time. That is the owner's point: the same 1% can be 1.5σ in one year and 6σ in another. The privacy rule of `_privacy_blocks` covers the
  new events too. Tapping a date opens the chart as now.
- One line between the two tables: "Usual 1-day move now 0.08%. In this lookback it ranged from 0.05% to 0.31% (highest Sep 2015)." from BASE at each past day. It explains why the two tables disagree.
- A fourth choice under "Next move": "Median (σ)": the median of the next move divided by (1.2533 x the usual move of that length, 1, 2 or 5 days, known at the event's close). So a 2015 follow-through and one now are on one scale. For both tables, and for "All days".

## Files and limits
- Same files on `seasonality-data`. Moves, dates, counts and ratios only, NEVER a level or a daily path (see `test_moves_publication.py`). Bump the version in the detail files; the page must read the old version without breaking until the first new edition is out, and the old page must fail closed on the new one.
- Caps may rise to 180 KB a file, 200 KB for ranks, 25 MB together, 5 minutes of build time. Report the real figures. If the supplement fails, `moves.json` and the Seasonality tab still publish.
- Do NOT touch `nextdays/`, `asiaflows/`, `flowcal/`, their pages, or `site/index.html`: other builds are open there. `nextdays/markets.py` keeps its own copy of the old sigma: do not change it, the reviewer will.

## The page
- 390 px first, no sideways scroll, nothing cut; light and dark; plain English. The top sentence keeps both readings: "-0.43% (-3.2σ) is bigger than 88% of 1-day moves in the last 10 years." (example of the form). Headings: "By σ: against the usual move just before each date" and "By size of the move".
- Notes under the main table: rewrite the sigma note in two short plain sentences; say which horizon uses one, three and six months, and that 10 and 20 days are rougher because few separate windows fit in the base.

## Checks to ship
- Unit tests: hand-made series with known answers for each h; parity of `measure` and `measure_all` on random prefixes for price, yield, points and swap tapes; no look-ahead (changing any close after i leaves BASE at i unchanged; changing a close inside the move leaves it unchanged);
  scale-free (doubling all moves leaves sigma unchanged); trending against mean-reverting series; missing sessions; rolls; pegs; minimum sample; step rounding, edges, tiny ticks, yearly stability; both tables sum to the same number of days; "Median (σ)"; privacy; sizes; old and new file versions.
- Browser tests at 390 and 1280 px, light and dark: second table, today's row, dates with both readings, show more, chart, back button.
- In the PR, on public Yahoo, FRED or Fed H.10 data for USDCNH 1d and 10d, SPX 1d and 10d, USDJPY 5d, US 10Y 1d, WTI 1d: share of days at 2, 3, 4 and 5 sigma under the old rule and the new one; both band tables for 10Y; the five largest moves by sigma and by size with both readings. For CNH also every 1-day move of 0.8% or more since 2014 with its
  sigma. Take care: Yahoo's DAILY currency rows sit a day late, and Yahoo has no usable daily CNH history; use Fed H.10 onshore CNY and say so. A second agent that has not read your code recomputes them; report every difference.
- All existing tests still pass.

## Way of working
Up to 20 agents, hard stop 2 hours, finish earlier if done. Sigma first, end to end, then the table. Push early to the draft PR and keep it runnable.
One draft PR against main, branch `astra/c50-movers-sigma-size-20261227`. Do NOT mark ready, merge, push to main or a data branch, run workflows, change workflow permissions, run SQL, or ask for a login or key.
Stage files by name; never commit downloaded prices. In the PR text list every item of this brief as done, partial (why) or not done (why).
