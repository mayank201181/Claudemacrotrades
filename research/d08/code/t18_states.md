# 18 · EM carry over the turn

[Scan](../stands_out.md) · [Conventions and sources](README.md) · [Event ledger](t18_events.csv) · [All splits](t18_splits.csv) · [Nearest observations](t18_nearest.csv) · [Reference states](t18_targets.csv)

Cells give **median outcomes in the printed order (n)**. A shared n applies to every horizon in that cell. Unavailable controls enter neither side. A/B means above / at or below the 50- then 200-session mean. Net k is the named futures contract in thousands. For Brent, WTI and gold the net is managed money. Other available nets are leveraged funds. The 2y columns are bp. The RV ratio uses the preceding 252 daily estimates. The reference is the last available setup for comparison. Each row below it is an earlier event with complete outcomes, ranked using only the prior state.

## High minus low

Dec 2005–Jan 2026. Last date with all five marks on or before 24 Dec → last such date on or before 8 / 15 Jan. Pre ends strictly before entry. Rates use the prior joint date. Top two minus bottom two policy rates. Each side USD 100. Spot local-currency spread to 8 / 15 Jan in pp, then 15 Jan including static policy accrual. Pre-moves use the same turn’s weights on a geometric spot index. Weights below are in % of one side.

**spot8 / spot15 / proxy15**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +0.66 / +1.47 / +1.73 (8) | +1.18 / +2.03 / +2.31 (13) | — / — / — (0) |
| 21-session move | +1.49 / +2.33 / +2.66 (9) | +0.50 / +1.66 / +1.92 (12) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +0.26 / +0.48 / +0.71 (3) | +0.68 / +1.77 / +2.09 (14) | +2.86 / +3.37 / +3.68 (4) |
| 21-session z | +0.86 / +2.18 / +2.38 (6) | +0.53 / +1.61 / +1.84 (13) | +2.87 / +2.08 / +2.41 (2) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +1.19 / +2.08 / +2.41 (8) | +0.53 / +1.71 / +2.01 (13) | Mean |
| 200-session mean | +0.50 / +0.65 / +0.95 (9) | +1.00 / +1.93 / +2.24 (12) | Mean |
| 2y over 5 marks | +0.53 / +1.71 / +2.01 (13) | +1.37 / +2.83 / +3.11 (8) | 0 bp |
| 2y over 21 marks | +0.54 / +1.72 / +2.01 (12) | +1.18 / +2.33 / +2.66 (9) | 0 bp |
| 20-day RV | +1.23 / +2.18 / +2.38 (10) | +0.50 / +1.12 / +1.30 (11) | 1× |
| Futures net | — / — / — (0) | — / — / — (0) | 0 |
| Net percentile | — / — / — (0) | — / — / — (0) | 50th |
| Weekly net change | — / — / — (0) | — / — / — (0) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | spot8 / spot15 / proxy15 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-21 | +1.20 / +2.53 | BB | +7.0 / +1.0 | 1.82 | — | — | — | — | — |
| 1 | 2024-12-23 | −0.45 / −1.04 | BB | +5.0 / −1.0 | 1.04 | — | — | 0.95 | 2024-12-24 · MXN +50 BRL +50 INR −50 IDR −50 | +0.53 / +1.71 / +2.01 |
| 2 | 2014-12-23 | +0.75 / +2.50 | AB | +11.0 / +18.0 | 1.28 | — | — | 1.01 | 2014-12-24 · MXN −50 BRL +50 ZAR −50 INR +50 | +0.83 / +1.83 / +2.17 |
| 3 | 2013-12-23 | −0.58 / +0.53 | BB | +3.0 / +9.0 | 0.94 | — | — | 1.02 | 2013-12-24 · MXN −50 BRL +50 ZAR −50 INR +50 | +1.49 / +3.44 / +3.73 |
| 4 | 2015-12-23 | +2.50 / +2.78 | AA | +1.0 / +6.0 | 1.86 | — | — | 1.13 | 2015-12-24 · MXN −50 BRL +50 ZAR −50 IDR +50 | +2.70 / +4.61 / +4.99 |
| 5 | 2021-12-22 | −0.39 / −0.85 | BB | +3.0 / +18.0 | 0.88 | — | — | 1.21 | 2021-12-23 · MXN +50 BRL +50 ZAR −50 IDR −50 | +1.35 / +1.61 / +1.84 |
| 6 | 2006-12-21 | −0.05 / −0.17 | BB | +1.0 / −5.0 | 0.68 | — | — | 1.23 | 2006-12-22 · MXN −50 BRL +50 INR −50 IDR +50 | +0.48 / +0.40 / +0.65 |
| 7 | 2011-12-22 | −0.59 / −2.85 | BB | +3.0 / +1.0 | 1.50 | — | — | 1.29 | 2011-12-23 · MXN −50 BRL +50 ZAR −50 INR +50 | +0.08 / +2.03 / +2.31 |

## USDMXN

Dec 2005–Jan 2026. Last date with all five marks on or before 24 Dec → last such date on or before 8 / 15 Jan. Pre ends strictly before entry. Rates use the prior joint date. USD pair % through 8 and 15 Jan, then long local currency % through 15 Jan with frozen policy accrual. L/M/H rank the pair’s own policy differential across 21 turns. Above/Below means above both or at/below both 50- and 200-session means.

**spot8 / spot15 / proxy15**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +0.15 / +0.22 / −0.08 (12) | −0.97 / −1.63 / +1.97 (9) | — / — / — (0) |
| 21-session move | −0.77 / −0.80 / +1.02 (8) | −0.82 / −1.30 / +1.58 (13) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | −2.95 / −4.77 / +5.43 (1) | −0.36 / −0.81 / +1.16 (18) | −2.09 / −3.31 / +3.73 (2) |
| 21-session z | −0.82 / −1.63 / +1.97 (3) | −0.82 / −0.96 / +1.31 (15) | −0.37 / −0.38 / +0.56 (3) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +1.16 / +1.93 / −1.61 (6) | −0.84 / −1.30 / +1.58 (15) | Mean |
| 200-session mean | +0.24 / +0.47 / −0.27 (10) | −0.84 / −1.30 / +1.58 (11) | Mean |
| 2y over 5 marks | −0.82 / −1.30 / +1.58 (11) | −0.33 / −0.81 / +1.16 (10) | 0 bp |
| 2y over 21 marks | −0.83 / −1.09 / +1.39 (12) | −0.35 / −1.30 / +1.58 (9) | 0 bp |
| 20-day RV | −0.82 / −1.22 / +1.47 (7) | −0.58 / −1.13 / +1.44 (14) | 1× |
| Futures net | −0.97 / −1.63 / +1.97 (11) | +0.85 / +1.33 / −1.11 (5) | 0 |
| Net percentile | −1.07 / −2.81 / +3.17 (8) | +0.24 / +0.47 / −0.27 (8) | 50th |
| Weekly net change | −1.00 / −1.98 / +2.34 (6) | −0.58 / −1.45 / +1.72 (10) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | spot8 / spot15 / proxy15 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-21 | +0.77 / +4.15 | AA | +14.0 / +10.0 | 1.35 | +13.5 | 31.5 | — | — | — |
| 1 | 2015-12-23 | +1.43 / +4.17 | AA | −1.0 / +7.0 | 0.94 | −25.5 | 41.7 | 0.80 | 2015-12-24 · L 2.875 pp · Above | +4.01 / +5.93 / −5.43 |
| 2 | 2017-12-21 | +1.68 / +4.43 | AA | +7.0 / +12.0 | 0.74 | +21.7 | 78.0 | 0.80 | 2017-12-22 · H 5.875 pp · Above | −2.66 / −3.61 / +4.09 |
| 3 | 2013-12-23 | +0.49 / +0.20 | BA | +4.0 / +9.0 | 0.98 | −18.2 | 25.8 | 1.09 | 2013-12-24 · L 3.375 pp · Mixed | +0.85 / +1.33 / −1.11 |
| 4 | 2011-12-22 | −0.69 / −2.54 | AA | +2.0 / +2.0 | 1.49 | −37.5 | 1.6 | 1.17 | 2011-12-23 · M 4.375 pp · Above | −0.82 / −1.79 / +2.08 |
| 5 | 2016-12-22 | +2.11 / +0.57 | AA | −7.0 / +15.0 | 0.69 | −56.7 | 8.0 | 1.22 | 2016-12-23 · M 5.125 pp · Above | +3.01 / +4.24 / −3.79 |
| 6 | 2009-12-23 | +1.52 / +0.17 | BB | +11.0 / +19.0 | 0.87 | — | — | 1.24 | 2009-12-24 · M 4.375 pp · Below | −1.46 / −1.49 / +1.78 |
| 7 | 2005-12-22 | −0.80 / +0.49 | BB | +3.0 / +8.0 | 1.28 | — | — | 1.28 | 2005-12-23 · L 4.020 pp · Below | −1.23 / −1.22 / +1.47 |

## USDBRL

Dec 2005–Jan 2026. Last date with all five marks on or before 24 Dec → last such date on or before 8 / 15 Jan. Pre ends strictly before entry. Rates use the prior joint date. USD pair % through 8 and 15 Jan, then long local currency % through 15 Jan with frozen policy accrual. L/M/H rank the pair’s own policy differential across 21 turns. Above/Below means above both or at/below both 50- and 200-session means.

**spot8 / spot15 / proxy15**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | −1.01 / −0.30 / +0.89 (9) | −1.08 / −2.16 / +2.79 (12) | — / — / — (0) |
| 21-session move | −1.10 / −2.37 / +3.00 (12) | −0.52 / −0.42 / +1.04 (9) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +2.27 / −0.78 / +1.33 (1) | −1.02 / −1.28 / +1.91 (18) | −1.73 / −2.59 / +3.25 (2) |
| 21-session z | −0.91 / +2.30 / −2.08 (1) | −0.58 / −0.78 / +1.35 (15) | −1.17 / −2.32 / +2.87 (5) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | −1.37 / −2.16 / +2.86 (16) | +0.34 / −0.09 / +0.45 (5) | Mean |
| 200-session mean | −1.01 / −2.32 / +2.87 (13) | −0.78 / −0.56 / +1.12 (8) | Mean |
| 2y over 5 marks | −1.01 / −2.00 / +2.47 (13) | −1.14 / −1.32 / +2.01 (8) | 0 bp |
| 2y over 21 marks | −1.02 / −1.93 / +2.57 (12) | −1.01 / −0.78 / +1.33 (9) | 0 bp |
| 20-day RV | −1.04 / −2.32 / +2.87 (13) | −0.95 / −0.74 / +1.34 (8) | 1× |
| Futures net | −1.17 / −1.93 / +2.57 (8) | −1.00 / −2.32 / +2.87 (7) | 0 |
| Net percentile | −1.76 / −1.87 / +2.47 (5) | −1.00 / −2.32 / +2.87 (9) | 50th |
| Weekly net change | −1.76 / −2.00 / +2.67 (7) | −0.91 / −2.33 / +2.87 (7) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | spot8 / spot15 / proxy15 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-21 | −2.46 / −4.54 | AA | +14.0 / +10.0 | 1.94 | +8.9 | 76.1 | — | — | — |
| 1 | 2017-12-21 | −0.99 / +1.90 | AA | +8.0 / +10.0 | 1.32 | −2.6 | 15.6 | 1.06 | 2017-12-22 · L 5.625 pp · Above | −2.71 / −3.15 / +3.59 |
| 2 | 2012-12-21 | −0.29 / −0.93 | AA | +1.0 / +1.0 | 0.88 | +3.8 | 87.5 | 1.06 | 2012-12-24 · L 7.125 pp · Above | −1.91 / −2.00 / +2.47 |
| 3 | 2011-12-22 | −0.43 / +2.11 | AA | +3.0 / +1.0 | 1.52 | +0.6 | — | 1.06 | 2011-12-23 · H 10.875 pp · Above | −0.58 / −3.50 / +4.27 |
| 4 | 2015-12-23 | +0.64 / +6.53 | AA | +1.0 / +6.0 | 1.24 | +8.2 | 82.2 | 1.31 | 2015-12-24 · H 13.875 pp · Above | +2.85 / +2.85 / −1.96 |
| 5 | 2021-12-22 | −0.14 / +2.07 | AA | +3.0 / +18.0 | 0.76 | −6.9 | 21.3 | 1.32 | 2021-12-23 · M 9.125 pp · Above | −1.00 / −2.51 / +3.14 |
| 6 | 2016-12-22 | −2.30 / −1.32 | AB | −6.0 / +13.0 | 0.75 | +6.3 | 51.7 | 1.34 | 2016-12-23 · H 13.125 pp · Mixed | −1.76 / −1.87 / +2.67 |
| 7 | 2008-12-23 | +0.35 / −3.29 | AA | +12.0 / −13.0 | 3.64 | — | — | 1.36 | 2008-12-24 · H 13.625 pp · Above | −4.63 / −0.22 / +1.04 |

## USDZAR

Dec 2005–Jan 2026. Last date with all five marks on or before 24 Dec → last such date on or before 8 / 15 Jan. Pre ends strictly before entry. Rates use the prior joint date. USD pair % through 8 and 15 Jan, then long local currency % through 15 Jan with frozen policy accrual. L/M/H rank the pair’s own policy differential across 21 turns. Above/Below means above both or at/below both 50- and 200-session means.

**spot8 / spot15 / proxy15**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +0.36 / +0.58 / −0.38 (9) | −0.31 / −0.55 / +0.88 (12) | — / — / — (0) |
| 21-session move | +0.05 / −0.85 / +1.11 (8) | −0.06 / +0.68 / −0.51 (13) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | −0.37 / −0.67 / +0.90 (4) | −0.06 / +0.68 / −0.51 (15) | +0.23 / −0.65 / +0.98 (2) |
| 21-session z | +0.07 / +0.15 / +0.09 (6) | −0.58 / −0.97 / +1.13 (11) | +0.38 / −0.08 / +0.35 (4) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | −0.57 / −1.13 / +1.53 (10) | +0.05 / +1.61 / −1.30 (11) | Mean |
| 200-session mean | +0.07 / +0.11 / +0.15 (12) | −0.81 / −1.53 / +1.97 (9) | Mean |
| 2y over 5 marks | −0.06 / −0.37 / +0.68 (11) | −0.26 / −0.60 / +0.82 (10) | 0 bp |
| 2y over 21 marks | −0.57 / −1.13 / +1.53 (12) | +0.36 / +0.68 / −0.51 (9) | 0 bp |
| 20-day RV | −0.19 / −0.55 / +0.88 (10) | −0.06 / +1.61 / −1.30 (11) | 1× |
| Futures net | +0.36 / −0.97 / +1.13 (3) | −0.56 / −0.74 / +1.08 (9) | 0 |
| Net percentile | +0.05 / −0.97 / +1.13 (5) | +0.25 / −0.69 / +0.91 (4) | 50th |
| Weekly net change | +0.36 / +1.61 / −1.30 (3) | −0.57 / −1.42 / +1.64 (8) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | spot8 / spot15 / proxy15 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-21 | +0.58 / +0.77 | AA | +14.0 / +10.0 | 0.70 | −1.8 | 27.1 | — | — | — |
| 1 | 2013-12-23 | +0.60 / +2.74 | AA | +4.0 / +9.0 | 0.76 | — | — | 0.61 | 2013-12-24 · M 4.875 pp · Above | +4.12 / +5.18 / −4.65 |
| 2 | 2021-12-22 | −1.60 / −0.90 | AA | −1.0 / +5.0 | 1.13 | −1.8 | 57.2 | 0.94 | 2021-12-23 · L 3.625 pp · Above | −0.58 / −1.90 / +2.15 |
| 3 | 2009-12-23 | +2.51 / +2.14 | AB | +11.0 / +19.0 | 0.91 | — | — | 0.97 | 2009-12-24 · H 6.875 pp · Mixed | −2.09 / −1.53 / +1.97 |
| 4 | 2012-12-21 | −0.33 / −4.01 | BA | +2.0 / −1.0 | 0.73 | — | — | 1.00 | 2012-12-24 · M 4.875 pp · Mixed | −0.06 / +2.69 / −2.33 |
| 5 | 2016-12-22 | +0.57 / −0.80 | AB | −7.0 / +15.0 | 0.99 | −0.2 | — | 1.17 | 2016-12-23 · H 6.375 pp · Mixed | −1.81 / −3.48 / +3.98 |
| 6 | 2005-12-22 | −1.48 / −2.64 | BB | +3.0 / +8.0 | 0.77 | — | — | 1.18 | 2005-12-23 · L 2.750 pp · Below | −4.54 / −5.12 / +5.57 |
| 7 | 2006-12-21 | +0.42 / −2.19 | BA | −7.0 / −9.0 | 0.73 | — | — | 1.19 | 2006-12-22 · M 3.750 pp · Mixed | +2.52 / +2.44 / −2.18 |

## USDINR

Dec 2005–Jan 2026. Last date with all five marks on or before 24 Dec → last such date on or before 8 / 15 Jan. Pre ends strictly before entry. Rates use the prior joint date. USD pair % through 8 and 15 Jan, then long local currency % through 15 Jan with frozen policy accrual. L/M/H rank the pair’s own policy differential across 21 turns. Above/Below means above both or at/below both 50- and 200-session means.

**spot8 / spot15 / proxy15**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +0.26 / −0.72 / +1.07 (8) | −0.05 / −0.05 / +0.14 (12) | −0.63 / −0.30 / +0.52 (1) |
| 21-session move | −0.21 / −1.25 / +1.51 (9) | +0.26 / −0.10 / +0.39 (12) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +0.03 / +0.50 / −0.40 (5) | −0.11 / −0.64 / +0.91 (15) | +0.88 / +1.44 / −1.30 (1) |
| 21-session z | +0.03 / +1.30 / −1.00 (3) | −0.05 / −0.49 / +0.86 (16) | −0.25 / −0.45 / +0.79 (2) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.13 / −0.67 / +0.98 (13) | −0.37 / −0.32 / +0.66 (8) | Mean |
| 200-session mean | +0.13 / −0.34 / +0.80 (15) | −0.63 / −0.47 / +0.71 (6) | Mean |
| 2y over 5 marks | −0.11 / −0.67 / +0.98 (13) | +0.02 / +0.12 / +0.08 (8) | 0 bp |
| 2y over 21 marks | −0.04 / −0.72 / +1.07 (12) | +0.01 / +0.14 / −0.02 (9) | 0 bp |
| 20-day RV | +0.03 / +0.50 / −0.40 (9) | −0.05 / −0.49 / +0.86 (12) | 1× |
| Futures net | — / — / — (0) | — / — / — (0) | 0 |
| Net percentile | — / — / — (0) | — / — / — (0) | 50th |
| Weekly net change | — / — / — (0) | — / — / — (0) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | spot8 / spot15 / proxy15 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-21 | +0.20 / −1.00 | BB | +7.0 / +1.0 | 1.11 | — | — | — | — | — |
| 1 | 2017-12-21 | −0.53 / −1.37 | BB | +8.0 / +10.0 | 0.85 | — | — | 0.51 | 2017-12-22 · M 4.625 pp · Below | −0.84 / −0.64 / +0.91 |
| 2 | 2006-12-21 | −0.11 / −0.58 | BB | +1.0 / −5.0 | 0.60 | — | — | 0.51 | 2006-12-22 · L 2.000 pp · Below | −0.11 / +0.14 / −0.02 |
| 3 | 2020-12-22 | +0.39 / −0.42 | BB | 0.0 / −5.0 | 0.89 | — | — | 0.73 | 2020-12-23 · M 3.875 pp · Below | −0.62 / −0.94 / +1.19 |
| 4 | 2013-12-23 | +0.24 / −1.76 | BA | +3.0 / +9.0 | 0.82 | — | — | 0.85 | 2013-12-24 · H 7.625 pp · Mixed | +0.52 / −0.34 / +0.80 |
| 5 | 2005-12-22 | −0.31 / −1.40 | BA | +6.0 / +4.0 | 1.63 | — | — | 0.93 | 2005-12-23 · L 2.000 pp · Mixed | −1.75 / −2.24 / +2.41 |
| 6 | 2010-12-22 | −0.73 / −0.95 | AB | −3.0 / +11.0 | 1.10 | — | — | 1.02 | 2010-12-23 · H 6.125 pp · Mixed | +0.64 / +0.78 / −0.40 |
| 7 | 2009-12-23 | +0.49 / +0.86 | AB | +7.0 / +20.0 | 0.65 | — | — | 1.08 | 2009-12-24 · M 4.625 pp · Mixed | −2.61 / −1.97 / +2.29 |

## USDIDR

Dec 2005–Jan 2026. Last date with all five marks on or before 24 Dec → last such date on or before 8 / 15 Jan. Pre ends strictly before entry. Rates use the prior joint date. USD pair % through 8 and 15 Jan, then long local currency % through 15 Jan with frozen policy accrual. L/M/H rank the pair’s own policy differential across 21 turns. Above/Below means above both or at/below both 50- and 200-session means.

**spot8 / spot15 / proxy15**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | −0.41 / −0.11 / +0.45 (11) | +0.53 / −0.51 / +0.84 (10) | — / — / — (0) |
| 21-session move | +0.24 / +0.03 / +0.26 (10) | −0.52 / −0.77 / +1.01 (11) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +1.28 / +0.80 / −0.47 (4) | −0.59 / −0.47 / +0.89 (16) | +0.38 / +0.16 / +0.07 (1) |
| 21-session z | −1.74 / −2.71 / +2.85 (3) | +0.16 / +0.16 / +0.07 (17) | −0.86 / −0.51 / +0.96 (1) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.16 / −0.11 / +0.45 (11) | −0.54 / −0.61 / +1.01 (10) | Mean |
| 200-session mean | +0.24 / +0.03 / +0.36 (16) | −0.66 / −1.49 / +1.74 (5) | Mean |
| 2y over 5 marks | −0.41 / +0.27 / +0.28 (13) | +0.07 / −0.60 / +0.91 (8) | 0 bp |
| 2y over 21 marks | −0.38 / −0.47 / +0.89 (12) | +0.32 / +0.27 / +0.07 (9) | 0 bp |
| 20-day RV | +0.53 / +0.46 / +0.04 (10) | −0.41 / −0.43 / +0.81 (11) | 1× |
| Futures net | — / — / — (0) | — / — / — (0) | 0 |
| Net percentile | — / — / — (0) | — / — / — (0) | 50th |
| Weekly net change | — / — / — (0) | — / — / — (0) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | spot8 / spot15 / proxy15 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-21 | −0.20 / +0.64 | AA | +7.0 / +1.0 | 0.65 | — | — | — | — | — |
| 1 | 2017-12-21 | −0.18 / +0.24 | AA | +8.0 / +10.0 | 0.84 | — | — | 0.40 | 2017-12-22 · L 2.875 pp · Above | −0.91 / −1.68 / +1.87 |
| 2 | 2024-12-23 | +0.99 / +1.68 | AA | +5.0 / −1.0 | 0.96 | — | — | 0.60 | 2024-12-24 · L 1.625 pp · Above | +0.32 / +1.10 / −0.99 |
| 3 | 2011-12-22 | −0.55 / +0.13 | AA | +3.0 / +1.0 | 1.94 | — | — | 0.70 | 2011-12-23 · M 5.875 pp · Above | +0.54 / +1.17 / −0.82 |
| 4 | 2012-12-21 | +0.20 / +0.23 | AA | +1.0 / +1.0 | 0.38 | — | — | 0.73 | 2012-12-24 · M 5.625 pp · Above | +0.16 / −0.11 / +0.45 |
| 5 | 2016-12-22 | +0.36 / −0.47 | AA | −6.0 / +13.0 | 0.83 | — | — | 0.76 | 2016-12-23 · M 4.125 pp · Above | −0.52 / −0.77 / +1.01 |
| 6 | 2010-12-22 | +0.16 / +0.61 | AA | −3.0 / +11.0 | 0.68 | — | — | 0.76 | 2010-12-23 · H 6.375 pp · Above | −0.24 / −0.43 / +0.81 |
| 7 | 2013-12-23 | +1.15 / +5.64 | AA | +3.0 / +9.0 | 1.29 | — | — | 0.82 | 2013-12-24 · H 7.375 pp · Above | −0.86 / −0.51 / +0.96 |
