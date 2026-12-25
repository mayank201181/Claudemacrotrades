# 07 · Heating oil and crude, 4 Jan 2000–24 Dec 2026

[Scan](../stands_out.md) · [Daily signals, exclusions and rolls](t07_screen.csv) · [Summary extract](t07_summary.csv) · [Prior states](t07_states.md) · [Source receipts](t07_sources.csv)

D0 is previous close → signal close. +1, +2 and +5 run from signal close to the indicated NYMEX close. +5 is background, not caused by the event. Levels use exchange dates. D0 requires the prior NYMEX close to coincide with the prior Brent date. The next marks are counted on the NYMEX calendar. If Brent has no mark on one of them, its path stays unknown through that horizon.

## Prompt prices · NYMEX closes through 24 Dec 2026

| NY date | HOF27 | BZG27 | BZH27 | BZ G−H | CLG27 | Crack |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-12-22 | 3.4213 | 93.90 | 91.34 | +2.56 | 84.34 | 59.3546 |
| 2026-12-23 | 3.2865 | 90.65 | 88.45 | +2.20 | 81.29 | 56.7430 |
| 2026-12-24 | 3.1600 | 90.80 | 88.22 | +2.58 | 80.93 | 51.7900 |

HO in dollars per gallon, other columns in dollars per barrel. The last row uses the same named deliveries as the preceding two dates, including the 24 December early close. Brent G−H means February minus March. Crack = 42 × January heating oil less February WTI. The generic 24 December Brent bar was already on the second contract.

## Signals

- **Diesel led.** Front HO return ≤ −3.50% and Brent return strictly greater than half the signed HO return. Flat or rising Brent qualifies.
- **Both fell.** Same HO cut and Brent at or below half the signed HO return.
- **Crude only.** Brent return ≤ −3.50% and HO flat or higher.
- **Back** means D0 Brent M1−M2 strictly above zero. Flat and contango form the complement.
- Of 6,777 NYMEX dates in 2000–24 Dec 2026, 48 lack one of the two required Brent endpoints (25 missing closes), 165 have different prior dates and 822 more change delivery. That leaves 5,742 comparable D0 dates. Thresholds use integer price ticks.
- The screen includes every raw candidate before these exclusions and every missing Brent endpoint. A row contributes only if eligible. H, W and B denote heating oil, WTI and Brent. “Expires” flags D0 final marks. “Roll” flags switches from D0 to that horizon. Roll 0 flags switches into D0. A question mark denotes an unavailable interval. The first mark of a new contract is excluded from D0. Of 51 eligible diesel-led dates, 13 coincide with a last trade proxy. For Brent +2, 1 historical path lacks a required mark (30 Dec 2004 → 4 Jan 2005). The 24 Dec 2026 path remains open.

## Returns by Brent curve

**4 Jan 2000–24 Dec 2026. D0 is previous close → signal close. +1, +2 and +5 run from signal close to the indicated NYMEX close. +5 is background, not caused by the event.** In each cell the top line is the group median · number lower/n. The second line is the equivalent for all comparable dates in that D0 curve state. The all-date comparison includes events and keeps the same horizon and missing-mark rules. Observations can overlap.

| Group | Brent M1−M2 | End | Brent % | WTI % | Crack $/bbl |
| --- | ---: | ---: | ---: | ---: | ---: |
| Diesel led | All | D0 | −0.98 · 39/51<br>+0.11 · 2,700/5,742 | −1.46 · 43/51<br>+0.11 · 2,726/5,741 | −2.85 · 50/51<br>0.00 · 2,865/5,742 |
| Diesel led | All | +1 | +1.13 · 15/49<br>+0.11 · 2,700/5,720 | +1.22 · 15/50<br>+0.10 · 2,735/5,740 | −0.03 · 27/50<br>0.00 · 2,877/5,741 |
| Diesel led | All | +2 | +0.95 · 16/49<br>+0.21 · 2,644/5,700 | +0.98 · 19/50<br>+0.18 · 2,722/5,739 | +0.01 · 25/50<br>+0.02 · 2,825/5,740 |
| Diesel led | All | +5 | +2.38 · 21/49<br>+0.48 · 2,580/5,649 | +2.99 · 21/50<br>+0.41 · 2,645/5,737 | −0.56 · 30/50<br>+0.06 · 2,782/5,738 |
| Diesel led | Back | D0 | −1.29 · 31/40<br>+0.22 · 1,491/3,376 | −1.54 · 34/40<br>+0.19 · 1,549/3,376 | −4.21 · 39/40<br>0.00 · 1,697/3,376 |
| Diesel led | Back | +1 | +1.13 · 11/39<br>+0.18 · 1,518/3,361 | +1.20 · 10/39<br>+0.16 · 1,562/3,375 | −0.07 · 24/39<br>−0.02 · 1,717/3,375 |
| Diesel led | Back | +2 | +0.39 · 14/39<br>+0.29 · 1,482/3,348 | +0.30 · 16/39<br>+0.30 · 1,526/3,374 | −0.44 · 22/39<br>+0.01 · 1,671/3,374 |
| Diesel led | Back | +5 | +0.10 · 19/39<br>+0.73 · 1,418/3,315 | +0.73 · 19/39<br>+0.57 · 1,482/3,372 | −0.92 · 25/39<br>+0.03 · 1,665/3,372 |
| Diesel led | Flat/contango | D0 | −0.71 · 8/11<br>−0.06 · 1,209/2,366 | −0.51 · 9/11<br>0.00 · 1,177/2,365 | −2.60 · 11/11<br>+0.01 · 1,168/2,366 |
| Diesel led | Flat/contango | +1 | +0.86 · 4/10<br>−0.01 · 1,182/2,359 | +1.82 · 5/11<br>+0.01 · 1,173/2,365 | +0.47 · 3/11<br>+0.02 · 1,160/2,366 |
| Diesel led | Flat/contango | +2 | +1.92 · 2/10<br>+0.01 · 1,162/2,352 | +1.87 · 3/11<br>−0.04 · 1,196/2,365 | +0.85 · 3/11<br>+0.03 · 1,154/2,366 |
| Diesel led | Flat/contango | +5 | +5.78 · 2/10<br>+0.01 · 1,162/2,334 | +6.39 · 2/11<br>+0.11 · 1,163/2,365 | +0.15 · 5/11<br>+0.10 · 1,117/2,366 |
| Both fell | All | D0 | −4.53 · 228/228<br>+0.11 · 2,700/5,742 | −4.56 · 227/227<br>+0.11 · 2,726/5,741 | −0.53 · 180/228<br>0.00 · 2,865/5,742 |
| Both fell | All | +1 | +0.30 · 101/227<br>+0.11 · 2,700/5,720 | +0.15 · 105/227<br>+0.10 · 2,735/5,740 | +0.05 · 111/228<br>0.00 · 2,877/5,741 |
| Both fell | All | +2 | +0.35 · 101/225<br>+0.21 · 2,644/5,700 | +0.45 · 103/226<br>+0.18 · 2,722/5,739 | +0.11 · 105/227<br>+0.02 · 2,825/5,740 |
| Both fell | All | +5 | +0.70 · 102/223<br>+0.48 · 2,580/5,649 | +0.82 · 104/226<br>+0.41 · 2,645/5,737 | +0.28 · 101/227<br>+0.06 · 2,782/5,738 |
| Both fell | Back | D0 | −4.43 · 94/94<br>+0.22 · 1,491/3,376 | −4.60 · 94/94<br>+0.19 · 1,549/3,376 | −0.72 · 81/94<br>0.00 · 1,697/3,376 |
| Both fell | Back | +1 | −0.02 · 47/94<br>+0.18 · 1,518/3,361 | −0.14 · 49/94<br>+0.16 · 1,562/3,375 | +0.05 · 46/94<br>−0.02 · 1,717/3,375 |
| Both fell | Back | +2 | +0.02 · 46/93<br>+0.29 · 1,482/3,348 | −0.30 · 49/93<br>+0.30 · 1,526/3,374 | +0.18 · 37/93<br>+0.01 · 1,671/3,374 |
| Both fell | Back | +5 | +0.46 · 43/92<br>+0.73 · 1,418/3,315 | −0.21 · 48/93<br>+0.57 · 1,482/3,372 | +0.56 · 35/93<br>+0.03 · 1,665/3,372 |
| Both fell | Flat/contango | D0 | −4.55 · 134/134<br>−0.06 · 1,209/2,366 | −4.53 · 133/133<br>0.00 · 1,177/2,365 | −0.38 · 99/134<br>+0.01 · 1,168/2,366 |
| Both fell | Flat/contango | +1 | +0.68 · 54/133<br>−0.01 · 1,182/2,359 | +0.58 · 56/133<br>+0.01 · 1,173/2,365 | +0.05 · 65/134<br>+0.02 · 1,160/2,366 |
| Both fell | Flat/contango | +2 | +0.61 · 55/132<br>+0.01 · 1,162/2,352 | +0.61 · 54/133<br>−0.04 · 1,196/2,365 | −0.03 · 68/134<br>+0.03 · 1,154/2,366 |
| Both fell | Flat/contango | +5 | +0.76 · 59/131<br>+0.01 · 1,162/2,334 | +1.12 · 56/133<br>+0.11 · 1,163/2,365 | +0.01 · 66/134<br>+0.10 · 1,117/2,366 |
| Crude only | All | D0 | −4.29 · 8/8<br>+0.11 · 2,700/5,742 | −3.95 · 6/8<br>+0.11 · 2,726/5,741 | +4.39 · 1/8<br>0.00 · 2,865/5,742 |
| Crude only | All | +1 | +1.45 · 3/8<br>+0.11 · 2,700/5,720 | +0.96 · 4/8<br>+0.10 · 2,735/5,740 | −0.35 · 5/8<br>0.00 · 2,877/5,741 |
| Crude only | All | +2 | +0.51 · 4/8<br>+0.21 · 2,644/5,700 | +0.05 · 4/8<br>+0.18 · 2,722/5,739 | −1.47 · 5/8<br>+0.02 · 2,825/5,740 |
| Crude only | All | +5 | +0.64 · 3/7<br>+0.48 · 2,580/5,649 | +4.06 · 3/8<br>+0.41 · 2,645/5,737 | −1.38 · 5/8<br>+0.06 · 2,782/5,738 |
| Crude only | Back | D0 | −4.15 · 6/6<br>+0.22 · 1,491/3,376 | −3.72 · 4/6<br>+0.19 · 1,549/3,376 | +5.10 · 1/6<br>0.00 · 1,697/3,376 |
| Crude only | Back | +1 | +1.45 · 2/6<br>+0.18 · 1,518/3,361 | +0.96 · 3/6<br>+0.16 · 1,562/3,375 | −0.60 · 4/6<br>−0.02 · 1,717/3,375 |
| Crude only | Back | +2 | +3.35 · 2/6<br>+0.29 · 1,482/3,348 | +2.61 · 2/6<br>+0.30 · 1,526/3,374 | −1.74 · 4/6<br>+0.01 · 1,671/3,374 |
| Crude only | Back | +5 | +0.64 · 2/5<br>+0.73 · 1,418/3,315 | +4.06 · 2/6<br>+0.57 · 1,482/3,372 | −1.38 · 4/6<br>+0.03 · 1,665/3,372 |
| Crude only | Flat/contango | D0 | −4.84 · 2/2<br>−0.06 · 1,209/2,366 | −4.37 · 2/2<br>0.00 · 1,177/2,365 | +2.82 · 0/2<br>+0.01 · 1,168/2,366 |
| Crude only | Flat/contango | +1 | −3.32 · 1/2<br>−0.01 · 1,182/2,359 | −2.18 · 1/2<br>+0.01 · 1,173/2,365 | +1.45 · 1/2<br>+0.02 · 1,160/2,366 |
| Crude only | Flat/contango | +2 | −5.58 · 2/2<br>+0.01 · 1,162/2,352 | −3.18 · 2/2<br>−0.04 · 1,196/2,365 | +0.56 · 1/2<br>+0.03 · 1,154/2,366 |
| Crude only | Flat/contango | +5 | +9.68 · 1/2<br>+0.01 · 1,162/2,334 | +14.63 · 1/2<br>+0.11 · 1,163/2,365 | +0.45 · 1/2<br>+0.10 · 1,117/2,366 |

## Both sides of 31 December

**4 Jan 2000–24 Dec 2026. Signal close → 31 December close / 31 December close → stated NYMEX close.** Use the final NYMEX mark on or before 31 December. A signal already on that mark has a zero first leg. Crude returns rebase at each leg start. Medians (n) on crossing dates only, including all eligible dates for comparison. A blank affects only its own leg. All D0 spans are within one year after roll exclusions. +5 is background, not caused by the event. [Every paired path and endpoint](t07_turn.csv)

| End | Turn dates | Brent % | WTI % | Crack $/bbl |
| --- | ---: | ---: | ---: | ---: |
| +1 | All dates | 0.00 (16) / +2.39 (15) | 0.00 (16) / +1.81 (16) | 0.00 (16) / −0.12 (16) |
| +1 | Diesel led | 0.00 (1) / — | 0.00 (1) / −3.06 (1) | 0.00 (1) / −1.22 (1) |
| +2 | All dates | 0.00 (41) / +1.64 (40) | 0.00 (41) / +1.42 (41) | 0.00 (41) / −0.09 (41) |
| +2 | Diesel led | 0.00 (3) / +2.24 (2) | 0.00 (3) / +1.53 (3) | 0.00 (3) / −0.73 (3) |
| +2 | Both fell | +2.25 (1) / −0.16 (1) | +1.20 (1) / −0.76 (1) | +0.47 (1) / +0.39 (1) |
| +5 | All dates | 0.00 (105) / +1.73 (107) | 0.00 (109) / +1.57 (109) | 0.00 (109) / −0.15 (109) |
| +5 | Diesel led | +0.34 (4) / +4.58 (3) | +1.84 (4) / +4.10 (4) | +0.06 (4) / −0.93 (4) |
| +5 | Both fell | +4.60 (3) / +2.06 (3) | +6.77 (3) / +2.49 (3) | −0.54 (3) / −0.14 (3) |

## Roll and data conventions

- Hold one barrel through each interval, switching at the outgoing close. At a switch subtract the incoming contract’s prior quote from today’s prompt. Sum those same-contract dollar moves, then scale by entry prompt for crude percentages. WTI returns starting at a nonpositive price stay blank. The crack is the dollar change in 42 × HO less WTI with each leg rolled separately. The two prompts need not share a delivery month.
- HO uses the final NYMEX date of the month. The CL proxy counts back three NYMEX sessions from the 25th or the preceding session when shut. Brent uses [D08’s archived roll calendar and dated CO strip](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t05_inputs.py). Historical dates are proxies, including July 2023–December 2025 month-end marks, penultimate in December. Unadjusted front closes feed the prior state. WTI and crack momentum and volatility use dollar changes to accommodate signed levels. CFTC disaggregated managed money is available for each future, with NYMEX Brent as the positioning proxy. No dedicated crack series is used.
- 1998–2004 NYMEX uses EIA’s archived May 2026 workbook. All 249 HO and WTI closes in 2000 are present. The 1998–2006 panel matches all 2,246 EIA dates. The 13 remaining raw Yahoo blanks on SPX-open dates fall outside that NYMEX calendar. HO has three decimals unless a named front confirms the EIA value within rounding and gives a fourth decimal. Through 2004 Brent uses the calendar-matched archive in D08. From Jan 2005 to 8 Sep 2026 use the paired daily generic archive. A dated HO close fills 2 Jan 2007, corroborated by same-delivery volume. Trading range and volume corroborate the repeated Brent close on 26 Sep 2014. From 9 Sep use D11 prompt prices and dated contracts for the calendar spreads and switches. [Shared receipts](market_sources.csv) · [Construction and assertions](t07_inputs.py)
