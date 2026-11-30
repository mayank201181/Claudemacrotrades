# Countries page audit, 30 Nov 2026

Scope: every line on the Countries page (2,563 lines, 24 economies, 254 indicators) and the code that fetches,
transforms and shows them.

## What was checked
1. Code read in full: `countries/fetch_all.py`, `derive.py`, `slim.py`, `site/countries.js`.
2. Automatic checks on every line and its history file: dates in order, no duplicate or future dates, latest value
   equals the last history point, value inside or outside its own history, jumps, stale observations, implausible
   percentages, identical histories under two labels, units against values.
3. Second source: 36 indicator pages for each of the 24 economies on Trading Economics (864 pages, page description
   text only), compared with the page value for the same period. IMF source files re-pulled for India and Japan
   reserves and the Taiwan WEO lines.
4. Astra's A35 ledger (`A35_mismatch.csv`): every line flagged "different definition", "different base or SA" or
   "unresolved discrepancy" that is still on its aggregator.

## Result
Headline lines agree with the second source for almost every economy: real GDP y/y and q/q, CPI y/y and m/m, core
CPI, unemployment, policy rate, 10y and 2y yields, PPI, exports, trade balance, current account.

Not in agreement, or not what the label says (now withheld, reasons line by line in `countries/withheld.csv`):
- New Zealand real GDP (OECD 3.0% y/y, 0.36% q/q against Stats NZ 2.6% and 0.2%).
- Switzerland real GDP (OECD is not adjusted for sport events) and industrial production (-4.3% against +0.8%).
- Australia core CPI (OECD ex food and energy 3.6% against trimmed mean 3.8%).
- "Wages" and "hourly earnings" from the OECD for Australia, Canada, Japan, South Korea, Mexico, New Zealand, France
  and the UK: manufacturing hourly earnings, up to 3 points away from the national wage measure.
- Capacity utilisation for Australia, India and Japan: survey balances, not utilisation rates.
- OECD composite business, manufacturing and consumer confidence where it could not be matched to the national
  survey (kept for the United States and South Africa, where it matches).
- UK trade balance from the IMF (goods, c.i.f.), Swiss trade balance, Canadian and South African current account.
- Taiwan IMF budget forecasts (the IMF file repeats the 2025 figure for every later year).
- China construction output (-38% y/y, no national series matches).
- Period-change lines computed from series that are not seasonally adjusted (employment change, household
  consumption, investment for several countries).
- Money lines where the aggregator and the central bank disagree.

Code faults fixed:
- % y/y was computed on series that change sign (change in inventories for 16 economies, Singapore net employment
  change): Australia inventories showed -13,380%. A series that is not always above zero now gets no % change and the
  line is left out.
- Unit text: capacity utilisation and OECD confidence were labelled "percentage balance"; US GDP q/q was a bare "%"
  (it is unannualised, 1.05% against the 4.3% annualised headline); US policy rate is the midpoint of the range; the
  euro-area policy rate is the deposit rate; OECD 10y yields are monthly averages; the real policy rate said "less
  core CPI" where it used headline.
- The "source" link pointed at plain text on about 390 lines.
- Dead feeds are left out (monthly lines older than nine months, quarterly lines older than 500 days).
- Withheld lines no longer feed desk-computed lines or get a public history file.

Known and left as they are (correct, but worth knowing):
- % y/y lines computed from a seasonally adjusted index can differ from the national calendar-adjusted headline by a
  few tenths (euro-area industrial production -1.0% here, -1.5% headline).
- US CPI y/y stops at September 2026: there is no October 2025 index to compare with.
- Participation rates from the OECD are for ages 15 to 64; national headlines often use 15+.
- Government debt and budget balance are IMF general-government figures, not national definitions.
- Australian, Korean, Mexican, South African, French, Italian and Spanish 10y yields are monthly averages.
- A "same series" verdict in the A35 ledger means the identity was assumed, not that values agree.
