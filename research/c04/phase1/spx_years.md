# SPX · How close were the example years?

**2000 ranked 23, 2008 ranked 56, 2012 ranked 1,927.** These are the best dates from each year on the 120-session volatility comparison ending 2026-12-14, among 24,546 eligible closes. The closest across all years was [2025-04-10](spx_years.html#examples/120/vol).

[Download the year browser](spx_years.html) · [Example dates and excursions](year_examples.csv) · [Original unrestricted matches](analogs_now.md)

![SPX, example years and unrestricted nearest date](spx_years.png)

Each year is an **end-year** constraint applied after the same search. A path may start in a different year. The three example years came from the original question. No date was chosen by its subsequent return. Ranks count every eligible close before any spacing, so several high ranks may identify one episode. This diagnostic leaves [the five distinct matches](method.md) unchanged.

## The 120-session comparison

Distances have different units across methods. The year with the most similar shape can have a very different amplitude. The last four columns give subsequent percentage changes. The chart legends give both dates.

|Distance|Match|Rank|Value|+5|+10|+20|+60|
|---|---|---:|---:|---:|---:|---:|---:|
|Volatility|[2025-04-10](spx_years.html#2025/120/vol)|1|1.5208|+0.28%|+4.88%|+7.44%|+18.89%|
|Volatility|[2000-11-13](spx_years.html#2000/120/vol)|23|2.0062|−0.64%|−1.12%|+1.47%|−2.70%|
|Volatility|[2008-01-28](spx_years.html#2008/120/vol)|56|2.1260|+1.98%|−1.10%|+2.02%|+1.92%|
|Volatility|[2012-06-25](spx_years.html#2012/120/vol)|1,927|4.0728|+3.94%|+2.11%|+1.87%|+11.21%|
|Shape|[1990-09-17](spx_years.html#1990/120/shape)|1|0.1422|−4.15%|−0.89%|−4.58%|+2.73%|
|Shape|[2008-08-04](spx_years.html#2008/120/shape)|116|0.2503|+4.51%|+2.37%|+2.29%|−24.70%|
|Shape|[2000-10-30](spx_years.html#2000/120/shape)|182|0.2703|+2.40%|−3.39%|−4.47%|−3.13%|
|Shape|[2012-06-25](spx_years.html#2012/120/shape)|645|0.3492|+3.94%|+2.11%|+1.87%|+11.21%|
|Time warp|[2025-04-10](spx_years.html#2025/120/dtw)|1|0.9025|+0.28%|+4.88%|+7.44%|+18.89%|
|Time warp|[2000-11-13](spx_years.html#2000/120/dtw)|9|1.2567|−0.64%|−1.12%|+1.47%|−2.70%|
|Time warp|[2008-07-29](spx_years.html#2008/120/dtw)|87|1.6019|+1.72%|+2.09%|+0.66%|−29.01%|
|Time warp|[2012-06-25](spx_years.html#2012/120/dtw)|1,961|3.5453|+3.94%|+2.11%|+1.87%|+11.21%|

## What changes with the length?

Each cell gives the best rank in that year on volatility-adjusted distance. Use the link to see the dated overlay. Windows include the [objective turn](method.md) where defined.

|Sessions|Closest overall|2000|2008|2012|
|---:|---|---:|---:|---:|
|5|[1982-06-08](spx_years.html#examples/5/vol)|[273](spx_years.html#2000/5/vol)|[30](spx_years.html#2008/5/vol)|[32](spx_years.html#2012/5/vol)|
|10|[1984-05-21](spx_years.html#examples/10/vol)|[154](spx_years.html#2000/10/vol)|[29](spx_years.html#2008/10/vol)|[256](spx_years.html#2012/10/vol)|
|15 · turn|[1931-11-20](spx_years.html#examples/15/vol)|[97](spx_years.html#2000/15/vol)|[201](spx_years.html#2008/15/vol)|[110](spx_years.html#2012/15/vol)|
|20|[1973-06-25](spx_years.html#examples/20/vol)|[3](spx_years.html#2000/20/vol)|[10](spx_years.html#2008/20/vol)|[293](spx_years.html#2012/20/vol)|
|60|[1937-04-30](spx_years.html#examples/60/vol)|[52](spx_years.html#2000/60/vol)|[20](spx_years.html#2008/60/vol)|[203](spx_years.html#2012/60/vol)|
|120|[2025-04-10](spx_years.html#examples/120/vol)|[23](spx_years.html#2000/120/vol)|[56](spx_years.html#2008/120/vol)|[1,927](spx_years.html#2012/120/vol)|
|250|[1998-10-01](spx_years.html#examples/250/vol)|[211](spx_years.html#2000/250/vol)|[272](spx_years.html#2008/250/vol)|[2,420](spx_years.html#2012/250/vol)|
|504|[1998-10-01](spx_years.html#examples/504/vol)|[35](spx_years.html#2000/504/vol)|[76](spx_years.html#2008/504/vol)|[1,113](spx_years.html#2012/504/vol)|
|756|[1998-10-06](spx_years.html#examples/756/vol)|[17](spx_years.html#2000/756/vol)|[254](spx_years.html#2008/756/vol)|[573](spx_years.html#2012/756/vol)|

## Inspect another year

The [browser](spx_years.html) covers 99 end years, every length from 5 to 756 sessions and all three distances. It contains 218,082 year and method comparisons. Each historical line continues for 60 sessions. Select a year, enter a length or use the slider. Tap the line for its backdrop, drawdown and run-up. Expand the list below to inspect all years ordered by distance. Very early and recent years have fewer eligible dates. When the two endpoints would be less than 60 sessions apart, the named date takes precedence over the overall winner.

For the complete table join [windows](year_windows.parquet) to [endpoint outcomes](year_endpoints.csv.gz) on `end`. The first table contains the start, end, unspaced rank, counts and distances. The second contains macro context, actual horizon dates, percentage and volatility changes, intraperiod extrema, drawdowns and run-ups. The forward path for a given historical close is independent of how that close was selected. In the downloaded viewer the fragment is #year/window/method, where method is vol, shape or dtw. The example view uses examples in place of the year.
