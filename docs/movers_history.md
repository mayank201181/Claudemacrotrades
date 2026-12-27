# Movers · How rare was the move, and what followed?

Select 1Y, 2Y, 5Y, 10Y, 20Y or Max above Movers. The visit starts at 10Y.
Open a cell for its distribution, then a band at or beyond ±3σ for every date, newest first.
Signed-in readers can open available History charts. Share links never request private bars.

## Reading the table

- Each end date contributes at most one move over 1, 2, 5, 10 or 20 sessions.
  Lookbacks include the calendar anniversary of this market’s close (28 Feb for a missing leap day).
  The close itself is excluded. Max uses everything held. * marks a shorter history and shows its start.
- Percentile ranks the absolute move in %, bp or points. Smaller moves count one, ties half.
  A valid move counts even without σ. Fewer than 120 earlier moves gives a dash.
  Whole percentiles round down so the 90th and 99th badges only appear at their thresholds.
- For each h, BASE is the mean absolute h-session close-to-close move over overlapping windows ending
  in the N sessions up to and including the starting close. Nothing inside the measured move enters.
  Use 21 sessions (at least 15 valid) for 1d and 2d, 63 (45) for 5d and 10d, 126 (90) for 20d.
  Fewer independent windows make 10d and 20d rougher. More than half the valid one-session changes
  must exceed 0.000000001 in magnitude. An absent or zero base means “No usual day”.
- σ = move / (√(π/2) × BASE). Regular moves allow one missing close at 5d and longer. Irregular
  prints count sessions and allow up to two extra at 5d and longer. Only a longer window is scaled
  by √(h / actual sessions), both in BASE and the numerator. Raw moves and percentiles stay unscaled.
  A missing end consumes a slot. Base windows crossing excluded closes or switches do not count.
- Unrounded bands are ≤−5, (−5,−4], (−4,−3], (−3,−2], (−2,−1], (−1,0), [0,1), [1,2),
  [2,3), [3,4), [4,5), ≥5. Shares use all eligible days, including those without σ.
- Windows overlap. Times counts the oldest case in the band, then the first window starting
  at or after its end, and repeats. Next columns use all days in the band, including overlaps.
- Next 1d, 2d and 5d each require an exact, completed endpoint after that close. Choose median,
  same direction or completed cases. A flat move counts in cases and never as a continuation.
  All days uses the same calculations on every eligible past window in the selected lookback.

## Coverage

Examples below are source starts from the public 24 Dec 2026 Seasonality inventory and Yahoo daily
histories. Each sheet reports the actual first close after joins and names source changes when known.
The first usable window, first σ and private chart can start later. Coverage varies with the edition.

| Group | Sources and examples |
| --- | --- |
| FX | History, including earlier Fed H.10 or ECB fixings where available. USD/JPY 4 Jan 1971, EUR/USD 4 Jan 1999, USD/CNH 22 Apr 2014, CLP/COP/PEN 13 Dec 2024. |
| FX crosses | Shared dates of the dollar pairs. AUD/JPY legs from 4 Jan 1971. The dollar index needs all six legs, from 4 Jan 1999. |
| Equities | History indices, S&P 500 from 30 Dec 1927, Nikkei 225 from 5 Jan 1965. Yahoo adjusted funds, XLK from 22 Dec 1998. |
| Bonds | Government yields and exchange settlements. US 10Y 2 Jan 1962, Japan 10Y 5 Jul 1986, Australia 3Y 3 Jan 1995, Germany 10Y 7 Aug 1997. |
| Rates | Same-day yield differences for slopes and spreads. UK real yields and breakevens from 2 Jan 1985, US from 2 Jan 2003. DTCC swap histories start Dec 2024, USD 5Y SOFR on 3 Dec. Tenors without stored history use the recent reports only. |
| Credit | FRED offers about three years of spreads, including US IG and HY from 12 Dec 2023. Funds use Yahoo adjusted closes. |
| Commodities | History front months, WTI 23 Aug 2000, Brent 30 Jul 2007, platinum 29 Oct 1997. Westmetall annual tables supply LME three-month prices back to the earliest year available. |
| Vol | History and Cboe indices, VIX from 2 Jan 1990. Extra indices use daily Yahoo adjusted closes, VVIX from 3 Jan 2007. |

Keep the edition’s own series. For an older History prefix use the median ratio or difference on the
latest 20 shared dates, requiring 10 and the existing agreement checks. Units follow the current row.
Disputed or quarantined closes cannot be endpoints. Percentage returns require positive endpoints.
A 1d move of at least 5σ that reverses by more than 80% the next session stays in the sample with “Check print”.

Today’s commodity move uses one delivery. Join its recent closes to the front on a shared date.
Yahoo drops expired contracts, so the switch days come from each exchange's expiry rule (`seasonality/moves_rolls.py`,
checked on EIA contract prices for crude and gas and on volume for the rest), plus those History confirmed itself.
Never infer one from a jump. Remove each switch return and its session, adjust older prices and block crossings
without a usable switch quote. Cocoa has no checked rule: its sheet warns that rolls remain. The chart shows the quoted front.
December crude, December fed funds, bills and contracts without a front archive use only their own life.
Early trading can be thin. SGX uses the available one-year feed. A failed extension leaves a shorter sample.

## Publication

The History job saves `moves.json` first. `moves_rank.json` holds each row’s slug, first and last dates,
five moves and five × six ranks. Late updates drop changed ranks. The browser checks date and move again.
`moves_history/<slug>.json` holds the source, exclusions, chart id and coverage, today’s bands and five horizons.
For each lookback, `b` contains 12 bands in ascending order, `u` counts moves without a usual day,
`a` is all days and `q` holds absolute quantiles at 0, 5, …, 90, 91, …, 100. Each nonempty line holds days, times, then median, cases and same-way count
for 1d, 2d and 5d. Events hold end, start, band, move, σ, the three next moves and a check flag.
Large sheets gzip only these derived figures. A packed date stores a day delta from 1 Jan 1970 or
the prior event, three next moves, the flag and groups of horizon index × 12 + band, days back,
move and σ in hundredths. Divide moves by `scale`. A dense run can otherwise expose daily changes,
so values linking long consecutive runs are withheld. Counts and dates remain complete.
Files are capped at 100 KB per detail, 150 KB for ranks and 12 MB together. A failed market
shows unavailable. A failed supplement leaves the edition intact. No private levels are published.
