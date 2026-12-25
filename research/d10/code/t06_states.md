# 06 · FX touch windows over the turn

[Scan](../stands_out.md) · [Conventions and sources](README.md) · [Event ledger](t06_events.csv) · [All splits](t06_splits.csv) · [Nearest observations](t06_nearest.csv) · [Reference states](t06_targets.csv)

Cells give **median outcomes in the printed order (n)**. A shared n applies to every horizon in that cell. Unavailable controls enter neither side. A/B means above / at or below the 50- then 200-session mean. Net k is the named futures contract in thousands. Brent and gold use managed money. Other available nets are leveraged funds. The 2y columns are bp. The RV ratio uses the preceding 252 daily estimates. The reference is the last available setup for comparison. Each row below it is an earlier event with complete outcomes, ranked using only the prior state.

## EURUSD

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. OANDA NY sessions.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +1.04 (5425) / −0.99 (5425) |  |  |
| 5-session move | +1.12 / −1.21 (8) | +1.35 / −1.04 (13) | — / — (0) |
| 21-session move | +1.28 / −1.18 (13) | +1.06 / −1.34 (8) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +0.48 / −2.59 (2) | +1.31 / −1.07 (18) | +1.13 / −1.25 (1) |
| 21-session z | +1.02 / −0.55 (3) | +1.28 / −1.18 (15) | +0.75 / −1.84 (3) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +1.28 / −1.25 (11) | +1.06 / −0.93 (10) | Mean |
| 200-session mean | +1.28 / −1.18 (11) | +0.92 / −1.42 (10) | Mean |
| 2y over 5 marks | +0.91 / −1.44 (11) | +1.31 / −0.93 (10) | 0 bp |
| 2y over 21 marks | +1.40 / −0.90 (12) | +1.10 / −1.25 (9) | 0 bp |
| 20-day RV | +1.35 / −1.25 (11) | +1.06 / −1.11 (10) | 1× |
| Futures net | +1.35 / −1.04 (3) | +0.91 / −1.25 (13) | 0 |
| Net percentile | +1.35 / −1.04 (5) | +0.91 / −1.25 (11) | 50th |
| Weekly net change | +1.10 / −1.28 (9) | +0.91 / −1.25 (7) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | +0.10 / −2.60 | BB | +15.0 / +23.0 | 1.34 | −80.1 | 1.0 | — | — | — |
| 1 | 2021-12-23 | −0.03 / +1.13 | BB | +7.0 / +11.0 | 1.09 | −53.6 | 43.6 | 0.84 | 2021-12-24 · 11 sessions to 2022-01-07 | +0.52 / −0.49 |
| 2 | 2016-12-23 | +0.04 / −0.93 | BB | −6.0 / +10.0 | 1.26 | −104.9 | 38.5 | 0.90 | 2016-12-27 · 8 sessions to 2017-01-06 | +1.93 / −1.10 |
| 3 | 2011-12-23 | 0.00 / −2.28 | BB | +4.0 / +2.0 | 0.78 | −84.8 | 6.7 | 0.91 | 2011-12-26 · 10 sessions to 2012-01-06 | +0.31 / −2.65 |
| 4 | 2010-12-23 | −0.98 / −1.66 | BA | +1.0 / +22.0 | 1.06 | −29.7 | 22.6 | 1.00 | 2010-12-24 · 11 sessions to 2011-01-07 | +2.44 / −1.59 |
| 5 | 2024-12-23 | −0.99 / −0.12 | BB | +5.0 / −4.0 | 1.42 | −38.2 | 6.7 | 1.04 | 2024-12-24 · 10 sessions to 2025-01-08 | +0.50 / −1.75 |

## USDJPY

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. OANDA NY sessions.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +1.08 (5425) / −1.06 (5425) |  |  |
| 5-session move | +0.88 / −0.96 (15) | +0.60 / −2.44 (6) | — / — (0) |
| 21-session move | +0.69 / −1.09 (11) | +1.20 / −1.64 (10) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +0.17 / −3.05 (3) | +0.81 / −1.32 (14) | +1.61 / −1.04 (4) |
| 21-session z | +1.69 / −1.54 (5) | +0.38 / −1.34 (12) | +0.89 / −1.33 (4) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.78 / −0.92 (14) | +1.47 / −1.73 (7) | Mean |
| 200-session mean | +0.78 / −0.92 (12) | +0.93 / −1.89 (9) | Mean |
| 2y over 5 marks | +1.29 / −1.09 (11) | +0.62 / −1.66 (10) | 0 bp |
| 2y over 21 marks | +0.74 / −1.81 (12) | +0.88 / −0.96 (9) | 0 bp |
| 20-day RV | +1.09 / −1.93 (13) | +0.59 / −0.85 (8) | 1× |
| Futures net | +0.49 / −1.89 (3) | +0.88 / −1.54 (13) | 0 |
| Net percentile | +0.69 / −1.76 (6) | +0.81 / −1.32 (10) | 50th |
| Weekly net change | +1.09 / −1.54 (9) | +0.27 / −1.59 (7) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | −0.22 / +1.59 | AA | +15.0 / +23.0 | 0.52 | −18.2 | 72.9 | — | — | — |
| 1 | 2019-12-23 | −0.15 / +0.68 | AA | −1.0 / +4.0 | 0.81 | −13.3 | 67.2 | 0.80 | 2019-12-24 · 10 sessions to 2020-01-08 | +0.27 / −1.59 |
| 2 | 2017-12-22 | +0.60 / +1.87 | AA | +7.0 / +17.0 | 0.75 | −78.0 | 19.4 | 0.81 | 2017-12-26 · 9 sessions to 2018-01-08 | +0.08 / −1.09 |
| 3 | 2016-12-23 | −0.49 / +3.53 | AA | −6.0 / +10.0 | 1.06 | −34.7 | 65.3 | 0.90 | 2016-12-27 · 8 sessions to 2017-01-06 | +1.09 / −1.93 |
| 4 | 2006-12-22 | +0.58 / +2.21 | AA | −2.0 / −3.0 | 0.71 | — | — | 0.90 | 2006-12-26 · 9 sessions to 2007-01-08 | +0.69 / −0.74 |
| 5 | 2021-12-23 | +0.63 / −0.86 | AA | +7.0 / +11.0 | 1.43 | −21.4 | 34.1 | 0.98 | 2021-12-24 · 11 sessions to 2022-01-07 | +1.69 / −0.11 |

## USDCHF

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. OANDA NY sessions.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +1.05 (5425) / −1.11 (5425) |  |  |
| 5-session move | +1.18 / −1.48 (10) | +0.82 / −1.63 (11) | — / — (0) |
| 21-session move | +0.68 / −1.65 (7) | +1.04 / −1.49 (14) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +1.93 / −3.69 (2) | +0.82 / −1.42 (17) | +2.36 / −1.92 (2) |
| 21-session z | +0.41 / −1.79 (5) | +1.57 / −1.42 (13) | +0.36 / −1.65 (3) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.63 / −1.81 (8) | +1.26 / −1.42 (13) | Mean |
| 200-session mean | +1.18 / −1.26 (10) | +0.82 / −1.56 (11) | Mean |
| 2y over 5 marks | +1.63 / −1.42 (11) | +0.49 / −1.71 (10) | 0 bp |
| 2y over 21 marks | +0.63 / −1.72 (12) | +1.57 / −1.40 (9) | 0 bp |
| 20-day RV | +1.47 / −1.94 (8) | +0.68 / −1.56 (13) | 1× |
| Futures net | +1.44 / −1.48 (8) | +0.68 / −1.15 (8) | 0 |
| Net percentile | +0.55 / −1.71 (10) | +1.88 / −0.60 (6) | 50th |
| Weekly net change | +1.04 / −1.49 (12) | +0.99 / −1.02 (4) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | −0.89 / +3.51 | AA | +15.0 / +23.0 | 1.05 | −13.2 | 21.3 | — | — | — |
| 1 | 2011-12-23 | +0.06 / +1.86 | AA | +4.0 / +2.0 | 0.93 | −0.4 | 30.3 | 0.85 | 2011-12-26 · 10 sessions to 2012-01-06 | +2.27 / −0.65 |
| 2 | 2017-12-22 | −0.15 / +0.75 | AA | +7.0 / +17.0 | 0.85 | −3.2 | 67.2 | 0.88 | 2017-12-26 · 9 sessions to 2018-01-08 | +0.21 / −1.97 |
| 3 | 2009-12-23 | +0.04 / +2.99 | AB | +11.0 / +19.0 | 0.75 | — | — | 1.09 | 2009-12-24 · 10 sessions to 2010-01-08 | +0.32 / −1.65 |
| 4 | 2021-12-23 | −0.11 / −1.68 | BA | +7.0 / +11.0 | 1.18 | −0.5 | 25.2 | 1.17 | 2021-12-24 · 11 sessions to 2022-01-07 | +0.53 / −0.89 |
| 5 | 2007-12-21 | +0.17 / +4.87 | AB | −12.0 / +20.0 | 1.31 | — | — | 1.34 | 2007-12-24 · 10 sessions to 2008-01-08 | +0.36 / −4.57 |

## EURCHF

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. OANDA NY sessions.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +0.51 (5425) / −0.54 (5425) |  |  |
| 5-session move | +0.30 / −0.49 (11) | +0.30 / −1.00 (10) | — / — (0) |
| 21-session move | +0.27 / −0.49 (9) | +0.32 / −0.86 (12) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +0.21 / −1.84 (2) | +0.36 / −0.50 (18) | +0.17 / −1.03 (1) |
| 21-session z | +0.74 / −1.59 (2) | +0.27 / −0.51 (17) | +0.71 / −0.89 (2) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.40 / −0.51 (7) | +0.29 / −0.74 (14) | Mean |
| 200-session mean | +0.43 / −0.41 (8) | +0.27 / −0.84 (13) | Mean |
| 2y over 5 marks | +0.27 / −0.73 (11) | +0.32 / −0.74 (10) | 0 bp |
| 2y over 21 marks | +0.33 / −0.74 (12) | +0.30 / −0.31 (9) | 0 bp |
| 20-day RV | +0.40 / −1.03 (9) | +0.28 / −0.39 (12) | 1× |
| Futures net | — / — (0) | — / — (0) | 0 |
| Net percentile | — / — (0) | — / — (0) | 50th |
| Weekly net change | — / — (0) | — / — (0) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | −0.79 / +0.78 | AB | +15.0 / +23.0 | 0.88 | — | — | — | — | — |
| 1 | 2022-12-23 | +0.19 / +0.89 | AB | +14.0 / −15.0 | 0.58 | — | — | 0.95 | 2022-12-27 · 9 sessions to 2023-01-06 | +0.16 / −0.84 |
| 2 | 2021-12-23 | −0.14 / −0.56 | BB | +7.0 / +11.0 | 1.11 | — | — | 1.02 | 2021-12-24 · 11 sessions to 2022-01-07 | +0.47 / −0.73 |
| 3 | 2017-12-22 | +0.78 / +0.83 | AA | +7.0 / +17.0 | 1.11 | — | — | 1.13 | 2017-12-26 · 9 sessions to 2018-01-08 | +0.40 / −0.51 |
| 4 | 2025-12-23 | −0.56 / −0.27 | BB | 0.0 / −3.0 | 0.69 | — | — | 1.15 | 2025-12-24 · 10 sessions to 2026-01-08 | +0.33 / −0.20 |
| 5 | 2009-12-23 | −1.30 / −1.37 | BB | +11.0 / +19.0 | 0.82 | — | — | 1.20 | 2009-12-24 · 10 sessions to 2010-01-08 | +0.19 / −1.02 |

## AUDUSD

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. OANDA NY sessions.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +1.32 (5425) / −1.34 (5425) |  |  |
| 5-session move | +1.92 / −0.88 (12) | +1.64 / −0.71 (9) | — / — (0) |
| 21-session move | +1.80 / −0.73 (11) | +1.84 / −0.80 (10) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +1.64 / −0.71 (7) | +2.04 / −0.73 (13) | +1.05 / −2.34 (1) |
| 21-session z | +1.64 / −0.89 (5) | +2.07 / −0.70 (12) | +1.32 / −1.05 (4) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +1.95 / −0.71 (10) | +1.64 / −0.89 (11) | Mean |
| 200-session mean | +1.92 / −0.58 (10) | +1.64 / −1.04 (11) | Mean |
| 2y over 5 marks | +2.11 / −0.89 (11) | +1.72 / −0.72 (10) | 0 bp |
| 2y over 21 marks | +2.07 / −0.96 (12) | +1.64 / −0.69 (9) | 0 bp |
| 20-day RV | +1.67 / −1.08 (8) | +1.80 / −0.71 (13) | 1× |
| Futures net | +2.11 / −0.62 (9) | +1.37 / −1.11 (7) | 0 |
| Net percentile | +2.11 / −0.55 (9) | +1.37 / −1.11 (7) | 50th |
| Weekly net change | +1.30 / −1.34 (9) | +2.11 / −1.04 (7) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | +1.86 / −2.00 | BB | +15.0 / +23.0 | 1.18 | +21.4 | 67.2 | — | — | — |
| 1 | 2021-12-23 | +0.83 / +0.68 | BB | +7.0 / +11.0 | 1.25 | −12.8 | 30.3 | 0.69 | 2021-12-24 · 11 sessions to 2022-01-07 | +0.46 / −1.57 |
| 2 | 2011-12-23 | +1.68 / +4.27 | BB | +4.0 / +2.0 | 1.36 | +21.5 | 18.8 | 0.96 | 2011-12-26 · 10 sessions to 2012-01-06 | +2.32 / −1.04 |
| 3 | 2022-12-23 | +0.41 / −0.76 | AB | +14.0 / −15.0 | 1.23 | −5.3 | 50.6 | 1.09 | 2022-12-27 · 9 sessions to 2023-01-06 | +2.58 / −0.38 |
| 4 | 2015-12-23 | +0.03 / −0.31 | AB | −1.0 / +7.0 | 1.07 | +11.0 | 69.7 | 1.10 | 2015-12-24 · 10 sessions to 2016-01-08 | +1.30 / −3.91 |
| 5 | 2013-12-23 | −0.15 / −2.67 | BB | +4.0 / +9.0 | 0.98 | −47.4 | 1.6 | 1.11 | 2013-12-24 · 10 sessions to 2014-01-08 | +0.79 / −1.13 |

## USDCNH

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. OANDA NY sessions.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +0.37 (3779) / −0.39 (3779) |  |  |
| 5-session move | +0.11 / −0.80 (10) | +0.31 / −0.75 (5) | — / — (0) |
| 21-session move | +0.47 / −0.42 (5) | +0.06 / −0.94 (10) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | — / — (0) | +0.09 / −0.96 (13) | — / — (0) |
| 21-session z | −0.02 / −1.68 (2) | +0.13 / −1.04 (10) | +3.47 / −0.21 (1) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.66 / −0.31 (4) | +0.08 / −0.96 (11) | Mean |
| 200-session mean | +0.27 / −1.14 (6) | +0.09 / −0.75 (7) | Mean |
| 2y over 5 marks | +0.15 / −0.62 (8) | +0.08 / −1.12 (7) | 0 bp |
| 2y over 21 marks | +0.22 / −0.65 (8) | +0.04 / −0.96 (7) | 0 bp |
| 20-day RV | +0.17 / −1.12 (7) | +0.07 / −0.85 (6) | 1× |
| Futures net | — / — (0) | — / — (0) | 0 |
| Net percentile | — / — (0) | — / — (0) | 50th |
| Weekly net change | — / — (0) | — / — (0) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | −0.14 / +0.65 | AB | +15.0 / +23.0 | 0.73 | — | — | — | — | — |
| 1 | 2011-12-23 | −0.39 / −0.77 | B– | +4.0 / +2.0 | — | — | — | 1.25 | 2011-12-26 · 10 sessions to 2012-01-06 | +0.31 / −0.65 |
| 2 | 2021-12-23 | −0.08 / −0.31 | BB | +7.0 / +11.0 | 0.76 | — | — | 1.25 | 2021-12-24 · 11 sessions to 2022-01-07 | +0.35 / −0.59 |
| 3 | 2017-12-22 | −0.63 / −0.22 | BB | +7.0 / +17.0 | 0.79 | — | — | 1.27 | 2017-12-26 · 9 sessions to 2018-01-08 | −0.02 / −1.49 |
| 4 | 2013-12-23 | +0.01 / −0.06 | BB | +4.0 / +9.0 | 0.98 | — | — | 1.28 | 2013-12-24 · 10 sessions to 2014-01-08 | +0.09 / −0.64 |
| 5 | 2012-12-21 | +0.04 / −0.06 | BB | +2.0 / −1.0 | 1.14 | — | — | 1.41 | 2012-12-24 · 10 sessions to 2013-01-08 | +0.17 / −0.40 |

## USDKRW

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. ECB reference proxy, Yahoo daily highs and lows.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +1.01 (4089) / −1.42 (4089) |  |  |
| 5-session move | +0.22 / −2.54 (11) | +1.01 / −1.57 (7) | — / — (0) |
| 21-session move | +0.22 / −2.41 (7) | +0.87 / −1.77 (11) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +0.34 / −1.83 (2) | +0.92 / −2.39 (13) | +0.22 / −2.41 (3) |
| 21-session z | +0.13 / −2.29 (1) | +0.68 / −2.40 (16) | +2.31 / −0.66 (1) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.87 / −2.39 (11) | +0.13 / −2.29 (7) | Mean |
| 200-session mean | +0.87 / −1.36 (9) | +0.12 / −2.56 (9) | Mean |
| 2y over 5 marks | +0.87 / −1.77 (11) | +0.55 / −2.41 (7) | 0 bp |
| 2y over 21 marks | +0.87 / −1.77 (11) | +0.22 / −2.41 (7) | 0 bp |
| 20-day RV | +0.87 / −2.29 (7) | +0.55 / −2.39 (11) | 1× |
| Futures net | — / — (0) | — / — (0) | 0 |
| Net percentile | — / — (0) | — / — (0) | 50th |
| Weekly net change | — / — (0) | — / — (0) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | −0.95 / −0.43 | AB | +18.0 / +22.0 | 0.88 | — | — | — | — | — |
| 1 | 2017-12-22 | −1.05 / −0.68 | BB | +7.0 / +12.0 | 0.79 | — | — | 1.03 | 2017-12-26 · 9 sessions to 2018-01-08 | +0.12 / −1.77 |
| 2 | 2013-12-23 | +0.75 / −0.05 | AB | +3.0 / +9.0 | 0.69 | — | — | 1.09 | 2013-12-24 · 10 sessions to 2014-01-08 | +0.92 / −2.54 |
| 3 | 2009-12-23 | +1.60 / +2.33 | AB | +7.0 / +20.0 | 0.79 | — | — | 1.23 | 2009-12-24 · 10 sessions to 2010-01-08 | −0.12 / −5.30 |
| 4 | 2010-12-23 | +0.07 / +0.63 | AB | −3.0 / +16.0 | 1.12 | — | — | 1.33 | 2010-12-24 · 11 sessions to 2011-01-07 | −0.48 / −5.22 |
| 5 | 2019-12-23 | −0.60 / −1.27 | BB | +2.0 / +7.0 | 1.16 | — | — | 1.34 | 2019-12-24 · 10 sessions to 2020-01-08 | +1.32 / −1.57 |

## USDINR

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. ECB reference proxy, Yahoo daily highs and lows.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +0.76 (4790) / −0.70 (4790) |  |  |
| 5-session move | +0.53 / −0.64 (11) | +0.55 / −1.30 (9) | — / — (0) |
| 21-session move | +0.52 / −1.41 (6) | +0.54 / −1.06 (14) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +0.77 / −1.49 (5) | +0.49 / −1.19 (15) | — / — (0) |
| 21-session z | +0.92 / −1.72 (3) | +0.51 / −1.06 (16) | +0.77 / −2.67 (1) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.85 / −1.19 (11) | +0.40 / −1.30 (9) | Mean |
| 200-session mean | +0.83 / −1.07 (14) | +0.36 / −1.25 (6) | Mean |
| 2y over 5 marks | +0.65 / −1.34 (12) | +0.52 / −0.79 (8) | 0 bp |
| 2y over 21 marks | +0.81 / −1.25 (12) | +0.44 / −1.13 (8) | 0 bp |
| 20-day RV | +0.81 / −1.50 (8) | +0.44 / −0.88 (12) | 1× |
| Futures net | — / — (0) | — / — (0) | 0 |
| Net percentile | — / — (0) | — / — (0) | 50th |
| Weekly net change | — / — (0) | — / — (0) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | +0.82 / −0.07 | BB | +18.0 / +22.0 | 1.03 | — | — | — | — | — |
| 1 | 2017-12-22 | 0.00 / −0.83 | BB | +7.0 / +12.0 | 0.77 | — | — | 0.79 | 2017-12-26 · 9 sessions to 2018-01-08 | +0.33 / −1.30 |
| 2 | 2020-12-23 | +0.21 / −0.38 | BB | +2.0 / −3.0 | 0.82 | — | — | 1.07 | 2020-12-24 · 10 sessions to 2021-01-08 | +0.40 / −1.37 |
| 3 | 2009-12-23 | +0.29 / +1.01 | AB | +7.0 / +20.0 | 0.57 | — | — | 1.18 | 2009-12-24 · 10 sessions to 2010-01-08 | −0.12 / −2.87 |
| 4 | 2013-12-23 | +0.11 / −1.67 | BA | +3.0 / +9.0 | 0.89 | — | — | 1.25 | 2013-12-24 · 10 sessions to 2014-01-08 | +1.22 / −0.40 |
| 5 | 2019-12-23 | +0.44 / −0.56 | AA | +2.0 / +7.0 | 0.62 | — | — | 1.42 | 2019-12-24 · 10 sessions to 2020-01-08 | +1.71 / −0.36 |

## USDIDR

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. ECB reference proxy, Yahoo daily highs and lows.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +0.82 (3419) / −1.29 (3419) |  |  |
| 5-session move | +0.56 / −1.89 (9) | +0.43 / −1.46 (7) | — / — (0) |
| 21-session move | +0.45 / −1.61 (8) | +0.56 / −1.79 (8) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +2.01 / −1.03 (2) | +0.40 / −2.13 (13) | +0.76 / −1.89 (1) |
| 21-session z | +0.34 / −4.06 (1) | +0.49 / −1.67 (14) | +0.80 / −0.85 (1) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.46 / −1.25 (8) | +0.49 / −2.21 (8) | Mean |
| 200-session mean | +0.58 / −1.33 (11) | +0.40 / −2.29 (5) | Mean |
| 2y over 5 marks | +0.40 / −1.46 (9) | +0.56 / −1.89 (7) | 0 bp |
| 2y over 21 marks | +0.49 / −1.28 (10) | +0.49 / −2.09 (6) | 0 bp |
| 20-day RV | +1.03 / −1.34 (6) | +0.37 / −2.01 (10) | 1× |
| Futures net | — / — (0) | — / — (0) | 0 |
| Net percentile | — / — (0) | — / — (0) | 50th |
| Weekly net change | — / — (0) | — / — (0) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | +0.07 / +1.08 | AA | +18.0 / +22.0 | 0.51 | — | — | — | — | — |
| 1 | 2017-12-22 | −0.14 / +0.57 | AA | +7.0 / +12.0 | 0.78 | — | — | 0.87 | 2017-12-26 · 9 sessions to 2018-01-08 | +0.07 / −1.33 |
| 2 | 2009-12-23 | +0.26 / −0.09 | AB | +7.0 / +20.0 | 0.51 | — | — | 1.22 | 2009-12-24 · 10 sessions to 2010-01-08 | −0.25 / −4.19 |
| 3 | 2010-12-23 | +0.15 / +0.95 | AA | −3.0 / +16.0 | 0.68 | — | — | 1.39 | 2010-12-24 · 11 sessions to 2011-01-07 | −0.11 / −2.38 |
| 4 | 2012-12-21 | +0.20 / +0.23 | AA | +1.0 / +1.0 | 0.38 | — | — | 1.40 | 2012-12-24 · 10 sessions to 2013-01-08 | +0.58 / −0.52 |
| 5 | 2013-12-23 | +1.15 / +5.64 | AA | +3.0 / +9.0 | 1.29 | — | — | 1.48 | 2013-12-24 · 10 sessions to 2014-01-08 | +0.80 / −0.85 |

## USDMYR

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. ECB reference proxy, Yahoo daily highs and lows.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +0.62 (3677) / −1.08 (3677) |  |  |
| 5-session move | +0.29 / −1.51 (9) | +0.36 / −1.25 (9) | — / — (0) |
| 21-session move | +0.54 / −0.81 (6) | +0.30 / −1.57 (12) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +1.41 / −1.84 (2) | +0.33 / −1.22 (14) | +0.05 / −1.84 (2) |
| 21-session z | +2.38 / −2.44 (1) | +0.30 / −1.38 (16) | +2.63 / −0.60 (1) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.48 / −0.90 (10) | +0.25 / −2.00 (8) | Mean |
| 200-session mean | +0.49 / −0.92 (9) | +0.23 / −2.36 (9) | Mean |
| 2y over 5 marks | +0.46 / −1.51 (11) | +0.31 / −1.25 (7) | 0 bp |
| 2y over 21 marks | +0.33 / −1.21 (12) | +0.37 / −1.44 (6) | 0 bp |
| 20-day RV | +0.46 / −1.25 (11) | +0.25 / −1.51 (7) | 1× |
| Futures net | — / — (0) | — / — (0) | 0 |
| Net percentile | — / — (0) | — / — (0) | 50th |
| Weekly net change | — / — (0) | — / — (0) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | −0.26 / +1.32 | AA | +18.0 / +22.0 | 1.05 | — | — | — | — | — |
| 1 | 2014-12-23 | +0.14 / +4.25 | AA | +11.0 / +18.0 | 1.40 | — | — | 0.86 | 2014-12-24 · 10 sessions to 2015-01-08 | +2.63 / −0.60 |
| 2 | 2015-12-23 | +0.19 / +1.61 | AA | +1.0 / +6.0 | 1.14 | — | — | 1.02 | 2015-12-24 · 10 sessions to 2016-01-08 | +2.99 / −1.70 |
| 3 | 2011-12-23 | −0.66 / −0.90 | AA | +2.0 / +2.0 | 1.20 | — | — | 1.11 | 2011-12-26 · 10 sessions to 2012-01-06 | +0.82 / −0.89 |
| 4 | 2009-12-23 | +0.38 / +1.46 | AB | +7.0 / +20.0 | 0.56 | — | — | 1.12 | 2009-12-24 · 10 sessions to 2010-01-08 | +0.11 / −3.31 |
| 5 | 2013-12-23 | +1.65 / +2.23 | AA | +3.0 / +9.0 | 0.82 | — | — | 1.14 | 2013-12-24 · 10 sessions to 2014-01-08 | +0.25 / −0.68 |

## USDTHB

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. OANDA NY sessions.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +0.63 (5106) / −0.65 (5106) |  |  |
| 5-session move | +0.68 / −0.92 (12) | +0.60 / −1.26 (8) | — / — (0) |
| 21-session move | +0.68 / −0.54 (9) | +0.68 / −1.50 (11) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | — / — (0) | +0.69 / −0.98 (16) | +0.50 / −1.40 (4) |
| 21-session z | +1.43 / −0.41 (3) | +0.59 / −1.08 (14) | +0.99 / −0.54 (3) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.97 / −0.54 (9) | +0.32 / −1.56 (11) | Mean |
| 200-session mean | +0.83 / −0.28 (8) | +0.50 / −1.37 (12) | Mean |
| 2y over 5 marks | +0.68 / −0.77 (11) | +0.68 / −1.50 (9) | 0 bp |
| 2y over 21 marks | +0.68 / −0.77 (11) | +0.68 / −1.25 (9) | 0 bp |
| 20-day RV | +0.99 / −1.13 (9) | +0.32 / −0.90 (11) | 1× |
| Futures net | — / — (0) | — / — (0) | 0 |
| Net percentile | — / — (0) | — / — (0) | 50th |
| Weekly net change | — / — (0) | — / — (0) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | +0.15 / +0.28 | AA | +15.0 / +23.0 | 0.88 | — | — | — | — | — |
| 1 | 2021-12-23 | +0.24 / +0.43 | AA | +7.0 / +11.0 | 1.06 | — | — | 0.42 | 2021-12-24 · 11 sessions to 2022-01-07 | +0.68 / −1.13 |
| 2 | 2011-12-23 | +0.02 / +0.04 | AA | +4.0 / +2.0 | 1.47 | — | — | 0.73 | 2011-12-26 · 10 sessions to 2012-01-06 | +1.53 / −0.19 |
| 3 | 2015-12-23 | +0.49 / +0.92 | AA | −1.0 / +7.0 | 0.99 | — | — | 0.80 | 2015-12-24 · 10 sessions to 2016-01-08 | +0.97 / −0.22 |
| 4 | 2016-12-23 | +0.32 / +0.86 | AA | −6.0 / +10.0 | 0.69 | — | — | 0.93 | 2016-12-27 · 8 sessions to 2017-01-06 | +0.29 / −0.90 |
| 5 | 2010-12-23 | +0.08 / +0.47 | AB | +1.0 / +22.0 | 1.30 | — | — | 1.06 | 2010-12-24 · 11 sessions to 2011-01-07 | +0.99 / −0.54 |

## USDMXN

23 Dec close → 8 Jan close, 2005–25 starts. Roll either weekend to Friday. Exclude entry day. Use the highest high and lowest low of subsequent sessions, in % of entry (signed). Compare all other starts of equal session count in each usable year. US 2y, futures on the non-USD currency where available. OANDA NY sessions.

**high_pct / low_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| **All comparable dates** | +1.30 (5416) / −1.19 (5416) |  |  |
| 5-session move | +1.67 / −1.02 (12) | +0.77 / −1.29 (9) | — / — (0) |
| 21-session move | +1.58 / −1.29 (7) | +0.99 / −1.13 (14) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +1.19 / −1.24 (1) | +1.06 / −1.11 (18) | +2.07 / −2.28 (2) |
| 21-session z | +0.77 / −1.51 (3) | +1.06 / −1.13 (14) | +2.38 / −1.20 (4) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +2.38 / −1.11 (8) | +0.77 / −1.24 (13) | Mean |
| 200-session mean | +2.38 / −1.01 (10) | +0.89 / −1.24 (11) | Mean |
| 2y over 5 marks | +1.42 / −1.51 (11) | +0.83 / −1.03 (10) | 0 bp |
| 2y over 21 marks | +1.37 / −1.20 (12) | +0.97 / −1.14 (9) | 0 bp |
| 20-day RV | +1.31 / −1.26 (6) | +1.01 / −1.12 (15) | 1× |
| Futures net | +0.74 / −1.53 (11) | +1.58 / −0.38 (5) | 0 |
| Net percentile | +0.60 / −1.56 (8) | +1.50 / −0.74 (8) | 50th |
| Weekly net change | +1.19 / −1.12 (6) | +0.98 / −1.38 (10) | 0 |

**Closest prior setups (n=5)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | high_pct / low_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-23 | −0.47 / +2.47 | AA | +15.0 / +23.0 | 1.21 | +4.9 | 28.3 | — | — | — |
| 1 | 2011-12-23 | −0.22 / −2.51 | AA | +4.0 / +2.0 | 1.48 | −28.5 | 5.4 | 0.82 | 2011-12-26 · 10 sessions to 2012-01-06 | +1.42 / −1.51 |
| 2 | 2015-12-23 | +1.43 / +4.17 | AA | −1.0 / +7.0 | 0.94 | −25.5 | 41.7 | 0.92 | 2015-12-24 · 10 sessions to 2016-01-08 | +4.36 / −0.38 |
| 3 | 2013-12-23 | +0.49 / +0.20 | BA | +4.0 / +9.0 | 0.98 | −18.2 | 25.8 | 0.93 | 2013-12-24 · 10 sessions to 2014-01-08 | +1.31 / −0.12 |
| 4 | 2021-12-23 | −0.89 / −3.64 | BA | +7.0 / +11.0 | 1.10 | +0.7 | 9.9 | 1.07 | 2021-12-24 · 11 sessions to 2022-01-07 | +0.58 / −1.53 |
| 5 | 2016-12-23 | +0.84 / −0.66 | AA | −6.0 / +10.0 | 0.71 | −79.3 | 2.2 | 1.10 | 2016-12-27 · 8 sessions to 2017-01-06 | +4.95 / −0.11 |
