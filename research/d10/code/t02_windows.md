# 02 · US orders and home sales

[Scan](../stands_out.md) · [Pre-event splits and neighbours](t02_states.md) · [Inputs and retrieval timestamps](t02_sources.csv) · [Survey ledger](t02_surprises.csv) · [Sampled bars](t02_bars.csv) · [Daily windows](t02_daily.csv)

## Which surprise

| 23 Dec NY | Series | Actual | Consensus | Difference | Prior SD (n) | Difference / SD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 08:30 | Core PCE Price Index m/m | 0.2 | 0.2 | 0.0 pp | 0.054 (34) | 0.00 |
| 08:30 | Core orders | -1.5 | 0.7 | −2.2 pp | 0.791 (31) | −2.78 |
| 08:30 | Final GDP Price Index q/q | 2 | 1.9 | +0.1 pp | 0.122 (11) | +0.82 |
| 10:00 | Home sales | 562 | 655 | −93.0 k SAAR | 56.106 (32) | −1.66 |

- Orders mean nondefence capital goods excluding aircraft, m/m. The [ForexFactoryScraper calendar](https://github.com/amedrycki/ForexFactoryScraper/blob/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) has core durables excluding transport, a different series. Use its USD new home sales (thousand SAAR) and inflation figures from 2007 through the November 2026 releases.
- For orders use the Investing.com calendar archived by XAUUSD-Calendar-Agent from October 2013 to June 2026. Keep only 08:30 New York advance prints with a forecast, checked against Forex Factory durable goods dates. Fill 5 missing forecasts from pre-release obeya economic calendars. Use TradingView’s exact series from July 2026. For 23 December, the 07:15 UTC TradingView capture precedes orders and the 21 December QuarkFX Forex Factory capture precedes housing and inflation. Actuals come from the 23 December 20:41 UTC TradingView snapshot. Earlier retrospective surveys may include revisions.
- Divide actual less consensus by the sample SD of that series’ survey errors over the preceding three calendar years, excluding the current release. Require 12 previous monthly or eight quarterly observations. Select orders and home sales separately at or below −1.5 SD. No earlier date met both tests.
- A joint morning requires at least one eligible growth release and at least one inflation release before noon NY. Either growth release must miss by any amount and every available inflation release must meet or beat consensus. Include monthly CPI and PPI (headline and core), core PCE and the quarterly GDP price index, by vintage. Count a date once, using the first growth miss and last inflation reading, whichever came later. Other joint dates use the first growth miss if there was one, else the first growth report, and the last inflation reading. These groups can overlap the single-series samples.
- Ordinary means other eligible releases of the same type. All includes the selected dates. Keep 23 December separate throughout. Every reaction is descriptive. Simultaneous GDP, claims and inflation releases can dominate the 08:30 move.

## Intraday

Each line gives **signed median · down count/n · median absolute move** in bp (10y) or % (indices), first to the early mark and then to the close, both from the printed start. NY dates and clocks match within rows. The single 23 December print uses its own observed path. A dash means no qualifying path.

| Release · asset / history | Print / NY marks | Selected | Ordinary | All | 23 Dec 2026 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Core orders · 10y<br>28 Jan 2025–25 Sep 2026 | 08:30<br>08:20 → 09:20 / 15:00 | −2.9 · 1/1 · 2.9<br>−5.3 · 1/1 · 5.3 | −0.2 · 10/19 · 1.1<br>−0.2 · 11/19 · 1.8 | −0.2 · 11/20 · 1.2<br>−0.2 · 12/20 · 1.8 | — (0) |
| Core orders · DXY<br>28 Jan 2025–25 Sep 2026 | 08:30<br>08:00 → 09:00 / 17:00 | −0.14 · 1/1 · 0.14<br>−0.31 · 1/1 · 0.31 | +0.04 · 8/19 · 0.08<br>+0.04 · 9/19 · 0.22 | +0.03 · 9/20 · 0.08<br>+0.01 · 10/20 · 0.23 | — (0) |
| Core orders · 10y<br>27 Oct 2026–25 Nov 2026 | 08:30<br>08:30 → 09:30 / 15:00 | — (0) | −0.3 · 1/2 · 2.0<br>+0.7 · 1/2 · 0.8 | −0.3 · 1/2 · 2.0<br>+0.7 · 1/2 · 0.8 | −0.4 · 1/1 · 0.4<br>+0.4 · 0/1 · 0.4 |
| Core orders · DXY<br>27 Oct 2026–25 Nov 2026 | 08:30<br>08:30 → 09:30 / 17:00 | — (0) | +0.04 · 0/2 · 0.04<br>0.00 · 1/2 · 0.24 | +0.04 · 0/2 · 0.04<br>0.00 · 1/2 · 0.24 | +0.41 · 0/1 · 0.41<br>+0.33 · 0/1 · 0.33 |
| Home sales · DXY<br>27 Jan 2025–25 Nov 2026 | 10:00<br>10:00 → 11:00 / 17:00 | −0.01 · 1/1 · 0.01<br>−0.52 · 1/1 · 0.52 | −0.03 · 11/19 · 0.06<br>+0.03 · 9/19 · 0.15 | −0.03 · 12/20 · 0.06<br>+0.01 · 10/20 · 0.16 | −0.04 · 1/1 · 0.04<br>−0.13 · 1/1 · 0.13 |
| Home sales · SPX<br>27 Jan 2025–24 Sep 2026 | 10:00<br>09:30 → 10:30 / 16:00 | −0.17 · 1/1 · 0.17<br>+0.36 · 0/1 · 0.36 | +0.13 · 5/17 · 0.30<br>+0.01 · 8/17 · 0.28 | +0.13 · 6/18 · 0.24<br>+0.01 · 8/18 · 0.32 | — (0) |
| Home sales · 10y<br>27 Oct 2026–25 Nov 2026 | 10:00<br>10:00 → 11:00 / 15:00 | — (0) | −2.1 · 2/2 · 2.1<br>+0.2 · 1/2 · 1.0 | −2.1 · 2/2 · 2.1<br>+0.2 · 1/2 · 1.0 | −0.6 · 1/1 · 0.6<br>−0.4 · 1/1 · 0.4 |
| Home sales · SPX<br>27 Oct 2026–25 Nov 2026 | 10:00<br>10:00 → 11:00 / 16:00 | — (0) | −0.15 · 1/2 · 0.47<br>+1.17 · 0/2 · 1.17 | −0.15 · 1/2 · 0.47<br>+1.17 · 0/2 · 1.17 | −0.32 · 1/1 · 0.32<br>+0.48 · 0/1 · 0.48 |
| Joint morning · 10y<br>27 Feb 2025–26 Aug 2026 | 08:30<br>08:20 → 09:20 / 15:00 | +0.4 · 1/2 · 1.8<br>+2.7 · 0/2 · 2.7 | +0.2 · 3/6 · 2.1<br>−1.0 · 3/6 · 1.9 | +0.2 · 4/8 · 2.0<br>+0.9 · 3/8 · 2.1 | — (0) |
| Joint morning · DXY<br>27 Feb 2025–26 Aug 2026 | 08:30<br>08:00 → 09:00 / 17:00 | +0.04 · 1/2 · 0.08<br>+0.29 · 0/2 · 0.29 | +0.01 · 3/6 · 0.13<br>−0.05 · 4/6 · 0.28 | +0.04 · 4/8 · 0.12<br>+0.06 · 4/8 · 0.28 | — (0) |
| Joint morning · DXY<br>13 Jan 2026–20 Feb 2026 | 10:00<br>10:00 → 11:00 / 17:00 | — (0) | −0.05 · 1/2 · 0.15<br>+0.04 · 1/2 · 0.16 | −0.05 · 1/2 · 0.15<br>+0.04 · 1/2 · 0.16 | — (0) |
| Joint morning · SPX<br>13 Jan 2026–20 Feb 2026 | 10:00<br>09:30 → 10:30 / 16:00 | — (0) | +0.12 · 1/2 · 0.49<br>+0.39 · 1/2 · 0.58 | +0.12 · 1/2 · 0.49<br>+0.39 · 1/2 · 0.58 | — (0) |
| Joint morning · 10y<br>25 Nov 2026–25 Nov 2026 | 08:30<br>08:30 → 09:30 / 15:00 | — (0) | −2.2 · 1/1 · 2.2<br>−0.2 · 1/1 · 0.2 | −2.2 · 1/1 · 2.2<br>−0.2 · 1/1 · 0.2 | −0.4 · 1/1 · 0.4<br>+0.4 · 0/1 · 0.4 |
| Joint morning · DXY<br>25 Nov 2026–25 Nov 2026 | 08:30<br>08:30 → 09:30 / 17:00 | — (0) | 0.00 · 0/1 · 0.00<br>−0.24 · 1/1 · 0.24 | 0.00 · 0/1 · 0.00<br>−0.24 · 1/1 · 0.24 | +0.41 · 0/1 · 0.41<br>+0.33 · 0/1 · 0.33 |

Yahoo Finance 5-minute data uses the bar ending immediately before the print through +60 minutes. Older hourly data starts up to 30 minutes early and ends 30–60 minutes afterwards. TNX uses the last bar through 15:00, DXY the 17:00 mark and SPX the 16:00 cash close. A 10:00 release cannot be aligned to the hourly TNX grid at +30 to +60. At 08:30 the cash equity market is closed. No intraday 2y yield was verified. Incomplete paths are omitted from this table only. The frozen bar extract allows replay after Yahoo’s lookback expires.

## Daily comparison

**Prior close → release-day (D0) / next trading close (+1)**, both cumulative. Keep dates with an intraday measurement in the daily comparison. Cells give signed median · down count/n · median absolute move in bp for Treasury CMTs near 15:30 and % for indices. DXY uses the vendor daily mark through 15 Dec 2026 and 17:00 NY from 16 Dec. SPX uses the cash close. Dates are the release spans in the retention table below.

| Release | Mark | Selected | Ordinary | All |
| --- | ---: | ---: | ---: | ---: |
| Core orders | 2y D0 | −1.0 · 2/2 · 1.0 | +1.0 · 43/137 · 2.0 | +1.0 · 45/139 · 2.0 |
| Core orders | 2y +1 | −5.0 · 2/2 · 5.0 | 0.0 · 53/137 · 3.0 | 0.0 · 55/139 · 3.0 |
| Core orders | 10y D0 | −2.5 · 2/2 · 2.5 | 0.0 · 59/137 · 3.0 | 0.0 · 61/139 · 3.0 |
| Core orders | 10y +1 | −5.5 · 2/2 · 5.5 | 0.0 · 65/137 · 3.0 | 0.0 · 67/139 · 3.0 |
| Core orders | DXY D0 | −0.29 · 2/2 · 0.29 | +0.05 · 61/137 · 0.26 | +0.05 · 63/139 · 0.26 |
| Core orders | DXY +1 | +0.21 · 1/2 · 0.51 | +0.02 · 66/137 · 0.35 | +0.02 · 67/139 · 0.35 |
| Core orders | SPX D0 | +0.56 · 0/2 · 0.56 | +0.06 · 62/137 · 0.46 | +0.06 · 62/139 · 0.47 |
| Core orders | SPX +1 | +1.92 · 0/2 · 1.92 | +0.26 · 48/137 · 0.59 | +0.27 · 48/139 · 0.59 |
| Home sales | 2y D0 | 0.0 · 6/15 · 1.0 | 0.0 · 77/208 · 2.0 | 0.0 · 83/223 · 2.0 |
| Home sales | 2y +1 | −1.0 · 10/15 · 2.0 | 0.0 · 97/208 · 3.0 | 0.0 · 107/223 · 3.0 |
| Home sales | 10y D0 | −1.0 · 10/15 · 3.0 | 0.0 · 94/208 · 3.0 | 0.0 · 104/223 · 3.0 |
| Home sales | 10y +1 | −3.0 · 10/15 · 4.0 | 0.0 · 97/208 · 4.0 | 0.0 · 107/223 · 4.0 |
| Home sales | DXY D0 | −0.18 · 9/15 · 0.22 | +0.01 · 99/208 · 0.26 | +0.01 · 108/223 · 0.26 |
| Home sales | DXY +1 | −0.16 · 11/15 · 0.44 | +0.06 · 95/208 · 0.30 | +0.04 · 106/223 · 0.30 |
| Home sales | SPX D0 | −0.22 · 9/15 · 0.30 | +0.08 · 93/208 · 0.51 | +0.06 · 102/223 · 0.48 |
| Home sales | SPX +1 | −0.23 · 10/15 · 0.44 | +0.23 · 87/208 · 0.73 | +0.18 · 97/223 · 0.73 |
| Joint morning | 2y D0 | +2.0 · 3/15 · 2.0 | 0.0 · 17/46 · 2.0 | +1.0 · 20/61 · 2.0 |
| Joint morning | 2y +1 | +2.0 · 6/15 · 3.0 | −0.5 · 23/46 · 3.0 | 0.0 · 29/61 · 3.0 |
| Joint morning | 10y D0 | 0.0 · 5/15 · 3.0 | 0.0 · 19/46 · 3.0 | 0.0 · 24/61 · 3.0 |
| Joint morning | 10y +1 | −1.0 · 8/15 · 4.0 | −2.0 · 25/46 · 4.0 | −1.0 · 33/61 · 4.0 |
| Joint morning | DXY D0 | +0.02 · 7/15 · 0.35 | +0.07 · 21/46 · 0.27 | +0.07 · 28/61 · 0.27 |
| Joint morning | DXY +1 | −0.02 · 8/15 · 0.41 | +0.01 · 23/46 · 0.28 | −0.01 · 31/61 · 0.28 |
| Joint morning | SPX D0 | +0.23 · 7/15 · 0.54 | +0.14 · 20/46 · 0.55 | +0.17 · 27/61 · 0.54 |
| Joint morning | SPX +1 | +0.40 · 4/15 · 0.70 | +0.19 · 17/46 · 0.71 | +0.27 · 21/61 · 0.70 |

## How much of the 10y move remained

For each date keep only the portion of the D0 move still present in its original direction at +1, capped at the original magnitude. Divide the sum retained by the sum of absolute D0 bp. An extension counts as fully retained, a reversal as zero, and a flat day adds no bp. Same prior-close anchor for both endpoints.

| Release | History | Selected | Ordinary | All |
| --- | ---: | ---: | ---: | ---: |
| Core orders | 28 Oct 2014–25 Nov 2026 | 5/5 bp = 100% (n=2) | 266/435 bp = 61% (n=137) | 271/440 bp = 62% (n=139) |
| Home sales | 28 Jan 2008–25 Nov 2026 | 42/58 bp = 72% (n=15) | 569/841 bp = 68% (n=208) | 611/899 bp = 68% (n=223) |
| Joint morning | 26 Nov 2008–25 Nov 2026 | 29/50 bp = 58% (n=15) | 114/167 bp = 68% (n=46) | 143/217 bp = 66% (n=61) |
