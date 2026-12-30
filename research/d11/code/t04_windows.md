# Offshore yuan and regional FX · 1 Jan 2015–24 Dec 2026

[Scan](../stands_out.md) · [All signal dates and prices](t04_paths.csv) · [Cells](t04_summary.csv) · [Year-end legs including bases](t04_turn.csv) · [States](t04_states.md) · [Market receipts](market_sources.csv)

A positive move means local appreciation. A hit means the local currency finished above its starting value in that orientation. For the seven USD-first quotes, take minus the simple percent return. For AUD/USD, take the simple percent return. Apply the same sign to USD/CNH as to USD/KRW.

- **Clock.** Cumulative change from the last mark before D0 through the D0 mark or one or two further CNH sessions. Dates follow the 17:00 New York close. Require an observed quote on every corresponding date from the start through the endpoint. Any missing intermediate or endpoint mark invalidates that return. No carry-forward or shorter clock.
- **Signal.** USD/CNH fell at least 0.35% on D0. A lower official CNY-per-USD parity than the preceding published fixing is stronger. An increase is weaker. The previous published fixing can precede a mainland holiday. Thirteen signals had no fixing that day and none had an unchanged fixing. The all-date base includes every eligible start, regardless of CNH direction.
- **Beta.** Within each column, regress the local cumulative move on the D0 CNH gain with an intercept. Beta is the slope in percentage points per percentage point. The hit rate is the share of positive moves. A high hit rate and a negative slope can coexist when large gains are already required at entry. The selected sample has a narrow range of D0 gains.
- **Net of DXY.** Keep the same raw trigger. From each signed return subtract its own prior DXY slope times DXY’s change over the corresponding dates. Estimate the slope with an intercept using adjacent one-session returns over the prior 252 CNH sessions, minimum 180 complete pairs, ending before D0. The net beta relates the adjusted local move through the stated endpoint to the adjusted D0 CNH gain. Net hits require a positive adjusted local move. Missing DXY marks reduce n.
- **Timing.** ECB reference crosses for KRW, MYR, SGD, INR and IDR use same-day EUR rates around 14:15 Central European time. TWD uses the Federal Reserve H.10 noon New York series through November 2026. Both marks precede the 17:00 New York signal. CNH, THB and AUD use OANDA closes dated the day after each New York 17:00 open. December 2026 uses Yahoo 16:00–17:00 New York hourly bars for these three and TWD. DXY uses the dated index close. The D0 and longer results include co-movement already realised before confirmation. The adjusted results also require the same date’s DXY close.
- **Coverage.** Official CNY/USD central parity comes from the SAFE series per 100 USD, then ChinaMoney actuals in 2026. The archives agree on 486 common dates. Shared [22–24 Dec checks](market_coverage.csv) use the underlying marks. CFTC leveraged funds exist for AUD. Five CNH futures reports in 2022 and 2024 have a ten-day freshness limit. Positive nets refer to futures as quoted. No direct net is substituted for the other currencies. Prior states use the last mark before D0, and the 23 Dec 2026 snapshot is the reference for both fixing groups.

## Raw · prior mark → D0, +1 or +2 CNH sessions

**Beta · hit rate (positive moves / n)** for each 2015–24 Dec 2026 sample. The all-date column is the full base. The all-falls column combines stronger, weaker and no new fix.

| Market · end | All dates | All falls | Stronger | Weaker | No new fix |
| --- | ---: | ---: | ---: | ---: | ---: |
| USD/KRW · D0 | +0.64 · 49.1% (1,493/3,040) | +0.14 · 77.1% (182/236) | +0.36 · 76.9% (93/121) | −0.02 · 77.1% (81/105) | +1.98 · 80.0% (8/10) |
| USD/KRW · +1 | +0.96 · 49.0% (1,476/3,012) | +0.72 · 81.7% (192/235) | +0.42 · 82.5% (99/120) | +0.91 · 80.0% (84/105) | +3.27 · 90.0% (9/10) |
| USD/KRW · +2 | +0.94 · 47.9% (1,430/2,984) | +0.87 · 73.3% (170/232) | +0.59 · 72.5% (87/120) | +1.03 · 73.5% (75/102) | +5.59 · 80.0% (8/10) |
| USD/TWD · D0 | +0.40 · 44.3% (1,277/2,883) | +0.29 · 67.7% (153/226) | +0.30 · 66.1% (74/112) | +0.17 · 70.3% (71/101) | +4.32 · 61.5% (8/13) |
| USD/TWD · +1 | +0.50 · 45.0% (1,247/2,773) | +0.42 · 75.7% (162/214) | +0.27 · 75.0% (78/104) | +0.30 · 75.3% (73/97) | +7.85 · 84.6% (11/13) |
| USD/TWD · +2 | +0.51 · 44.8% (1,194/2,663) | +0.45 · 73.2% (145/198) | +0.16 · 74.0% (71/96) | +0.45 · 71.1% (64/90) | +7.93 · 83.3% (10/12) |
| USD/MYR · D0 | +0.31 · 47.7% (1,449/3,040) | +0.04 · 63.6% (150/236) | +0.11 · 76.0% (92/121) | −0.02 · 48.6% (51/105) | +1.36 · 70.0% (7/10) |
| USD/MYR · +1 | +0.62 · 47.5% (1,431/3,012) | +0.31 · 72.3% (170/235) | +0.28 · 79.2% (95/120) | +0.29 · 65.7% (69/105) | +1.95 · 60.0% (6/10) |
| USD/MYR · +2 | +0.67 · 47.6% (1,419/2,984) | +0.50 · 71.1% (165/232) | +0.50 · 75.8% (91/120) | +0.47 · 64.7% (66/102) | +1.99 · 80.0% (8/10) |
| USD/THB · D0 | +0.65 · 50.1% (1,556/3,106) | +0.59 · 86.3% (208/241) | +0.39 · 84.6% (104/123) | +0.70 · 88.6% (93/105) | +1.74 · 84.6% (11/13) |
| USD/THB · +1 | +0.64 · 50.2% (1,559/3,105) | +0.70 · 76.7% (184/240) | +0.51 · 73.8% (90/122) | +0.81 · 80.0% (84/105) | +2.42 · 76.9% (10/13) |
| USD/THB · +2 | +0.64 · 50.2% (1,557/3,104) | +1.00 · 70.0% (168/240) | +0.69 · 67.2% (82/122) | +1.18 · 72.4% (76/105) | +3.36 · 76.9% (10/13) |
| USD/SGD · D0 | +0.38 · 49.7% (1,510/3,040) | +0.20 · 78.0% (184/236) | +0.25 · 83.5% (101/121) | +0.18 · 70.5% (74/105) | +0.88 · 90.0% (9/10) |
| USD/SGD · +1 | +0.63 · 48.3% (1,454/3,012) | +0.41 · 83.0% (195/235) | +0.31 · 86.7% (104/120) | +0.48 · 78.1% (82/105) | +1.51 · 90.0% (9/10) |
| USD/SGD · +2 | +0.64 · 49.0% (1,462/2,984) | +0.54 · 80.2% (186/232) | +0.39 · 85.0% (102/120) | +0.64 · 74.5% (76/102) | +1.96 · 80.0% (8/10) |
| USD/INR · D0 | +0.25 · 49.7% (1,512/3,040) | 0.00 · 66.9% (158/236) | +0.14 · 66.1% (80/121) | −0.09 · 67.6% (71/105) | +0.36 · 70.0% (7/10) |
| USD/INR · +1 | +0.35 · 47.6% (1,435/3,012) | +0.09 · 64.7% (152/235) | +0.05 · 70.0% (84/120) | +0.12 · 59.0% (62/105) | +0.35 · 60.0% (6/10) |
| USD/INR · +2 | +0.33 · 46.7% (1,395/2,984) | +0.12 · 59.1% (137/232) | +0.04 · 58.3% (70/120) | +0.19 · 59.8% (61/102) | −0.50 · 60.0% (6/10) |
| USD/IDR · D0 | +0.36 · 47.9% (1,455/3,040) | +0.07 · 64.8% (153/236) | +0.10 · 68.6% (83/121) | +0.04 · 60.0% (63/105) | +1.34 · 70.0% (7/10) |
| USD/IDR · +1 | +0.61 · 46.4% (1,397/3,012) | +0.21 · 70.2% (165/235) | +0.27 · 71.7% (86/120) | +0.15 · 68.6% (72/105) | +1.64 · 70.0% (7/10) |
| USD/IDR · +2 | +0.60 · 45.3% (1,352/2,984) | +0.31 · 64.2% (149/232) | +0.44 · 64.2% (77/120) | +0.19 · 64.7% (66/102) | +1.53 · 60.0% (6/10) |
| AUD/USD · D0 | +1.11 · 51.0% (1,584/3,106) | +0.89 · 82.2% (198/241) | +0.67 · 80.5% (99/123) | +1.04 · 83.8% (88/105) | +0.39 · 84.6% (11/13) |
| AUD/USD · +1 | +1.10 · 49.3% (1,531/3,105) | +0.93 · 78.3% (188/240) | +0.32 · 77.0% (94/122) | +1.35 · 81.9% (86/105) | +0.48 · 61.5% (8/13) |
| AUD/USD · +2 | +1.11 · 50.0% (1,553/3,104) | +0.95 · 72.9% (175/240) | +0.29 · 70.5% (86/122) | +1.41 · 78.1% (82/105) | −0.02 · 53.8% (7/13) |

## Net of DXY · prior mark → D0, +1 or +2 CNH sessions

**Beta · hit rate (positive moves / n)** on observed FX and dollar-index dates, 2015–24 Dec 2026.

| Market · end | All dates | All falls | Stronger | Weaker | No new fix |
| --- | ---: | ---: | ---: | ---: | ---: |
| USD/KRW · D0 | +0.49 · 48.8% (1,407/2,884) | +0.04 · 64.5% (147/228) | −0.04 · 67.2% (78/116) | +0.15 · 60.8% (62/102) | −0.54 · 70.0% (7/10) |
| USD/KRW · +1 | +0.55 · 50.0% (1,389/2,778) | −0.26 · 77.7% (171/220) | −0.70 · 80.9% (89/110) | +0.15 · 74.0% (74/100) | −2.49 · 80.0% (8/10) |
| USD/KRW · +2 | +0.56 · 48.8% (1,303/2,672) | −0.12 · 68.6% (140/204) | −0.51 · 68.0% (70/103) | +0.28 · 68.5% (63/92) | −0.95 · 77.8% (7/9) |
| USD/TWD · D0 | +0.35 · 48.9% (1,399/2,859) | +0.27 · 61.5% (139/226) | +0.20 · 58.9% (66/112) | +0.21 · 64.4% (65/101) | +4.23 · 61.5% (8/13) |
| USD/TWD · +1 | +0.35 · 48.2% (1,319/2,737) | +0.13 · 70.1% (150/214) | −0.11 · 69.2% (72/104) | +0.11 · 70.1% (68/97) | +7.08 · 76.9% (10/13) |
| USD/TWD · +2 | +0.34 · 48.1% (1,259/2,615) | +0.17 · 68.9% (135/196) | −0.14 · 65.6% (63/96) | +0.23 · 70.5% (62/88) | +7.32 · 83.3% (10/12) |
| USD/MYR · D0 | +0.27 · 49.1% (1,417/2,884) | +0.04 · 58.3% (133/228) | +0.08 · 73.3% (85/116) | 0.00 · 43.1% (44/102) | +0.77 · 40.0% (4/10) |
| USD/MYR · +1 | +0.40 · 48.7% (1,352/2,778) | −0.17 · 65.9% (145/220) | −0.36 · 73.6% (81/110) | −0.04 · 59.0% (59/100) | +0.10 · 50.0% (5/10) |
| USD/MYR · +2 | +0.46 · 47.8% (1,276/2,672) | −0.02 · 64.7% (132/204) | −0.25 · 69.9% (72/103) | +0.13 · 59.8% (55/92) | +1.22 · 55.6% (5/9) |
| USD/THB · D0 | +0.40 · 51.9% (1,520/2,926) | +0.37 · 73.8% (172/233) | +0.11 · 71.2% (84/118) | +0.57 · 76.5% (78/102) | +0.92 · 76.9% (10/13) |
| USD/THB · +1 | +0.35 · 51.7% (1,467/2,835) | +0.23 · 62.7% (141/225) | 0.00 · 60.7% (68/112) | +0.40 · 63.0% (63/100) | +1.63 · 76.9% (10/13) |
| USD/THB · +2 | +0.34 · 52.6% (1,444/2,744) | +0.38 · 59.0% (124/210) | +0.09 · 57.1% (60/105) | +0.61 · 57.0% (53/93) | +1.97 · 91.7% (11/12) |
| USD/SGD · D0 | +0.26 · 51.2% (1,477/2,884) | +0.15 · 68.4% (156/228) | +0.16 · 75.9% (88/116) | +0.16 · 59.8% (61/102) | +0.20 · 70.0% (7/10) |
| USD/SGD · +1 | +0.30 · 49.9% (1,385/2,778) | −0.15 · 78.6% (173/220) | −0.24 · 84.5% (93/110) | −0.04 · 73.0% (73/100) | −1.27 · 70.0% (7/10) |
| USD/SGD · +2 | +0.33 · 50.4% (1,348/2,672) | −0.04 · 77.5% (158/204) | −0.18 · 80.6% (83/103) | +0.10 · 73.9% (68/92) | −0.06 · 77.8% (7/9) |
| USD/INR · D0 | +0.19 · 50.7% (1,461/2,884) | −0.06 · 56.6% (129/228) | +0.06 · 54.3% (63/116) | −0.16 · 57.8% (59/102) | +0.25 · 70.0% (7/10) |
| USD/INR · +1 | +0.24 · 48.6% (1,349/2,778) | −0.17 · 60.9% (134/220) | −0.13 · 66.4% (73/110) | −0.19 · 56.0% (56/100) | −0.97 · 50.0% (5/10) |
| USD/INR · +2 | +0.25 · 47.8% (1,276/2,672) | −0.13 · 55.9% (114/204) | −0.26 · 56.3% (58/103) | −0.02 · 54.3% (50/92) | +0.44 · 66.7% (6/9) |
| USD/IDR · D0 | +0.25 · 48.6% (1,403/2,884) | +0.03 · 54.8% (125/228) | +0.08 · 59.5% (69/116) | −0.01 · 48.0% (49/102) | +0.50 · 70.0% (7/10) |
| USD/IDR · +1 | +0.37 · 47.2% (1,310/2,778) | −0.29 · 62.7% (138/220) | −0.31 · 64.5% (71/110) | −0.25 · 61.0% (61/100) | −0.20 · 60.0% (6/10) |
| USD/IDR · +2 | +0.40 · 46.6% (1,244/2,672) | −0.14 · 58.8% (120/204) | −0.12 · 59.2% (61/103) | −0.16 · 56.5% (52/92) | +1.38 · 77.8% (7/9) |
| AUD/USD · D0 | +0.63 · 51.6% (1,510/2,926) | +0.52 · 70.8% (165/233) | +0.18 · 72.9% (86/118) | +0.73 · 70.6% (72/102) | +1.89 · 53.8% (7/13) |
| AUD/USD · +1 | +0.57 · 51.7% (1,465/2,835) | +0.31 · 63.1% (142/225) | −0.05 · 58.9% (66/112) | +0.54 · 71.0% (71/100) | +1.09 · 38.5% (5/13) |
| AUD/USD · +2 | +0.61 · 52.8% (1,449/2,744) | +0.26 · 67.1% (141/210) | −0.11 · 62.9% (66/105) | +0.53 · 73.1% (68/93) | +0.60 · 58.3% (7/12) |

## How much of the initial USD/CNH fall remained at +2?

Median share left (n), 2015–24 Dec 2026. For each date divide the prior-close → +2 CNH gain by the prior-close → D0 raw CNH gain. The net column first removes the dollar component from the +2 numerator, preserving the same initial fall as denominator. Negative values mean reversal and values above 100% mean extension. A positive D0 CNH gain is required for this comparison. The 24 Dec 2026 response is still open.

| D0 sample | Raw remaining | Net remaining |
| --- | ---: | ---: |
| All CNH gains | 86.6% (1,533) | 65.9% (1,353) |
| All falls | 82.1% (240) | 61.5% (210) |
| Stronger | 82.2% (122) | 59.9% (105) |
| Weaker | 83.4% (105) | 65.9% (93) |
| No new fix | 58.8% (13) | 61.9% (12) |

## Year-end paths

Each 2015–24 Dec 2026 signal whose window spans 31 Dec shows the gain from the prior mark to the last CNH session on or before 31 Dec and from there to the endpoint. Each leg uses its own start and the original DXY loading. A dash means a missing mark or an empty first leg when the window starts at the year-end close. The [ledger](t04_turn.csv) also splits all comparable dates. These returns are individual observations.

| Market | D0 · fix | End | To 31 Dec | Raw / net % | From 31 Dec | Raw / net % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| USD/CNH | 2021-01-04 · Weaker | D0 | 31 Dec → 31 Dec | — / — | 31 Dec → 04 Jan | +0.73 / +0.72 |
| USD/CNH | 2021-01-04 · Weaker | +1 | 31 Dec → 31 Dec | — / — | 31 Dec → 05 Jan | +1.01 / +0.85 |
| USD/CNH | 2022-12-30 · Stronger | +1 | 29 Dec → 30 Dec | +0.82 / +0.68 | 30 Dec → 02 Jan | −0.14 / — |
| USD/CNH | 2017-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.65 / +0.32 | 29 Dec → 02 Jan | +0.17 / +0.07 |
| USD/CNH | 2021-01-04 · Weaker | +2 | 31 Dec → 31 Dec | — / — | 31 Dec → 06 Jan | +0.82 / +0.69 |
| USD/CNH | 2022-12-30 · Stronger | +2 | 29 Dec → 30 Dec | +0.82 / +0.68 | 30 Dec → 03 Jan | −0.08 / — |
| USD/CNH | 2023-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.38 / +0.53 | 29 Dec → 02 Jan | −0.36 / +0.03 |
| USD/KRW | 2021-01-04 · Weaker | D0 | 31 Dec → 31 Dec | — / — | 31 Dec → 04 Jan | +0.50 / +0.48 |
| USD/KRW | 2021-01-04 · Weaker | +1 | 31 Dec → 31 Dec | — / — | 31 Dec → 05 Jan | +0.01 / −0.16 |
| USD/KRW | 2022-12-30 · Stronger | +1 | 29 Dec → 30 Dec | +0.61 / +0.48 | 30 Dec → 02 Jan | −0.86 / — |
| USD/KRW | 2017-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.67 / +0.42 | 29 Dec → 02 Jan | +0.44 / +0.37 |
| USD/KRW | 2021-01-04 · Weaker | +2 | 31 Dec → 31 Dec | — / — | 31 Dec → 06 Jan | +0.30 / +0.15 |
| USD/KRW | 2022-12-30 · Stronger | +2 | 29 Dec → 30 Dec | +0.61 / +0.48 | 30 Dec → 03 Jan | −1.33 / — |
| USD/KRW | 2023-12-28 · Stronger | +2 | 27 Dec → 29 Dec | −0.20 / −0.04 | 29 Dec → 02 Jan | −1.22 / −0.80 |
| USD/TWD | 2021-01-04 · Weaker | D0 | 31 Dec → 31 Dec | — / — | 31 Dec → 04 Jan | 0.00 / −0.01 |
| USD/TWD | 2021-01-04 · Weaker | +1 | 31 Dec → 31 Dec | — / — | 31 Dec → 05 Jan | +0.32 / +0.25 |
| USD/TWD | 2022-12-30 · Stronger | +1 | 29 Dec → 30 Dec | −0.07 / −0.12 | 30 Dec → 02 Jan | — / — |
| USD/TWD | 2017-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +1.04 / +0.88 | 29 Dec → 02 Jan | +0.20 / +0.15 |
| USD/TWD | 2021-01-04 · Weaker | +2 | 31 Dec → 31 Dec | — / — | 31 Dec → 06 Jan | +0.28 / +0.22 |
| USD/TWD | 2022-12-30 · Stronger | +2 | 29 Dec → 30 Dec | −0.07 / −0.12 | 30 Dec → 03 Jan | — / — |
| USD/TWD | 2023-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.87 / +0.98 | 29 Dec → 02 Jan | −0.62 / −0.35 |
| USD/MYR | 2021-01-04 · Weaker | D0 | 31 Dec → 31 Dec | — / — | 31 Dec → 04 Jan | +0.36 / +0.34 |
| USD/MYR | 2021-01-04 · Weaker | +1 | 31 Dec → 31 Dec | — / — | 31 Dec → 05 Jan | +0.10 / −0.05 |
| USD/MYR | 2022-12-30 · Stronger | +1 | 29 Dec → 30 Dec | +0.42 / +0.39 | 30 Dec → 02 Jan | 0.00 / — |
| USD/MYR | 2017-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.70 / +0.61 | 29 Dec → 02 Jan | +0.68 / +0.65 |
| USD/MYR | 2021-01-04 · Weaker | +2 | 31 Dec → 31 Dec | — / — | 31 Dec → 06 Jan | +0.26 / +0.14 |
| USD/MYR | 2022-12-30 · Stronger | +2 | 29 Dec → 30 Dec | +0.42 / +0.39 | 30 Dec → 03 Jan | +0.03 / — |
| USD/MYR | 2023-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.73 / +0.78 | 29 Dec → 02 Jan | −0.16 / −0.04 |
| USD/THB | 2021-01-04 · Weaker | D0 | 31 Dec → 31 Dec | — / — | 31 Dec → 04 Jan | +0.34 / +0.32 |
| USD/THB | 2021-01-04 · Weaker | +1 | 31 Dec → 31 Dec | — / — | 31 Dec → 05 Jan | +0.33 / +0.18 |
| USD/THB | 2022-12-30 · Stronger | +1 | 29 Dec → 30 Dec | +0.02 / −0.16 | 30 Dec → 02 Jan | +0.20 / — |
| USD/THB | 2017-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.79 / +0.57 | 29 Dec → 02 Jan | +0.38 / +0.32 |
| USD/THB | 2021-01-04 · Weaker | +2 | 31 Dec → 31 Dec | — / — | 31 Dec → 06 Jan | +0.26 / +0.14 |
| USD/THB | 2022-12-30 · Stronger | +2 | 29 Dec → 30 Dec | +0.02 / −0.16 | 30 Dec → 03 Jan | +0.65 / — |
| USD/THB | 2023-12-28 · Stronger | +2 | 27 Dec → 29 Dec | −0.19 / +0.08 | 29 Dec → 02 Jan | +0.31 / +1.01 |
| USD/SGD | 2021-01-04 · Weaker | D0 | 31 Dec → 31 Dec | — / — | 31 Dec → 04 Jan | +0.33 / +0.31 |
| USD/SGD | 2021-01-04 · Weaker | +1 | 31 Dec → 31 Dec | — / — | 31 Dec → 05 Jan | +0.23 / +0.06 |
| USD/SGD | 2022-12-30 · Stronger | +1 | 29 Dec → 30 Dec | +0.58 / +0.50 | 30 Dec → 02 Jan | −0.01 / — |
| USD/SGD | 2017-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.28 / +0.03 | 29 Dec → 02 Jan | +0.55 / +0.48 |
| USD/SGD | 2021-01-04 · Weaker | +2 | 31 Dec → 31 Dec | — / — | 31 Dec → 06 Jan | +0.37 / +0.23 |
| USD/SGD | 2022-12-30 · Stronger | +2 | 29 Dec → 30 Dec | +0.58 / +0.50 | 30 Dec → 03 Jan | −0.36 / — |
| USD/SGD | 2023-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.12 / +0.21 | 29 Dec → 02 Jan | −0.46 / −0.22 |
| USD/INR | 2021-01-04 · Weaker | D0 | 31 Dec → 31 Dec | — / — | 31 Dec → 04 Jan | +0.06 / +0.05 |
| USD/INR | 2021-01-04 · Weaker | +1 | 31 Dec → 31 Dec | — / — | 31 Dec → 05 Jan | −0.23 / −0.32 |
| USD/INR | 2022-12-30 · Stronger | +1 | 29 Dec → 30 Dec | +0.23 / +0.17 | 30 Dec → 02 Jan | −0.13 / — |
| USD/INR | 2017-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.44 / +0.31 | 29 Dec → 02 Jan | +0.60 / +0.57 |
| USD/INR | 2021-01-04 · Weaker | +2 | 31 Dec → 31 Dec | — / — | 31 Dec → 06 Jan | −0.06 / −0.14 |
| USD/INR | 2022-12-30 · Stronger | +2 | 29 Dec → 30 Dec | +0.23 / +0.17 | 30 Dec → 03 Jan | −0.27 / — |
| USD/INR | 2023-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.17 / +0.20 | 29 Dec → 02 Jan | −0.18 / −0.11 |
| USD/IDR | 2021-01-04 · Weaker | D0 | 31 Dec → 31 Dec | — / — | 31 Dec → 04 Jan | +1.23 / +1.20 |
| USD/IDR | 2021-01-04 · Weaker | +1 | 31 Dec → 31 Dec | — / — | 31 Dec → 05 Jan | +0.96 / +0.64 |
| USD/IDR | 2022-12-30 · Stronger | +1 | 29 Dec → 30 Dec | +1.12 / +1.06 | 30 Dec → 02 Jan | −0.52 / — |
| USD/IDR | 2017-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.11 / −0.04 | 29 Dec → 02 Jan | +0.43 / +0.39 |
| USD/IDR | 2021-01-04 · Weaker | +2 | 31 Dec → 31 Dec | — / — | 31 Dec → 06 Jan | +0.96 / +0.70 |
| USD/IDR | 2022-12-30 · Stronger | +2 | 29 Dec → 30 Dec | +1.12 / +1.06 | 30 Dec → 03 Jan | −0.85 / — |
| USD/IDR | 2023-12-28 · Stronger | +2 | 27 Dec → 29 Dec | −0.25 / −0.15 | 29 Dec → 02 Jan | −0.43 / −0.18 |
| AUD/USD | 2021-01-04 · Weaker | D0 | 31 Dec → 31 Dec | — / — | 31 Dec → 04 Jan | −0.34 / −0.41 |
| AUD/USD | 2021-01-04 · Weaker | +1 | 31 Dec → 31 Dec | — / — | 31 Dec → 05 Jan | +0.88 / +0.28 |
| AUD/USD | 2022-12-30 · Stronger | +1 | 29 Dec → 30 Dec | +0.61 / +0.30 | 30 Dec → 02 Jan | −0.24 / — |
| AUD/USD | 2017-12-28 · Stronger | +2 | 27 Dec → 29 Dec | +0.49 / −0.08 | 29 Dec → 02 Jan | +0.29 / +0.12 |
| AUD/USD | 2021-01-04 · Weaker | +2 | 31 Dec → 31 Dec | — / — | 31 Dec → 06 Jan | +1.43 / +0.94 |
| AUD/USD | 2022-12-30 · Stronger | +2 | 29 Dec → 30 Dec | +0.61 / +0.30 | 30 Dec → 03 Jan | −1.32 / — |
| AUD/USD | 2023-12-28 · Stronger | +2 | 27 Dec → 29 Dec | −0.52 / −0.14 | 29 Dec → 02 Jan | −0.75 / +0.22 |
