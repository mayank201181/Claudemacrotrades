**No weekly comparison cleared both controls. Restricting the sample to fresh daily turns reversed the options results.**  
Across all dates, 20-session touches in the weekly direction were 1.66 percentage points less frequent in conflict than in agreement. On fresh turns they were 1.02 points more frequent.  
Matching on volatility and distance from the daily mean reproduced the all-date gap to within 0.04 percentage points.  
Weekly momentum followed 54.54% of contrary turns within 20 sessions, against 54.23% on similar non-turn dates.  
In 2019–2026, weekly momentum confirmed 63.4% of turns in the top fifth by signed daily vote and 50.4% in the bottom fifth.  

# C62 B | When a daily turn challenges the weekly chart

## Three registered comparisons

A conflict means daily desk momentum points against the latest completed weekly 5/35 trend. P10 also requires a fresh daily momentum turn and weekly momentum still opposed. P11 and P12 compare conflict with agreement, including continuing states. P12 counts a touch 2√20 U from the next close in the weekly trend direction. All three use 20 sessions. Probability gaps are in percentage points (pp). Range is in prior daily move units (U).

| Test | Through 2018 | 2019–26 | Pooled | 95% interval | Shift p | BH q | Grade |
|---|---:|---:|---:|---:|---:|---:|---:|
| P10 follow less matched, pp | -0.14 | +1.30 | +0.30 | -1.48 to +2.09 | 0.8616 | 0.8616 | C |
| P11 range gap, U | -0.219 | -0.231 | -0.222 | -0.294 to -0.151 | 0.0040 | 0.0240 | D |
| P12 weekly touch gap, pp | -1.86 | -1.20 | -1.66 | -2.20 to -1.12 | 0.0025 | 0.0240 | B |

Each active week counts once per arm. Intervals use 12 weekly lags. The joint 10% false-discovery cut across 2,000 synchronized shifts retains P2, P3, P4, P5, P6, P11, P12. None of the twelve tests beats both controls. The completed [family table](family.csv) replaces Part A’s provisional bounds.

**P10 · C.** The 14,874 matched turns across 1,349 weeks beat random dates in the same weekly state (50.84% followed). Requiring the same daily trend and similar distance from the daily mean raised the benchmark to 54.23%. The early lift was negative. The later +1.30 pp shrank to +0.20 pp without 2024 and 2021. Verified-clock FX alone gave -1.35 pp later.

**P11 · D.** The wider-range hypothesis works descriptively on fresh turns (+0.186 U). Across all dates it reverses in both eras. Conflict averaged 7.272 U versus 7.495 U. Even with complete intraday highs and lows the gap was -0.112 U. Removing 2008 and 2020 left -0.219 U. The small two-sided q supports a difference in the opposite direction.

**P12 · B.** The barrier in the weekly direction was reached on 7.01% versus 8.67% of dates. The slower daily filter agreed on 98.0% of labels. Its gap was -1.62 pp on common dates. The -0.04 pp weekly increment narrowly passed the slow-average comparison. The historical-date test below broke the case for a weekly advantage. Full high-low paths alone gave -0.88 pp, closes alone -1.46 pp.

The daily 25/175 judge produced a P10 lift of +0.42 pp and a P11 gap of -0.214 U. Using the running weekly chart instead gave +1.31 pp, -0.210 U and -1.61 pp for P10–P12. Neither change rescues a distinctive weekly effect.

## Two kinds of confirmation · secondary

In 2019–2026, 4,530 turns had both weekly signs opposed and a complete 20-session window, including events without matches. Weekly momentum followed on 55.1%, but the weekly trend did so on only 6.0%. Requiring a fresh weekly reversal with the same three-bar absence rule reduced the rates to 51.0% and 5.4%.

On the same dates the running week raised momentum alignment to 69.5%. It already agreed at inception on 5.1%. Median delay among confirmations fell from 9 to 6 sessions. A provisional signal can disappear by Friday. Counting every contrary-to-trend turn also mixes in the 17.8% where completed momentum was already aligned.

**How often did Friday undo the signal?** Among 2,683 initial intraweek alignments with a subsequent completed print, 36.6% were gone when that week closed. Across the original risk set, only 46.1% showed completed-week agreement at session 20. This [follow-up](persistence.csv) distinguishes a first touch of the new state from staying there.

On confirmed paths, the mean signed move from the next close was +2.638 U by confirmation and +2.101 U at session 20. The round trip cost 0.167 U, leaving +2.471 and +1.934 U respectively. These are hindsight-selected paths. Among those that finished positive (72.3%), the median fraction already travelled was 87.5%.

The table shows the share still unconfirmed by each deadline in the later period. Lag quartiles use only confirmations within 20 sessions. Each horizon requires its own complete window.

| Class | Turns at 20 | Momentum lag, median (IQR) | Momentum misses 20 / 40 / 60 | Trend misses 20 / 40 / 60 | Move covered¹ |
|---|---:|---:|---:|---:|---:|
| All markets | 4,530 | 9 (5–14) | 44.9% / 22.2% / 10.8% | 94.0% / 81.7% / 70.1% | 87.5% |
| Dollar pairs | 910 | 10 (5–15) | 51.7% / 25.6% / 13.3% | 93.5% / 77.6% / 63.8% | 87.9% |
| Crosses | 560 | 9 (5–14) | 49.2% / 29.8% / 18.5% | 92.4% / 82.1% / 71.2% | 87.8% |
| Asian FX | 602 | 9 (5–14) | 54.6% / 31.7% / 19.5% | 94.7% / 84.0% / 71.2% | 87.3% |
| Indices | 1,200 | 9 (5–13) | 39.6% / 18.1% / 7.6% | 92.5% / 79.2% / 68.5% | 78.6% |
| Yields | 696 | 10 (5–14) | 36.6% / 15.9% / 5.9% | 95.7% / 87.5% / 77.0% | 86.8% |
| Energy | 297 | 8 (4–14) | 34.8% / 11.9% / 2.8% | 93.7% / 76.1% / 61.2% | 71.9% |
| Metals | 265 | 10 (5–14) | 42.2% / 16.8% / 3.8% | 96.3% / 80.9% / 71.2% | 93.8% |

¹ Median fraction on confirmed, positive finishes. The chart holds the sample fixed through 60 sessions.

![Cumulative alignment of running and closed weekly signals](confirmation.png)

## What separates the turns · secondary

The model trained through 2018 and scored 4,530 later turns in 412 weeks. The benchmark always predicts the training incidence. Lower Brier loss is better. The top and bottom fifths split ties and give each week equal total weight before ranking.

| Forecast | Training Brier | Later Brier | Bottom fifth | Top fifth | Later spread, pp |
|---|---:|---:|---:|---:|---:|
| Training rate | 0.24812 | 0.24749 | 55.1% | 55.1% | +0.00 |
| Seven features | 0.24514 | 0.24455 | 49.6% | 64.5% | +14.91 |
| Signed daily vote | 0.24599 | 0.24485 | 50.4% | 63.4% | +13.00 |

The best single feature by training loss was the daily net vote times the turn sign. Its training mean was -9.11. A higher reading can simply mean fewer studies still leaning against the turn. The full model improved on the constant by 0.00294 (95% interval 0.00067 to 0.00521). Its gain over the vote alone was 0.00030 (-0.00092 to 0.00152). The other six features add little demonstrable accuracy.

In a descriptive class check the full model did worse than the pooled constant on dollar pairs by 0.00178 Brier. These forecasts concern a later sign change. They do not measure its persistence or the payoff available after it.

## Options | Separate a new turn from a standing conflict

On dates with five earlier matches, the observed weekly touch gap was -1.60 pp and the historical benchmark gave -1.64 pp. Matching uses the same instrument, prior 21-session volatility rank and signed distance from the 20-day mean. Each match keeps the original direction but uses its own entry and U. The residual 95% interval spans -0.51 to +0.59 pp.

**Fresh turns reverse the sign.** Conflict less agreement in range was +0.188 U early and +0.183 U later. The corresponding weekly touch differences were +0.89 and +1.33 pp. The fresh range gap less its matched benchmark was +0.223 U pooled. Its later interval of -0.070 to +0.557 U includes zero. This secondary comparison does not justify a barrier adjustment.

![Observed and matched path differences by era](paths.png)

Each pair below is conflict / agreement in 2019–2026. Volatility is the ratio of future daily RMS change to that of the prior 21 sessions. Both barriers are 2√h U from the next close. Each side can hit once. The finish band is ±1 U.

| Market | Days | Range U | Vol ratio | Weekly hit | Other hit | End inside |
|---|---:|---:|---:|---:|---:|---:|
| All | 5 | 3.29 / 3.35 | 0.997 / 1.026 | 6.1% / 6.6% | 7.0% / 7.0% | 35.7% / 35.6% |
| All | 20 | 7.41 / 7.64 | 1.075 / 1.118 | 7.3% / 8.5% | 7.1% / 7.3% | 18.1% / 17.7% |
| All | 60 | 14.05 / 14.54 | 1.153 / 1.203 | 9.5% / 11.1% | 8.0% / 8.3% | 10.5% / 10.4% |
| G10 FX | 20 | 7.80 / 7.92 | 1.043 / 1.064 | 7.2% / 7.4% | 7.2% / 7.6% | 18.1% / 18.1% |
| Asian FX | 20 | 7.09 / 6.99 | 1.067 / 1.082 | 6.2% / 7.9% | 9.4% / 7.5% | 17.2% / 18.2% |
| Asian indices | 20 | 7.94 / 8.12 | 1.090 / 1.104 | 9.9% / 11.2% | 8.5% / 9.5% | 16.7% / 16.6% |
| Yields | 20 | 6.16 / 6.52 | 1.057 / 1.101 | 8.6% / 9.3% | 2.8% / 4.1% | 20.3% / 18.5% |
| Energy | 20 | 6.98 / 8.12 | 1.253 / 1.524 | 6.0% / 7.9% | 6.4% / 7.2% | 21.9% / 18.3% |
| Metals | 20 | 7.57 / 8.24 | 1.064 / 1.131 | 11.8% / 15.2% | 7.0% / 7.5% | 19.0% / 17.6% |

At 20 sessions the weekly barrier was strictly first on 7.23% versus 8.45% of paths. Same-bar order is unresolved. Neither barrier was observed to be hit on 85.7% versus 84.3% of observed paths. The [full grid](touch.csv) includes 1 and 1.5 multiples and a separately scaled finish band.

Some FX closes have an uncertain cut. Curves and physical assessments can be published late. Close-only observations miss intraday crossings. These historical frequencies mix monitoring conventions and cannot establish the price of a continuously monitored option.

## Four hours | Description only

H4 desk turns agree with both available daily and completed-week trends or oppose both. Enter at the next H4 close and exit in the same slot. The full sample is dominated by FX and gold. Gross, cost and net columns use the entire sample. The recent slice also contains the four futures once weekly history is available. All gaps are WITH less AGAINST in U.

| Days | WITH gross / cost / net | AGAINST gross / cost / net | Net gap | Through 2018 | 2019–26 | 2025–26 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | -0.050 / 0.072 / -0.122 | 0.025 / 0.070 / -0.045 | -0.077 | -0.037 | -0.147 | +0.028 |
| 2 | -0.035 / 0.072 / -0.107 | -0.005 / 0.070 / -0.075 | -0.031 | +0.005 | -0.097 | +0.057 |
| 3 | -0.057 / 0.072 / -0.129 | 0.020 / 0.070 / -0.050 | -0.078 | -0.050 | -0.130 | +0.083 |
| 4 | -0.039 / 0.072 / -0.111 | 0.013 / 0.070 / -0.057 | -0.054 | -0.029 | -0.098 | +0.131 |
| 5 | 0.000 / 0.072 / -0.072 | -0.026 / 0.070 / -0.096 | +0.025 | +0.038 | +0.002 | +0.190 |

Agreement lagged at one through four sessions across the full history. At five sessions, later FX alone gave -0.101 U. Futures gave +0.818 U across only 61 weeks (57 WITH and 79 AGAINST). Restoring possible roll periods on the adjusted history reduced that to +0.468 U. The contracts are continuous vendor series. Individual historical switches could not be verified.

One U is 1.2533 times mean absolute daily change over the preceding 21 sessions. Yields use bp. Costs are stressed round trips without carry, financing or basis. Statistics describe this snapshot. No trading recommendation.

[Definitions](frozen_B.md) · [Results](tests_B.csv) · [Controls](controls_B.csv) · [Lag](lag.csv) · [Forecasts](features.csv) · [Stress tests](thin.csv) · [Four hours](h4.csv) · [Sources and checks](completeness_B.md)
