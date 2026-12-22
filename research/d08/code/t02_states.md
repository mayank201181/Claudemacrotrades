# 02 · S&P e-mini positioning and open interest

[Scan](../stands_out.md) · [Conventions and sources](README.md) · [Event ledger](t02_events.csv) · [All splits](t02_splits.csv) · [Nearest observations](t02_nearest.csv) · [Reference states](t02_targets.csv)

Cells give **median outcomes in the printed order (n)**. A shared n applies to every horizon in that cell. Unavailable controls enter neither side. A/B means above / at or below the 50- then 200-session mean. Net k is the named futures contract in thousands. For Brent, WTI and gold the net is managed money. Other available nets are leveraged funds. The 2y columns are bp. The RV ratio uses the preceding 252 daily estimates. The reference is the last available setup for comparison. Each row below it is an earlier event with complete outcomes, ranked using only the prior state.

## SPX · P · position date

CFTC position date close, historical only. The figure was still private then. SPX in % from that close to 5, 20 and 60 SPX sessions later. State ends one common session before entry. The reference is the 16 Dec 2026 report released 18 Dec. OI and SPX direction compare the two weekly position dates.

**+5 / +20 / +60**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +0.30 / +1.79 / +2.30 (14) | +0.57 / +1.36 / +3.05 (18) | — / — / — (0) |
| 21-session move | +0.37 / +1.79 / +2.71 (16) | +0.90 / +1.36 / +2.74 (16) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +1.02 / +1.17 / +3.21 (11) | +0.42 / +1.69 / +2.60 (19) | +0.22 / −0.81 / −0.45 (2) |
| 21-session z | +0.79 / +1.17 / +2.26 (15) | +0.57 / +1.94 / +2.85 (14) | −1.86 / +1.69 / −1.20 (3) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.33 / +1.69 / +2.60 (17) | +0.79 / +1.54 / +3.21 (15) | Mean |
| 200-session mean | +0.45 / +1.48 / +2.71 (26) | +0.83 / +2.54 / +2.06 (6) | Mean |
| 2y over 5 marks | −0.73 / +0.21 / −1.63 (14) | +0.91 / +1.92 / +3.09 (18) | 0 bp |
| 2y over 21 marks | +0.18 / +1.02 / +1.56 (22) | +0.81 / +2.11 / +3.87 (10) | 0 bp |
| 20-day RV | +0.49 / +1.62 / +1.56 (20) | +0.45 / +1.66 / +2.85 (12) | 1× |
| Futures net | +0.03 / +1.54 / −7.64 (9) | +0.64 / +1.69 / +2.96 (23) | 0 |
| Net percentile | +0.45 / +1.62 / +2.71 (32) | — / — / — (0) | 50th |
| Weekly net change | +0.64 / +1.54 / +2.89 (23) | +0.03 / +1.94 / +2.35 (9) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | +5 / +20 / +60 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-15 | −5.01 / −8.84 | BB | −16.0 / −21.0 | 2.26 | −228.9 | 95.2 | — | — | — |
| 1 | 2018-12-17 | −3.48 / −5.76 | BB | −2.0 / −16.0 | 2.20 | −16.9 | 96.5 | 0.95 | 2018-12-18 · 18 Dec 18 position · SPX down · OI rose | −3.08 / +3.53 / +11.26 |
| 2 | 2018-12-21 | −7.05 / −8.53 | BB | −10.0 / −16.0 | 2.17 | +47.8 | 98.4 | 1.10 | 2018-12-24 · 24 Dec 18 position · SPX down · OI fell | +6.76 / +12.39 / +19.12 |
| 3 | 2015-01-05 | −3.26 / −2.59 | BA | −5.0 / +11.0 | 1.70 | −189.6 | 89.5 | 1.27 | 2015-01-06 · 06 Jan 15 position · SPX down · OI fell | +1.02 / +1.94 / +3.21 |
| 4 | 2022-01-24 | −5.42 / −6.10 | BB | 0.0 / +31.0 | 1.21 | −13.0 | 95.9 | 1.35 | 2022-01-25 · 25 Jan 22 position · SPX down · OI rose | +4.36 / −3.01 / +0.85 |
| 5 | 2018-04-02 | −0.25 / −3.58 | BB | −3.0 / +3.0 | 3.16 | +20.0 | 99.0 | 1.38 | 2018-04-03 · 03 Apr 18 position · SPX up · OI rose | +1.62 / +1.54 / +3.26 |
| 6 | 2014-12-15 | −3.43 / −2.44 | BA | −4.0 / +7.0 | 1.06 | −143.1 | 94.6 | 1.49 | 2014-12-16 · 16 Dec 14 position · SPX down · OI rose | +5.55 / +1.01 / +5.50 |
| 7 | 2022-02-18 | −1.58 / −2.99 | BB | −3.0 / +39.0 | 1.75 | +30.5 | 96.5 | 1.53 | 2022-02-22 · 22 Feb 22 position · SPX down · OI rose | +0.03 / +4.81 / −8.85 |

## VIX · P · position date

CFTC position date close, historical only. The figure was still private then. VIX in points from that close to 5, 20 and 60 SPX sessions later. State ends one common session before entry. The reference is the 16 Dec 2026 report released 18 Dec. OI and SPX direction compare the two weekly position dates.

**+5 / +20 / +60**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | −0.58 / −2.00 / −1.31 (19) | −0.07 / −0.48 / −0.89 (13) | — / — / — (0) |
| 21-session move | −0.58 / −1.83 / −0.89 (25) | +0.57 / −0.48 / −1.56 (7) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | −0.70 / −2.10 / +3.57 (4) | +0.17 / −0.55 / −1.82 (15) | −1.36 / −1.18 / −0.57 (13) |
| 21-session z | +0.06 / +2.01 / +5.31 (2) | −0.03 / −1.43 / −1.69 (18) | −2.15 / −1.67 / −0.08 (12) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | −0.63 / −2.79 / −1.31 (21) | +0.08 / +0.06 / −0.89 (11) | Mean |
| 200-session mean | −0.71 / −3.24 / −1.88 (20) | +0.04 / −0.13 / −1.10 (12) | Mean |
| 2y over 5 marks | +0.09 / −1.29 / +0.44 (14) | −0.61 / −1.11 / −2.25 (18) | 0 bp |
| 2y over 21 marks | −0.60 / −1.59 / −1.43 (22) | −0.03 / −0.40 / −0.21 (10) | 0 bp |
| 20-day RV | −0.45 / −2.16 / +0.40 (19) | −0.58 / −0.55 / −1.56 (13) | 1× |
| Futures net | −0.60 / −4.20 / −4.82 (2) | −0.26 / −0.89 / −0.73 (30) | 0 |
| Net percentile | −0.56 / −1.83 / −3.19 (19) | 0.00 / −0.48 / −0.57 (13) | 50th |
| Weekly net change | −0.52 / −3.13 / −2.01 (14) | −0.26 / −0.65 / −0.08 (18) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | +5 / +20 / +60 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-15 | +16.35 / +31.61 | AA | −16.0 / −21.0 | 1.81 | −23.5 | 54.5 | — | — | — |
| 1 | 2018-12-17 | +8.30 / +15.39 | AA | −2.0 / −16.0 | 1.08 | −38.6 | 80.6 | 0.74 | 2018-12-18 · 18 Dec 18 position · SPX down · OI rose | +4.83 / −7.52 / −12.48 |
| 2 | 2018-12-21 | +39.20 / +33.94 | AA | −10.0 / −16.0 | 0.97 | −21.1 | 84.4 | 0.88 | 2018-12-24 · 24 Dec 18 position · SPX down · OI fell | −12.85 / −17.18 / −19.59 |
| 3 | 2018-04-02 | −5.03 / +5.12 | AA | −3.0 / +3.0 | 1.71 | +14.6 | 92.0 | 0.89 | 2018-04-03 · 03 Apr 18 position · SPX up · OI rose | −0.63 / −5.61 / −3.19 |
| 4 | 2015-01-05 | +37.38 / +59.36 | AA | −5.0 / +11.0 | 1.65 | +10.6 | 95.9 | 0.95 | 2015-01-06 · 06 Jan 15 position · SPX down · OI fell | −0.56 / −2.79 / −6.45 |
| 5 | 2021-11-29 | +28.20 / +38.90 | AA | −1.0 / +1.0 | 1.55 | −71.9 | 52.5 | 0.97 | 2021-11-30 · 30 Nov 21 position · SPX down · OI rose | −5.30 / −10.24 / +0.40 |
| 6 | 2021-12-13 | −25.28 / +15.01 | AA | +1.0 / +15.0 | 1.87 | −76.1 | 48.7 | 1.15 | 2021-12-14 · 14 Dec 21 position · SPX down · OI rose | −0.88 / −4.27 / +8.86 |
| 7 | 2018-03-26 | +10.57 / +27.53 | AA | +2.0 / +8.0 | 1.76 | −6.3 | 85.0 | 1.19 | 2018-03-27 · 27 Mar 18 position · SPX down · OI rose | −2.44 / −4.66 / −7.86 |

## SPX · R · public close

First cash close on or after CFTC publication, assuming release before the close. SPX in % from that close to 5, 20 and 60 SPX sessions later. State ends one common session before entry. The reference is the 16 Dec 2026 report released 18 Dec. OI and SPX direction compare the two weekly position dates.

**+5 / +20 / +60**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +0.37 / +0.68 / +1.85 (19) | +1.21 / +2.58 / +0.16 (13) | — / — / — (0) |
| 21-session move | +0.05 / +1.46 / +2.39 (17) | +1.55 / +2.26 / −3.35 (15) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +1.06 / +2.97 / −3.62 (10) | +0.33 / +0.99 / +2.12 (14) | +0.42 / +0.41 / +2.36 (8) |
| 21-session z | +1.64 / +0.78 / −4.52 (12) | +0.24 / +1.82 / +2.61 (17) | +0.05 / +2.13 / +0.16 (3) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.30 / +1.37 / +1.83 (22) | +1.38 / +2.57 / −1.90 (10) | Mean |
| 200-session mean | +0.41 / +1.46 / +1.85 (27) | +0.58 / +3.19 / −5.79 (5) | Mean |
| 2y over 5 marks | −0.02 / −0.71 / +0.07 (14) | +0.49 / +2.40 / +1.92 (18) | 0 bp |
| 2y over 21 marks | +0.58 / +0.68 / −0.76 (21) | +0.41 / +2.13 / +3.25 (11) | 0 bp |
| 20-day RV | +0.77 / +2.18 / +0.07 (20) | +0.07 / +1.64 / +2.78 (12) | 1× |
| Futures net | +0.05 / −0.71 / −5.98 (9) | +0.47 / +2.12 / +2.39 (23) | 0 |
| Net percentile | +0.44 / +1.97 / +1.83 (32) | — / — / — (0) | 50th |
| Weekly net change | +0.49 / +1.97 / +1.92 (22) | +0.33 / +1.80 / +0.99 (10) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | +5 / +20 / +60 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-17 | +2.13 / −1.96 | BB | +3.0 / +1.0 | 2.49 | −158.4 | 99.7 | — | — | — |
| 1 | 2018-05-03 | −1.40 / −0.57 | BA | 0.0 / +21.0 | 2.04 | −18.4 | 97.8 | 1.12 | 2018-05-04 · 01 May 18 position · SPX up · OI fell | +2.41 / +3.13 / +5.74 |
| 2 | 2018-04-05 | +2.22 / −2.39 | BA | +2.0 / +5.0 | 3.26 | +20.0 | 99.0 | 1.16 | 2018-04-06 · 03 Apr 18 position · SPX up · OI rose | +1.99 / +2.26 / +4.69 |
| 3 | 2014-12-18 | +1.27 / +0.46 | AA | +5.0 / +14.0 | 1.58 | −143.1 | 94.6 | 1.35 | 2014-12-19 · 16 Dec 14 position · SPX down · OI rose | +0.96 / −1.86 / +0.90 |
| 4 | 2018-12-20 | −6.91 / −8.30 | BB | −8.0 / −12.0 | 2.12 | −16.9 | 96.5 | 1.41 | 2018-12-21 · 18 Dec 18 position · SPX down · OI rose | +3.73 / +9.19 / +18.14 |
| 5 | 2022-02-17 | −2.75 / −3.36 | BB | −12.0 / +45.0 | 1.82 | +58.5 | 99.0 | 1.41 | 2022-02-18 · 15 Feb 22 position · SPX down · OI rose | +0.58 / +2.58 / −5.98 |
| 6 | 2018-03-29 | −0.11 / −2.69 | BA | −2.0 / +2.0 | 2.97 | −110.9 | 93.3 | 1.42 | 2018-04-02 · 27 Mar 18 position · SPX down · OI rose | +1.21 / +2.56 / +5.47 |
| 7 | 2022-01-27 | −3.48 / −9.61 | BB | +10.0 / +44.0 | 1.06 | −13.0 | 95.9 | 1.43 | 2022-01-28 · 25 Jan 22 position · SPX down · OI rose | +1.55 / −1.31 / −5.79 |

## VIX · R · public close

First cash close on or after CFTC publication, assuming release before the close. VIX in points from that close to 5, 20 and 60 SPX sessions later. State ends one common session before entry. The reference is the 16 Dec 2026 report released 18 Dec. OI and SPX direction compare the two weekly position dates.

**+5 / +20 / +60**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | −0.38 / −0.87 / +0.07 (15) | −0.09 / +0.05 / −0.86 (17) | — / — / — (0) |
| 21-session move | −0.23 / −0.51 / −0.86 (23) | −0.09 / +0.05 / +0.89 (9) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +0.72 / +1.53 / +1.81 (4) | −0.16 / −0.23 / −0.54 (20) | −1.24 / −6.10 / +0.24 (8) |
| 21-session z | −0.56 / −0.46 / +0.66 (2) | −0.01 / −0.59 / −0.54 (20) | −1.74 / +0.39 / +2.59 (10) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.18 / −0.87 / −1.21 (21) | −0.38 / +0.05 / −0.10 (11) | Mean |
| 200-session mean | −0.42 / −1.51 / −1.82 (21) | −0.09 / +0.59 / +0.47 (11) | Mean |
| 2y over 5 marks | +0.28 / +0.14 / −0.39 (14) | −0.40 / −0.59 / −0.16 (18) | 0 bp |
| 2y over 21 marks | −0.23 / −0.44 / −0.86 (21) | +0.07 / −0.51 / −0.10 (11) | 0 bp |
| 20-day RV | 0.00 / +0.08 / −0.02 (18) | −0.16 / −0.69 / −0.54 (14) | 1× |
| Futures net | −0.34 / −2.86 / −4.73 (2) | −0.16 / −0.47 / −0.02 (30) | 0 |
| Net percentile | −0.92 / −1.77 / −1.88 (18) | −0.01 / +0.65 / +0.60 (14) | 50th |
| Weekly net change | −0.42 / −1.51 / −3.02 (13) | +0.07 / +0.59 / +0.42 (19) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | +5 / +20 / +60 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-17 | −22.30 / −19.95 | BA | +3.0 / +1.0 | 1.85 | −17.7 | 69.7 | — | — | — |
| 1 | 2018-04-05 | −17.18 / +3.16 | BA | +2.0 / +5.0 | 1.76 | +14.6 | 92.0 | 0.63 | 2018-04-06 · 03 Apr 18 position · SPX up · OI rose | −4.08 / −6.72 / −5.89 |
| 2 | 2015-01-08 | −11.41 / +19.70 | AA | −5.0 / −2.0 | 1.58 | +10.6 | 95.9 | 0.89 | 2015-01-09 · 06 Jan 15 position · SPX down · OI fell | +3.40 / +1.00 / −3.57 |
| 3 | 2018-05-03 | −2.09 / −20.74 | BA | 0.0 / +21.0 | 0.89 | −8.7 | 80.6 | 0.93 | 2018-05-04 · 01 May 18 position · SPX up · OI fell | −2.12 / −2.03 / −1.94 |
| 4 | 2014-12-18 | −16.28 / +21.28 | AA | +5.0 / +14.0 | 1.63 | −26.5 | 86.3 | 0.95 | 2014-12-19 · 16 Dec 14 position · SPX down · OI rose | −1.43 / +2.36 / −2.42 |
| 5 | 2018-03-29 | −14.44 / +0.60 | AA | −2.0 / +2.0 | 1.68 | −6.3 | 85.0 | 0.96 | 2018-04-02 · 27 Mar 18 position · SPX down · OI rose | −1.85 / −7.69 / −7.70 |
| 6 | 2021-12-16 | −4.68 / +25.66 | AA | −6.0 / +10.0 | 1.90 | −76.1 | 48.7 | 1.07 | 2021-12-17 · 14 Dec 21 position · SPX down · OI rose | −3.89 / +1.22 / +5.10 |
| 7 | 2013-11-07 | +1.16 / −29.03 | BB | −2.0 / −11.0 | 1.18 | −80.1 | 50.0 | 1.07 | 2013-11-08 · 05 Nov 13 position · SPX down · OI rose | −0.71 / +0.59 / +4.33 |

## SPX · T · next close

First cash close strictly after the public session R. SPX in % from that close to 5, 20 and 60 SPX sessions later. State ends one common session before entry. The reference is the 16 Dec 2026 report released 18 Dec. OI and SPX direction compare the two weekly position dates.

**+5 / +20 / +60**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +0.02 / +1.01 / +1.76 (16) | +1.02 / +2.56 / +2.67 (16) | — / — / — (0) |
| 21-session move | +0.16 / +1.72 / +2.57 (20) | +1.33 / +1.77 / −1.60 (12) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +1.98 / +3.55 / −1.96 (8) | −0.04 / +1.71 / +2.72 (19) | +1.03 / +0.03 / +1.42 (5) |
| 21-session z | +1.62 / +1.54 / −3.42 (11) | +0.04 / +1.85 / +2.67 (18) | +0.22 / +1.73 / +1.42 (3) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.27 / +1.54 / +2.50 (19) | +0.03 / +2.85 / +1.57 (13) | Mean |
| 200-session mean | +0.42 / +1.71 / +2.50 (25) | −0.55 / +2.38 / −7.34 (7) | Mean |
| 2y over 5 marks | +0.16 / +0.49 / +0.53 (16) | +0.76 / +2.16 / +2.96 (16) | 0 bp |
| 2y over 21 marks | +0.22 / +1.54 / +0.83 (23) | +0.42 / +1.99 / +3.10 (9) | 0 bp |
| 20-day RV | +0.25 / +2.13 / +0.53 (20) | +0.21 / +1.66 / +2.67 (12) | 1× |
| Futures net | +0.03 / +2.38 / −4.10 (13) | +0.27 / +1.71 / +2.63 (19) | 0 |
| Net percentile | +0.25 / +1.72 / +2.31 (32) | — / — / — (0) | 50th |
| Weekly net change | +0.42 / +1.99 / +2.51 (25) | −0.41 / +0.94 / +0.23 (7) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | +5 / +20 / +60 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-18 | +3.33 / −0.30 | BB | +7.0 / +1.0 | 2.44 | −176.3 | 99.7 | — | — | — |
| 1 | 2018-04-02 | −0.25 / −3.58 | BB | −3.0 / +3.0 | 3.16 | +20.0 | 99.0 | 1.02 | 2018-04-03 · 27 Mar 18 position · SPX down · OI rose | +1.62 / +1.54 / +3.26 |
| 2 | 2022-02-25 | +0.10 / +0.80 | BB | +6.0 / +42.0 | 1.97 | +73.4 | 99.0 | 1.19 | 2022-02-28 · 22 Feb 22 position · SPX down · OI rose | −3.95 / +4.61 / −9.89 |
| 3 | 2017-09-01 | +1.37 / +0.18 | AA | 0.0 / +1.0 | 1.38 | −72.7 | 99.0 | 1.21 | 2017-09-05 · 29 Aug 17 position · SPX down · OI rose | +1.57 / +3.12 / +6.84 |
| 4 | 2014-12-19 | +3.41 / +1.07 | AA | +11.0 / +13.0 | 1.59 | −16.1 | 99.7 | 1.22 | 2014-12-22 · 16 Dec 14 position · SPX down · OI rose | +0.09 / −0.74 / +1.42 |
| 5 | 2012-12-14 | −0.32 / +4.29 | BA | −1.0 / −1.0 | 0.79 | −140.0 | 98.4 | 1.24 | 2012-12-17 · 11 Dec 12 position · SPX up · OI rose | −0.26 / +2.96 / +9.11 |
| 6 | 2013-12-20 | +2.42 / +2.07 | AA | +3.0 / +9.0 | 0.93 | −38.2 | 99.7 | 1.25 | 2013-12-23 · 17 Dec 13 position · SPX down · OI rose | +1.11 / +0.03 / +2.11 |
| 7 | 2013-11-15 | +1.56 / +3.75 | AA | +2.0 / −3.0 | 0.82 | −129.6 | 99.0 | 1.25 | 2013-11-18 · 12 Nov 13 position · SPX up · OI fell | +0.61 / −0.59 / +2.63 |

## VIX · T · next close

First cash close strictly after the public session R. VIX in points from that close to 5, 20 and 60 SPX sessions later. State ends one common session before entry. The reference is the 16 Dec 2026 report released 18 Dec. OI and SPX direction compare the two weekly position dates.

**+5 / +20 / +60**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | −1.90 / −4.04 / +0.51 (16) | +0.30 / −0.63 / −0.70 (16) | — / — / — (0) |
| 21-session move | −1.30 / −2.39 / −0.28 (20) | +0.44 / −0.65 / −0.11 (12) | — / — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | +0.68 / +0.73 / +1.96 (5) | −0.01 / −0.99 / −0.70 (21) | −5.16 / −9.75 / −5.90 (6) |
| 21-session z | +0.09 / +1.50 / +4.12 (2) | +0.31 / −0.99 / −0.70 (21) | −5.01 / −5.15 / +0.40 (9) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | −1.99 / −5.38 / −2.71 (18) | +0.28 / −0.29 / +0.97 (14) | Mean |
| 200-session mean | −1.99 / −5.38 / −1.91 (18) | +0.44 / −0.29 / +0.97 (14) | Mean |
| 2y over 5 marks | −0.16 / +0.06 / +0.54 (16) | −0.20 / −2.55 / −0.81 (16) | 0 bp |
| 2y over 21 marks | −0.40 / −1.90 / −0.70 (23) | +0.29 / −0.62 / +0.47 (9) | 0 bp |
| 20-day RV | −0.52 / −2.56 / −0.15 (18) | +0.12 / −0.32 / −0.12 (14) | 1× |
| Futures net | −2.92 / −6.32 / −4.41 (2) | +0.12 / −0.80 / +0.43 (30) | 0 |
| Net percentile | −1.65 / −2.40 / −1.53 (19) | +0.57 / −0.31 / +1.33 (13) | 50th |
| Weekly net change | −0.40 / −1.90 / −0.70 (15) | +0.24 / −0.99 / +0.40 (17) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | +5 / +20 / +60 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-18 | −25.20 / −29.19 | BB | +7.0 / +1.0 | 1.83 | −17.9 | 69.1 | — | — | — |
| 1 | 2021-12-10 | −39.06 / −0.21 | BB | +7.0 / +26.0 | 1.89 | −76.1 | 48.7 | 0.69 | 2021-12-13 · 07 Dec 21 position · SPX up · OI rose | +2.56 / −1.90 / +9.92 |
| 2 | 2013-11-08 | −2.86 / −21.72 | BB | −1.0 / −5.0 | 1.20 | −83.2 | 48.1 | 0.76 | 2013-11-11 · 05 Nov 13 position · SPX down · OI rose | +0.57 / +1.38 / +2.76 |
| 3 | 2017-09-01 | −10.20 / −2.97 | BB | 0.0 / +1.0 | 2.26 | −69.6 | 58.9 | 0.77 | 2017-09-05 · 29 Aug 17 position · SPX down · OI rose | −1.65 / −2.72 / −1.53 |
| 4 | 2013-11-15 | −5.50 / −9.57 | BB | +2.0 / −3.0 | 0.55 | −81.5 | 50.0 | 0.81 | 2013-11-18 · 12 Nov 13 position · SPX up · OI fell | −0.31 / +3.11 / +0.47 |
| 5 | 2013-11-01 | +1.45 / −24.84 | BB | +1.0 / +2.0 | 1.44 | −66.6 | 52.5 | 0.84 | 2013-11-04 · 22 Oct 13 position · SPX up · OI rose | −0.40 / +1.62 / +5.48 |
| 6 | 2013-12-20 | −12.50 / +2.91 | BB | +3.0 / +9.0 | 0.90 | −101.2 | 29.6 | 0.87 | 2013-12-23 · 17 Dec 13 position · SPX down · OI rose | +0.68 / +0.73 / +1.96 |
| 7 | 2013-11-22 | +0.57 / −7.12 | BB | 0.0 / 0.0 | 0.68 | −85.3 | 45.5 | 0.89 | 2013-11-25 · 19 Nov 13 position · SPX up · OI rose | +1.76 / −0.31 / +1.44 |
