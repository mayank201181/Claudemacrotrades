# 08 · Singapore core CPI and USDSGD

[Scan](../stands_out.md) · [Conventions and sources](README.md) · [Event ledger](t08_events.csv) · [All splits](t08_splits.csv) · [Nearest observations](t08_nearest.csv) · [Reference states](t08_targets.csv)

Cells give **median outcomes in the printed order (n)**. A shared n applies to every horizon in that cell. Unavailable controls enter neither side. A/B means above / at or below the 50- then 200-session mean. Net k is the named futures contract in thousands. The 2y columns are bp. The RV ratio uses the preceding 252 daily estimates. The reference is the last available setup for comparison. Each row below it is an earlier event with complete outcomes, ranked using only the prior state.

## USDSGD · core CPI with numerical estimates

USDSGD % from the last 17:00 New York close before the event to the 17:00 close on its Singapore date (D0) and to the fifth session after D0 (+5, six closes in total). Intraday changes in spot bp start at the last minute close before 13:00 SGT and end at 13:01 or 13:15. The second leg runs from 13:01 to 13:15 SGT. The 2y is SGS. Context gives core versus estimate, then CPI release month relative to MAS.

**D0_pct / D5_pct / m1_bp / m1_to_15_bp / m15_bp**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +0.07 / +0.15 / +1.02 / 0.00 / +0.54 (27) | −0.16 / −0.19 / +0.15 / +0.08 / +1.58 (19) | — / — / — / — / — (0) |
| 21-session move | +0.03 / +0.18 / +0.15 / 0.00 / +0.54 (23) | −0.04 / −0.27 / +0.39 / 0.00 / +1.70 (23) | — / — / — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | −0.02 / −0.19 / +0.91 / +1.81 / +3.75 (5) | −0.01 / −0.07 / +1.02 / 0.00 / +0.94 (35) | +0.05 / +0.14 / −1.88 / −0.85 / −3.50 (6) |
| 21-session z | −0.04 / −0.37 / −0.24 / −1.86 / +1.58 (9) | −0.02 / +0.04 / +0.65 / +0.23 / +1.22 (32) | +0.26 / +0.04 / −0.81 / −1.70 / −1.44 (5) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.03 / +0.07 / +0.15 / 0.00 / +0.15 (23) | −0.04 / −0.19 / +0.91 / +0.08 / +1.70 (23) | Mean |
| 200-session mean | +0.03 / +0.01 / +0.15 / +0.59 / +1.68 (17) | −0.03 / −0.07 / +0.39 / −0.47 / +0.94 (29) | Mean |
| 2y over 5 marks | +0.06 / +0.06 / +0.11 / 0.00 / +1.22 (22) | −0.04 / −0.11 / +0.65 / −0.18 / −0.15 (24) | 0 bp |
| 2y over 21 marks | +0.06 / +0.21 / +0.47 / −0.07 / +0.36 (18) | −0.03 / −0.10 / +0.27 / +0.04 / +1.26 (28) | 0 bp |
| 20-day RV | +0.01 / −0.07 / +1.21 / +0.56 / +2.12 (22) | −0.04 / −0.01 / −0.11 / −0.29 / −0.15 (24) | 1× |
| Leveraged net | — / — / — / — / — (0) | — / — / — / — / — (0) | 0 |
| Net percentile | — / — / — / — / — (0) | — / — / — / — / — (0) | 50th |
| Weekly net change | — / — / — / — / — (0) | — / — / — / — / — (0) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | D0_pct / D5_pct / m1_bp / m1_to_15_bp / m15_bp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-18 | +0.46 / +0.78 | AA | +1.0 / +6.0 | 0.81 | — | — | — | — | — |
| 1 | 2024-03-22 | +0.85 / +0.45 | AA | −4.0 / +6.0 | 0.80 | — | — | 0.36 | 2024-03-25 · Above · Before | −0.23 / +0.25 / −5.05 / +0.59 / −4.45 |
| 2 | 2024-06-21 | +0.12 / +0.24 | AA | −1.0 / −8.0 | 0.91 | — | — | 0.43 | 2024-06-24 · Above · Before | −0.16 / +0.18 / −0.96 / −0.44 / −1.40 |
| 3 | 2023-09-22 | +0.15 / +0.63 | AA | +8.0 / +2.0 | 0.66 | — | — | 0.47 | 2023-09-25 · Below · Before | +0.08 / +0.58 / +1.83 / −0.15 / +1.68 |
| 4 | 2025-11-21 | +0.68 / +0.69 | AA | −3.0 / −19.0 | 0.68 | — | — | 0.52 | 2025-11-24 · Above · After | −0.16 / −0.85 / −0.15 / −3.14 / −3.29 |
| 5 | 2026-06-22 | +0.82 / +1.05 | AA | +9.0 / −3.0 | 0.83 | — | — | 0.53 | 2026-06-23 · Below · Before | +0.26 / +0.04 / +2.24 / −1.70 / +0.54 |
| 6 | 2023-10-20 | +0.20 / +0.41 | AA | +1.0 / −2.0 | 0.91 | — | — | 0.56 | 2023-10-23 · Below · Same | −0.39 / −0.57 / +0.15 / 0.00 / +0.15 |
| 7 | 2023-08-22 | −0.06 / +1.96 | AA | +8.0 / +16.0 | 0.71 | — | — | 0.59 | 2023-08-23 · In line · Other | −0.39 / −0.60 / −0.81 / −2.80 / −3.61 |

## USDSGD · MAS statements

USDSGD % from the last 17:00 New York close before the event to the 17:00 close on its Singapore date (D0) and to the fifth session after D0 (+5, six closes in total). The 2y is SGS. Stance is the announced MAS action.

**D0_pct / D5_pct**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | −0.05 / −0.09 (19) | −0.18 / −0.32 (32) | — / — (0) |
| 21-session move | −0.02 / +0.08 (21) | −0.21 / −0.44 (30) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | −0.22 / −0.13 (12) | −0.06 / −0.09 (35) | +0.27 / −0.49 (4) |
| 21-session z | −0.09 / −0.09 (12) | −0.15 / −0.20 (31) | −0.10 / +0.09 (8) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | −0.05 / 0.00 (23) | −0.18 / −0.38 (28) | Mean |
| 200-session mean | −0.10 / −0.03 (22) | −0.11 / −0.18 (29) | Mean |
| 2y over 5 marks | +0.05 / −0.32 (15) | −0.16 / −0.07 (36) | 0 bp |
| 2y over 21 marks | −0.10 / −0.20 (25) | −0.16 / −0.10 (26) | 0 bp |
| 20-day RV | −0.18 / −0.20 (22) | −0.06 / −0.10 (29) | 1× |
| Leveraged net | — / — (0) | — / — (0) | 0 |
| Net percentile | — / — (0) | — / — (0) | 50th |
| Weekly net change | — / — (0) | — / — (0) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | D0_pct / D5_pct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-18 | +0.46 / +0.78 | AA | +1.0 / +6.0 | 0.81 | — | — | — | — | — |
| 1 | 2016-10-13 | +0.64 / +1.29 | AA | −2.0 / +5.0 | 0.67 | — | — | 0.29 | 2016-10-14 · unchanged | +0.66 / +0.93 |
| 2 | 2026-10-13 | +0.20 / +0.75 | AA | −5.0 / +12.0 | 0.81 | — | — | 0.33 | 2026-10-14 · unchanged | +0.45 / −0.20 |
| 3 | 2023-10-12 | +0.23 / +0.67 | AA | −8.0 / +11.0 | 0.85 | — | — | 0.45 | 2023-10-13 · unchanged | −0.05 / +0.15 |
| 4 | 2015-01-27 | +0.14 / +1.16 | AA | 0.0 / −5.0 | 1.35 | — | — | 0.50 | 2015-01-28 · ease | +1.06 / +0.74 |
| 5 | 2022-10-13 | +0.09 / +1.75 | AA | −8.0 / +14.0 | 1.31 | — | — | 0.66 | 2022-10-14 · tighten | −0.32 / −1.07 |
| 6 | 2024-04-11 | +0.34 / +1.56 | AA | +11.0 / +29.0 | 0.92 | — | — | 0.66 | 2024-04-12 · unchanged | +0.61 / +0.63 |
| 7 | 2022-07-13 | +0.06 / +0.82 | AA | +11.0 / +19.0 | 1.39 | — | — | 0.69 | 2022-07-14 · tighten | −0.15 / −1.14 |
