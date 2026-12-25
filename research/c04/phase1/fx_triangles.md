# Spot FX quote consistency

**On 98 pair dates the direct close differs materially from multiple routes.** These dates touch 7,010 of 536,524 ranked rows, including 2 of 315 default chart matches. In 431 rows at least one displayed move uses a flagged endpoint. The direct bars and original selections are unchanged.

This post-selection source check cannot identify a faulty leg. Bid spreads, thin trading and different last updates inside the closing hour can all separate the quotes. Alternate routes share sources. The comparison provides neither independent confirmations nor executable arbitrage.

## Repeated discrepancies

| Pair | Flagged dates | First | Last | Affected rows | Rows with flagged move endpoints | Default matches |
|---|---:|---|---|---:|---:|---:|
| CADJPY | 80 | 2007-10-23 | 2010-09-22 | 1,059 | 207 | 1 |
| AUDUSD | 15 | 2007-07-27 | 2009-10-30 | 3,484 | 205 | 1 |
| EURGBP | 1 | 2008-12-25 | 2008-12-25 | 614 | 0 | 0 |
| NZDCHF | 1 | 2015-05-22 | 2015-05-22 | 1,249 | 11 | 0 |
| USDSGD | 1 | 2009-03-13 | 2009-03-13 | 604 | 8 | 0 |

### Default charts touching these dates

- [AUDUSD · 120 changes · rank 1](charts/AUDUSD.png) from 2008-03-06 to 2008-09-03. Flags touch the historical path, historical scale and continuation. Neither the match nor any horizon close has a repeated discrepancy.
- [CADJPY · 120 changes · rank 3](wide/charts/CADJPY.png) from 2010-05-28 to 2010-11-12. Flags touch the historical path and historical scale. Neither the match nor any horizon close has a repeated discrepancy.

### Direct exposure at move endpoints

The broader **any** screen marks every leg of a discrepant triangle. The narrower **repeated** screen requires agreement across multiple routes. The table lists any-route flags on default cards and repeated-route flags on all core panels. A flagged move uses the matched close or the indicated expiry close. The dates in the last column are the expiries.

| Screen | Chart | Rank | Match | Horizon and expiry |
|---|---|---:|---|---|
| repeated | [AUDUSD · turn · dtw](atlas.html#asset=AUDUSD&window=turn&method=dtw) | 2 | 2008-09-01 | +10 2008-09-15 |
| repeated | [AUDUSD · 60 · vol](atlas.html#asset=AUDUSD&window=60&method=vol) | 2 | 2008-08-29 | +10 2008-09-12 |
| any | [CADCHF · default](wide/charts/CADCHF.png) | 4 | 2010-05-19 | +60 2010-08-11 |
| any | [NZDSEK · default](wide/charts/NZDSEK.png) | 2 | 2024-12-09 | +10 2024-12-24 |
| any | [USDJPY · default](charts/USDJPY.png) | 2 | 2008-06-23 | +60 2008-09-15 |

The latest paths touch an any-route discrepancy for EURNOK from 504 changes, EURSEK from 506 changes. Across all pairs, 0 default matches have this exposure.

## Coverage and limits

- The observation cutoff is 2026-12-14T23:53:42+00:00. All 242,570 accepted daily bars match 5,821,680 archived hourly observations in the [core](../fx_notes.md) and [expanded](../extended_fx_notes.md) feeds. For each date the source symbol, payload hashes, daily timestamp and all four OHLC fields were checked against the 24 distinct hour starts in the roll ending at 17:00 New York. These checks identify the recorded interval. The final tick within each hour has no separate timestamp.
- Of 75 pairs, 67 have at least one matching route on some date and 57 have at least two. At the individual close level 220,355 have at least one route and 187,768 have two or more. The remaining closes cannot clear the corresponding diagnostic.
- A route through a third currency requires both other direct closes on precisely the same New York date. The residual in log basis points equals `10,000 × (log direct − log leg 1 − log leg 2)` after orienting both legs. A positive residual means more units of the second currency per unit of the first on the direct leg. No route enters any price tape.
- **Any** marks every incident leg if a triangle exceeds 100 log basis points in absolute value. 410 of 370,138 common triangle dates do so across 144 triangles with data. On each triangle’s own latest common date, 0 exceed the threshold. Those dates differ across markets.
- **Repeated** requires two or more routes beyond 100 log basis points on the same side and the median signed residual across all available routes also beyond that limit on that side. The threshold is a descriptive diagnostic chosen during the source review. The broader screen includes the narrower one. It touches 84,206 ranked rows across 41 pairs, including 33 default matches. Never sum the screens.

## Trace to the atlas

- [Pair coverage](fx_triangles.csv) counts direct observations, route checks, affected inputs and continuations. [Triangle coverage](fx_triangle_routes.csv) counts each currency triple once. [Dated flags](fx_triangle_dates.csv) list all incident legs and signed residuals by third currency. Classification precedes rounding.
- [Ranked rows](fx_triangle_matches.csv.gz) join to the [full scan](wide/windows/) by asset, window, method and rank. Each row lists flagged dates in both inputs and the continuation, the scale start dates, all four expiry dates and whether the row belongs to a default card or [core window](analogs_now.csv). The same match may have multiple core labels. Repeated dates across windows and methods inflate row totals.
- A path includes both endpoints. The scale uses the last 61 closes. A through flag covers any observation strictly after the match through that horizon, including intermediate extrema. A move flag concerns only the match or the horizon close. An unflagged move can still have a flagged normalization, path or excursion. A flagged observation outside these inputs can also affect the choice of a turn. The audit does not redetermine turns or rank alternative paths.

[Elapsed time and gaps](fx_continuity.md) · [Code](../code/fx_triangles.py)
