# FOMC minutes · public release windows

[Event list, votes and source links](../code/t8_calendar.csv) · [Observed paths](t8_releases.csv) · [All groups](t8_groups.csv) · [22–25 December audit](t8_check.csv)

The Board [schedules](https://www.federalreserve.gov/newsevents/2026-december.htm) the 8–9 December meeting minutes for **30 December 2026 at 14:00 New York**. The [statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm) records a 25 bp increase and a 12–0 vote. No consensus measure or surprise score.

## Reading the tables

Each cell contains **n / % strictly higher / median change / median absolute change**. A flat move counts in n. A dash means no qualifying observations. Ordinary observations use other trading dates with the same marks in the available period. Other economic news and policy decisions can occur on those dates or on a minutes day. Daily figures include the morning before publication. Daily and intraday populations overlap and are never pooled.

- **Prior → D0 or +1** uses the last close before the release to the release-date close or the next market close, cumulative. Yield changes in bp are 100 × the change in percentage points. Index changes in % are simple returns. Historical period 1 January 2004 through 24 December 2026. Every daily series ends 24 December.
- **14− → 15, D0 or +1** starts with the last bar ending immediately before 14:00 New York. The end is the last bar through 15:00, the same day's close or the next close. The Board's press notices confirm 14:00 on all dates with intraday observations. The 10 April 2013 [09:00 release](https://www.federalreserve.gov/newsevents/pressreleases/monetary20130410a.htm) appears only in daily comparisons. H.15 does not supply intraday yields.
- **Groups** overlap across dimensions. Hiking means the last nonzero change at or before the underlying meeting was positive, including subsequent holds until a cut. This includes extended plateaus and avoids inferring a final hike date from future decisions. The [C12 decision history](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/events.csv) supplies target changes, with the [15 March 2020 emergency cut](https://www.federalreserve.gov/monetarypolicy/fomcminutes20200315.htm) added. Dissent means at least one vote against the meeting's policy action, irrespective of direction. Appended calls released together count once. The Fed's historical and current calendars and individual voting lines are linked in the event list. The 26 December–8 January filter uses **release** dates, inclusive. Eight of those 21 releases were in hiking regimes, all eight in January. Story unknown.
- **Missing marks** stay missing. The 11 November 2004 release fell on a US bond holiday. The prior yield and next dated mark are shown separately. Both cumulative yield reactions remain missing. Intraday +1 comparisons require a same-day close in both the release and ordinary samples. This excludes eight ordinary 10y paths with a following mark but no 17:00 close on the first day. The 3 July 2024 [14:00 release](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240703a.htm) followed the 13:00 NYSE close. The release-day reaction is withheld across all four markets because a subsequent daily mark is unconfirmed. SPX +1 then starts at the 13:00 pre-release close. The other +1 comparisons start on 2 July. Calendar-checked prices retain genuine DXY and Treasury marks on some stock-market holidays.
- **Year turn** uses the final dated mark on or before 31 December if the 31st is closed. Every release window spanning New Year starts at that mark, so the first leg is zero and the second is the full displayed move. The event file gives each split and anchor. Ordinary +1 controls starting before the last December close and ending in January are excluded. No return crosses an unobserved session.

## 2y · bp

| Sample | Prior → D0 | Prior → +1 | 14− → 15 | 14− → D0 | 14− → +1 |
|---|---:|---:|---:|---:|---:|
| ordinary days | 5,566 / 42.3 / 0.00 / 2.00 | 5,543 / 45.0 / 0.00 / 3.00 | — | — | — |
| all minutes | 182 / 43.4 / 0.00 / 2.00 | 183 / 37.2 / 0.00 / 4.00 | — | — | — |
| hiking | 75 / 40.0 / 0.00 / 3.00 | 76 / 39.5 / −0.50 / 4.50 | — | — | — |
| other regime | 107 / 45.8 / 0.00 / 2.00 | 107 / 35.5 / 0.00 / 3.00 | — | — | — |
| 26 Dec–8 Jan | 21 / 42.9 / 0.00 / 2.00 | 21 / 52.4 / 1.00 / 4.00 | — | — | — |
| outside turn | 161 / 43.5 / 0.00 / 2.00 | 162 / 35.2 / 0.00 / 3.00 | — | — | — |
| dissent | 76 / 43.4 / 0.00 / 2.00 | 76 / 36.8 / 0.00 / 3.50 | — | — | — |
| unanimous | 106 / 43.4 / 0.00 / 2.50 | 107 / 37.4 / 0.00 / 4.00 | — | — | — |

## 10y · bp

| Sample | Prior → D0 | Prior → +1 | 14− → 15 | 14− → D0 | 14− → +1 |
|---|---:|---:|---:|---:|---:|
| ordinary days | 5,566 / 45.4 / 0.00 / 3.00 | 5,543 / 46.0 / 0.00 / 4.00 | 1,849 / 48.3 / 0.00 / 0.51 | 1,841 / 49.7 / 0.00 / 0.90 | 1,792 / 50.2 / 0.17 / 3.61 |
| all minutes | 182 / 51.1 / 1.00 / 3.00 | 183 / 48.6 / 0.00 / 5.00 | 62 / 53.2 / 0.20 / 1.15 | 62 / 41.9 / 0.00 / 1.15 | 56 / 55.4 / 0.46 / 3.04 |
| hiking | 75 / 44.0 / −1.00 / 3.00 | 76 / 50.0 / 0.50 / 4.00 | 25 / 56.0 / 0.40 / 1.10 | 25 / 44.0 / 0.00 / 1.07 | 24 / 75.0 / 3.10 / 4.39 |
| other regime | 107 / 56.1 / 1.00 / 3.00 | 107 / 47.7 / 0.00 / 5.00 | 37 / 51.4 / 0.10 / 1.20 | 37 / 40.5 / 0.00 / 1.20 | 32 / 40.6 / −0.95 / 2.53 |
| 26 Dec–8 Jan | 21 / 47.6 / 0.00 / 5.00 | 21 / 61.9 / 3.00 / 7.00 | 7 / 42.9 / −1.00 / 1.10 | 7 / 28.6 / −1.00 / 1.75 | 5 / 100.0 / 3.20 / 3.20 |
| outside turn | 161 / 51.6 / 1.00 / 3.00 | 162 / 46.9 / 0.00 / 5.00 | 55 / 54.5 / 0.20 / 1.20 | 55 / 43.6 / 0.00 / 1.10 | 51 / 51.0 / 0.20 / 3.00 |
| dissent | 76 / 57.9 / 2.00 / 3.00 | 76 / 55.3 / 1.50 / 5.00 | 20 / 65.0 / 0.47 / 0.97 | 20 / 50.0 / 0.15 / 1.00 | 18 / 66.7 / 2.19 / 2.54 |
| unanimous | 106 / 46.2 / 0.00 / 3.00 | 107 / 43.9 / −1.00 / 5.00 | 42 / 47.6 / 0.00 / 1.20 | 42 / 38.1 / −0.50 / 1.23 | 38 / 50.0 / −0.05 / 3.05 |

## DXY · %

| Sample | Prior → D0 | Prior → +1 | 14− → 15 | 14− → D0 | 14− → +1 |
|---|---:|---:|---:|---:|---:|
| ordinary days | 5,613 / 49.6 / 0.000 / 0.269 | 5,590 / 50.2 / 0.010 / 0.390 | 672 / 47.5 / −0.003 / 0.035 | 672 / 47.2 / −0.003 / 0.036 | 670 / 53.0 / 0.021 / 0.245 |
| all minutes | 183 / 52.5 / 0.025 / 0.260 | 184 / 45.7 / −0.046 / 0.434 | 21 / 57.1 / 0.017 / 0.082 | 21 / 66.7 / 0.017 / 0.089 | 21 / 61.9 / 0.073 / 0.127 |
| hiking | 76 / 50.0 / 0.010 / 0.256 | 77 / 51.9 / 0.033 / 0.378 | 5 / 80.0 / 0.092 / 0.092 | 5 / 80.0 / 0.089 / 0.089 | 5 / 80.0 / 0.172 / 0.172 |
| other regime | 107 / 54.2 / 0.072 / 0.264 | 107 / 41.1 / −0.100 / 0.464 | 16 / 50.0 / 0.007 / 0.074 | 16 / 62.5 / 0.009 / 0.084 | 16 / 56.2 / 0.025 / 0.109 |
| 26 Dec–8 Jan | 21 / 57.1 / 0.204 / 0.338 | 21 / 57.1 / 0.223 / 0.498 | 2 / 100.0 / 0.025 / 0.025 | 2 / 100.0 / 0.026 / 0.026 | 2 / 100.0 / 0.088 / 0.088 |
| outside turn | 162 / 51.9 / 0.022 / 0.256 | 163 / 44.2 / −0.072 / 0.430 | 19 / 52.6 / 0.003 / 0.092 | 19 / 63.2 / 0.002 / 0.098 | 19 / 57.9 / 0.032 / 0.172 |
| dissent | 76 / 64.5 / 0.124 / 0.364 | 76 / 48.7 / 0.000 / 0.456 | 12 / 75.0 / 0.040 / 0.096 | 12 / 75.0 / 0.041 / 0.095 | 12 / 75.0 / 0.088 / 0.108 |
| unanimous | 107 / 43.9 / −0.027 / 0.221 | 108 / 43.5 / −0.060 / 0.401 | 9 / 33.3 / −0.025 / 0.066 | 9 / 55.6 / 0.001 / 0.077 | 9 / 44.4 / −0.097 / 0.308 |

## SPX · %

| Sample | Prior → D0 | Prior → +1 | 14− → 15 | 14− → D0 | 14− → +1 |
|---|---:|---:|---:|---:|---:|
| ordinary days | 5,598 / 54.6 / 0.071 / 0.503 | 5,575 / 56.8 / 0.160 / 0.752 | 1,611 / 53.6 / 0.018 / 0.125 | 1,611 / 52.2 / 0.019 / 0.207 | 1,605 / 54.2 / 0.081 / 0.619 |
| all minutes | 183 / 53.0 / 0.055 / 0.464 | 184 / 54.3 / 0.096 / 0.766 | 53 / 60.4 / 0.036 / 0.143 | 53 / 54.7 / 0.057 / 0.210 | 53 / 54.7 / 0.062 / 0.627 |
| hiking | 76 / 50.0 / −0.004 / 0.412 | 77 / 50.6 / 0.003 / 0.597 | 22 / 54.5 / 0.004 / 0.246 | 22 / 40.9 / −0.022 / 0.204 | 22 / 59.1 / 0.172 / 0.790 |
| other regime | 107 / 55.1 / 0.088 / 0.513 | 107 / 57.0 / 0.141 / 0.951 | 31 / 64.5 / 0.048 / 0.129 | 31 / 64.5 / 0.133 / 0.210 | 31 / 51.6 / 0.038 / 0.604 |
| 26 Dec–8 Jan | 21 / 47.6 / −0.021 / 0.706 | 21 / 52.4 / 0.003 / 1.142 | 6 / 50.0 / −0.119 / 0.195 | 6 / 16.7 / −0.209 / 0.290 | 6 / 33.3 / −0.938 / 0.962 |
| outside turn | 162 / 53.7 / 0.069 / 0.445 | 163 / 54.6 / 0.122 / 0.715 | 47 / 61.7 / 0.036 / 0.143 | 47 / 59.6 / 0.093 / 0.189 | 47 / 57.4 / 0.101 / 0.607 |
| dissent | 76 / 60.5 / 0.151 / 0.419 | 76 / 57.9 / 0.274 / 0.803 | 14 / 64.3 / 0.093 / 0.161 | 14 / 71.4 / 0.184 / 0.227 | 14 / 64.3 / 0.114 / 0.782 |
| unanimous | 107 / 47.7 / −0.031 / 0.502 | 108 / 51.9 / 0.065 / 0.690 | 39 / 59.0 / 0.008 / 0.139 | 39 / 48.7 / −0.009 / 0.189 | 39 / 51.3 / 0.054 / 0.627 |

## Five nearest past states per market

Each search uses the 24 December 2026 close as a provisional reference for the upcoming minutes. It includes all earlier release dates with both daily outcomes. [State values](t8_states.csv), [pre-event comparisons with n and all-minutes rates](t8_splits.csv) and [distances, blocks and subsequent reactions](t8_nearest.csv) use the common C12 definitions. The CFTC report as of 21 December was published 23 December. The historical leveraged-fund split starts with reports published from July 2010. No historical positions have been backfilled. The split columns labelled `base` include all available reactions, and `known` uses the subset with that feature observed.

| Market | Rank | Release | Distance | Prior → D0 | Prior → +1 | 14− → 15 NY |
|---|---:|---|---:|---:|---:|---:|
| 2y | 1 | 2026-07-08 | 0.488 | +2.0 bp | −3.0 bp | — |
| 2y | 2 | 2005-07-21 | 0.512 | +6.0 bp | +2.0 bp | — |
| 2y | 3 | 2006-04-18 | 0.518 | −7.0 bp | −5.0 bp | — |
| 2y | 4 | 2005-10-11 | 0.551 | +4.0 bp | +6.0 bp | — |
| 2y | 5 | 2021-10-13 | 0.558 | +2.0 bp | +1.0 bp | — |
| 10y | 1 | 2026-04-08 | 0.464 | −4.0 bp | −4.0 bp | +1.2 bp |
| 10y | 2 | 2025-05-28 | 0.491 | +4.0 bp | +0.0 bp | −1.2 bp |
| 10y | 3 | 2026-07-08 | 0.501 | +1.0 bp | −1.0 bp | −1.0 bp |
| 10y | 4 | 2025-02-19 | 0.545 | −2.0 bp | −5.0 bp | −2.1 bp |
| 10y | 5 | 2006-04-18 | 0.630 | −2.0 bp | +3.0 bp | — |
| DXY | 1 | 2021-11-24 | 0.417 | +0.363% | −0.415% | — |
| DXY | 2 | 2016-11-23 | 0.465 | +0.653% | +0.445% | — |
| DXY | 3 | 2005-07-21 | 0.571 | −0.459% | +0.336% | — |
| DXY | 4 | 2019-07-10 | 0.621 | −0.400% | −0.451% | — |
| DXY | 5 | 2021-10-13 | 0.650 | −0.466% | −0.592% | — |
| SPX | 1 | 2007-04-11 | 0.595 | −0.657% | −0.041% | — |
| SPX | 2 | 2004-11-11 | 0.657 | +0.909% | +1.828% | — |
| SPX | 3 | 2013-01-03 | 0.664 | −0.209% | +0.277% | — |
| SPX | 4 | 2005-05-24 | 0.723 | +0.018% | −0.322% | — |
| SPX | 5 | 2007-10-09 | 0.753 | +0.810% | +0.637% | — |

## Source and timing checks

- US yields use Federal Reserve [H.15 constant maturities](https://www.federalreserve.gov/releases/h15/) and [Treasury daily par yields](https://home.treasury.gov/resource-center/data-chart-center/interest-rates). The Treasury 2y and 10y calendars agree. Their missing NYSE trading dates are Columbus Day or Veterans Day. Daily SPX and DXY use Yahoo's exchange dates and vendor closes. The dollar index is not a Yahoo spot FX pair. Two missing 2016 DXY dates are reconciled to the public daily archives in [the shared code](../code/common.py).
- The 10y first-hour series uses [archived TradingView US10Y](https://github.com/Seggov/seasonal-market-dashboard/blob/58b54c115ee12efc48376831b5def3e272057baf/data/US10Y_1h.csv) from 2 January 2019 to 9 September 2026 NY, with hourly bars starting at 13:00 and 14:00. Requiring a subsequent 15:00 bar excludes truncated sessions. For 61 releases the same source supplies the 17:00 NY closing mark. Six following sessions lack a 16:00–17:00 bar, including shortened sessions. Those endpoints remain blank. The [source description](https://github.com/Seggov/seasonal-market-dashboard/blob/58b54c115ee12efc48376831b5def3e272057baf/data/FUENTES_DATOS.txt) identifies OHLC exports in UTC. The [reconciliation](../code/t8_bars.py) checks 1,913 overlapping 15:00 observations against H.15. These yields can differ from a constant maturity.
- Yahoo **^TNX** supplies one additional observation on 18 November 2026. Its five-minute bars from 29 October through 24 December supply the 13:55 and 14:55 bars. The 15:00 mark is the last full bar and serves as the closing mark on both dates. Each path uses one source throughout. **^TNX** hourly bars start at :20 and the [Kubula archive](https://github.com/Kubula-xu/claude-finance-data/tree/6bc3bfcb8c536e20a879e87ced1e501b06ef34e8/data) also spans 14:00 inside a bar.
- Intraday DXY uses **DX-Y.NYB** hourly closes, bars starting at 13:00 and 14:00 NY, 8 March 2024 through 24 December 2026. The [archived 2024 feed](https://github.com/mm01rahman/AFRP-Datasets/blob/dfd18955373d9e549a706462b512d9a270c311fe/raw/dxy/dxy_1h_raw.csv) matches the later Yahoo tape to within 0.001 at more than 99.5% of 9,358 overlapping closes. Yahoo's daily DXY close often approximates the end of the first hour. These windows provide little independent information about later trading.
- Intraday cash SPX uses five-minute bars beginning at 13:55 and 14:55 NY in [public IBKR index files](https://github.com/birddograbbit/DecisionTree/tree/2c0b8883213ae826f8ddf203568ff6b1cd292b44/data/raw) from 25 June 2019 through 21 July 2025 and [archived Yahoo bars](https://github.com/Alexduanran/spx-0dte-archive/blob/53495c43bb3c6df82a0ed0462b9ff0fa278f5fb6/features/intraday.csv) from 19 May through 24 December 2026. The UTC stamps of the former are converted to NY time. [Bar checks](../code/t8_bars.py) reconcile all 1,526 IBKR session opens and at least 3,000 overlapping Yahoo closes to 0.001 index point. Every bar is range-checked against its daily cash index. SPX and DXY close windows use their daily vendor closes, including when the last intraday bar differs.
- **Sources wanted.** A verified public 2y cash yield tape, older correctly timed 10y and DXY quotes and the missing cash SPX intervals. An exploratory Yahoo chart request returned HTTP 429. The shared dated market downloads and independently pinned public archives supply the observations used here. Early close bars without an exact endpoint are omitted.
