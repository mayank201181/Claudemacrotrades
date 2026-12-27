# C52 Movers scanner: today's moves whose next days have gone heavily one way (test, then build, Sun 27 Dec 2026)

Two parts in one draft pull request: a walk-forward TEST of the rule on past years, and the cards for the top of Movers. The page part stays switched off until the owner has seen the test.
Read first: `AGENTS.md`, `docs/movers_history.md`, `astra_tasks/C50_movers_sigma_and_size_table_2026-12-27.md`, `seasonality/moves.py`, `moves_history.py`, `moves_sources.py`, `moves_late.py`, `site/moves.js`, `site/moves-history.js`,
the `.mv-` block of `site/style.css`, `tests/test_moves*.py`, `tests/moves_browser.cjs`, and how `.github/workflows/history.yml` and `seasonality.yml` build and publish these files.

## What the owner wants (27 Dec 2026)
- 13:54 SGT: "should we put an attention scanner in the moves tab also, where it captures those moves where the subsequent moves are heavily weighed in one direction, let's say with more than 70% probability".
- 14:59 SGT, "Sure yes" to this plan: flag a move only if it is unusual today (about 2σ), 70% or more went one way over at least 30 SEPARATE cases, it beats that market's normal rate, it held in the older and the recent half, and the median is worth trading.
  Each card shows the move, the count, the median, the worst case and the normal rate. A strong split on 10 to 29 cases goes in a separate thin list. Expect few cards and none on many days. First run the rules over past years so he sees how often flagged moves went on to work.
- The 2σ and 30-case cut-offs were proposed by us, not by him. If the test says another value is clearly better, say so and show it. Do not quietly change it.

Why care is needed: about 350 markets x 5 lengths x 2 follow-through lengths is about 3,500 looks a day. With 30 fair coin flips 70% or more on one given side happens 2% of the time, on either side 4%. An earlier study here (C13) found 98% of 1,422 comparisons of attention
scores had no directional follow-through. A finding of "it does not work" is a good result. Do not search until something passes.

## The rule (primary version, written down BEFORE any result is looked at)
For a market, a move length h in 1, 2, 5, 10, 20 and a follow-through k in 2, 5 sessions, on the close of day t:
1. EVENT: |sigma| >= 2 with the live sigma of `moves.rolling`. The comparison set is every earlier move of the SAME SIGN with |sigma| at or above a floor: 2 when today is in [2, 3), 3 when today is 3 or more. If the 3 floor has fewer than 30 separate cases, use the 2 floor and say so on the card.
2. SEPARATE CASES: go through past events oldest first. Take one, then the next whose own window starts at or after the close of the last one taken PLUS its k follow-through sessions. So neither the moves nor the follow-throughs share a day. n = number taken with a completed follow-through.
3. ONE WAY: at least 70% of the n went the same way (up or down, whichever is larger; a flat counts as neither but stays in n), and n >= 30.
4. BEATS NORMAL: normal = share of ALL earlier days on which the same k-session move went that way. Share minus normal >= 10 points, and the one-sided exact binomial chance of seeing this many given the normal rate is 5% or less.
5. BOTH HALVES: split the n cases in the middle by date. Each half at least 60% that way and above normal.
6. WORTH TRADING: the median follow-through in the flagged direction is at least 0.25 of the usual k-session move known at each event's close (the "Median (σ)" measure, times 1.2533), and the MEAN in the flagged direction is above zero.
THIN LIST: same events with n from 10 to 29, 70% or more, share minus normal >= 10 points, median and mean as in 6. No binomial or halves test. Always shown apart, with a plain line saying how many such rows chance alone would give that day.

## Part 1: the test over past years
- For every market and every past date from the first on which a card could exist: apply the rule with ONLY what was known at that close. History is what ended by then, follow-throughs must be completed by then, sigma, normal rate, halves and usual move likewise. Then record what the next k sessions did.
- A card repeated on following days of the same episode counts once in the main score (its first day). Report the all-days figure too.
- REPORT, for main and thin cards, by k, by asset group, by h, by calendar year, and for moves that continued against moves that reversed: number of cards, cards per week, share that went the flagged way, the normal rate for the same markets and direction, the median and mean follow-through in sigma, average gain against average loss, worst case.
  Errors: many markets flag on the same day for one reason (all dollar pairs). Give intervals from resampling whole WEEKS across all markets, never single cards. Also count independent weeks.
- THREE CONTROLS: (a) the same rule on outcomes shifted by a random number of whole years or blocks, keeping the calendar and the links between markets, at least 200 times: how many cards and what hit rate does chance give? (b) the simpler rule with items 1 to 3 only, to show what 4, 5 and 6 add; (c) betting on the market's own normal direction on the same dates.
- A SMALL FIXED GRID, all of it reported, none picked by its result: sigma floor 2, 2.5, 3; cases 20, 30, 50; share 65%, 70%, 75%; k 1, 2, 5. The primary rule stays the headline. If a neighbour is much better, show whether it is also better before AND after 1 January 2016.
- The production closes are private. So write this as code that runs in the History job on its own tapes, and develop on public data (Yahoo, FRED, Fed H.10) for at least 60 markets: 20 currency pairs and crosses, 15 equity indices and funds, 10 government yields, 10 commodities, 3 vol indices. State exactly which.
  Yahoo's DAILY currency rows sit a day late and it has no usable daily CNH history: use H.10 there. Continuous futures from Yahoo contain contract switches: use `moves_rolls.py`.
- Verdict in plain words at the top of the PR: do flagged moves go on to work out of sample, by how much, how sure are we, is it broad or a few markets, is it worth a place on the page?

## Part 2: file and page
- One new file `moves_scan.json` beside `moves_rank.json` on `seasonality-data`: `version`, `asof`, today's main cards, thin rows, the day's count of looks, and `record` (the out-of-sample record above, from the production tapes, in under 40 KB). Moves, dates, counts and ratios only, NEVER a level or a daily path. Same privacy test as the other files.
  Built in the same step as `moves_history`. If it fails or takes over 4 minutes, everything else still publishes and the page shows nothing old as if it were today's. When `moves_late.py` changes a row after the edition, drop or recompute its cards.
- New file `site/moves-scan.js`, called from `site/moves.js`, placed at the TOP of Movers above the table. One constant `ON = false` keeps it hidden; `?scan=1` shows it for checking. Do not touch `site/index.html` unless a script tag is needed; if so, load it lazily from `moves.js` like `moves-history.js`.
- A card: market and move ("USD/CNH fell 0.43% in 1 day, -4.4σ"), then the point in one sentence ("Over the next 5 days it went up in 24 of 32 separate cases, 75%. Normally 52%."), then median, average gain against average loss, worst case with its date, older and recent half ("12 of 16, 12 of 16"), and "day 3 of this episode" if it is not new.
  Tap opens the existing sheet on that market, length and the "Same way" view. (Numbers here are examples of the form.)
- Cards that say the same thing (several dollar pairs, KOSPI and its fund, 1-day and 2-day of one move) are grouped under the one with the strongest case, with "also: ..." beneath. The group rule must be fixed and written down.
- At most 8 cards shown, "Show more" for the rest. Thin list folded, below. If nothing passes: one line, "Nothing passed today", plus how many moves were checked.
- One line under the heading with the production record: "Past cards like these went the flagged way 58% of the time, against 53% normally (1,240 cards in 610 weeks, since 2001)." It must come from `record`, for the same kind of card, never typed in by hand.
- 390 px first, no sideways scroll, light and dark, plain English, no jargon beyond σ.

## Checks to ship
- Unit tests with hand-made series and known answers for every rule item; no look-ahead (changing any close after t changes no card and no count at t); separate cases checked against a slow independent loop; ties and flats; the 3 to 2 floor fallback; halves with odd n; grouping; repeated days; missing, disputed and switched closes; privacy; size and time limits; a failure leaves the other files untouched.
- A second agent that has not read your code recomputes, from public closes, all cards for S&P 500, Nikkei, USDJPY, US 10-year and WTI over all history. Report every difference.
- Browser tests at 390 and 1280 px, light and dark: no cards, one card, many cards, grouped cards, thin list, old file, missing file, tap to the sheet, back button.
- All existing tests still pass.

## Way of working
Up to 20 agents, hard stop 3 hours, finish earlier if done. Test first on 5 markets end to end, then widen, then the page. Push early to the draft PR and keep it runnable.
One draft PR against main, branch `astra/c52-movers-scanner-20261227`. Do NOT mark ready, merge, push to main or a data branch, run workflows, change workflow permissions, run SQL, or ask for a login or key. Do not touch `nextdays/`, `asiaflows/`, `flowcal/` or their pages.
Stage files by name; never commit downloaded prices or bulky result files (summary tables in the PR and one `docs/movers_scanner.md`). In the PR text list every item of this brief as done, partial (why) or not done (why).
