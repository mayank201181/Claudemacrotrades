# 17 · Fed hikes priced a month ahead

[Scan](../stands_out.md) · [Conventions and sources](README.md) · [Event ledger](t17_events.csv) · [All splits](t17_splits.csv) · [Nearest observations](t17_nearest.csv) · [Reference states](t17_targets.csv)

Cells give **median outcomes in the printed order (n)**. A shared n applies to every horizon in that cell. Unavailable controls enter neither side. A/B means above / at or below the 50- then 200-session mean. Net k is the named futures contract in thousands. For Brent, WTI and gold the net is managed money. Other available nets are leveraged funds. The 2y columns are bp. The RV ratio uses the preceding 252 daily estimates. The reference is the last available setup for comparison. Each row below it is an earlier event with complete outcomes, ranked using only the prior state.

## 2y Treasury before the FOMC

Any hike ≥80% at the last quote on or before one calendar month before the FOMC. From the previous observed close to decision day and five subsequent closes. Decision is the Fed change in bp. 2y CMT moves and all prior moves in bp.

**decision_bp / d0_bp / d5_bp**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +25.00 / +2.00 / +3.00 (25) | +25.00 / −2.50 / −2.00 (10) | +25.00 / −2.00 / +5.00 (3) |
| 21-session move | +25.00 / +1.00 / +2.50 (24) | +25.00 / 0.00 / +5.00 (13) | +25.00 / +5.00 / +2.00 (1) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +50.00 / +1.00 / −1.00 (5) | +25.00 / +0.50 / +4.50 (24) | +25.00 / +2.00 / +3.00 (9) |
| 21-session z | +25.00 / −0.50 / +3.50 (10) | +25.00 / +2.00 / +4.50 (18) | +25.00 / −1.50 / −1.50 (10) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +25.00 / +1.00 / +2.50 (28) | +25.00 / +0.50 / +2.00 (10) | Mean |
| 200-session mean | +25.00 / +1.00 / +2.50 (38) | — / — / — (0) | Mean |
| 2y over 5 marks | +25.00 / +2.00 / +3.00 (25) | +25.00 / −2.00 / −1.00 (13) | 0 bp |
| 2y over 21 marks | +25.00 / +1.00 / +2.50 (24) | +25.00 / +0.50 / +3.50 (14) | 0 bp |
| 20-day RV | +25.00 / −1.00 / +1.00 (22) | +25.00 / +1.50 / +5.00 (16) | 1× |
| Futures net | +50.00 / −6.00 / +4.00 (3) | +25.00 / 0.00 / +2.00 (11) | 0 |
| Net percentile | +62.50 / −5.50 / −2.00 (6) | +25.00 / −1.50 / +2.00 (8) | 50th |
| Weekly net change | +25.00 / 0.00 / +2.00 (1) | +25.00 / −4.00 / +2.00 (13) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | decision_bp / d0_bp / d5_bp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-21 | +14.00 / +10.00 | AA | +14.0 / +10.0 | 0.98 | −1257.9 | 95.2 | — | — | — |
| 1 | 2006-01-30 | +17.00 / +15.00 | AA | +17.0 / +15.0 | 0.97 | — | — | 0.52 | 2006-01-31 · 21.0 bp at screen | +25.00 / +2.00 / +9.00 |
| 2 | 2006-03-27 | +7.00 / −2.00 | AA | +7.0 / −2.0 | 1.01 | — | — | 0.57 | 2006-03-28 · 21.6 bp at screen | +25.00 / +9.00 / +12.00 |
| 3 | 2005-06-29 | +3.00 / +5.00 | AA | +3.0 / +5.0 | 0.74 | — | — | 0.57 | 2005-06-30 · 21.5 bp at screen | +25.00 / +1.00 / +13.00 |
| 4 | 2005-02-01 | +6.00 / +21.00 | AA | +6.0 / +21.0 | 0.66 | — | — | 0.58 | 2005-02-02 · 24.8 bp at screen | +25.00 / +3.00 / −5.00 |
| 5 | 2005-10-31 | +15.00 / +27.00 | AA | +15.0 / +27.0 | 0.78 | — | — | 0.72 | 2005-11-01 · 22.2 bp at screen | +25.00 / +2.00 / +3.00 |
| 6 | 2006-05-09 | +5.00 / +8.00 | AA | +5.0 / +8.0 | 1.08 | — | — | 0.73 | 2006-05-10 · 25.1 bp at screen | +25.00 / +4.00 / 0.00 |
| 7 | 2005-03-21 | −3.00 / +34.00 | AA | −3.0 / +34.0 | 0.50 | — | — | 0.74 | 2005-03-22 · 24.7 bp at screen | +25.00 / +14.00 / +14.00 |

## 2y Treasury before the one-month screen

2y CMT state in bp at the last close strictly before the ≥80% pricing observation. Step repricing in bp from that observation (last quote on or before one calendar month before the FOMC) to the last quote before the decision. Decision in bp.

**reprice_bp / decision_bp**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +1.29 / +25.00 (21) | +0.13 / +25.00 (16) | +1.00 / +25.00 (1) |
| 21-session move | +0.34 / +25.00 (29) | +1.40 / +25.00 (8) | +1.00 / +25.00 (1) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | −0.55 / +50.00 (7) | +0.42 / +25.00 (26) | +1.55 / +25.00 (5) |
| 21-session z | +3.73 / +37.50 (6) | −1.22 / +25.00 (24) | +7.18 / +37.50 (8) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +1.29 / +25.00 (31) | +0.50 / +25.00 (7) | Mean |
| 200-session mean | +0.75 / +25.00 (38) | — / — (0) | Mean |
| 2y over 5 marks | +1.29 / +25.00 (21) | +0.50 / +25.00 (17) | 0 bp |
| 2y over 21 marks | +0.34 / +25.00 (29) | +1.00 / +25.00 (9) | 0 bp |
| 20-day RV | +3.43 / +50.00 (20) | −1.97 / +25.00 (18) | 1× |
| Futures net | +3.95 / +37.50 (4) | +1.89 / +25.00 (10) | 0 |
| Net percentile | +7.18 / +62.50 (8) | −1.14 / +25.00 (6) | 50th |
| Weekly net change | +7.75 / +75.00 (5) | −0.55 / +25.00 (9) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | reprice_bp / decision_bp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-21 | +14.00 / +10.00 | AA | +14.0 / +10.0 | 0.98 | −1257.9 | 95.2 | — | — | — |
| 1 | 2004-10-07 | +9.00 / +22.00 | AA | +9.0 / +22.0 | 0.66 | — | — | 0.58 | 2004-11-10 · entry 2004-10-08 | +3.75 / +25.00 |
| 2 | 2005-09-29 | +18.00 / +16.00 | AA | +18.0 / +16.0 | 1.14 | — | — | 0.60 | 2005-11-01 · entry 2005-09-30 | +1.55 / +25.00 |
| 3 | 2005-07-07 | +6.00 / +14.00 | AA | +6.0 / +14.0 | 0.91 | — | — | 0.60 | 2005-08-09 · entry 2005-07-08 | +0.34 / +25.00 |
| 4 | 2000-02-17 | +2.00 / +23.00 | AA | +2.0 / +23.0 | 0.82 | — | — | 0.64 | 2000-03-21 · entry 2000-02-18 | −3.69 / +25.00 |
| 5 | 2005-11-09 | +6.00 / +27.00 | AA | +6.0 / +27.0 | 0.85 | — | — | 0.65 | 2005-12-13 · entry 2005-11-10 | −3.17 / +25.00 |
| 6 | 1994-12-29 | +11.00 / +25.00 | AA | +11.0 / +25.0 | 1.26 | — | — | 0.67 | 1995-02-01 · entry 1994-12-30 | −13.48 / +50.00 |
| 7 | 2006-02-27 | +8.00 / +25.00 | AA | +8.0 / +25.0 | 0.61 | — | — | 0.67 | 2006-03-28 · entry 2006-02-28 | −2.21 / +25.00 |

## Nearby Fed funds futures before the FOMC

Any hike ≥80% at the last quote on or before one calendar month before the FOMC. From the previous observed close to decision day and five subsequent closes. Decision is the Fed change in bp. Prior price moves in %. D0 and +5 in price points × 100. A rise means a lower implied rate. Unadjusted rolls affect moves and RV.

**decision_bp / d0_bp / d5_bp**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +25.00 / +0.25 / +0.12 (10) | +25.00 / 0.00 / −1.00 (21) | +25.00 / 0.00 / −2.50 (7) |
| 21-session move | +25.00 / −23.75 / −22.50 (2) | +25.00 / 0.00 / −0.75 (36) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +37.50 / +0.12 / +0.25 (6) | +25.00 / 0.00 / −1.50 (31) | +50.00 / −6.00 / −8.00 (1) |
| 21-session z | +25.00 / 0.00 / 0.00 (17) | +25.00 / 0.00 / −0.50 (17) | +25.00 / −0.62 / −20.75 (4) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +25.00 / −23.75 / −22.50 (2) | +25.00 / 0.00 / −0.75 (36) | Mean |
| 200-session mean | 0.00 / +1.50 / +2.00 (1) | +25.00 / 0.00 / −1.00 (37) | Mean |
| 2y over 5 marks | +25.00 / 0.00 / −0.50 (27) | +25.00 / 0.00 / −1.50 (11) | 0 bp |
| 2y over 21 marks | +25.00 / 0.00 / −0.50 (24) | +25.00 / 0.00 / −1.50 (14) | 0 bp |
| 20-day RV | +25.00 / 0.00 / −0.12 (28) | +25.00 / 0.00 / −10.25 (10) | 1× |
| Futures net | +62.50 / +0.38 / +0.25 (8) | +25.00 / −0.12 / −0.38 (6) | 0 |
| Net percentile | +50.00 / +0.25 / 0.00 (9) | +25.00 / 0.00 / −0.50 (5) | 50th |
| Weekly net change | +37.50 / +0.25 / −0.12 (10) | +25.00 / −0.12 / −0.25 (4) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | decision_bp / d0_bp / d5_bp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-21 | 0.00 / −0.19 | BB | +7.0 / +1.0 | 16.01 | −49.2 | 55.1 | — | — | — |
| 1 | 2017-12-12 | 0.00 / −0.14 | BB | +2.0 / +19.0 | 13.05 | −233.7 | 2.9 | 0.60 | 2017-12-13 · 21.5 bp at screen | +25.00 / −0.25 / −0.50 |
| 2 | 2018-06-12 | 0.00 / −0.12 | BB | 0.0 / −2.0 | 8.50 | −169.3 | 23.2 | 0.60 | 2018-06-13 · 23.1 bp at screen | +25.00 / +0.25 / 0.00 |
| 3 | 2018-03-20 | −0.01 / −0.08 | BB | +4.0 / +12.0 | 7.40 | −41.3 | 85.0 | 0.60 | 2018-03-21 · 24.4 bp at screen | +25.00 / −0.25 / −0.25 |
| 4 | 2026-12-08 | +0.01 / −0.20 | BB | +5.0 / +21.0 | 16.00 | +262.9 | 93.9 | 0.72 | 2026-12-09 · 21.1 bp at screen | +25.00 / +0.25 / +0.50 |
| 5 | 2000-06-27 | 0.00 / −0.28 | BB | +10.0 / −21.0 | 1.73 | — | — | 0.79 | 2000-06-28 · 22.0 bp at screen | 0.00 / −0.50 / −2.50 |
| 6 | 2004-11-09 | −0.02 / −0.17 | BB | +19.0 / +8.0 | 9.11 | — | — | 0.81 | 2004-11-10 · 21.8 bp at screen | +25.00 / 0.00 / 0.00 |
| 7 | 1994-08-15 | −0.01 / −0.17 | BB | +4.0 / +17.0 | 1.27 | — | — | 0.82 | 1994-08-16 · 53.7 bp at screen | +50.00 / −7.00 / −6.00 |

## Nearby Fed funds futures before the one-month screen

Nearby futures price changes in %, including unadjusted rolls, at the last close strictly before the ≥80% pricing observation. Step repricing in bp from that observation (last quote on or before one calendar month before the FOMC) to the last quote before the decision. Decision in bp.

**reprice_bp / decision_bp**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | −0.03 / +50.00 (14) | +0.34 / +25.00 (13) | +1.29 / +25.00 (11) |
| 21-session move | +0.69 / +25.00 (2) | +0.75 / +25.00 (36) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +2.86 / +25.00 (5) | +0.50 / +25.00 (31) | +6.42 / +50.00 (2) |
| 21-session z | +3.75 / +25.00 (13) | +0.42 / +25.00 (22) | −0.23 / +25.00 (3) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | −3.76 / +25.00 (1) | +1.00 / +25.00 (37) | Mean |
| 200-session mean | −16.41 / 0.00 (1) | +1.00 / +25.00 (37) | Mean |
| 2y over 5 marks | +1.15 / +25.00 (22) | +0.13 / +25.00 (16) | 0 bp |
| 2y over 21 marks | +0.50 / +25.00 (31) | +1.00 / +25.00 (7) | 0 bp |
| 20-day RV | −0.11 / +25.00 (30) | +1.51 / +25.00 (8) | 1× |
| Futures net | +5.87 / +50.00 (8) | +1.38 / +25.00 (6) | 0 |
| Net percentile | +5.14 / +50.00 (9) | +1.48 / +25.00 (5) | 50th |
| Weekly net change | +3.31 / +25.00 (10) | +0.88 / +37.50 (4) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | reprice_bp / decision_bp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-21 | 0.00 / −0.19 | BB | +7.0 / +1.0 | 16.01 | −49.2 | 55.1 | — | — | — |
| 1 | 2022-08-18 | 0.00 / −0.66 | BB | +5.0 / +5.0 | 20.56 | −14.5 | 43.6 | 0.68 | 2022-09-21 · entry 2022-08-19 | +20.36 / +75.00 |
| 2 | 2004-10-07 | −0.16 / −0.18 | BB | +9.0 / +12.0 | 15.00 | — | — | 0.73 | 2004-11-10 · entry 2004-10-08 | +3.75 / +25.00 |
| 3 | 2000-02-17 | 0.00 / −0.31 | BB | −6.0 / +16.0 | 4.88 | — | — | 0.75 | 2000-03-21 · entry 2000-02-18 | −3.69 / +25.00 |
| 4 | 2005-05-26 | 0.00 / −0.23 | BB | +5.0 / −6.0 | 1.49 | — | — | 0.77 | 2005-06-30 · entry 2005-05-27 | +1.00 / +25.00 |
| 5 | 2000-04-13 | +0.01 / −0.17 | BB | +5.0 / −8.0 | 1.54 | — | — | 0.78 | 2000-05-16 · entry 2000-04-14 | +16.97 / +50.00 |
| 6 | 2022-12-29 | 0.00 / −0.34 | BB | +6.0 / −15.0 | 1.09 | −8.1 | 43.6 | 0.79 | 2023-02-01 · entry 2022-12-30 | −8.04 / +25.00 |
| 7 | 2018-05-10 | 0.00 / −0.02 | BB | +5.0 / +22.0 | 1.07 | −126.0 | 44.9 | 0.86 | 2018-06-13 · entry 2018-05-11 | −1.73 / +25.00 |
