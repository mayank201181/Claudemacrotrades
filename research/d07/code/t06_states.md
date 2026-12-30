# 06 · Dollar highs with limited support from two-year spreads

[Scan](../stands_out.md) · [Conventions and sources](README.md) · [Event ledger](t06_events.csv) · [All splits](t06_splits.csv) · [Nearest observations](t06_nearest.csv) · [Reference states](t06_targets.csv)

Cells give **median outcomes in the printed order (n)**. A shared n applies to every horizon in that cell. Unavailable controls enter neither side. A/B means above / at or below the 50- then 200-session mean. Net k is the named futures contract in thousands. For Brent, WTI and gold the net is managed money. Other available nets are leveraged funds. The 2y columns are bp. The RV ratio uses the preceding 252 daily estimates. The reference is the last available setup for comparison. Each row below it is an earlier event with complete outcomes, ranked using only the prior state.

## DXY prior state

4 Jul 2005–16 Dec 2026. From each qualifying DXY high date’s close to +10 and +20 observed closes per asset, %. DXY daily proxy and EURUSD 17:00 NY. Each state ends at its own preceding close. Reference 15 Dec 2026. ICE dollar index net. US 2y and CFTC data cut off before the prior daily close date.

**DXY +10 / DXY +20 / EURUSD +10 / EURUSD +20**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | −0.33 (114) / −0.26 (113) / +0.61 (114) / +0.45 (113) | −0.99 / −1.33 / +1.96 / +1.67 (9) | — / — / — / — (0) |
| 21-session move | −0.43 (119) / −0.35 (118) / +0.68 (119) / +0.63 (118) | +1.17 / +1.58 / −1.33 / −1.45 (4) | — / — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | — / — / — / — (0) | −0.46 (54) / −0.14 (53) / +0.70 (54) / +0.56 (53) | −0.32 / −0.32 / +0.52 / +0.52 (69) |
| 21-session z | — / — / — / — (0) | −0.14 / −0.24 / +0.43 / +0.05 (51) | −0.61 (72) / −0.43 (71) / +0.79 (72) / +0.82 (71) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | −0.39 (123) / −0.28 (122) / +0.65 (123) / +0.54 (122) | — / — / — / — (0) | Mean |
| 200-session mean | −0.39 (123) / −0.28 (122) / +0.65 (123) / +0.54 (122) | — / — / — / — (0) | Mean |
| 2y over 5 marks | −0.28 / −0.32 / +0.52 / +0.56 (59) | −0.43 (64) / −0.24 (63) / +0.76 (64) / +0.45 (63) | 0 bp |
| 2y over 21 marks | −0.41 / −0.57 / +0.66 / +0.83 (76) | −0.32 (47) / +0.47 (46) / +0.43 (47) / −0.33 (46) | 0 bp |
| 20-day RV | −0.34 (93) / −0.38 (92) / +0.52 (93) / +0.63 (92) | −0.52 / −0.06 / +0.82 / +0.15 (30) | 1× |
| Futures net | −0.49 (51) / −0.19 (50) / +0.77 (51) / +0.50 (50) | −0.14 / −0.55 / +0.26 / +0.64 (37) | 0 |
| Net percentile | −0.43 (49) / −0.22 (48) / +0.65 (49) / +0.50 (48) | −0.27 / −0.43 / +0.42 / +0.64 (39) | 50th |
| Weekly net change | −0.33 / −0.44 / +0.55 / +0.63 (56) | −0.55 (32) / +0.18 (31) / +0.72 (32) / +0.52 (31) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | DXY +10 / DXY +20 / EURUSD +10 / EURUSD +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-15 | +0.94 / +2.23 | AA | −7.0 / −14.0 | 1.07 | −3.8 | 44.9 | — | — | — |
| 1 | 2012-01-10 | +1.49 / +2.53 | AA | +1.0 / +2.0 | 0.97 | −8.1 | 36.6 | 0.37 | 2012-01-11 · hit 2 | −2.38 / −3.43 / +3.15 / +4.36 |
| 2 | 2024-12-31 | +0.42 / +2.60 | AA | −6.0 / +5.0 | 1.05 | −9.7 | 22.6 | 0.42 | 2025-01-02 · hit 5 | −0.39 / −0.93 / +0.34 / +1.22 |
| 3 | 2013-05-16 | +1.18 / +1.34 | AA | +4.0 / +2.0 | 1.14 | −5.8 | 43.6 | 0.45 | 2013-05-17 · hit 1 | −1.90 / −4.40 / +1.23 / +3.95 |
| 4 | 2012-01-05 | +0.56 / +2.96 | AA | −5.0 / 0.0 | 0.95 | −6.8 | 37.9 | 0.45 | 2012-01-06 · hit 1 | −1.91 / −2.65 / +1.67 / +3.45 |
| 5 | 2019-08-30 | +1.31 / +0.54 | AA | −8.0 / −36.0 | 0.87 | +1.4 | 44.3 | 0.50 | 2019-09-03 · hit 2 | −0.70 / +0.18 / +0.90 / −0.38 |
| 6 | 2020-02-14 | +0.45 / +1.94 | AA | 0.0 / −14.0 | 0.75 | +1.1 | 36.0 | 0.52 | 2020-02-18 · hit 1 | −2.32 / +0.12 / +3.53 / +1.90 |
| 7 | 2018-08-10 | +1.28 / +1.63 | AA | −2.0 / +6.0 | 1.01 | +1.3 | 60.2 | 0.52 | 2018-08-13 · hit 3 | −1.67 / −1.38 / +2.36 / +1.62 |

## EURUSD prior state

4 Jul 2005–16 Dec 2026. From each qualifying DXY high date’s close to +10 and +20 observed closes per asset, %. DXY daily proxy and EURUSD 17:00 NY. Each state ends at its own preceding close. Reference 15 Dec 2026. CME euro net. US controls run through that prior close.

**DXY +10 / DXY +20 / EURUSD +10 / EURUSD +20**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | −0.46 / +0.14 / +0.46 / −0.18 (10) | −0.39 (113) / −0.28 (112) / +0.68 (113) / +0.54 (112) | — / — / — / — (0) |
| 21-session move | +1.11 / +1.58 / −0.73 / −1.45 (6) | −0.42 (117) / −0.31 (116) / +0.75 (117) / +0.63 (116) | — / — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | −0.17 / −0.26 / +0.50 / +0.41 (74) | −0.57 (48) / −0.43 (47) / +0.89 (48) / +0.64 (47) | +0.06 / +2.22 / +0.50 / −1.34 (1) |
| 21-session z | −0.59 (73) / −0.31 (72) / +0.77 (73) / +0.71 (72) | −0.02 / −0.13 / +0.49 / +0.15 (48) | −1.99 / −2.01 / +0.99 / +0.66 (2) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | — / — / — / — (0) | −0.39 (123) / −0.28 (122) / +0.65 (123) / +0.54 (122) | Mean |
| 200-session mean | — / — / — / — (0) | −0.39 (123) / −0.28 (122) / +0.65 (123) / +0.54 (122) | Mean |
| 2y over 5 marks | −0.09 / −0.08 / +0.49 / +0.15 (60) | −0.50 (63) / −0.59 (62) / +0.77 (63) / +0.84 (62) | 0 bp |
| 2y over 21 marks | −0.34 / −0.54 / +0.52 / +0.82 (77) | −0.52 (46) / +0.47 (45) / +0.77 (46) / −0.38 (45) | 0 bp |
| 20-day RV | −0.13 (99) / −0.26 (98) / +0.43 (99) / +0.41 (98) | −1.23 / −0.44 / +1.58 / +0.83 (24) | 1× |
| Futures net | +2.45 / +2.14 / −2.41 / −2.21 (4) | −0.41 (84) / −0.37 (83) / +0.66 (84) / +0.64 (83) | 0 |
| Net percentile | +0.14 / −0.43 / +0.17 / +0.84 (29) | −0.60 (59) / −0.23 (58) / +0.98 (59) / +0.59 (58) | 50th |
| Weekly net change | −0.46 / −0.27 / +0.72 / +0.13 (42) | −0.33 (46) / −0.43 (45) / +0.55 (46) / +0.83 (45) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | DXY +10 / DXY +20 / EURUSD +10 / EURUSD +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-15 | −0.93 / −2.10 | BB | −16.0 / −21.0 | 1.24 | −81.6 | 0.3 | — | — | — |
| 1 | 2019-09-25 | −0.79 / −1.33 | BB | −9.0 / +14.0 | 1.06 | −106.7 | 12.4 | 0.56 | 2019-09-26 · hit 3 | −0.50 / −1.59 / +0.77 / +1.69 |
| 2 | 2018-08-13 | −1.24 / −2.37 | BB | −3.0 / +2.0 | 0.97 | −82.5 | 32.2 | 0.59 | 2018-08-14 · hit 4 | −2.08 / −2.00 / +3.10 / +2.30 |
| 3 | 2024-12-30 | −0.22 / −1.40 | BB | −6.0 / +5.0 | 1.32 | −46.5 | 2.2 | 0.59 | 2024-12-31 · hit 4 | +0.55 / −0.64 / −0.61 / +0.64 |
| 4 | 2018-08-10 | −1.34 / −2.23 | BB | −2.0 / +1.0 | 0.99 | −82.5 | 32.2 | 0.61 | 2018-08-13 · hit 3 | −1.67 / −1.38 / +2.36 / +1.62 |
| 5 | 2024-12-31 | −0.51 / −2.12 | BB | −5.0 / +12.0 | 1.28 | −46.5 | 2.2 | 0.61 | 2025-01-02 · hit 5 | −0.39 / −0.93 / +0.34 / +1.22 |
| 6 | 2010-05-04 | −1.43 / −3.69 | BB | −7.0 / −22.0 | 1.16 | — | — | 0.62 | 2010-05-05 · hit 1 | +2.75 / +3.64 / −3.11 / −4.40 |
| 7 | 2009-03-04 | −0.49 / −2.91 | BB | −12.0 / +8.0 | 1.21 | — | — | 0.65 | 2009-03-05 · hit 2 | −6.71 / −5.23 / +8.97 / +7.34 |
