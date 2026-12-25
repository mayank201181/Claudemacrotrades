# 09 · USDINR · low-volatility breakouts

[Scan](../stands_out.md) · [Conventions and sources](README.md) · [Event ledger](t09_events.csv) · [All splits](t09_splits.csv) · [Nearest observations](t09_nearest.csv) · [Reference states](t09_targets.csv)

Cells give **median outcomes in the printed order (n)**. A shared n applies to every horizon in that cell. Unavailable controls enter neither side. A/B means above / at or below the 50- then 200-session mean. Net k is the named futures contract in thousands. For Brent, WTI and gold the net is managed money. Other available nets are leveraged funds. The 2y columns are bp. The RV ratio uses the preceding 252 daily estimates. The reference is the last available setup for comparison. Each row below it is an earlier event with complete outcomes, ranked using only the prior state.

## USDINR · Closing marks

2 Feb 1999 through 18 Dec 2026. The signal mark must exceed the highest of the previous 20 close proxies (H.10 noon NY, then Yahoo hourly on 14–18 Dec 2026). 20-return annualised log RV through the signal must be below the prior 252 estimates’ 25th percentile. Percent from the signal mark to +5 and +20 subsequent marks. C12 state ends one mark earlier. US controls stop a day earlier for marks before 16:00 NY. US 2y in bp, no identified INR TFF contract. RBI labels cover positive auction awards in the preceding seven calendar days. Friday is a comparison state for the next mark and did not qualify. [Details](t09_audit.md)

**+5 % / +20 %**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +0.02 / −0.01 (158) | −0.04 / −0.04 (23) | +0.13 / +0.12 (8) |
| 21-session move | +0.02 / 0.00 (162) | −0.11 / +0.11 (24) | 0.00 / −0.18 (3) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | — / — (0) | 0.00 / −0.01 (148) | +0.13 / +0.39 (41) |
| 21-session z | — / — (0) | 0.00 / 0.00 (156) | +0.11 / 0.00 (33) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.01 / 0.00 (168) | +0.12 / −0.07 (21) | Mean |
| 200-session mean | +0.03 / +0.02 (152) | −0.16 / −0.24 (37) | Mean |
| 2y over 5 marks | +0.02 / −0.06 (106) | 0.00 / +0.05 (83) | 0 bp |
| 2y over 21 marks | +0.05 / 0.00 (111) | −0.02 / −0.01 (78) | 0 bp |
| 20-day RV | −0.05 / +1.23 (1) | +0.02 / 0.00 (188) | 1× |
| Futures net | — / — (0) | — / — (0) | 0 |
| Net percentile | — / — (0) | — / — (0) | 50th |
| Weekly net change | — / — (0) | — / — (0) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | +5 % / +20 % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-18 | −0.04 / −1.26 | BB | +7.0 / +1.0 | 1.20 | — | — | — | — | — |
| 1 | 2014-06-13 | +0.79 / +0.25 | BB | +2.0 / +3.0 | 0.86 | — | — | 1.09 | 2014-06-16 · Injection only | −0.03 / −0.02 |
| 2 | 2019-04-22 | +0.37 / +0.91 | BB | +3.0 / −2.0 | 0.86 | — | — | 1.14 | 2019-04-23 · Both | −0.20 / −0.24 |
| 3 | 2019-04-19 | +0.23 / +0.95 | BB | +3.0 / −2.0 | 0.84 | — | — | 1.15 | 2019-04-22 · Both | +0.23 / −0.07 |
| 4 | 2010-02-04 | −0.30 / −0.13 | BB | −2.0 / −21.0 | 0.77 | — | — | 1.21 | 2010-02-05 · No match | −0.60 / −2.61 |
| 5 | 2019-04-23 | +0.39 / +1.31 | BB | −2.0 / −3.0 | 0.86 | — | — | 1.24 | 2019-04-24 · Injection only | −0.56 / −0.29 |
| 6 | 2021-06-14 | +0.49 / −0.44 | BB | +2.0 / 0.0 | 0.72 | — | — | 1.29 | 2021-06-15 · No match | +1.39 / +1.62 |
| 7 | 2014-04-21 | +0.45 / −0.51 | BB | +6.0 / −4.0 | 0.64 | — | — | 1.36 | 2014-04-22 · Injection only | −0.94 / −3.65 |

## USDINR · Intraday highs

8 Jan 2026 through 18 Dec 2026. The signal mark must exceed the highest hourly high across the previous 20 observed Yahoo sessions ending at 17:00 NY. 20-return annualised log RV through the signal must be below the prior 252 estimates’ 25th percentile. Percent from the signal mark to +5 and +20 subsequent marks. C12 state ends one mark earlier. US controls stop a day earlier for marks before 16:00 NY. US 2y in bp, no identified INR TFF contract. RBI labels cover positive auction awards in the preceding seven calendar days. Friday is a comparison state for the next mark and did not qualify. [Details](t09_audit.md)

**+5 % / +20 %**

| Prior state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5-session move | +0.06 / −0.98 (8) | — / — (0) | — / — (0) |
| 21-session move | −0.28 / −1.14 (7) | +1.07 / −0.17 (1) | — / — (0) |
| **Size** | **z < −1** | **−1 to +1** | **z > +1** |
| 5-session z | — / — (0) | −1.12 / −1.25 (5) | +0.41 / −0.59 (3) |
| 21-session z | — / — (0) | +0.46 / −0.59 (3) | −1.12 / −1.25 (5) |
| **State** | **Above** | **At or below** | **Cut** |
| 50-session mean | +0.06 / −0.98 (8) | — / — (0) | Mean |
| 200-session mean | +0.06 / −0.98 (8) | — / — (0) | Mean |
| 2y over 5 marks | +0.46 / −0.59 (5) | −1.67 / −1.69 (3) | 0 bp |
| 2y over 21 marks | +0.06 / −0.98 (8) | — / — (0) | 0 bp |
| 20-day RV | — / — (0) | +0.06 / −0.98 (8) | 1× |
| Futures net | — / — (0) | — / — (0) | 0 |
| Net percentile | — / — (0) | — / — (0) | 50th |
| Weekly net change | — / — (0) | — / — (0) | 0 |

**Closest prior setups (n=7)**

| # | Pre close | 5 / 21 | MA | 2y 5 / 21 | RV× | Net k | Rank % | Distance | Event | +5 % / +20 % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ref | 2026-12-18 | −0.02 / −1.06 | BB | +7.0 / +1.0 | 1.06 | — | — | — | — | — |
| 1 | 2026-01-15 | +0.50 / −0.06 | AA | +7.0 / +5.0 | 0.90 | — | — | 0.99 | 2026-01-16 · Injection only | +1.07 / −0.17 |
| 2 | 2026-09-30 | +0.09 / +0.93 | AA | +18.0 / +55.0 | 0.68 | — | — | 2.13 | 2026-10-01 · Absorption only | +0.46 / −1.14 |
| 3 | 2026-01-19 | +0.85 / +1.45 | AA | +5.0 / +11.0 | 0.71 | — | — | 2.18 | 2026-01-20 · Injection only | +0.41 / −0.51 |
| 4 | 2026-01-20 | +0.92 / +1.68 | AA | +6.0 / +11.0 | 0.69 | — | — | 2.37 | 2026-01-21 · Injection only | +0.55 / −0.81 |
| 5 | 2026-09-14 | +1.13 / +0.13 | AA | +28.0 / +50.0 | 0.68 | — | — | 2.40 | 2026-09-15 · Absorption only | −0.28 / −0.59 |
| 6 | 2026-01-27 | +0.41 / +1.74 | AA | −7.0 / +6.0 | 0.71 | — | — | 2.45 | 2026-01-28 · Injection only | −1.79 / −1.25 |
| 7 | 2026-10-05 | +0.33 / +1.93 | AA | −8.0 / +50.0 | 0.62 | — | — | 2.54 | 2026-10-06 · Absorption only | −1.12 / −1.69 |
