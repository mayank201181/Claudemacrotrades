# C57 Movers: mark FX rows whose 17:00 New York price is old (Mon 28 Dec 2026)

Follow-up to C56 (PR #1257, merged). Its check found that USD/CNY, USD/INR and USD/MYR can carry a quote from hours before the 17:00 New York cut, so their move is not comparable with, for example, USD/CNH. The closes stay exactly as they are. Only a label is added.

## What to build
1. When the build makes the 17:00 New York close of a dollar pair from hourly bars, keep the time of the last bar in which the price really changed or was observed, BEFORE any gap is filled or carried. Keep a carried flag. No extra downloads.
2. A close is "old" when that time is 2 hours or more before the 17:00 cut. Say in the PR how often each pair is marked over the days available, so that the rule marks real cases and does not mark a pair nearly every day for a harmless reason. If 2 hours is wrong, propose a better number with the counts; do not tune it silently.
   Flat bars need care: Yahoo can repeat an old quote with fresh stamps (USD/CNY on 24 Dec repeated the 13:48 quote). A price unchanged over several hourly bars counts as old from its last change.
3. Label on the row, both in "Last market update" and "Selected date", short and factual: "price from 14:00 New York". It is the time of the last price seen, NOT proof of a trade, so never write "last trade". If only the START of the 1-day move is old, say "1d starts from a 12:00 price". Crosses built from an old leg carry the label too, naming the leg.
4. Past dates: label them where the hourly data still in hand proves it. Where it cannot be known, show nothing and say once in the notes that older dates are not checked.
5. One sentence in "How it is measured": the label, the rule and why it matters for the like-for-like comparison.
6. If the time is missing or a file is older, the page works as now, without the label. Moves, sigmas, percentiles, sort, counts and the scanner are unchanged. Assert this in a test.
7. Search, the health check, the late-settlement job and the by-date files must accept the new field. The published field is a time only, never a price.

## Checks to ship
Unit tests with hand-made hourly bars: fresh, carried, repeated flat quote, old start only, a cross with one old leg, summer and winter time, missing hours. Browser tests at 390 and 1280 px, light and dark: label fits, nothing scrolls sideways. All Movers tests pass.
In the PR text give the 22, 23 and 24 Dec result for USD/CNH, USD/CNY, USD/INR, USD/MYR, USD/KRW and USD/TWD, computed from public hourly data, then each item as done, partial or not done with the reason.

## Way of working
Up to 4 agents, hard stop 2 hours. Start from the latest main, one draft PR, branch `astra/c57-old-onshore-quotes-20261228`. Do not mark ready, merge, run workflows, push to main or a data branch, or change a close. Avoid `site/app.js`. Stage files by name, no downloaded prices.
