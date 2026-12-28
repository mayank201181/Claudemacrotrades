# C56 Movers: "Last market update" or "Selected date" (build, Mon 28 Dec 2026)

One draft pull request: the data by date, the page, the tests, and one check on USD/CNH against USD/CNY.
Read first: `AGENTS.md`, `docs/movers_history.md`, `seasonality/moves.py`, `moves_history.py`, `moves_sources.py`, `moves_late.py`, `site/moves.js`, `site/moves-history.js`, the `.mv-` block of `site/style.css`,
`tests/test_moves*.py`, `tests/moves_browser.cjs`, and how `.github/workflows/history.yml`, `seasonality.yml` and `moves_late.yml` build and publish these files.

## What the owner wants (28 Dec 2026, 17:53 SGT, his words, tidied)
"Some of these pairs or assets have different closing dates because one day might have been a holiday. Provide a feature on top where I can select last market update, in which case it will appear like it's appearing now, or selected date, which when I click it can give me a chance to select the date. So I can select 24th December or 23rd December, and then it will show only those where the data is available for that date. So then it's apple for apple comparison, we are comparing like for like."

## The page
1. At the top of Movers, above the filters: a two-way switch, "Last market update" (default, exactly today's page) and "Selected date". Choosing "Selected date" shows a date control beside or below it, opened on the newest date that has data.
   The control lists real dates only ("Thu 24 Dec"), newest first, each with its number of markets ("Thu 24 Dec, 238 markets"). A native `select` works best on his iPhone; choose another control only if it is clearly better there.
2. With a date picked, show ONLY markets with a close on exactly that date. Everything follows that date: 1d, 2d, 5d, 10d, 20d moves, sigmas, percentiles for every lookback, the counts in the group buttons, the "3 of 285 moved" line, the sort, Up/Down, "Show all".
   A row never says "market closed since" or "stale" in this view: rows without that close are not there.
3. One line under the control says what is missing, in plain words: "238 of 361 markets have a close for Thu 24 Dec. 123 left out." Make the 123 openable to see the names, by group, folded by default. The two numbers must add up to the edition's own list of markets.
4. The heading line shows the date in view, and how old the file is if it is stale. The day being viewed must never be mistaken for the latest close.
5. The switch, the date, group, direction, sort and lookback survive a tap on another filter and a refresh of the data while the tab is open. A fresh visit starts on "Last market update". If the picked date leaves the file, fall back to the newest and say so.
6. "After similar moves" (the scanner) belongs to the latest edition: hide it with a date picked.
7. A tap on a move opens the existing history sheet. With a date picked, "Today" in the sheet, its band, percentile and chart must be that date's move, or be left out with a plain label. They must never show the latest move under an older date.
   Do the honest simple version if the full one is expensive, and say which you did.
8. Search and the health check keep using the latest edition, unchanged.
9. 390 px first: no sideways scroll, thumb-sized controls, light and dark. Plain English, short.

## The data
- `site/moves.js` reads `moves.json` and `moves_rank.json` from the `seasonality-data` branch, latest edition only. Closes are private, so the page cannot work out other dates: the build must publish them. `moves_history.measurements` already gives moves and sigmas for every past close.
- Suggested: one small file per date (moves, sigmas, percentiles by lookback, row metadata) plus one index of dates with counts, loaded only when he picks a date. Keep it cheap: the History job has a time budget. Report the seconds and bytes added.
- How many dates: at least the last 22 weekdays; up to about 60 if the privacy rule allows. The same privacy rule as the other files holds: moves, sigmas, percentiles and dates only, NEVER a level, and no unbroken daily path longer than `_privacy_blocks` allows for that market.
  If fewer dates than 22 are possible for some markets, say which and why. Do not loosen the rule.
- "As of" means only data up to that close: the sigma base, percentiles, the lookback window and the disputed-close test must not use anything later. Exception to state on the page if it applies: a later correction to a past close is used.
- For the newest date the numbers must equal the "Last market update" row for each market whose last close is that date. Say where they cannot (futures: the current row stays on one contract, history takes switches out) and handle it: the same contract rule on past dates if the data are there, otherwise the difference is stated on the row.
  Do not silently show a different 1d move for 24 Dec in the two views.
- Weekends: a Sunday or Saturday print of one market (one row is dated 27 Dec today) does not deserve a date in the list. Suggest a fixed minimum share of markets, and write it down.
- A session that a market skipped (holiday) stays a skipped session, as now: a 1d move is from the previous close of that market. If the previous close is older than for the other markets that is still correct, but say it on the row, because "like for like" is the owner's point: one market's 1d can cover two calendar sessions. Short text, for example "from Tue 22 Dec".
- `moves_late.py` adds German, French, Italian, Spanish and Japanese closes after the edition. The by-date files must take those changes too, or the rows concerned must be marked. No stale number beside a fresh one.
- A failure in this supplement never stops `moves.json`, the ranks or the histories. The page then shows "Selected date is not available in this edition" and the default view works.
- The branch is force-pushed as one commit for each edition, so nothing is kept from earlier editions unless the build writes it again.

## Check: USD/CNH against USD/CNY
On the 24 Dec edition USD/CNH was -0.43% on the day, -4.4 sigma, 88th percentile, and USD/CNY -0.51%, -3.2 sigma, 94th. Do the two use a close from the same time of day?
- Trace both to source and bar in the code: which provider, which bar, which time, on 22, 23 and 24 Dec. The page says 17:00 New York for all FX. Onshore yuan stops trading at 03:00 Beijing (14:00 New York in winter), so check whether a 17:00 value is a fresh price, the last onshore trade, or a filled bar.
- Check the size of both moves against an outside source at one matching time (for example hourly CNH and CNY). State what you could and could not verify; if a host is refused, say so, do not guess.
- Does the same apply to other onshore pairs (KRW, TWD, INR, IDR, PHP, MYR, THB, BRL)? One short table: pair, time of the close actually used.
- If the times differ, do NOT change the closes in this pull request. Propose the fix, with its cost, and put a short label on those rows ("last onshore trade 14:00 New York") only if you have proved it.
- Also explain in one sentence why a larger sigma can go with a lower percentile here.

## Checks to ship
- Unit tests with hand-made series and known answers: as-of moves, sigma and percentile equal those of a series cut at that date, computed by a slow independent path; changing any later close changes nothing on an earlier date; markets without the close are left out and counted; holidays; futures switches; weekend prints; late settlements; privacy; size; failure leaves the other files untouched.
- Browser tests at 390 and 1280 px, light and dark: default view unchanged; pick 24 Dec, then 23 Dec, then back; counts in buttons, the "moved" line and left-out list agree with the rows; sheet on a past date; missing and damaged file; refresh while a date is picked.
- All existing tests pass. Put screenshots of both views at 390 px in the PR text if you can; otherwise say that you could not.

## Way of working
Up to 6 agents, hard stop 3 hours, finish earlier if done. One draft PR against main, branch `astra/c56-movers-date-20261228`. Push early and keep it runnable.
Do NOT mark ready, merge, push to main or a data branch, run workflows, change workflow permissions, run SQL, or ask for a login or key. Do not touch News (`site/app.js` was changed today by another task: avoid it unless there is no other way), `nextdays/`, `asiaflows/`, `flowcal/`.
Stage files by name; never commit downloaded prices. Update `docs/movers_history.md`. In the PR text list every item of this brief as done, partial (why) or not done (why), and put the CNH/CNY answer first.
