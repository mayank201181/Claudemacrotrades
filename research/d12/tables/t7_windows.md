# ISM manufacturing · Calendar and reaction tables

**[Tuesday 5 January 2027, 10:00 New York](https://github.com/mayank201181/Claudemacrotrades/blob/4b9265c924528f8ca93d074049b0198f4e36c7c7/supabase/migrations/051_ism_jan_2027.sql#L1-L4)** for December activity. The 22 Dec transcription quotes the [ISM calendar](https://ismworld.org/supply-management-news-and-reports/reports/rob-report-calendar/) and its New Year adjustment. The [25 Dec TradingView snapshot](https://raw.githubusercontent.com/worrawoot-git/economic-calendar/a42ff7517214fac796e5dc35672e3e4e383b0ead/data.json) has [two entries](t7_schedule.csv). ID 1001701202004 matches 5 Jan. ID 1001690799304 lists 4 Jan without a forecast. The dated publisher quotation takes priority over the first-business-day rule. Direct ISM access was unavailable.

[Actuals and consensus](t7_calendar.csv) · [All dated reactions](t7_reactions.csv) · [Comparison data](t7_groups.csv) · [22–25 Dec observations](t7_check.csv) · [Source receipts](t7_sources.csv)

## Sample and windows

- [ForexFactoryScraper](https://github.com/amedrycki/ForexFactoryScraper/blob/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) supplies 240 monthly release observations with consensus, January 2007 through December 2026. Historical rows may reflect edits since release. Error in PMI points is actual minus forecast. Divide by the sample SD of all earlier errors, with at least two required. No mean subtraction. Miss ≤ −1 SD, beat ≥ +1 SD, ordinary strictly inside. January and February 2007 remain unscored and count only in the overall bases. For the next print, one SD is 1.727 points on 240 past errors. No forecast from another provider enters the score.
- **Early January** uses release dates 1–8 Jan, including New Year rescheduling. Every January observation was on 2–5 Jan. The five misses were 2008, 2009, 2015, 2019 and 2020. January 2020 just qualified at −1.0019 SD. Only January 2021 was a large beat. Seasonal story unknown.
- **10− → 11** uses the last completed bar before 10:00 NY through the bar ending 11:00. **10− → D0 or +1** starts at that same pre-release mark and ends at the release or following market close. **Prior → D0 or +1** instead starts at the preceding market close, so other overnight and morning news also enter. Both comparisons to +1 are cumulative. Daily and timed histories overlap, and their results are shown separately. The archive gives 10:00 NY on 239 dates and 09:45 on 3 Aug 2015. The latter has only daily coverage.
- **At year-end**, releases on the first observed session have a zero prior-close → last-December-close leg. Their December-close → D0 and → +1 changes appear separately in [the ledger](t7_reactions.csv). [Split lookbacks](t7_turn.csv) show every 5- or 21-print change crossing the last mark on or before 31 Dec, including the 2y control. Add bp changes and compound index returns. The 2y uses one set of moves for both roles.
- Cells are **up / n · median signed move · median absolute move**. Ties are in n. Each scope has its own ordinary and all-release rows. A dash means no verified path. Yields in bp, indices in simple percent.


## 2y · bp

| Releases | Surprise | 10− → 11 | 10− → D0 | 10− → +1 | Prior → D0 | Prior → +1 |
|---|---|---:|---:|---:|---:|---:|
| 1–8 Jan | Miss | — | — | — | 1/5 · −5 · 11 | 2/5 · 0 · 2 |
| 1–8 Jan | Ordinary | — | — | — | 6/13 · 0 · 2 | 9/13 · +3 · 3 |
| 1–8 Jan | Beat | — | — | — | 1/1 · +2 · 2 | 1/1 · +3 · 3 |
| 1–8 Jan | All | — | — | — | 8/20 · −0.5 · 2 | 12/20 · +2 · 3 |
| All months | Miss | — | — | — | 5/25 · −3 · 3 | 5/25 · −2 · 3 |
| All months | Ordinary | — | — | — | 85/176 · 0 · 3 | 86/176 · 0 · 3 |
| All months | Beat | — | — | — | 26/37 · +2 · 3 | 20/37 · +2 · 3 |
| All months | All | — | — | — | 117/240 · 0 · 3 | 111/240 · 0 · 3 |

## 10y · bp

| Releases | Surprise | 10− → 11 | 10− → D0 | 10− → +1 | Prior → D0 | Prior → +1 |
|---|---|---:|---:|---:|---:|---:|
| 1–8 Jan | Miss | 0/2 · −4.045 · 4.045 | 0/2 · −6.145 · 6.145 | 1/2 · +0.705 · 2.795 | 1/5 · −8 · 10 | 2/5 · −7 · 13 |
| 1–8 Jan | Ordinary | 3/5 · +0.7 · 0.7 | 2/5 · −1.6 · 1.7 | 4/5 · +4.1 · 4.1 | 5/13 · 0 · 3 | 7/13 · +1 · 5 |
| 1–8 Jan | Beat | 1/1 · +0.8 · 0.8 | 1/1 · +2.1 · 2.1 | 1/1 · +10.2 · 10.2 | 1/1 · +3 · 3 | 1/1 · +11 · 11 |
| 1–8 Jan | All | 4/8 · +0.25 · 1.36 | 3/8 · −1.65 · 3.145 | 6/8 · +3.8 · 3.8 | 7/20 · −1.5 · 4 | 10/20 · +0.5 · 6.5 |
| All months | Miss | 0/9 · −3.3 · 3.3 | 0/9 · −4.19 · 4.19 | 2/9 · −2.47 · 3.88 | 5/25 · −5 · 6 | 8/25 · −3 · 4 |
| All months | Ordinary | 37/75 · 0 · 1.7 | 33/72 · −0.15 · 2.85 | 31/70 · −0.55 · 5.2 | 91/176 · +1 · 4 | 88/176 · +0.5 · 5 |
| All months | Beat | 6/11 · +0.8 · 1.1 | 5/11 · −0.9 · 1.88 | 7/10 · +3.455 · 4.355 | 25/37 · +3 · 4 | 21/37 · +2 · 4 |
| All months | All | 43/95 · −0.18 · 1.8 | 38/92 · −0.8 · 2.785 | 40/89 · −0.7 · 4.9 | 122/240 · +1 · 4 | 117/240 · 0 · 5 |

## DXY · %

| Releases | Surprise | 10− → 11 | 10− → D0 | 10− → +1 | Prior → D0 | Prior → +1 |
|---|---|---:|---:|---:|---:|---:|
| 1–8 Jan | Miss | — | — | — | 2/5 · −0.01 · 0.652 | 2/5 · −0.186 · 1.056 |
| 1–8 Jan | Ordinary | 1/2 · −0.023 · 0.15 | 1/2 · −0.178 · 0.189 | 0/2 · −0.338 · 0.338 | 8/13 · +0.1 · 0.258 | 8/13 · +0.215 · 0.308 |
| 1–8 Jan | Beat | — | — | — | 0/1 · −0.49 · 0.49 | 0/1 · −0.389 · 0.389 |
| 1–8 Jan | All | 1/2 · −0.023 · 0.15 | 1/2 · −0.178 · 0.189 | 0/2 · −0.338 · 0.338 | 11/20 · +0.076 · 0.413 | 11/20 · +0.189 · 0.508 |
| All months | Miss | 1/1 · +0.101 · 0.101 | 1/1 · +0.205 · 0.205 | 0/1 · −0.956 · 0.956 | 14/25 · +0.03 · 0.32 | 9/25 · −0.185 · 0.495 |
| All months | Ordinary | 18/31 · +0.042 · 0.115 | 20/31 · +0.109 · 0.199 | 17/31 · +0.075 · 0.27 | 97/176 · +0.057 · 0.289 | 95/176 · +0.074 · 0.394 |
| All months | Beat | — | — | — | 21/37 · +0.067 · 0.29 | 20/37 · +0.031 · 0.429 |
| All months | All | 19/32 · +0.051 · 0.112 | 21/32 · +0.114 · 0.202 | 17/32 · +0.042 · 0.272 | 134/240 · +0.051 · 0.294 | 126/240 · +0.035 · 0.422 |

## SPX · %

| Releases | Surprise | 10− → 11 | 10− → D0 | 10− → +1 | Prior → D0 | Prior → +1 |
|---|---|---:|---:|---:|---:|---:|
| 1–8 Jan | Miss | 0/1 · −0.091 · 0.091 | 0/1 · −0.086 · 0.086 | 1/1 · +0.267 · 0.267 | 1/5 · −0.706 · 1.444 | 2/5 · −0.355 · 1.444 |
| 1–8 Jan | Ordinary | 1/4 · −0.088 · 0.154 | 2/4 · −0.036 · 0.344 | 1/4 · −0.791 · 1.113 | 9/13 · +0.754 · 0.886 | 8/13 · +1.045 · 1.332 |
| 1–8 Jan | Beat | 0/1 · −0.373 · 0.373 | 1/1 · +0.299 · 0.299 | 1/1 · +0.872 · 0.872 | 1/1 · +0.708 · 0.708 | 1/1 · +1.283 · 1.283 |
| 1–8 Jan | All | 1/6 · −0.097 · 0.154 | 3/6 · +0.043 · 0.272 | 3/6 · −0.159 · 0.933 | 11/20 · +0.638 · 0.867 | 12/20 · +0.936 · 1.308 |
| All months | Miss | 1/7 · −0.17 · 0.18 | 2/7 · −0.195 · 0.408 | 4/7 · +0.267 · 0.982 | 7/25 · −0.447 · 0.69 | 10/25 · −0.395 · 1.054 |
| All months | Ordinary | 30/64 · −0.023 · 0.22 | 35/64 · +0.091 · 0.364 | 39/64 · +0.203 · 0.798 | 109/176 · +0.257 · 0.638 | 104/176 · +0.291 · 0.921 |
| All months | Beat | 5/9 · +0.015 · 0.216 | 5/9 · +0.236 · 0.533 | 7/9 · +1.131 · 1.131 | 27/37 · +0.502 · 0.725 | 22/37 · +0.768 · 1.283 |
| All months | All | 36/80 · −0.036 · 0.217 | 42/80 · +0.063 · 0.382 | 50/80 · +0.33 · 0.877 | 144/240 · +0.245 · 0.657 | 138/240 · +0.289 · 0.938 |

## Five closest January setups per asset

Each match uses the [24 Dec 2026 state](t7_states.csv), provisional until the last close before 5 Jan. Distances use the [C12 features](../code/common.py) only, without a surprise or an outcome in the metric. [All five matches in both universes](t7_nearest.csv) include each available response. [Pre-event splits](t7_splits.csv) carry the ordinary-print comparison on the same side and an all-print base for the selected date scope. Net leveraged-fund futures positions use reports available by the pre-event mark, from July 2010. For DXY and early SPX closes, the 2y control and position release must predate the close date. Yield marks also exclude same-day positions. The latest CFTC report here is dated 21 Dec and published 23 Dec.

| Market | Rank | Release | PMI error / SD | Distance | 10− → 11 | Prior → D0 | Prior → +1 |
|---|---:|---|---:|---:|---:|---:|---:|
| 2y (bp) | 1 | 2007-01-03 | — | 0.904 | — | −4 | −9 |
| 2y (bp) | 2 | 2010-01-04 | +0.874 | 0.962 | — | −5 | −13 |
| 2y (bp) | 3 | 2018-01-03 | +0.89 | 1.247 | — | +2 | +4 |
| 2y (bp) | 4 | 2014-01-02 | +0.103 | 1.353 | — | +1 | +3 |
| 2y (bp) | 5 | 2016-01-04 | −0.478 | 1.462 | — | −4 | −2 |
| 10y (bp) | 1 | 2007-01-03 | — | 0.830 | — | −1 | −6 |
| 10y (bp) | 2 | 2018-01-03 | +0.89 | 0.910 | — | −2 | 0 |
| 10y (bp) | 3 | 2016-01-04 | −0.478 | 0.960 | — | −3 | −2 |
| 10y (bp) | 4 | 2023-01-04 | −0.054 | 0.976 | +2.1 | −10 | −8 |
| 10y (bp) | 5 | 2026-01-05 | −0.229 | 1.099 | −0.6 | −2 | −1 |
| DXY (%) | 1 | 2016-01-04 | −0.478 | 0.637 | — | +0.243 | +0.781 |
| DXY (%) | 2 | 2022-01-04 | −0.695 | 0.693 | — | +0.052 | −0.052 |
| DXY (%) | 3 | 2017-01-03 | +0.548 | 0.707 | — | +0.801 | +0.303 |
| DXY (%) | 4 | 2015-01-02 | −1.081 | 0.847 | — | +0.897 | +1.23 |
| DXY (%) | 5 | 2010-01-04 | +0.874 | 1.029 | — | −0.424 | −0.308 |
| SPX (%) | 1 | 2007-01-03 | — | 1.050 | — | −0.12 | +0.003 |
| SPX (%) | 2 | 2014-01-02 | +0.103 | 1.093 | — | −0.886 | −0.919 |
| SPX (%) | 3 | 2013-01-02 | +0.251 | 1.142 | — | +2.54 | +2.326 |
| SPX (%) | 4 | 2022-01-04 | −0.695 | 1.176 | −0.441 | −0.063 | −2.001 |
| SPX (%) | 5 | 2012-01-03 | +0.288 | 1.288 | — | +1.547 | +1.566 |

## Price clocks and missing marks

- **Daily.** The [Fed H.15](https://www.federalreserve.gov/releases/h15/) and [Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates) constant maturities use published market dates. Yahoo SPX and DX-Y.NYB use exchange dates. Two absent 2016 DXY marks match in independent public archives before any lag is calculated. All four markets end on 24 Dec 2026 and have valid 22–24 Dec closes. Christmas is closed. [Daily inputs](../code/common.py) and [validation](../code/t8.py).
- **10y.** The [TradingView hourly archive](https://github.com/Seggov/seasonal-market-dashboard/blob/58b54c115ee12efc48376831b5def3e272057baf/data/US10Y_1h.csv) spans 2 Jan 2019 through 9 Sep 2026 NY, covering 93 first hours. Use bars starting at 09:00 and 10:00, then 16:00 for the 17:00 close. Missing 17:00 on 1 Mar 2022, 1 Jul 2022 and 3 Jul 2023 removes those dates from both closing horizons. Following closes are also missing on 2 Apr 2021, 2 Jul 2021 and 2 Jul 2026. Yahoo ^TNX from 29 Oct to 24 Dec 2026 adds the November and December releases, using bars opening at 09:55, 10:55 and 14:55 for the 15:00 close. Each timed path uses one source throughout. These yields can differ from daily constant maturities.
- **SPX.** [Cash five-minute bars](../code/t8_bars.py) run 25 Jun 2019–21 Jul 2025 and 19 May–24 Dec 2026. Use 09:55 and 10:55 bar opens, then daily SPX closes. Ten releases from Aug 2025 to May 2026 have no verified cash first hour. The 09:30 hourly bar spans the announcement.
- **DXY.** The [archived DX-Y.NYB](https://github.com/mm01rahman/AFRP-Datasets/blob/dfd18955373d9e549a706462b512d9a270c311fe/raw/dxy/dxy_1h_raw.csv) and direct Yahoo hourly tape run 8 Mar 2024–24 Dec 2026. Use the 09:00 and 10:00 bar opens, then daily DXY closes. The 2 Feb 2026 beat lacks both hourly quotes. No large beat has a timed DXY path. The 24 Dec early session also lacks exact hourly marks on this clock. No ISM release falls on that date.
- **Sources wanted.** ISM's original online release schedule, a public intraday US 2y cash yield series, earlier and missing intraday 10y, SPX and DXY marks, and original time-stamped survey vintages to check later edits. The ISM host was outside the allowed list.
