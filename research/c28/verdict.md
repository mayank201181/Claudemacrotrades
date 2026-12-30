- **The best FX result is on the corridor.** USDJPY stayed inside ±1 expected move for 21 sessions 25.9% of the time after quiet starts and 53.1% after volatile starts. The model gives 37.1% for both.
- Both tests earn A. In 2019–26 the split widened to **26.77% versus 55.23%**. Each one-sided USDJPY 1× test in those states only earns B.
- Across FX, one-month touches average 32.6% up and 30.9% down at 1× versus 31.7% model. At 2× they reach **7.4% and 7.1%** versus 4.55%. Estimating volatility alone accounts for about half the extra tail hits.
- **No unconditional one-month FX touch earns A.** No FX implied-volatility test passes the cut. The evidence is about setting barrier widths from realised moves. An OTC pricing edge remains unproved.
- Outside FX the one-month 2× asymmetry runs in opposite directions. Downside leads by 6.9 points in the S&P 500 and upside by 6.3 in US natural gas. No yield result clears the rates correction.

# C28 · Real touch odds

[All markets and ranks](markets.md) · [24 December FX snapshot](snapshot.md) · [Test ledger](tests.csv) · [How to reproduce](README.md) · [Coverage and independent check](completeness.md)

## 1 · How often the path reaches the wall

One month means 21 observed sessions. In the [date-weighted panel](panel.csv) the unit of stress is points per 100 payout at opening delta. Use the last 21 changes through entry to estimate a sample SD in log FX, and multiply by √21. “Low” means below the median of the previous 252 such estimates. Sides follow each market’s quotation. Each entry date gets one vote after averaging eligible pairs that day. The FX panel has **6,215 dates and 135,381 overlapping windows**. Each period excludes windows crossing the split.

| Wall | Model per side | Through 2018 ↑ / ↓ | 2019–26 ↑ / ↓ | All ↑ / ↓ | Touch / digital ↑ / ↓ | Round-trip stress, pt / 100 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5× | 61.71% | 61.58 / 60.29% | 61.90 / 59.91% | 61.68 / 60.17% | 2.02 / 2.07 | 3.67 |
| 1× | 31.73% | 32.23 / 30.82% | 33.35 / 30.95% | 32.60 / 30.86% | 2.04 / 2.06 | 2.53 |
| 1.5× | 13.36% | 15.40 / 14.85% | 16.43 / 14.53% | 15.74 / 14.75% | 2.07 / 2.09 | 1.35 |
| 2× | 4.55% | 7.09 / 7.28% | 7.95 / 6.64% | 7.37 / 7.07% | 2.10 / 2.11 | 0.56 |
| 3× | 0.27% | 1.87 / 1.97% | 2.22 / 1.61% | 1.99 / 1.85% | 2.35 / 2.14 | 0.05 |

- **The denominator matters.** If returns were iid Gaussian and the only uncertainty were the prior 21-day sample SD, the continuous reference becomes an absolute Student with 20 degrees of freedom. At 1×, 2× and 3× that gives **32.93%, 5.93% and 0.71%**. At 2× the residual excess is 1.44 and 1.14 points. Changing variance, jumps and quote quality can all contribute. Conditioning on the same SD that sets the wall mechanically narrows it after quiet periods.
- **Sampling changes both legs.** In 2019–26 EURUSD upper 1× was 31.20% on highs and 24.57% at daily closes on the same 2,051 starts. Daily checks missed 136 touches. The daily Gaussian reference is 26.25%. On 1,988 complete hourly grids the printed high hit 31.24% versus 28.67% on hourly closes, 51 misses, with a 30.50% hourly reference. Model finish given hit rises from 50% continuously to 52.01% hourly and 60.43% daily. [Paired grid results](monitoring.csv.gz)
- The [nine G10 dollar pairs](blind.csv) in 2019–26 give 33.3711 / 32.5190% at 1×, 6.2734 / 7.4159% at 2× and 36.4684% survival inside ±1×. These are 2,051 dates across 18,396 windows. Across all 27, requiring the NY terminal hour throughout gives 33.1 / 31.3% at 1× over the full history. Fixed non-overlap gives 31.9 / 30.6%.
- **Changing the scale moves the answer.** EURUSD 1× was 32.7 / 32.5% using RV21, 29.5 / 29.8% on the annual variance blend and 22.8 / 26.1% on EVZ. Their supports differ at 6,190, 5,788 and 4,289 starts. EVZ is an FXE proxy. On 2,100 starts the dated one-month CNH option series gives 24.4 / 25.7%, with 24.0 / 26.7% in the later period. Neither illustrates a confirmed dealer premium gap.
- Only EURUSD, GBPUSD, EURGBP and USDCNH have usable free option series or proxies. Longer tenors remain separate. **Volatility elsewhere in FX is estimated.** The 1,104 FX option-scale tests have minimum adjusted q of 0.114. There is no USDJPY surface, one-touch offer, skew history or positioning evidence in this sample. The comparison is to reflection and the conventional 2× digital rule. [Sources, tenors and lags](factor_notes.md)

## 2 · Where the digital loses the path

- **One of 4,800 FX finish tests earns A.** Five-session USDMXN downside at 2× the blended move touched on 111 of 4,783 starts. Only **34/111** finished below, or 30.6% versus 50%, a **3.26×** touch/digital ratio. It was 24/73 then 10/38. The matched shortfall is 17.4 points, q 0.063. Disjoint windows give 7/21 and q 0.991. That last check supports the direction with very little precision.
- One-month 1× yen crosses finish beyond 53.8% of upper hits but only 43.1% of lower hits, ratios 1.86 and 2.32. In 2019–26 EURJPY alone gives 1.87 and 2.89. USDJPY gives 1.85 and 2.33. Those differences remain descriptive. [Every pair and side](markets.md)
- At 3× a large multiple can come from very few finishes. In the later G10 dollar sample, lower-wall hits exceeded lower digitals by a factor of 3.26. EURUSD had 16 such touches and **one** finish. Thin samples carry no proof.

![One-month FX gaps by side and conditional finish](02_touch_and_finish.png)

## 3 · Two walls and a volatility reset

[One-month double no-touch by initial volatility](corridor_panel.csv). Both barriers use the same scale throughout the window.

| FX corridor | Model | All | Below median | At or above | 2019–26 below / above |
| --- | ---: | ---: | ---: | ---: | ---: |
| ±1× | 37.08% | 38.80% | 28.97% | 49.53% | 28.15 / 48.67% |
| ±1.5× | 73.28% | 69.81% | 61.38% | 78.71% | 60.10 / 79.30% |
| ±2× | 90.90% | 85.62% | 80.21% | 91.13% | 79.06 / 92.68% |

- At ±1× the low/high split was 29.4 / 50.0% through 2018. Fixed disjoint starts still give 29.9 / 50.7% overall. Removing the two best years separately leaves low and high gaps of −7.1 and +11.1 points. Removing 2008 and 2020 gives −7.8 and +13.0. The half-year block 95% half-widths are 2.0 and 2.8 points.
- **USDJPY, all strict NY.** Low had 727/2,810 survivors against 51.38% on matched high starts. High had 1,298/2,445 against 25.35% on matched low starts. Early survival was 25.33 / 51.62%. Later it was 283/1,057 and 549/994. Both q values are 0.0413. Block half-widths are 5.0 and 7.0 points. After deleting the two strongest years, the gaps to model remain −9.82 and +13.46 points.
- The probability of touching **at least one** USDJPY wall is therefore 74.13% in the low state versus 46.91% in the high state. Adding the two hit rates would double-count the 104 and 34 windows that hit both walls. The DNT gap is −11.21 and +16.01 payout points respectively, versus 3.28 and 2.01 of two-wall opening stress.
- The only A month cells were **September GBPUSD**, both ten sessions and 558 starts. Survival inside ±1× was 22.6% (22.1% then 23.7%), inside ±1.5× 55.0% (55.1% then 54.9%). The two bands on identical dates are one pattern. [All 12 entry months and regimes](tests.csv)

![Observed touch and survival profiles at fixed volatility states](01_fx_regimes.png)

## 4 · Which side and why

- Where the policy differential is at least 300 bp in absolute terms, the **earning side** hits 29.7% versus 33.1% for the paying side at 21 sessions and 1×. The gap was −2.6 then −4.9 points. The 95% half-width is 6.0 points. Deleting 2015 and 2018 shrinks the full gap to −0.8. None of the 540 carry-side tests passes.
- In the nine managed pairs the 1× upper-minus-lower gap flips from −4.3 to +1.7 points. In EURJPY and AUDJPY together it flips from −2.5 to +1.3. The five-session AUDJPY 2× exception is much cleaner on raw direction, 5.68% up and 10.27% down over 6,192 starts, q 0.0985. Its fitted residual still points down by 6.13 points but q rises to 0.927 on 4,231 starts.
- A five-session USDJPY 2× downside touch is 8.29% versus 4.55%, A, q 0.082. The up-minus-down comparison itself fails. No FX residual side passes. At one month the average of USDJPY 2× side frequencies still exceeds the drift model by 4.07 points, with a two-sided terminal excess of 4.41. Both tails can be wrong together.
- [Drift attribution](markets.md) uses within-market estimates of the intercept, lagged cash differential and 50-day trend in that order. The fit expands using completed changes only through 2018. Missing Japanese policy history reduces support. CNH uses onshore policy. The residual also captures unstable scale, gaps and model error.

## 5 · One condition at a time

**Starting volatility accounts for 569 of 686 FX A grades** across touches and corridors. At one month, 32 of 34 A conditional touch tests use this split. The table reports separate [date-weighted cuts](panel.csv) for 1×. Membership can differ materially.

| Condition at entry | Upper hit, first / second | Lower hit, first / second | ±1× survival, first / second |
| --- | ---: | ---: | ---: |
| Low / high RV21 | 37.9 / 27.5% | 36.6 / 23.9% | 29.0 / 49.5% |
| 50-day trend up / flat or down | 32.4 / 32.6% | 31.2 / 30.9% | 38.5 / 38.9% |
| Base carry positive / otherwise | 33.0 / 32.2% | 32.1 / 29.7% | 37.3 / 40.2% |
| Upper / lower range decile | 35.0 / 33.6% | 34.1 / 35.4% | 33.7 / 34.5% |
| Meeting / confirmed clear | 32.2 / 33.9% | 31.9 / 26.3% | 38.0 / 41.3% |
| Includes year-end / otherwise | 30.2 / 32.8% | 35.4 / 30.5% | 37.0 / 38.9% |

- Middle-of-range survival is 39.9%. Year-end has only 463 start dates, with strongly overlapping windows. Meeting windows cover 84,218 market starts against 2,045 confirmed negatives. Only one EURUSD start has a confirmed negative. Unpublished dates remain unknown. No causal meeting premium follows from these aggregates.
- The strongest practical caveat is **width selection**. In a quiet sample the lagging volatility estimate may be low simply by chance. The corridor result would say much less about an option already marked at a forward-looking volatility. On the observed FX option scales, there is no corrected confirmation.

## 6 · Do figures break differently?

[Matched approaches](level_panel.csv) start within half a normal day of the next figure or one-year extreme. Each comparison uses the same signed distance on an earlier, similar day. “Run” needs a close at least half a normal day beyond the level five sessions after the first strict break. “Back” means back to or through it. Continuation rates condition on breaking.

| Level / decoy | Paired approaches / dates | Break by day 5 | Still through at +1 | Run at +5 | Back at +5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Big figure | 23,975 / 5,697 | 91.4 / 90.4% | 49.8 / 50.8% | 41.4 / 42.0% | 50.3 / 49.6% |
| Annual extreme | 1,955 / 1,370 | 88.9 / 86.3% | 51.4 / 43.2% | 41.7 / 38.9% | 49.0 / 53.1% |

No FX level test passes out of 540. At annual extremes the early run advantage of 4.6 points shrank to 0.2 in 2019–26. The original gold control is different. At annual highs, **59/93** approaches broke and held one more day versus **32/93** controls, q 0.076. The excess was +25.5 then +34.2 points. A bid high is only evidence of a print.

## 7 · Managed currencies after 21 quiet sessions

- There were 149 qualifying onsets on 145 dates, with 136 first escapes in 21 sessions. The [matched set](calm_panel.csv) has **143 pairs on 140 dates**. Split the next 20 sessions into four five-session windows and reset the bands each time.
- At 2×, at least two windows hit on **23.6%** of long-calm dates versus **8.6%** of short-calm matches. That gap narrowed from 25.0 versus 3.9% to 21.9 versus 14.1%. The marginal long-calm hit rate was already 25.1% per trial, implying **26.3%** repeats under independence. At 1× the equivalent observed and independent rates are 93.6% and 93.1%. More individual hits can explain the repeats. No calm test clears the cut.
- Median first-break excursions from entry, in RV21 times the square root of elapsed sessions, with escape counts in brackets, were CNH 1.57 (21), INR 1.67 (18), IDR 2.46 (6), MYR 1.30 (9), SGD 1.70 (32), TWD 2.05 (10), KRW 1.40 (16), PHP 2.21 (10), THB 1.04 (14). IDR had one repeated 2× event on seven matched starts, shift p 0.496. [Dated outcomes](calm_dates.csv) · [Thin cases](thin.csv)

## Pair map and rough value

- The [map](map.csv) takes the three largest absolute gaps **through 2018** per FX pair with distinct horizon, strike and side. Of the 81, 10 grade A, 52 B and 19 reverse. EURJPY year-end downside 1.5× over 21 sessions goes from +17.3 to −3.8 points. USDZAR low-volatility 1× upside retains +9.4 of its original +16.2 points.
- The [model-fit screen](model_fit.csv) required ≤3 points mean absolute error and ≤5 worst across eight cells, with ≥252 starts in each. **All nine G10 dollar pairs plus USDSGD, USDPHP and EURGBP** qualified through 2018. EURUSD, GBPUSD, USDCHF, AUDUSD, USDCAD and USDSGD still met it later. EURJPY only qualified later. The early list stays fixed.
- Below are expiry-settled, undiscounted **points per 100 payout** from [one_month.csv](one_month.csv). Gap is real frequency less model. The absolute gap is the adverse margin that consumes it. Stress is a separate opening-delta translation of one assumed underlying round trip. It cannot measure option bid/offer, path hedging or gap risk.

| 1× barrier, 21 sessions | Starts | Hit | Gap | Margin kills | Round trip bp | Stress pt | Grade |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| FX all dates, upper | 6,215 dates | 32.60% | +0.87 | 0.87 | 9.82 | 2.53 | pooled |
| USDZAR upper, low | 2,737 | 45.12% | +13.39 | 13.39 | 20 | 2.94 | A |
| EURSEK lower, high | 2,544 | 18.24% | −13.49 | 13.49 | 10 | 2.38 | A |
| AUDJPY upper, high | 2,648 | 21.79% | −9.94 | 9.94 | 6 | 0.76 | A |
| USDJPY upper, low | 2,810 | 40.82% | +9.09 | 9.09 | 6 | 1.64 | B |
| USDINR lower, high | 2,030 | 16.90% | −14.83 | 14.83 | 15 | 3.83 | A, mixed clock |

INR illustrates why the clock matters. Just **25** of those 2,030 starts have strict NY17 support. By contrast, all the ZAR, SEK and AUDJPY starts shown meet the NY rule. The full ledger specifies the AQR and BIS stress assumptions. No FX state in this table uses a quoted one-touch price.

## Owner extension · Same questions, separate families

| Family | Tests | Pass joint cut | A | B | C | D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FX | 35,430 | 719 | 686 | 13,868 | 10,684 | 10,192 |
| Rates | 4,160 | 0 | 0 | 1,039 | 1,830 | 1,291 |
| Equities | 4,000 | 161 | 142 | 1,394 | 1,678 | 786 |
| Commodities | 4,912 | 77 | 76 | 1,563 | 1,940 | 1,333 |

- **Rates.** Use 60-day realised yield moves in bp. US 10y 1× over one month had median width 23.45 bp, with 29.1 / 31.9% hits over 5,957 starts. Daily closes give 26.0 / 26.2% versus 26.25% model. US 2y had 37.7 / 22.6% on ranges, but the upper hit fell from 43.6% to 31.5%. The 2y ranges stop in 2024. Bund and JGB have just 382 and 162 usable starts, with no early JGB range sample.
- MOVE gives 29.2 / 29.1% on US 10y, 21.0 / 13.7% on US 2y, 19.9 / 13.9% on Bund and 0 / 8.6% on JGB. A common US composite can set a wildly inappropriate local wall. The zero on Japan is over 222 starts. [All widths, clocks and finish rates](markets.md#yield-widths-in-basis-points)
- **Equities.** SPX one-month 2× gives 2.51 / 9.43% over 6,723 starts, with the signed difference −6.57 then −7.75 points, q 0.022. The upper rate alone earns A, the lower C. After drift the gap is −6.04, q 0.036. At 1× in 2019–26 only 39.93% of lower touches finished below, versus 60.65% of upper hits finishing above. Across eight indices the full-period finish split is 60.0 / 45.9%. NDX, SOX, Nikkei, KOSPI, HSI and HSCEI have A results elsewhere in the grid. TAIEX has none.
- **Commodities.** Of 76 A results, 18 are in tests 1, 2 and 4. Natural gas supplies 15, gold two and WTI one. The other 58 come from the wider gold and Brent control tests. Gas one-month 2× gives 10.04 / 3.77% over 6,044 starts. Upper minus lower was +4.86 then +9.15 points. After drift the gap is +6.07, q 0.051. The individual sides are both B. The analogous SPX and gas two-wall round-trip stresses are 0.76 and 0.36 payout points.
- Brent’s 2× hits are 11.53 / 8.90% against WTI at 6.81 / 9.13%. Opening-gap adjustments on 195 of 233 Brent rolls may discard genuine news. Silver futures have only 637 complete one-month starts versus 4,179 on spot. Their upper rates are 10.68% and 9.21%. Spot is a sensitivity in the same correction, excluded from pooled portfolios. Copper has no qualifying A and no full carry fit.

![One-month yield, equity and commodity calibration gaps](03_other_markets.png)

## How much to trust

- The four 10% Benjamini–Hochberg cuts use the worse of 2,000 common circular date shifts and a separate calendar-block calibration test. A also needs the same sign in both periods and support from matched dates. B meets two gates. D overrides if the sign flips. C is descriptive. The test ledger gives each miss its numerical reason. [Protocol and limitations](frozen.md)
- The holdout never selects a wall or re-fits the drift. Grades and q values use both periods, so the split is a check on historical stability. It cannot establish a prospective trading record. A count of related walls greatly overstates the number of separate findings. All 904 A effects keep their signs after dropping the two most supportive years and separately 2008 and 2020. This checks direction only.
- The [whole panel](panel.csv) loses 5.47 points of ±2× one-month survival versus model. Omitting FX, rates, equities, commodities or volatility one at a time leaves −5.55, −5.63, −4.97, −5.33 and −5.58 points. Removing equities flips the sign of the pooled upper-minus-lower gap. The tail frequency generalises better than its direction.

## Last close · 24 December 2026

- [All 27 pairs](snapshot.md) · [Moves, barriers, dates and single-state histories](today.json). At 17:00 New York USDJPY was 161.837 on the Dukascopy bid tape. Low RV21 gave an estimated move of 0.73 log % in 10 sessions and 1.06% in 21, with one-month 1× barriers at **160.129 and 163.563**. One-month upper / lower historical frequencies in this state were 40.8 / 37.0% at 1× and 11.1 / 11.1% at 2×.
- EURUSD was 1.07009 on the same clock. High RV21 gave 1.35% and 1.95% moves, with one-month 1× barriers at **1.04940 and 1.09119**. At 21 sessions the corresponding frequencies were 26.6 / 28.5% and 6.2 / 6.2%. These histories use just the volatility split. Combining year-end, trend and calendar conditions would change the sample.
- Twenty-two pairs had a terminal-hour quote. MYR, INR, IDR, BRL and PHP ended earlier. Eight histories contain clock proxies. A printed range can miss a touched level and says nothing about tradable size. [FX timing audit](fx_sources.md) · [Other closes and roll caveats](other_sources.md)
