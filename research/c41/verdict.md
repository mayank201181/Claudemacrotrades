**Nothing clears the 10% false-discovery cut.** USDJPY reversed over five sessions on 330/628 new US surprise dates (52.5%) against 50.8% on matched days. Shift p = 0.409, q = 0.962.\
**Since 2019 the first-day move grew slightly.** USDJPY kept 105.6% in aggregate, up from 70.3% through 2018. The later reversal rate was 127/253, just 0.6 percentage points above ordinary days.\
**The starting mark changes the answer.** On the same 600 dates, 82% of the full day survived and 118% of the pre-release-to-close move survived. The two moves had opposite signs 146 times.\
**C33’s weak-payroll count replicates.** Only one of 15 first-day falls continued. Even so, the original 21 recent dates retained 75% of the initial move in aggregate.\
**A touch was ordinary.** USDJPY revisited the pre-print mark on 475/604 paths (78.6%) versus 80.4% matched and 80.2% for the walk. Of those 475, 238 ended back on the starting side.

## What survived the first test

- [C33](https://github.com/mayank201181/Claudemacrotrades/blob/b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba/research/c33/verdict.md) had already seen all 56 weak payrolls **and all 66 hot core CPI dates**. Excluding every C33 date leaves 642 distinct release dates. Some forward windows overlap. One initial move was flat and 13 lacked a usable match. [Date audit](audit/usdjpy_eligibility.csv)
- The [one frozen confirmation](frozen.md) asks whether the move from 17:00 NY to the fifth subsequent close opposes the **actual prior-close to first-close move**. **B on frequency**, with a gap of +1.7 pp and a [quarter-block 95% interval](precision.csv) of −3.0 to +6.6 pp. Early was 203/375 versus 51.7% matched. Late was 127/253 versus 49.6%.
- **D on amount.** The aggregate retained 84.4% against 86.1% on ordinary days (p = 0.496). Early retention was 70.3% versus 81.0% matched, late 105.6% versus 93.9%. The median date retained 88.6%. Only 38.7% finished at or through the prior close.
- Gross signed giveback averaged +0.145z. After a [4 bp round trip](markets.csv) costing 0.089z, that leaves +0.056z (95% interval −0.151 to +0.258z), against +0.039z matched after 0.087z. Double cost leaves −0.033z. Early net was +0.196z after 0.081z, late −0.152z after 0.101z.

Early covers 2007–18 and late runs from January 2019 through 24 December 2026. No consistent 1999–2006 survey history was available. Retention weights each remaining fraction by the absolute first move in prior normal days. Each Match column refers to the figure immediately before it. The p column tests reversal frequency.

| Sessions | Reversals | Rate | Match | Early | Late | Kept | Match | Early | Late | p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| +1 | 326/628 | 51.9% | 51.3% | 53.9% | 49.0% | 94.6% | 103.3% | 87.0% | 106.0% | 0.512 |
| +2 | 330/628 | 52.5% | 51.0% | 54.1% | 50.2% | 87.3% | 103.0% | 74.0% | 107.2% | 0.462 |
| +5 | 330/628 | 52.5% | 50.8% | 54.1% | 50.2% | 84.4% | 86.1% | 70.3% | 105.6% | 0.409 |
| +10 | 336/627 | 53.6% | 49.4% | 57.0% | 48.6% | 82.3% | 95.1% | 76.3% | 91.1% | 0.018 |

The +10 frequency looks strongest before adjustment. It fell from 57.0% to 48.6% across eras and its q is 0.962. The other horizons cannot replace the prespecified +5 test.

![USDJPY actual reversals and retained share against ordinary dates](charts/01_close.png)

## What the payroll observation measured

- On the [original paired dates](audit/c33_replication.csv), the 17/21 first-hour falls and the 4/21 subsequent declines both replicate. Of those four declines, three followed a rising day. Fourteen of the 15 falling days rebounded. Three of six rising days fell. Together that is **17/21 actual reversals** versus 20/34 earlier. Earlier post-close declines numbered 17/34.
- Size tells a different story. The old samples kept **71.7% early and 74.6% late**. A high count of opposite moves can coexist with almost unchanged aggregate retention.
- [Matching afresh](audit/c33_dates.csv) loses 2 July 2026 as well as 3 April 2020. The recent count becomes 16/20 with **90.0% kept**. The omitted July day moved −5.33z then +4.59z. For both eras the weak side reversed 36/54 against 51.2% matched, p = 0.039, q = 0.962. It remains a discovery sample.

## January and the release sides

- [Calendar and dated inputs](today.json) as captured 26 Dec. Manufacturing and services ISM fall on **5 and 7 January at 23:00 Singapore**, payrolls and earnings **8 January**, core CPI **13 January** and retail **15 January** at **21:30 Singapore**. The latter four releases are 12, 12, nine and seven US sessions from the scheduled 27 January FOMC. Core PCE is outside the window.
- **Payrolls sit outside the near-Fed group.** On old weak payrolls, 15/16 reversed near a decision against 21/38 otherwise. Only seven early and nine late cases were near, and the matched difference shrank from +65.6 to +15.2 pp (interaction p = 0.012, q = 0.962). On new releases the near-Fed reversal rate was just 49.5%.
- **Cold CPI retained more than hot CPI in both eras**, including 120% versus 52% lately. Only the cold side contributed new dates. No direct hot-minus-cold significance claim follows from two separately tested sides.
- Below-survey earnings kept 54% versus 99% matched. The overlap with payrolls makes a wage-specific interpretation unsafe. For **strong payrolls**, later retention was 90% versus 48% earlier.

[Twelve January cards](release_cards.json) use the full historical side calendars below. ↑ and ↓ mean above and below survey. R/K/T grade reversal, retention and touch against matches separately. Counts for the close and the pre-print path can differ. All columns refer to +5.

| Print | n | Rev. | Match | Kept | Match | Early | Late | Touches | Rate | R/K/T |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ISM mfg ↑ | 71 | 47.9% | 47.2% | 117.2% | 115.0% | 98.7% | 173.4% | 54/69 | 78.3% | D/D/C |
| ISM mfg ↓ | 55 | 56.4% | 55.2% | 75.9% | 78.5% | 102.6% | 46.0% | 40/51 | 78.4% | B/C/D |
| ISM services ↑ | 80 | 52.5% | 52.9% | 77.6% | 65.0% | 53.5% | 101.9% | 70/79 | 88.6% | D/D/B |
| ISM services ↓ | 65 | 58.5% | 45.9% | 74.1% | 128.1% | 52.8% | 103.6% | 54/63 | 85.7% | B/D/C |
| Payrolls ↑ | 68 | 54.4% | 51.5% | 70.7% | 106.1% | 47.5% | 89.9% | 37/58 | 63.8% | B/B/C |
| Payrolls ↓ | 54 | 66.7% | 51.2% | 78.9% | 113.6% | 71.7% | 90.0% | 31/48 | 64.6% | B/B/C |
| Hourly earnings ↑ | 72 | 59.7% | 46.8% | 94.1% | 125.4% | 58.1% | 135.7% | 46/64 | 71.9% | B/D/C |
| Hourly earnings ↓ | 100 | 59.0% | 51.2% | 54.2% | 98.5% | 60.0% | 43.2% | 60/91 | 65.9% | B/B/C |
| Core CPI ↑ | 65 | 53.8% | 50.3% | 62.1% | 70.0% | 72.7% | 52.1% | 44/58 | 75.9% | B/B/C |
| Core CPI ↓ | 78 | 46.2% | 55.3% | 139.9% | 83.4% | 154.9% | 119.9% | 56/78 | 71.8% | C/C/C |
| Retail sales ↑ | 62 | 45.2% | 51.6% | 109.2% | 63.2% | 71.9% | 153.8% | 52/61 | 85.2% | D/D/B |
| Retail sales ↓ | 72 | 43.1% | 47.7% | 97.0% | 103.0% | 103.0% | 85.7% | 51/70 | 72.9% | C/C/D |
| Core PCE ↑ | 34 | 58.8% | 51.5% | 79.6% | 85.6% | 66.8% | 95.8% | 31/36 | 86.1% | B/B/B |
| Core PCE ↓ | 64 | 57.8% | 51.3% | 58.2% | 56.8% | 33.1% | 76.9% | 47/61 | 77.0% | B/C/C |

## Is there a deciding state?

No state clears the cut. January gave back most of day one, with 31/46 reversals versus 56.5% matched. The January differential has p = 0.227. Among the 170 dates with a usable front future, pricing at least half a step coincided with **fewer** reversals. That estimate depends on the location of the meeting within the month.

Each gap is the reversal rate less its own matched rate **in** the state, minus the same difference **outside**. Early and late are those gaps in pp. The last five rows use payrolls on both sides. Others use the new dates. Unknowns drop out. Gap p-values are two-sided. All q ≥ 0.962.

| State | n in/out | Rev. in | Out | Kept in | Out | Gap pp | Early | Late | p | Grade |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10y yield agrees | 432/183 | 53.2% | 50.8% | 76.9% | 114.2% | +3.3 | +3.3 | +3.2 | 0.524 | B |
| Day ≥2z | 56/572 | 62.5% | 51.6% | 78.5% | 86.4% | +9.9 | +17.8 | -2.3 | 0.286 | D |
| &#124;Day z&#124; ≥ surprise in cut units | 133/495 | 53.4% | 52.3% | 96.4% | 75.1% | +2.6 | +7.5 | -5.9 | 0.691 | D |
| Surprise ≥2 cuts | 223/405 | 49.8% | 54.1% | 98.0% | 76.5% | -6.9 | -4.0 | -10.5 | 0.158 | B |
| Day &lt;1z given ≥2 cuts | 134/89 | 51.5% | 47.2% | 109.9% | 93.1% | +0.1 | +0.6 | +0.6 | 0.995 | B |
| Day ≥1z given &lt;2 cuts | 144/261 | 50.0% | 56.3% | 100.7% | 26.3% | -6.6 | -4.7 | -10.0 | 0.329 | B |
| Fed in 0–10 sessions | 216/412 | 49.5% | 54.1% | 86.4% | 83.4% | -5.8 | -5.9 | -5.6 | 0.332 | B |
| ≥12.5 bp priced | 54/116 | 44.4% | 59.5% | 116.6% | 45.8% | -17.4 | -6.5 | -29.5 | 0.097 | B |
| Those priced with news | 26/28 | 38.5% | 50.0% | 159.3% | 51.0% | -4.4 | +29.7 | -38.5 | 0.826 | D |
| Prior month up | 343/284 | 54.2% | 50.7% | 87.1% | 80.1% | +1.0 | +6.0 | -6.5 | 0.904 | D |
| Day follows month | 307/320 | 53.7% | 51.6% | 68.9% | 97.2% | +2.1 | -2.8 | +9.4 | 0.689 | D |
| CFTC net short yen | 363/252 | 52.3% | 52.8% | 83.6% | 88.4% | +4.1 | +5.2 | +2.9 | 0.396 | B |
| High realised vol | 277/350 | 52.0% | 53.1% | 63.2% | 98.1% | +1.3 | +3.5 | -1.7 | 0.792 | D |
| Day follows surprise | 383/245 | 54.6% | 49.4% | 79.0% | 94.4% | +2.2 | +1.5 | +3.5 | 0.629 | B |
| 25 Dec–7 Jan | 24/604 | 70.8% | 51.8% | 26.4% | 87.6% | +9.8 | +5.4 | +15.2 | 0.498 | B |
| January | 46/582 | 67.4% | 51.4% | 32.3% | 89.3% | +9.9 | +2.9 | +19.3 | 0.227 | B |
| Jobs disagree with U3 | 55/42 | 54.5% | 59.5% | 117.0% | 62.5% | -2.1 | -1.2 | -5.1 | 0.849 | B |
| Two revisions oppose | 49/71 | 53.1% | 63.4% | 106.9% | 59.5% | -17.1 | -22.9 | -11.5 | 0.119 | B |
| Two revisions erase | 7/113 | 14.3% | 61.9% | 277.3% | 67.8% | -64.2 | -80.4 | -43.3 | 0.004 | C |
| Last revision opposes | 58/64 | 51.7% | 67.2% | 100.5% | 53.7% | -16.1 | -18.9 | -13.5 | 0.134 | B |
| Last revision erases | 4/118 | 25.0% | 61.0% | 193.0% | 70.9% | -60.5 | -77.6 | -43.3 | 0.036 | C |

- The 10y yield alignment differential is unusually stable across eras but small relative to sampling noise. The large-day differential changes sign. Net short versus net long yen barely separates the raw rates.
- The dramatic payroll cancellation result rests on **one reversal in seven**. Its unadjusted p tests the difference between groups. [Every thin case and the chance of its own arm](thin.csv) are recorded separately.
- At **24 Dec 2026, 22:00 UTC** USDJPY was up over 21 sessions, realised volatility was 0.51× its trailing median and the 21 Dec CFTC report released 23 Dec showed net long yen. The dated January Fed funds future implied roughly +23 bp versus EFFR through 22 Dec under flat pre-decision funding. Only four calendar days follow the meeting, so each 1 bp of monthly basis moves that estimate by 7.75 bp. The January prints and contemporaneous market readings remain unknown.

## The path from the close

- The median distance back to the pre-release mark was only 0.45z. The walk averages the continuous zero-drift first-passage probability at each actual distance using the prior scale. Ordinary days are matched by distance band, sign, volatility and clock. At +5 the gap versus ordinary days was −1.8 pp (95% interval −5.1 to +1.5). The walk gap was −1.6 pp (−4.4 to +1.3).
- The [same-date comparison](audit/clock_comparison.csv) holds the post-close return fixed. In the 600-date intersection, the full day averaged 0.90z in absolute size versus 0.58z from the release. The prior session and overnight move often change the sign being evaluated. On all 607 pre-to-close pairs, **117.9%** remained against 83.4% matched.
- Of 604 complete paths, 237 touched and finished at or through the old mark. Another 238 touched and came back. Three ended across without a containing range. Those gaps do not count as touches.

Day is the median session of first contact conditional on a hit. Runs are median excursions in z **away** from the old level, from the close through the last minute before contact, or the full window on misses. The minute check covers 602 paths at each horizon, with zero hit disagreements on common dates.

| By | Touches | Rate | Match | Walk | p vs M / W | Early | Late | Day | Run on hits | All runs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| +5 | 475/604 | 78.6% | 80.4% | 80.2% | 0.909 / 0.830 | 79.7% | 77.1% | 1 | 0.30 | 0.49 |
| +10 | 514/603 | 85.2% | 85.9% | 85.7% | 0.773 / 0.811 | 86.6% | 83.3% | 1 | 0.35 | 0.50 |

- Daily ranges alone put the median away move on hits between 0.01 and 0.58z by +5, 0.02 and 0.64z by +10. The minute estimate is much tighter. No spread, premium or executable barrier fill is inferred.
- **Half of hour one already undone at 17:00.** Of material first hours (≥0.25z), another move against the hour followed on 38/72 by +1, 34/72 by +2, 33/72 by +5 and 33/72 by +10. At +5 that is 45.8% versus 39.8% on matched days. When the hour held, 99/202 reversed versus 53.9% matched. The +10.9 pp interaction has p = 0.346. Further giveback averaged −0.001z gross, −0.092z after 0.091z cost.
- FX and cash sessions differ. S&P 500 cash revisited on 382/582 paths (65.6% versus 65.6% matched and 74.3% walk). The previous cash close is the last observable mark for 08:30 data. The continuous walk ignores the opening gap. See [clock coverage](audit/availability.csv) for sparse or absent paths.

![Touches by release side at five and ten sessions against matched days and a walk](charts/03_touch.png)

## Where did the first day hold?

Across 640 dates the equal-date panel kept **98.2%**, versus 96.8% matched. AUDUSD kept less than ordinary dates in both periods (pooled 86% versus 107%, retention p = 0.044, q = 0.962). USDSGD and USDJPY switched from giveback to extension. The US 5y and 10y, gold and both US indices went the other way. KRW has only recent observations.

+5 on the first economic close after the release, then five local sessions. FX closes at 17:00 NY. US2Y is a delayed official observation. Cost and net are mean z for the signed post-close giveback. [Each market’s cost, clock and floor](markets.csv) apply on the event and its controls. R/K grade frequency and share.

| Market | n | Kept | Match | Early | Late | Rev. / match | Cost z | Net z | R/K |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| USDJPY | 628 | 84.4% | 86.1% | 70.3% | 105.6% | 52.5% / 50.8% | 0.089 | +0.056 | B/D |
| EURUSD | 625 | 88.6% | 87.8% | 82.4% | 97.6% | 50.7% / 52.1% | 0.092 | +0.012 | D/C |
| GBPUSD | 622 | 93.4% | 96.9% | 86.1% | 103.5% | 51.6% / 47.9% | 0.086 | -0.027 | D/D |
| USDCHF | 629 | 106.8% | 76.7% | 112.5% | 98.9% | 49.6% / 50.8% | 0.088 | -0.151 | C/C |
| AUDUSD | 625 | 85.8% | 107.4% | 89.1% | 81.6% | 51.5% / 48.1% | 0.069 | +0.063 | B/B |
| USDCAD | 623 | 105.1% | 90.7% | 116.2% | 90.3% | 48.8% / 49.7% | 0.096 | -0.140 | C/C |
| USDKRW | 58 | 70.7% | 77.1% | — | 70.7% | 51.7% / 55.2% | 0.183 | +0.064 | C/C |
| USDSGD | 629 | 89.0% | 104.7% | 74.5% | 108.9% | 50.7% / 49.2% | 0.194 | -0.094 | D/D |
| US2Y | 518 | 101.7% | 91.3% | 111.8% | 88.5% | 47.1% / 50.0% | 0.266 | -0.288 | C/C |
| US5Y | 620 | 93.6% | 92.4% | 102.0% | 83.2% | 51.1% / 50.2% | 0.141 | -0.077 | C/C |
| US10Y | 617 | 94.5% | 99.3% | 102.8% | 83.4% | 50.1% / 49.9% | 0.108 | -0.053 | C/C |
| GOLD | 575 | 100.6% | 106.4% | 118.5% | 78.8% | 46.4% / 48.9% | 0.058 | -0.064 | C/C |
| SPX | 627 | 94.8% | 100.6% | 101.2% | 85.6% | 49.6% / 48.2% | 0.027 | +0.020 | C/C |
| NDX | 624 | 98.5% | 104.9% | 107.3% | 85.9% | 48.6% / 48.2% | 0.031 | -0.018 | C/C |
| Equal date | 640 | 98.2% | 96.8% | 98.7% | 97.4% | 49.9% / 49.7% | 0.124 | -0.107 | D/C |

Restricting non-FX to the same start and end NY dates gives 101% retained in US2Y, 95% in 5y, 96% in 10y, 100% in gold, 98% in S&P and 106% in Nasdaq. The [event rows](moves.csv.gz) distinguish the economic close from publication. These are local observations on shared dates, with no synthetic 17:00 cash mark.

![Early and late five-session retention across the focus markets](charts/02_markets.png)

## How much confidence?

- **Selection.** The [protocol](frozen.md) and code were committed as [a4e575d](https://github.com/mayank201181/Claudemacrotrades/tree/a4e575d51508510e5ebe3a3a3f9696f2ac5ef667/research/c41) before measuring returns. One paired vote per US date, 2,000 common calendar rotations within eras, Benjamini–Hochberg across 2,654 tests. There were 105 raw p-values ≤0.05 and zero adjusted values ≤0.10. B meets two of three gates. Here all Bs miss the statistical gate.
- **Dependence.** [Dropping 2012 and 2019](robustness.csv.gz), the largest contributors to the frequency edge, turns +1.7 pp into −0.7 pp. Removing 2008 and 2020 leaves +1.6 pp but net giveback of −0.012z after 0.089z. Drop any one [asset class](asset_drops.csv) and the panel gap stays between −0.2 and +0.5 pp.
- **Controls.** The mean first day was 0.93z in absolute size versus 0.91z for 2.94 earlier matches per date. Excluding other qualifying prints leaves 564 cases (52.1% reversed versus 50.9%). Spacing starts by more than ten weekdays leaves 266 (52.3% versus 51.0%). Restoring overlapping C33 dates for all requested sides other than weak payrolls gives 806 (53.1% versus 50.6%).
- **Survey vintage.** Retrospective polls dominate. Only 37 new dates have independently timestamped pre-release polls confirming the same side. They give 19/37 reversals (51.4% versus 49.1% matched) and **100.7% retained**, all since 2019. What would change the conclusion is a fresh timestamped sample with persistently more reversals, lower retention and a positive cost-adjusted difference versus matches.

[Full tests and C/D explanations](tests.csv) · [Independent reconciliation and gaps](completeness.md) · [Prior papers and repositories](prior_research.csv) · [Data, definitions and replay](README.md)
