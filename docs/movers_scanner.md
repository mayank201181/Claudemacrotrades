# Movers scanner

**Live from 27 December 2026 as background, on Mayank's choice that day (16:55 SGT): "Show it, with its record on top". It is not a trading signal.** The test recommended leaving it off. On the 68 tradable proxies from January 2010, the main rule worked 447 times in 802 first cards (55.74%, against 52.64% normally). The excess was +3.09 points with a whole-week 95% interval of −0.96 to +7.08. Choosing each market’s usual direction on the same dates would have won 444 times. The difference was three wins before costs.

[The pre-specified test](../astra_tasks/C52_movers_scanner_build_2026-12-27.md) asks whether a large move and a one-sided history predict the next two or five sessions. A 70% past split is a selection condition. The walk-forward results estimate how often the next one worked.

## Production closes, 27 December 2026: count from the next close

The first production run scored 6,183 tradable main cards since 2010 at 61.8% right, against 50.7% normally. The public replay above had 55.7% against 52.6%. The gap is mostly not tradable:

- 1,756 of the 3,352 rates cards were one spread, France against Germany in futures. Its 2σ days reversed 83% of the time the next day and 45% of the time over days two to five. EUR/HUF (666 of 1,366 currency cards) went from 73% to 50%, and SGD/TWD from 70% to 46%. A move that vanishes in one session and then does nothing looks like a pricing quirk, most likely two sides recorded at different times (inferred from the pattern, not traced to the source). Nobody could deal at that close.
- So the record counts the same calls **from the next close** (`record.nextClose`). The page printed it as a paragraph until the owner had that removed on 27 December (21:29 SGT: "I think that para is not even needed"). It stays in the file and here: 3,126 of 6,047 main cards (51.7%, against 50.7% normally). Each card also shows its own cases counted from the next close (`later` of `laterN`). None of this changes which cards appear.
- On the public histories the same count gives 422 of 794 (53.1%, against 52.6% normally), so no edge is left there.

## Decisions fixed before looking at results

- Use [Movers' own σ and clocks](movers_history.md). Test each close, market and move length (1, 2, 5, 10 and 20 sessions) separately. Use unrounded readings. For moves of at least 2σ, take past moves of the same sign of at least 2σ. From 3σ, use 3σ if 30 cases qualify, otherwise disclose the fallback to 2σ.
- Take the earliest eligible event, then the first whose **start** is at or after that case's **follow-through end**. Count only exact, valid follow-throughs complete by the decision close. Sharing the boundary close is fine. The normal rate uses every complete window of that length through the decision close, including overlaps. A flat stays in the denominator and wins neither way.
- Require at least 30 cases, at least 70% in one direction, at least 10 percentage points above normal and a one-sided exact binomial tail of at most 5% at that normal rate. Split in time order, giving the recent half the extra case when odd. Both halves must reach 60% and each must strictly beat normal.
- Sign each outcome in the forecast direction and scale by √(π/2) times the base for the follow-through length at that event's close. Require a positive mean and a median of at least a quarter of the usual absolute move (median in σ × √(π/2) ≥ 0.25). Missing scales drop only from size statistics. The separate 10–29 list keeps the share, advantage and size requirements, without the halves or binomial tests.
- Count the first card of a consecutive run for the same market, move length, follow-through length, move sign, forecast direction and list. A missing session breaks a run. Also show all card days. Grouping for display does not alter the score. Only completed forecasts enter success rates. The comparison is the mean of those cards' own normal rates at issue.
- Resample calendar weeks as units, keeping all markets and horizons together within each week. Report 95% intervals and the number of distinct weeks. A week can still be related to the next. Compare with the market's more frequent direction on the identical dates, rules 1–3 alone and 200 synchronised shifts of outcomes in whole blocks.
- Show every combination of floors 2, 2.5 and 3σ, minima 20, 30 and 50, shares 65%, 70% and 75%, and next 1, 2 and 5 sessions. Use the cell's minimum for the 3σ fallback and never go below the cell's floor. Split at 1 January 2016. The headline stays at the original settings.
- Report all markets and a tradable proxy set excluding volatility indices, over all dates and from 1 January 2010. Use earlier data to train in both periods. Equities and government yields stand for exposure through related instruments. These returns do not include basis, financing, entry delay or costs.
- For a print check, measure the next session's giveback against the **whole original move**, on its original price base. Exclude strictly more than 80% only in the diagnostic. The next close is unknowable at issue, and this also removes genuine reversals. Never use the exclusion to filter live cards.

## What was tested

The public replay covers **72 markets and 739,458 observations** from 30 December 1927 to 24 December 2026. Each series starts when its source starts. The first pass used only SPX, N225, USDJPY, US10Y and CL. The same settings then ran on the full panel. Earlier observations remain available for training when scoring from 2010.

- **26 currency pairs and crosses.** [Fed H.10](https://www.federalreserve.gov/releases/h10/) New York noon observations through 18 December 2026, using the Fed calendar. The 20 dollar pairs are EURUSD, GBPUSD, AUDUSD, NZDUSD, USDJPY, USDCAD, USDCHF, USDSEK, USDNOK, USDCNY, USDHKD, USDKRW, USDTWD, USDSGD, USDINR, USDMYR, USDTHB, USDMXN, USDBRL, USDZAR. The six crosses are EURJPY, EURGBP, AUDJPY, AUDNZD, GBPJPY, SGDJPY. Both legs must have that day’s fixing. CNY is onshore. There is no CNH substitution and no Yahoo FX. Noon in New York differs from the production close.
- **19 equities.** Yahoo daily exchange dates through 24 December, with DAX through 23 December. The 15 indices are SPX (^GSPC), NDX (^NDX), DJI (^DJI), RTY (^RUT), SOX (^SOX), DAX (^GDAXI), SX5E (^STOXX50E), FTSE (^FTSE), N225 (^N225), KOSPI (^KS11), TAIEX (^TWII), HSI (^HSI), NIFTY (^NSEI), STI (^STI), ASX200 (^AXJO). EEM, XLK, XLF and XLE use distribution-adjusted closes. Identical duplicate observations count once. Conflicting duplicates fail the load.
- **11 US yields.** [Fed H.15](https://www.federalreserve.gov/releases/h15/) Treasury constant maturities through 22 December, from the original release underlying the FRED series. Terms are 1, 3 and 6 months and 1, 2, 3, 5, 7, 10, 20 and 30 years. Changes are in basis points, so up means higher yield. These are US tenors with considerable common exposure.
- **12 commodities.** Yahoo daily CL=F, BZ=F, NG=F, RB=F, HO=F, GC=F, SI=F, HG=F, PL=F, ZW=F, ZC=F, ZS=F through 24 December. [The roll calendar](../seasonality/moves_rolls.py) identifies switches. Drop the switch return and its session, join on the prior basis and reject invalid joins. A later roll cannot rescale an earlier observation. Nonpositive WTI quotes cannot be percentage endpoints.
- **4 volatility indices.** Yahoo daily ^VIX, ^VXN, ^OVX, ^VVIX in points through 24 December. They all leave the tradable sample. For that sample, cash indices and constant-maturity yields proxy exposures via other instruments. Results exclude basis, carry, entry delay, spread, fees and market impact.

These are current-vintage public histories. The replay respects observation order and exact session clocks. Revisions, stale early closes, differences from investable instruments and historical publication delays remain possible. The study measures predictability from a recorded close. It cannot establish a fill at that close.

### Reading the results

- **Hits/cards** gives wins over scored cards. The first possible main look was 30 March 1931 and the first scored main card was 7 November 1934. For thin rows those dates were 11 February and 22 May 1929. Of 4,859 first main cards, 86 lacked an exact completed outcome. Of 4,424 first thin cards, 141 did. Counting repeats, the corresponding exclusions were 147 of 8,947 and 260 of 10,304. A repeat cannot replace an unscored first day.
- **Weeks** counts distinct Monday–Sunday weeks of issue with at least one scored card, across all markets. Cards per week includes empty weeks from the first eligible look for the list to 24 December 2026, or the part of that span in the stated period. All group rates use this common span. The universe grew over time.
- **Normal** averages the contemporaneous frequency of the indicated direction across the cards. Edge is the difference in percentage points (pp), calculated before rounding. The separate same-date control trades the more frequent direction on each of those dates. Ties go up.
- **95% intervals** use 2,000 bootstrap draws with replacement of whole active weeks, retaining the joint outcomes, dates, markets, horizons and matched normal rates within each week. The seed is 20261227. Weekly clusters capture simultaneous signals. Adjacent weeks can still be dependent. There is no interval for a single week. Subgroup and grid intervals are descriptive, without a multiple-testing correction.
- **Sizes** are signed in the indicated direction and divided by each event’s own prior scale. Gain and loss are separate averages conditional on positive and negative results. Zero is neither and remains in the median and mean. Missing scales leave 4,754 sized main cards and 4,220 sized thin cards. A dash means unavailable. Continuation and reversal refer to the prediction relative to the original move.

### Independent five-market check

A second agent who had not read the scanner rebuilt cases and expiry dates chronologically from public observations, recomputed scales, counts, halves and the binomial test, and returned every issued card. Comparison keys were market, session, move length, following length and list. Counts below include open cards on the left and only scored first days on the right.

| Market | Main issued | Main first | Main hits/scored | Thin issued | Thin first | Thin hits/scored |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| S&P 500 | 30 | 19 | 7/19 | 94 | 62 | 34/62 |
| Nikkei 225 | 199 | 149 | 86/148 | 151 | 65 | 38/65 |
| USD/JPY | 190 | 78 | 44/76 | 112 | 41 | 14/39 |
| US 10-year | 37 | 27 | 12/24 | 122 | 34 | 19/33 |
| WTI | 0 | 0 | 0/0 | 11 | 9 | 4/9 |
| Total | 456 | 273 | 149/267 | 490 | 211 | 109/208 |

**946 matches, zero missing and zero extra.** No difference in dates, list, direction, floor, counts, half counts, worst date or episode day. Move, σ, normal, median, mean, gain, loss and worst matched to 10⁻¹⁰ absolute and relative tolerance. The largest absolute floating difference was 3.29 × 10⁻¹⁴. The WTI comparison includes 316 contract switches.

The two implementations differed only below publication precision. Across 906 cards with at least one floating-point difference (SPX 122, N225 327, USDJPY 290, US10Y 156, CL 11), **zero displayed numbers changed**. The table accounts for all differing fields. One card can differ in several fields.

| Field | Unequal before rounding | Maximum absolute difference |
| --- | ---: | ---: |
| Event move | 3 | 3.29 × 10⁻¹⁴ |
| Event σ | 379 | 2.84 × 10⁻¹⁴ |
| Median | 455 | 2.03 × 10⁻¹⁴ |
| Mean | 531 | 3.55 × 10⁻¹⁵ |
| Average gain | 316 | 3.77 × 10⁻¹⁵ |
| Average loss | 310 | 2.22 × 10⁻¹⁵ |
| Worst | 309 | 2.89 × 10⁻¹⁵ |

## Where the result comes from

The main rule hit 61.58% over all markets and years against 51.41% normally. Excluding volatility indices puts that at 58.14% against 51.18%. Since 2010 the all-market figure rises to 64.08% while tradable markets alone fall to 55.74%. Of the 1,818 recent first cards, 1,016 were volatility-index reversals. They accounted for about 88% of the number of wins above normal.

| Sample | Hits / cards | Weeks | Cards/wk | Hit % | Normal % | Edge, pp [95%] | Median σ | Mean σ [95%] | Avg + / − σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Currencies | 59 / 127 | 108 | 0.143 | 46.46 | 47.85 | -1.39 [-10.23 to +7.86] | -0.113 | -0.210 [-0.497 to +0.058] | 0.88 / -1.16 | -9.79 |
| Equities | 317 / 532 | 326 | 0.600 | 59.59 | 53.88 | +5.71 [+0.80 to +10.41] | 0.171 | 0.163 [+0.034 to +0.287] | 0.88 / -0.90 | -7.32 |
| Rates | 12 / 22 | 21 | 0.025 | 54.55 | 41.63 | +12.92 [-8.12 to +32.59] | 0.157 | 0.456 [-0.525 to +1.391] | 2.05 / -1.86 | -4.06 |
| Commodities | 59 / 121 | 97 | 0.136 | 48.76 | 54.23 | -5.47 [-15.53 to +4.60] | -0.012 | -0.094 [-0.402 to +0.207] | 1.01 / -1.14 | -3.99 |
| Thin · Currencies | 21 / 46 | 39 | 0.052 | 45.65 | 46.67 | -1.02 [-15.91 to +14.38] | -0.362 | -0.388 [-0.862 to +0.054] | 0.82 / -1.40 | -6.16 |
| Thin · Equities | 137 / 224 | 155 | 0.253 | 61.16 | 53.28 | +7.88 [+0.74 to +14.90] | 0.244 | 0.105 [-0.103 to +0.302] | 0.85 / -1.06 | -7.07 |
| Thin · Rates | 12 / 23 | 20 | 0.026 | 52.17 | 44.93 | +7.25 [-11.87 to +26.83] | 0.160 | -0.545 [-1.815 to +0.468] | 1.16 / -2.40 | -11.12 |
| Thin · Commodities | 26 / 57 | 41 | 0.064 | 45.61 | 53.71 | -8.09 [-20.93 to +7.04] | -0.099 | -0.025 [-0.218 to +0.210] | 0.63 / -0.62 | -1.56 |

- Equities supplied 532 of the 802 main tradable cards since 2010. Every one pointed up. On the other 270 cards combined, 48.15% worked against 50.20% normally and the mean was −0.106σ.
- FX had a negative mean of −0.210σ. USDCNY contributed the worst outcome at −9.79σ on a 5-day move flagged for reversal on 11 August 2015, measured over the next 2 sessions. USDKRW had no main cards since 2010. USDTWD had 13, of which 7 worked. Neither supplied a removed card in this period.
- Of the 22 rates observations, 20 were US 1-month yields, one was 3-month and one was 6-month. Flats help explain the low normal rate. In commodities, 100 of 121 came from soybeans and silver.
- Thin cards hit 56.00% on the recent tradable set. The average winner was +0.83σ against an average loss of −1.13σ, for a negative mean of −0.024σ. They should stay separate.

<details>
<summary>Tradable markets across eras and after removing the largest contributors</summary>

| Sample | Hits / cards | Weeks | Cards/wk | Hit % | Normal % | Edge, pp [95%] | Median σ | Mean σ [95%] | Avg + / − σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Main · Before 2000 | 1136 / 1914 | 827 | 0.533 | 59.35 | 50.35 | +9.00 [+6.11 to +11.87] | 0.218 | 0.393 [+0.277 to +0.507] | 1.30 / -0.98 | -11.76 |
| Main · 2000–09 | 275 / 480 | 269 | 0.918 | 57.29 | 52.07 | +5.23 [+0.05 to +9.98] | 0.198 | 0.048 [-0.082 to +0.177] | 0.89 / -1.10 | -4.80 |
| Main · 2010–15 | 203 / 363 | 190 | 1.156 | 55.92 | 51.97 | +3.96 [-1.94 to +9.92] | 0.123 | 0.030 [-0.174 to +0.216] | 0.95 / -1.16 | -9.79 |
| Main · 2016+ | 244 / 439 | 256 | 0.765 | 55.58 | 53.20 | +2.38 [-3.10 to +7.67] | 0.119 | 0.107 [-0.028 to +0.238] | 0.91 / -0.90 | -7.32 |
| Main · 2020+ | 134 / 249 | 149 | 0.682 | 53.82 | 53.52 | +0.30 [-6.77 to +7.21] | 0.120 | 0.099 [-0.101 to +0.301] | 1.08 / -1.05 | -7.32 |
| Main · 2010+ ex equities | 130 / 270 | 201 | 0.304 | 48.15 | 50.20 | -2.06 [-8.20 to +4.23] | -0.031 | -0.106 [-0.317 to +0.098] | 1.04 / -1.19 | -9.79 |
| Main · 2010+ ex NIFTY | 358 / 662 | 378 | 0.746 | 54.08 | 52.38 | +1.70 [-2.86 to +6.01] | 0.089 | 0.019 [-0.111 to +0.144] | 0.94 / -1.08 | -9.79 |
| Thin · Before 2000 | 1505 / 2637 | 1127 | 0.713 | 57.07 | 50.14 | +6.93 [+4.61 to +9.20] | 0.211 | 0.280 [+0.183 to +0.375] | 1.30 / -1.16 | -13.48 |
| Thin · 2000–09 | 471 / 891 | 369 | 1.704 | 52.86 | 51.37 | +1.49 [-2.07 to +5.08] | 0.074 | 0.054 [-0.049 to +0.156] | 0.94 / -0.96 | -13.29 |
| Thin · 2010–15 | 134 / 246 | 151 | 0.783 | 54.47 | 51.50 | +2.97 [-3.74 to +10.09] | 0.149 | 0.036 [-0.137 to +0.190] | 0.76 / -0.85 | -6.16 |
| Thin · 2016+ | 62 / 104 | 79 | 0.181 | 59.62 | 52.96 | +6.65 [-2.55 to +16.15] | 0.182 | -0.165 [-0.615 to +0.267] | 0.99 / -1.87 | -11.12 |
| Thin · 2020+ | 27 / 45 | 35 | 0.123 | 60.00 | 53.85 | +6.15 [-8.51 to +19.86] | 0.172 | -0.265 [-1.187 to +0.463] | 1.13 / -2.36 | -11.12 |
| Thin · 2010+ ex equities | 59 / 126 | 93 | 0.142 | 46.83 | 49.54 | -2.71 [-12.02 to +6.92] | -0.128 | -0.254 [-0.558 to +0.002] | 0.81 / -1.22 | -11.12 |
| Thin · 2010+ ex NIFTY | 138 / 254 | 177 | 0.286 | 54.33 | 51.70 | +2.63 [-3.65 to +8.91] | 0.151 | -0.056 [-0.273 to +0.148] | 0.86 / -1.17 | -11.12 |

</details>

### Does the length matter?

| Sample | Hits / cards | Weeks | Cards/wk | Hit % | Normal % | Edge, pp [95%] | Median σ | Mean σ [95%] | Avg + / − σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Main · 2d continuation | 186 / 301 | 207 | 0.339 | 61.79 | 53.02 | +8.77 [+2.91 to +14.75] | 0.174 | 0.228 [+0.117 to +0.341] | 0.78 / -0.68 | -3.72 |
| Main · 2d reversal | 55 / 112 | 90 | 0.126 | 49.11 | 48.62 | +0.48 [-8.64 to +10.53] | 0.000 | -0.065 [-0.481 to +0.327] | 1.34 / -1.48 | -9.79 |
| Main · 5d continuation | 129 / 256 | 198 | 0.289 | 50.39 | 53.47 | -3.08 [-9.97 to +3.97] | 0.018 | -0.075 [-0.247 to +0.101] | 0.85 / -1.01 | -2.87 |
| Main · 5d reversal | 77 / 133 | 105 | 0.150 | 57.89 | 53.57 | +4.33 [-4.18 to +13.23] | 0.325 | 0.118 [-0.163 to +0.417] | 1.12 / -1.26 | -7.32 |
| Thin · 2d continuation | 47 / 80 | 69 | 0.090 | 58.75 | 50.68 | +8.07 [-3.30 to +19.42] | 0.134 | -0.058 [-0.294 to +0.146] | 0.52 / -0.88 | -4.83 |
| Thin · 2d reversal | 40 / 71 | 57 | 0.080 | 56.34 | 53.42 | +2.92 [-8.32 to +14.27] | 0.274 | 0.170 [-0.114 to +0.446] | 0.96 / -0.87 | -3.77 |
| Thin · 5d continuation | 43 / 79 | 70 | 0.089 | 54.43 | 52.89 | +1.54 [-9.22 to +11.95] | 0.113 | -0.034 [-0.230 to +0.146] | 0.57 / -0.75 | -3.03 |
| Thin · 5d reversal | 66 / 120 | 94 | 0.135 | 55.00 | 51.27 | +3.73 [-5.90 to +13.77] | 0.244 | -0.109 [-0.508 to +0.271] | 1.16 / -1.68 | -11.12 |

The best lead for a separate prospective test is **two-session equity continuation after an unusually large rise**. It went up on 157 of 248, 63.31% against 53.50%, with a +0.255σ mean, average gain +0.73σ and average loss −0.58σ. NIFTY supplied 110. Without it the excess fell to +7.14 points [−2.73 to +16.22]. Since 2020, with NIFTY included, it was +3.56 [−7.94 to +14.48]. This is a subgroup of the fixed rule, selected after inspecting the table. There is no case here for taking the displayed 70% as an expected win rate.

## First cards and the bad-print check

The starred rows remove only scored first cards whose move was undone by **more than 80%** on the very next session. A rise from the first close to the event close is compared with the next fall on the same starting base, and conversely. Exactly 80% stays. First days are fixed before the exclusion. A missing exact next close is unclassified and stays in. There were 79 such main cards and 95 thin over all years, including 4 and 2 respectively on recent tradable markets. Rankings count first cards before display grouping, breaking equal counts alphabetically by ID.

<details>
<summary>Main · sample with and without givebacks, then the top ten in each case</summary>

| Sample | Hits / cards | Weeks | Cards/wk | Hit % | Normal % | Edge, pp [95%] | Median σ | Mean σ [95%] | Avg + / − σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All markets · full | 2939 / 4773 | 1716 | 0.955 | 61.58 | 51.41 | +10.16 [+8.07 to +12.10] | 0.340 | 0.341 [+0.232 to +0.440] | 1.31 / -1.25 | -16.94 |
| All markets · full · ≤80%* | 2814 / 4620 | 1694 | 0.925 | 60.91 | 51.46 | +9.45 [+7.34 to +11.50] | 0.307 | 0.281 [+0.175 to +0.380] | 1.23 / -1.23 | -16.94 |
| Tradable · full | 1858 / 3196 | 1542 | 0.640 | 58.14 | 51.18 | +6.95 [+4.88 to +9.14] | 0.191 | 0.260 [+0.186 to +0.336] | 1.15 / -1.01 | -11.76 |
| Tradable · full · ≤80%* | 1775 / 3087 | 1519 | 0.618 | 57.50 | 51.25 | +6.25 [+4.17 to +8.44] | 0.166 | 0.198 [+0.132 to +0.271] | 1.05 / -0.98 | -11.76 |
| All markets · 2010+ | 1165 / 1818 | 545 | 2.050 | 64.08 | 52.49 | +11.59 [+7.73 to +15.51] | 0.474 | 0.337 [+0.088 to +0.562] | 1.41 / -1.58 | -16.94 |
| All markets · 2010+ · ≤80%* | 1135 / 1777 | 544 | 2.003 | 63.87 | 52.48 | +11.39 [+7.39 to +15.06] | 0.459 | 0.315 [+0.071 to +0.537] | 1.38 / -1.57 | -16.94 |
| Tradable · 2010+ | 447 / 802 | 446 | 0.904 | 55.74 | 52.64 | +3.09 [-0.96 to +7.08] | 0.121 | 0.072 [-0.037 to +0.186] | 0.93 / -1.01 | -9.79 |
| Tradable · 2010+ · ≤80%* | 442 / 788 | 443 | 0.888 | 56.09 | 52.62 | +3.47 [-0.45 to +7.44] | 0.130 | 0.090 [-0.029 to +0.196] | 0.93 / -0.99 | -9.79 |

| Sample | Ten most frequent markets, with number of first cards |
| --- | ---: |
| All markets · full | VIX 1073 · AUDNZD 642 · VVIX 273 · HSI 237 · VXN 214 · US1Y 208 · US5Y 175 · N225 148 · NIFTY 140 · USDKRW 131 |
| All markets · full · ≤80%* | VIX 1040 · AUDNZD 576 · VVIX 266 · HSI 235 · VXN 210 · US1Y 207 · US5Y 174 · N225 146 · NIFTY 138 · USDKRW 126 |
| Tradable · full | AUDNZD 642 · HSI 237 · US1Y 208 · US5Y 175 · N225 148 · NIFTY 140 · USDKRW 131 · US3Y 124 · US7Y 106 · DJI 105 |
| Tradable · full · ≤80%* | AUDNZD 576 · HSI 235 · US1Y 207 · US5Y 174 · N225 146 · NIFTY 138 · USDKRW 126 · US3Y 124 · DJI 105 · US7Y 104 |
| All markets · 2010+ | VIX 518 · VVIX 273 · VXN 208 · NIFTY 140 · HSI 76 · XLF 73 · ZS 58 · DJI 57 · XLK 57 · SI 42 |
| All markets · 2010+ · ≤80%* | VIX 502 · VVIX 266 · VXN 204 · NIFTY 138 · HSI 76 · XLF 71 · DJI 57 · XLK 57 · ZS 55 · TAIEX 40 |
| Tradable · 2010+ | NIFTY 140 · HSI 76 · XLF 73 · ZS 58 · DJI 57 · XLK 57 · SI 42 · TAIEX 41 · AUDNZD 36 · DAX 34 |
| Tradable · 2010+ · ≤80%* | NIFTY 138 · HSI 76 · XLF 71 · DJI 57 · XLK 57 · ZS 55 · TAIEX 40 · SI 38 · AUDNZD 36 · DAX 34 |

</details>

<details>
<summary>Thin · sample with and without givebacks, then the top ten in each case</summary>

| Sample | Hits / cards | Weeks | Cards/wk | Hit % | Normal % | Edge, pp [95%] | Median σ | Mean σ [95%] | Avg + / − σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All markets · full | 2449 / 4283 | 1793 | 0.839 | 57.18 | 50.66 | +6.52 [+4.73 to +8.30] | 0.200 | 0.238 [+0.170 to +0.311] | 1.21 / -1.12 | -13.48 |
| All markets · full · ≤80%* | 2372 / 4152 | 1770 | 0.813 | 57.13 | 50.74 | +6.39 [+4.60 to +8.25] | 0.193 | 0.222 [+0.157 to +0.288] | 1.14 / -1.06 | -13.48 |
| Tradable · full | 2172 / 3878 | 1726 | 0.759 | 56.01 | 50.59 | +5.42 [+3.63 to +7.21] | 0.168 | 0.200 [+0.129 to +0.270] | 1.18 / -1.11 | -13.48 |
| Tradable · full · ≤80%* | 2106 / 3759 | 1699 | 0.736 | 56.03 | 50.67 | +5.35 [+3.41 to +7.22] | 0.165 | 0.189 [+0.119 to +0.257] | 1.11 / -1.05 | -13.48 |
| All markets · 2010+ | 317 / 516 | 270 | 0.582 | 61.43 | 51.87 | +9.57 [+4.34 to +14.52] | 0.298 | 0.222 [+0.021 to +0.406] | 1.11 / -1.20 | -11.12 |
| All markets · 2010+ · ≤80%* | 311 / 507 | 269 | 0.572 | 61.34 | 51.90 | +9.44 [+4.41 to +14.35] | 0.290 | 0.214 [+0.025 to +0.402] | 1.09 / -1.18 | -11.12 |
| Tradable · 2010+ | 196 / 350 | 230 | 0.395 | 56.00 | 51.93 | +4.07 [-1.46 to +9.99] | 0.172 | -0.024 [-0.202 to +0.147] | 0.83 / -1.13 | -11.12 |
| Tradable · 2010+ · ≤80%* | 196 / 348 | 229 | 0.392 | 56.32 | 51.93 | +4.39 [-1.51 to +10.33] | 0.172 | -0.005 [-0.180 to +0.158] | 0.83 / -1.10 | -11.12 |

| Sample | Ten most frequent markets, with number of first cards |
| --- | ---: |
| All markets · full | VIX 169 · USDKRW 159 · AUDNZD 157 · RTY 145 · VVIX 139 · ZS 111 · US7Y 107 · NIFTY 102 · US3Y 101 · NDX 100 |
| All markets · full · ≤80%* | VIX 166 · USDKRW 147 · RTY 145 · AUDNZD 134 · VVIX 132 · ZS 110 · US7Y 105 · NIFTY 101 · US3Y 101 · NDX 100 |
| Tradable · full | USDKRW 159 · AUDNZD 157 · RTY 145 · ZS 111 · US7Y 107 · NIFTY 102 · US3Y 101 · NDX 100 · FTSE 98 · DAX 95 |
| Tradable · full · ≤80%* | USDKRW 147 · RTY 145 · AUDNZD 134 · ZS 110 · US7Y 105 · NIFTY 101 · US3Y 101 · NDX 100 · DAX 95 · FTSE 95 |
| All markets · 2010+ | VVIX 125 · NIFTY 96 · SX5E 40 · BZ 37 · OVX 33 · DAX 26 · US1M 23 · TAIEX 16 · EURUSD 15 · ZS 14 |
| All markets · 2010+ · ≤80%* | VVIX 118 · NIFTY 96 · SX5E 38 · BZ 37 · OVX 33 · DAX 26 · US1M 23 · TAIEX 16 · EURUSD 15 · ZS 14 |
| Tradable · 2010+ | NIFTY 96 · SX5E 40 · BZ 37 · DAX 26 · US1M 23 · TAIEX 16 · EURUSD 15 · ZS 14 · HSI 13 · ASX200 11 |
| Tradable · 2010+ · ≤80%* | NIFTY 96 · SX5E 38 · BZ 37 · DAX 26 · US1M 23 · TAIEX 16 · EURUSD 15 · ZS 14 · HSI 13 · ASX200 11 |

</details>

The retrospective check removed 153 of 4,773 main cards overall, including 14 of 802 recent tradable cards (five equities and nine commodities). It removes real snapbacks too, so the result cannot be used to decide at the original close. The change in the recent tradable hit rate was +0.36 points before rounding. The interval on excess wins still includes zero.

As a separate sensitivity, exclude known givebacks from the **historical comparisons** before the oldest-first selection. Leave the normal rate, current event and all thresholds alone. This reselection gives 546/954 on recent tradables, +4.13 points [+0.39 to +7.73]. Removing realised givebacks from those scores as well gives 542/934, +4.93 [+1.41 to +8.54]. Reselecting old cases changes which cards exist and can remove genuine reversals. Neither sensitivity is used in the main rule or live.

<details>
<summary>Historical comparison sensitivity for all four cuts</summary>

| Group | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Main · All markets · full | 2717/4464 | 1684 | 0.894 | 60.9 | 51.8 | +9.1 [+7.0, +11.2] | 0.31 | 0.30 | 1.23/-1.18 | -16.94 |
| Main · All markets · full · ≤80%* | 2672/4377 | 1668 | 0.876 | 61.0 | 51.8 | +9.2 [+7.0, +11.4] | 0.31 | 0.30 | 1.21/-1.15 | -16.94 |
| Main · Tradable · full | 1740/3059 | 1531 | 0.612 | 56.9 | 51.7 | +5.2 [+2.9, +7.4] | 0.16 | 0.18 | 1.01/-0.94 | -8.53 |
| Main · Tradable · full · ≤80%* | 1729/3008 | 1515 | 0.602 | 57.5 | 51.8 | +5.7 [+3.6, +7.9] | 0.18 | 0.21 | 1.00/-0.89 | -8.17 |
| Main · All markets · 2010+ | 1235/1922 | 585 | 2.167 | 64.3 | 52.8 | +11.5 [+7.9, +14.8] | 0.46 | 0.36 | 1.36/-1.46 | -16.94 |
| Main · All markets · 2010+ · ≤80%* | 1207/1876 | 581 | 2.115 | 64.3 | 52.8 | +11.6 [+7.8, +15.2] | 0.45 | 0.35 | 1.34/-1.43 | -16.94 |
| Main · Tradable · 2010+ | 546/954 | 495 | 1.076 | 57.2 | 53.1 | +4.1 [+0.4, +7.7] | 0.15 | 0.12 | 0.92/-0.96 | -7.32 |
| Main · Tradable · 2010+ · ≤80%* | 542/934 | 490 | 1.053 | 58.0 | 53.1 | +4.9 [+1.4, +8.5] | 0.15 | 0.16 | 0.92/-0.91 | -7.32 |
| Thin · All markets · full | 2481/4353 | 1778 | 0.852 | 57.0 | 50.8 | +6.2 [+4.3, +8.0] | 0.19 | 0.22 | 1.21/-1.15 | -27.55 |
| Thin · All markets · full · ≤80%* | 2441/4226 | 1756 | 0.827 | 57.8 | 50.9 | +6.9 [+5.1, +8.5] | 0.21 | 0.26 | 1.19/-1.06 | -13.48 |
| Thin · Tradable · full | 2220/3979 | 1714 | 0.779 | 55.8 | 50.7 | +5.1 [+3.3, +6.8] | 0.16 | 0.18 | 1.18/-1.14 | -27.55 |
| Thin · Tradable · full · ≤80%* | 2185/3858 | 1689 | 0.755 | 56.6 | 50.8 | +5.8 [+4.0, +7.6] | 0.17 | 0.23 | 1.17/-1.04 | -13.48 |
| Thin · All markets · 2010+ | 314/512 | 270 | 0.577 | 61.3 | 52.1 | +9.3 [+3.9, +14.4] | 0.29 | 0.22 | 1.10/-1.20 | -11.12 |
| Thin · All markets · 2010+ · ≤80%* | 311/505 | 269 | 0.569 | 61.6 | 52.1 | +9.5 [+4.1, +14.5] | 0.29 | 0.22 | 1.08/-1.18 | -11.12 |
| Thin · Tradable · 2010+ | 203/364 | 233 | 0.410 | 55.8 | 51.9 | +3.8 [-1.8, +9.9] | 0.15 | -0.02 | 0.83/-1.12 | -11.12 |
| Thin · Tradable · 2010+ · ≤80%* | 203/361 | 232 | 0.407 | 56.2 | 51.9 | +4.3 [-1.5, +10.0] | 0.17 | 0.00 | 0.83/-1.09 | -11.12 |

</details>

## Repeated cards

Counting every day of a run raises the recent tradable count to 1,437 and reduces the main gap to +1.90 points [−1.71 to +5.37]. Repeated forecasts on the same move are strongly related.

| Sample | Hits / cards | Weeks | Cards/wk | Hit % | Normal % | Edge, pp [95%] | Median σ | Mean σ [95%] | Avg + / − σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Main · All markets · full | 5359 / 8800 | 1832 | 1.761 | 60.90 | 51.38 | +9.52 [+7.31 to +11.72] | 0.350 | 0.373 [+0.259 to +0.492] | 1.38 / -1.22 | -16.94 |
| Main · Tradable · full | 3145 / 5588 | 1675 | 1.118 | 56.28 | 51.04 | +5.24 [+3.19 to +7.40] | 0.164 | 0.233 [+0.161 to +0.307] | 1.14 / -0.97 | -11.76 |
| Main · All markets · 2010+ | 2380 / 3640 | 582 | 4.104 | 65.38 | 52.31 | +13.07 [+9.35 to +16.85] | 0.544 | 0.470 [+0.241 to +0.695] | 1.52 / -1.52 | -16.94 |
| Main · Tradable · 2010+ | 777 / 1437 | 496 | 1.620 | 54.07 | 52.17 | +1.90 [-1.71 to +5.37] | 0.097 | 0.030 [-0.076 to +0.128] | 0.88 / -0.98 | -9.79 |
| Thin · All markets · full | 5690 / 10044 | 2003 | 1.967 | 56.65 | 50.36 | +6.29 [+4.54 to +7.97] | 0.188 | 0.262 [+0.179 to +0.357] | 1.26 / -1.09 | -17.02 |
| Thin · Tradable · full | 5096 / 9197 | 1942 | 1.801 | 55.41 | 50.23 | +5.18 [+3.39 to +6.91] | 0.153 | 0.229 [+0.138 to +0.332] | 1.23 / -1.07 | -17.02 |
| Thin · All markets · 2010+ | 848 / 1408 | 334 | 1.587 | 60.23 | 51.76 | +8.47 [+4.02 to +12.76] | 0.306 | 0.265 [+0.050 to +0.462] | 1.20 / -1.18 | -11.12 |
| Thin · Tradable · 2010+ | 536 / 1003 | 296 | 1.131 | 53.44 | 51.46 | +1.98 [-2.62 to +6.56] | 0.114 | 0.000 [-0.236 to +0.220] | 0.97 / -1.16 | -11.12 |

## Three comparisons

### Shift the outcomes in calendar blocks

Each of 200 trials rotates the four 13-week blocks in each successive 52-week span by 1, 2 or 3 blocks, chosen independently per span. The calendar starts on Monday 1 January 1900. Every market and both horizons use the same draw, seeded by 20261227 plus the trial number from 0. Event dates and weekdays stay fixed. The future move travels with its scale, with completion on the receiving session clock. Both real and donor outcomes must exist. Holidays and unavailable donors can reduce counts. No forward fills. The scanner refits from the shifted prior outcomes at every close, including normal, both halves, sizes and episode boundaries.

| First cards | Actual n | Shifted n [95%] | Shifted hit % [95%] | Shifted edge in pp [95%] | Trials ≥ actual n / hit / edge |
| --- | ---: | ---: | ---: | ---: | ---: |
| Main · all | 4773 | 789.8 [489 to 1101] | 52.56 [48.59 to 55.94] | +0.04 [-3.81 to +3.25] | 0 / 0 / 0 |
| Main · tradable 2010+ | 802 | 275.5 [145 to 425] | 53.20 [45.92 to 60.22] | +0.34 [-6.55 to +6.58] | 0 / 43 / 40 |
| Thin · all | 4283 | 2702.2 [2383 to 3059] | 51.77 [49.61 to 53.94] | +0.48 [-1.68 to +2.53] | 0 / 0 / 0 |
| Thin · tradable 2010+ | 350 | 315.1 [210 to 432] | 51.33 [44.30 to 58.45] | -0.24 [-7.44 to +5.85] | 61 / 19 / 17 |

Shifted columns give the average across trials and the 2.5th to 97.5th percentiles of trials. The final column counts how many trials matched or exceeded each observed measure separately. More cards emerged than the shifted comparison would suggest. **40 of 200** trials reached the recent tradable advantage over normal. These rotations preserve contemporaneous links while breaking the link to the event. They can also break persistence and are a diagnostic, with different numbers of valid donor days.

### Stop at the one-way split

On tradable markets from 2010, applying only items 1–3 gave 487/874 (55.72%) and +0.069σ. The full filters cut the count to 802 with 55.74% and +0.072σ. Each comparison has its own first-day runs. For the small list, items 1–3 retain the 10–29 range and 70% split.

<details>
<summary>Both lists by universe and period</summary>

| Group | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Main · items 1–3 · All markets · full | 3191/5195 | 1816 | 1.040 | 61.4 | 51.4 | +10.0 [+8.0, +12.0] | 0.34 | 0.34 | 1.31/-1.23 | -16.94 |
| Main · items 1–3 · Tradable · full | 2087/3584 | 1647 | 0.717 | 58.2 | 51.2 | +7.0 [+4.9, +9.1] | 0.20 | 0.27 | 1.17/-1.02 | -12.32 |
| Main · items 1–3 · All markets · 2010+ | 1217/1904 | 557 | 2.147 | 63.9 | 52.5 | +11.4 [+7.4, +15.1] | 0.47 | 0.33 | 1.39/-1.56 | -16.94 |
| Main · items 1–3 · Tradable · 2010+ | 487/874 | 462 | 0.985 | 55.7 | 52.7 | +3.0 [-0.7, +6.9] | 0.12 | 0.07 | 0.93/-1.03 | -9.79 |
| Main · usual · All markets · full | 2904/4773 | 1716 | 0.955 | 60.8 | 51.6 | +9.2 [+7.2, +11.2] | 0.32 | 0.34 | 1.33/-1.23 | -16.94 |
| Main · usual · Tradable · full | 1822/3196 | 1542 | 0.640 | 57.0 | 51.5 | +5.6 [+3.5, +7.7] | 0.17 | 0.26 | 1.17/-0.98 | -11.76 |
| Main · usual · All markets · 2010+ | 1163/1818 | 545 | 2.050 | 64.0 | 52.6 | +11.4 [+7.6, +15.3] | 0.47 | 0.33 | 1.40/-1.59 | -16.94 |
| Main · usual · Tradable · 2010+ | 444/802 | 446 | 0.904 | 55.4 | 52.7 | +2.6 [-1.1, +6.4] | 0.12 | 0.07 | 0.93/-1.01 | -9.79 |
| Thin · items 1–3 · All markets · full | 2653/4657 | 1863 | 0.912 | 57.0 | 50.9 | +6.0 [+4.3, +7.8] | 0.19 | 0.22 | 1.18/-1.12 | -27.55 |
| Thin · items 1–3 · Tradable · full | 2374/4248 | 1800 | 0.832 | 55.9 | 50.9 | +5.0 [+3.2, +6.8] | 0.16 | 0.18 | 1.15/-1.11 | -27.55 |
| Thin · items 1–3 · All markets · 2010+ | 348/567 | 287 | 0.639 | 61.4 | 51.9 | +9.5 [+4.8, +14.3] | 0.29 | 0.23 | 1.07/-1.12 | -11.12 |
| Thin · items 1–3 · Tradable · 2010+ | 227/400 | 248 | 0.451 | 56.8 | 51.9 | +4.8 [-0.4, +10.1] | 0.17 | 0.01 | 0.81/-1.05 | -11.12 |
| Thin · usual · All markets · full | 2362/4283 | 1793 | 0.839 | 55.1 | 51.9 | +3.2 [+1.4, +5.0] | 0.14 | 0.14 | 1.16/-1.18 | -17.27 |
| Thin · usual · Tradable · full | 2096/3878 | 1726 | 0.759 | 54.0 | 51.9 | +2.2 [+0.4, +4.0] | 0.12 | 0.10 | 1.13/-1.17 | -17.27 |
| Thin · usual · All markets · 2010+ | 317/516 | 270 | 0.582 | 61.4 | 52.6 | +8.9 [+3.5, +14.1] | 0.32 | 0.22 | 1.11/-1.20 | -11.12 |
| Thin · usual · Tradable · 2010+ | 200/350 | 230 | 0.395 | 57.1 | 52.1 | +5.0 [-0.8, +11.1] | 0.19 | 0.01 | 0.84/-1.12 | -11.12 |

</details>

### Use the market’s own usual direction

On the exact same dates, take the more frequent direction using only the market and the matching number of sessions at that close. The last columns are the scanner minus that choice, resampling the pair together. Disagreements can end flat.

| Same dates | Cards | Agree | Only card won | Only usual won | Extra pp [95%] | Extra mean σ [95%] |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Main · All markets · full | 4773 | 4437 | 183 | 148 | +0.73 [-0.06 to +1.55] | +0.004 [-0.023 to +0.031] |
| Main · Tradable · full | 3196 | 2881 | 173 | 137 | +1.13 [0.00 to +2.26] | +0.003 [-0.038 to +0.042] |
| Main · All markets 2010+ | 1818 | 1754 | 32 | 30 | +0.11 [-0.78 to +1.03] | +0.005 [-0.019 to +0.030] |
| Main · Tradable 2010+ | 802 | 747 | 28 | 25 | +0.37 [-1.53 to +2.18] | +0.002 [-0.047 to +0.046] |
| Main · Currencies 2010+ | 127 | 84 | 20 | 23 | -2.36 [-13.22 to +8.80] | -0.132 [-0.385 to +0.108] |
| Main · Equities 2010+ | 532 | 532 | 0 | 0 | 0.00 [0.00 to 0.00] | 0.000 [0.000 to 0.000] |
| Main · Rates 2010+ | 22 | 10 | 8 | 2 | +27.27 [0.00 to +52.17] | +0.860 [+0.200 to +1.672] |
| Main · Commodities 2010+ | 121 | 121 | 0 | 0 | 0.00 [0.00 to 0.00] | 0.000 [0.000 to 0.000] |
| Thin · All markets · full | 4283 | 3410 | 467 | 380 | +2.03 [+0.51 to +3.62] | +0.101 [+0.031 to +0.178] |
| Thin · Tradable · full | 3878 | 3088 | 420 | 344 | +1.96 [+0.38 to +3.62] | +0.102 [+0.023 to +0.186] |
| Thin · All markets 2010+ | 516 | 458 | 29 | 29 | 0.00 [-2.98 to +3.05] | -0.001 [-0.073 to +0.068] |
| Thin · Tradable 2010+ | 350 | 336 | 5 | 9 | -1.14 [-3.45 to +1.16] | -0.032 [-0.086 to +0.013] |
| Thin · Currencies 2010+ | 46 | 43 | 0 | 3 | -6.52 [-14.89 to 0.00] | -0.141 [-0.352 to 0.000] |
| Thin · Equities 2010+ | 224 | 215 | 4 | 5 | -0.45 [-3.33 to +2.25] | -0.021 [-0.091 to +0.037] |
| Thin · Rates 2010+ | 23 | 23 | 0 | 0 | 0.00 [0.00 to 0.00] | 0.000 [0.000 to 0.000] |
| Thin · Commodities 2010+ | 57 | 55 | 1 | 1 | 0.00 [-5.17 to +5.27] | +0.002 [-0.028 to +0.038] |

The scanner and that simple direction agreed 747 times out of 802. There were 28 additional hits against 25 hits lost and two flat disagreements. This comparison preserves any value of **when** the date was selected. It tests whether the scanner added to the direction call.

## All 81 fixed settings

Every combination uses the same complete-case rule, with that cell’s minimum, share and floor. The first column gives floor in σ, minimum separate cases, required percentage and next sessions. Bold marks the two primary settings. Each dated split column shows **cards / excess hit rate in points**. The first two split columns cover all markets, the last two only tradable markets from 2010. A zero count has no estimated edge.

- The largest full-history gap, +20.9 points at 3σ / 50 / 75% / 5, came from 104 cards. Its gap was +4.9 before 2016 and +26.0 afterwards. It produced **zero** tradable cards from 2010.
- At 2σ / 30 / 75% / 5 the all-market gaps were +10.5 and +20.7, ahead of the primary +7.9 and +15.0. Only 60 recent tradable cards remained and their gap was −1.2.
- At 2σ / 30 / 75% / 2 the recent tradable result was 100/155, +11.40 points [+3.41 to +18.96]. It beat the 70% version over 2010–15 (+10.60 vs +5.26) and 2016 onward (+11.97 vs +7.40). Across **all** markets it trailed in both periods (+10.0 vs +10.2 before 2016 and +10.8 vs +12.3 afterwards).
- Of those 155 cards, 138 were equities and 89 came from NIFTY and XLK. Resampling the union of active weeks for both settings together, recalculating each edge with its own card count, puts the +4.88 point improvement at **−1.45 to +10.83**. The usual direction also won 100 of 155. This comparison is one of many. There is no clear reason to replace 2σ, 30 or 70%.

[The complete 81-row table, including both sets of date splits, is in PR #1164.](https://github.com/mayank201181/Claudemacrotrades/pull/1164) The reproduction code below regenerates every cell.

## How this goes onto Movers

### History and late settlements

- [The builder](../seasonality/moves.py) saves the edition and settlement inputs first. It then builds the ordinary ranks and sheets. [The scanner](../seasonality/moves_history.py) runs on the prepared histories of successful rows with the same clocks, exclusions, scale and documented roll handling. A current row must match the actual unrounded winning observation, calendar, unit and edition after display rounding. The history can extend further back than the contract used for today’s move.
- Each run scores the primary rule again on the histories available then. A latest-vintage reconstruction can change when the universe or data change. Controls and the 81-cell experiment are public research runs outside the daily job. The page reads only the edition’s own record.
- History’s existing Linux step forks a separate worker with a 240-second wall-clock budget. It hands only bytes back to the parent. The optional file is omitted on timeout, error or excessive size. The other files have already been written. Seasonality copies the artifact as before. No workflow changes are needed.
- The entire `moves_scan.json` must be smaller than 40,000 bytes. The top-level fields are `version` (1), `asof`, `built_at`, `main`, `thin`, `checked`, `looks`, `chance`, `coverage` and `record`. For a busy close, `cardFields` names the shared columns in both lists, leaving every row in place. No raw quote, daily history, provider note or underlying case list is sent.
- A checked move is a usable current market and length. It supplies two looks. For each look eligible for the thin list, 4,096 seeded draws of its case count sample the market’s completed outcomes and their own scales with replacement. Test both signs, flats, the rate and size gates. Sum the simulated pass probabilities across eligible looks. This estimates a count of raw thin rows before grouping, conditional on today’s opportunities. It differs from the 200 whole-panel calendar rotations.
- `coverage` holds the move count and thin expectation by market. [Late settlements](../seasonality/moves_late.py) retain only identical rows of the original edition, recalculate both totals and the expectation and refresh the build stamp. The record remains the last full History replay. It is refreshed on the next full build.
- `record.main` and `record.thin` are scored first cards. `allDays`, `tradable`, `since2010` and `tradable2010` carry each list separately. Base64-decode and gunzip `breakdownGzip` for labelled aggregate columns, with no daily observations. Its per-list tables cover next length, move length, group, year, continuation, recent tradable groups, the print check and top ten lists. Absent annual rows mean zero scored cards.

### Display and grouping

[Movers](../site/moves.js) loads [the panel](../site/moves-scan.js) above the table. Date, build time, row, move and σ must still match the edition. A missing, failed, invalid or stale supplement clears the panel. A valid empty scan reports “Nothing passed today” and the number of moves checked.

- Work separately within main and thin lists. A group needs the same market family, initial sign, forecast sign and next length. Move lengths can differ. Express dollar pairs as USD moves by reversing both signs when USD is the quote currency. DXY is dollar-positive. Other crosses stand alone.
- Families, when those IDs exist, are KOSPI and EWY, SPX with SPY/IVV/VOO, NDX with QQQ, DJI with DIA, and RTY with IWM. Other IDs stand alone. No new symbols are required in the edition.
- Cards sit under their kind of market: currencies, rates, commodities, equities, credit, volatility indices. Each heading prints how past cards of that kind and list did since 2010, counted from the next close (`record.nextClose`), against normal. Volatility indices have their own heading and never enter the tradable total.
- Rank by smallest one-sided binomial tail, then more cases, larger excess over normal, alphabetical ID, shorter move and shorter follow-through. On thin rows the tail only orders the display. The strongest card leads each group. Open “Also” to see the others. Show eight groups first, with “Show more” for the rest and the thin list folded separately.
- The total record is not shown on the page. A day without main cards folds into one line that opens the thin list. Tap opens the market and move length at Max in [Same way](../site/moves-history.js). That sheet counts overlapping continuations in individual bands. The card can call for a reversal and pools separate cases above its floor. The sheet explains the difference. Back returns to the originating card.

### Publication rehearsal

| Input | Moves / looks | Main / thin | File bytes | Record bytes | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| 72 public histories, 24 Dec 2026 | 170 / 340 | 0 / 0 | 18,318 | 17,757 | 11.64 |
| 350 rows from the same histories, 24 Dec 2026 | 800 / 1,600 | 0 / 0 | 20,464 | 18,129 | 23.41 |
| 350 rows from the same histories, 5 Aug 2024 | 1,735 / 3,470 | 72 / 5 | 32,798 | 17,791 | 25.73 |

These are scanner-only measurements on the development host. The 350-row tests cycle through the 72 inputs with distinct IDs. They test capacity. Only current rows can issue cards, which excludes earlier Fed cutoffs on 24 December. The busy close estimated 3.50 thin rows from chance alone. Sharing field names reduced its 44,107-byte plain representation without dropping a card. Actual production tapes and timings remain unobserved.

## Reproduce the public replay

Run from the project root with History’s Python requirements and pytest. Only the explicit public loader makes requests. It holds the observations in memory. Do not put downloads, individual rows or paths in the repository. The [source definitions and controls](../tests/test_moves_sources.py) pin the symbols, clocks, dates and seeds. The input digest for this run was `f6b6ebce0e85015d5bcc87418202f5582511a1b1af0b79240dec9bc011a00a42`. Adjusted closes and historical releases may be revised.

A second run of the example below downloaded the panel again. Yahoo’s four adjusted fund histories had small revisions, which changed the input digest to `001f4bb038058eedd288471037adb23a93d32eb1c1b8182b117c1885df5522f7`. All 16 list, universe, period and print-check combinations retained the same counts, hits and weeks. Their mean outcomes changed by less than 0.00000009σ. Counts and hits were unchanged in all 81 grid cells and their date splits. The average results of all four 200-shift comparisons matched to rounding.

```python
import hashlib
from collections import Counter
from tests import test_moves_sources as study
from seasonality import moves_history as m

data = study.public_closes()
digest = hashlib.sha256()
for sid in study.PUBLIC_MARKETS:
    for name in (sid + "_d", sid + "_c"):
        digest.update(name.encode() + b"\0" + data[name].tobytes())
print(digest.hexdigest())
tapes = dict(study.public_tapes(data))
end = max(str(t.days[-1]) for t in tapes.values())
rows, starts, unscored = study.replay(tapes)
print(starts, unscored)
record = m.scan_record(rows, starts, end)
for tier, start in starts.items():
    daily = [r for r in rows if r.tier == tier]
    first = [r for r in daily if r.first]
    modern = [r for r in first if r.group != "Vol" and r.date >= "2010-01-01"]
    for sample, cutoff in ((first, start), (daily, start), (modern, "2010-01-01")):
        print(tier, m.summary(sample, cutoff, end))
        for dimension, key, stats in m.breakdown(sample, cutoff, end):
            print(dimension, key, stats)
    for cut in (start, "2010-01-01"):
        for tradable in (False, True):
            for remove in (False, True):
                sample = [r for r in first if r.date >= cut and (not tradable or r.group != "Vol")
                          and (not remove or not r.undone)]
                print(tier, cut, tradable, remove, m.summary(sample, cut, end))
                print(sorted(Counter(r.sid for r in sample).items(), key=lambda x: (-x[1], x[0]))[:10])

simple = study.replay(tapes, rule=m.Rule(simple=True))[0]
usual = study.replay(tapes, favorite=True)[0]
sensitivity = list(study.omit_past_givebacks(tapes))
for settings, scores in study.fixed_grid(tapes):
    print(settings, scores)
for label, trials in study.shift_control(tapes, trials=200).items():
    import numpy as np
    print(label, np.mean(trials, axis=0), np.percentile(trials, [2.5, 97.5], axis=0))
```

Apply the same first-day and period selections to `simple`, `usual` and `sensitivity`. For the paired comparison, keep the scanner’s hit indicator, replace the baseline by the usual direction’s realised hit (zero or one) and subtract its signed σ from the scanner’s before calling `summary`. For the 75% versus 70% comparison, sample the sorted union of active weeks, with the same draw in both settings, using seed 20261227. Compute each advantage on its own cards before subtracting.

## Results by horizon, group and direction

Each block partitions its sample four ways. “Move” is the length of the event, “Next” the length of the forecast. Use each partition separately.

Columns give hits over scored cards, active weeks, cards per calendar week, hit rate, average normal rate, their difference with its 95% interval, then the signed median, mean, average positive and negative move and worst outcome.

<details>
<summary>Main · first cards, all markets</summary>

| Group | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Next 2d | 1347/2176 | 1211 | 0.436 | 61.9 | 51.2 | +10.7 [+8.1, +13.0] | 0.32 | 0.27 | 1.20/-1.27 | -13.74 |
| Next 5d | 1592/2597 | 1256 | 0.520 | 61.3 | 51.6 | +9.7 [+6.9, +12.5] | 0.35 | 0.40 | 1.41/-1.23 | -16.94 |
| Move 1d | 598/1026 | 731 | 0.205 | 58.3 | 51.3 | +6.9 [+4.0, +10.3] | 0.20 | 0.24 | 1.21/-1.14 | -13.74 |
| Move 2d | 818/1320 | 856 | 0.264 | 62.0 | 51.2 | +10.8 [+7.9, +13.6] | 0.34 | 0.34 | 1.27/-1.19 | -13.74 |
| Move 5d | 903/1436 | 746 | 0.287 | 62.9 | 51.7 | +11.2 [+8.1, +14.2] | 0.35 | 0.37 | 1.36/-1.32 | -16.94 |
| Move 10d | 521/826 | 451 | 0.165 | 63.1 | 51.2 | +11.8 [+7.6, +16.1] | 0.49 | 0.39 | 1.39/-1.35 | -16.94 |
| Move 20d | 99/165 | 111 | 0.033 | 60.0 | 51.9 | +8.1 [-0.8, +16.8] | 0.41 | 0.41 | 1.48/-1.21 | -13.46 |
| Commodities | 81/150 | 124 | 0.030 | 54.0 | 54.3 | -0.3 [-8.5, +8.5] | 0.11 | -0.01 | 0.92/-1.11 | -3.99 |
| Equities | 651/1112 | 732 | 0.223 | 58.5 | 54.6 | +3.9 [+0.5, +7.3] | 0.18 | 0.17 | 0.89/-0.87 | -7.32 |
| Currencies | 701/1215 | 668 | 0.243 | 57.7 | 48.7 | +9.0 [+5.6, +12.3] | 0.18 | 0.32 | 1.40/-1.18 | -11.76 |
| Rates | 425/719 | 374 | 0.144 | 59.1 | 49.4 | +9.7 [+4.2, +15.1] | 0.24 | 0.36 | 1.20/-0.91 | -6.59 |
| Volatility indices | 1081/1577 | 444 | 0.316 | 68.5 | 51.9 | +16.7 [+12.4, +20.9] | 0.83 | 0.50 | 1.59/-1.87 | -16.94 |
| Continuation | 1182/2040 | 1146 | 0.408 | 57.9 | 52.0 | +5.9 [+3.1, +8.7] | 0.16 | 0.22 | 1.00/-0.89 | -7.30 |
| Reversal | 1757/2733 | 944 | 0.547 | 64.3 | 51.0 | +13.3 [+10.4, +16.3] | 0.54 | 0.43 | 1.52/-1.56 | -16.94 |

</details>

<details>
<summary>Thin · first cards, all markets</summary>

| Group | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Next 2d | 1030/1840 | 1192 | 0.360 | 56.0 | 50.7 | +5.3 [+2.8, +7.7] | 0.15 | 0.19 | 1.13/-1.07 | -13.29 |
| Next 5d | 1419/2443 | 1399 | 0.478 | 58.1 | 50.6 | +7.5 [+5.2, +9.7] | 0.24 | 0.27 | 1.26/-1.16 | -13.48 |
| Move 1d | 422/748 | 501 | 0.146 | 56.4 | 51.4 | +5.0 [+1.1, +8.9] | 0.22 | 0.25 | 1.27/-1.20 | -12.13 |
| Move 2d | 454/804 | 547 | 0.157 | 56.5 | 50.4 | +6.1 [+2.5, +9.9] | 0.17 | 0.30 | 1.31/-1.08 | -13.29 |
| Move 5d | 621/1053 | 684 | 0.206 | 59.0 | 50.1 | +8.9 [+5.6, +12.1] | 0.26 | 0.19 | 1.12/-1.19 | -13.48 |
| Move 10d | 536/954 | 642 | 0.187 | 56.2 | 50.7 | +5.5 [+1.9, +9.2] | 0.16 | 0.25 | 1.24/-1.08 | -8.88 |
| Move 20d | 416/724 | 474 | 0.142 | 57.5 | 50.9 | +6.5 [+2.3, +10.5] | 0.19 | 0.22 | 1.11/-1.02 | -11.12 |
| Commodities | 169/324 | 204 | 0.063 | 52.2 | 51.1 | +1.1 [-5.2, +7.1] | 0.11 | -0.01 | 0.88/-1.02 | -13.29 |
| Equities | 770/1310 | 744 | 0.257 | 58.8 | 54.8 | +4.0 [+0.8, +7.0] | 0.20 | 0.09 | 0.89/-1.04 | -13.12 |
| Currencies | 862/1592 | 884 | 0.312 | 54.1 | 48.0 | +6.1 [+3.2, +9.2] | 0.13 | 0.25 | 1.45/-1.26 | -13.48 |
| Rates | 371/652 | 388 | 0.128 | 56.9 | 48.1 | +8.8 [+3.9, +13.4] | 0.21 | 0.39 | 1.27/-0.89 | -11.12 |
| Volatility indices | 277/405 | 209 | 0.079 | 68.4 | 51.3 | +17.1 [+11.4, +22.7] | 0.63 | 0.59 | 1.43/-1.24 | -9.74 |
| Continuation | 1403/2426 | 1233 | 0.475 | 57.8 | 50.7 | +7.1 [+4.8, +9.5] | 0.23 | 0.28 | 1.15/-0.97 | -12.13 |
| Reversal | 1046/1857 | 996 | 0.364 | 56.3 | 50.6 | +5.7 [+2.8, +8.4] | 0.18 | 0.18 | 1.27/-1.31 | -13.48 |

</details>

<details>
<summary>Main · first cards, tradable since 2010</summary>

| Group | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Next 2d | 241/413 | 280 | 0.466 | 58.4 | 51.8 | +6.5 [+1.2, +11.4] | 0.16 | 0.15 | 0.91/-0.94 | -9.79 |
| Next 5d | 206/389 | 278 | 0.439 | 53.0 | 53.5 | -0.5 [-6.1, +4.8] | 0.06 | -0.01 | 0.95/-1.09 | -7.32 |
| Move 1d | 117/208 | 177 | 0.234 | 56.3 | 53.2 | +3.0 [-3.7, +9.9] | 0.12 | 0.08 | 0.88/-0.95 | -4.62 |
| Move 2d | 99/175 | 147 | 0.197 | 56.6 | 53.2 | +3.4 [-4.2, +11.2] | 0.14 | 0.10 | 1.02/-1.11 | -4.06 |
| Move 5d | 147/270 | 185 | 0.304 | 54.4 | 53.0 | +1.5 [-5.3, +7.5] | 0.10 | -0.02 | 0.82/-1.05 | -9.79 |
| Move 10d | 55/93 | 79 | 0.105 | 59.1 | 50.7 | +8.4 [-2.0, +18.7] | 0.27 | 0.32 | 1.21/-0.98 | -4.61 |
| Move 20d | 29/56 | 48 | 0.063 | 51.8 | 50.4 | +1.4 [-12.2, +15.1] | 0.10 | 0.02 | 0.84/-0.86 | -3.09 |
| Commodities | 59/121 | 97 | 0.136 | 48.8 | 54.2 | -5.5 [-15.5, +4.6] | -0.01 | -0.09 | 1.01/-1.14 | -3.99 |
| Equities | 317/532 | 326 | 0.600 | 59.6 | 53.9 | +5.7 [+0.8, +10.4] | 0.17 | 0.16 | 0.88/-0.90 | -7.32 |
| Currencies | 59/127 | 108 | 0.143 | 46.5 | 47.9 | -1.4 [-10.2, +7.9] | -0.11 | -0.21 | 0.88/-1.16 | -9.79 |
| Rates | 12/22 | 21 | 0.025 | 54.5 | 41.6 | +12.9 [-8.1, +32.6] | 0.16 | 0.46 | 2.05/-1.86 | -4.06 |
| Continuation | 315/557 | 334 | 0.628 | 56.6 | 53.2 | +3.3 [-1.6, +8.2] | 0.11 | 0.09 | 0.81/-0.85 | -3.72 |
| Reversal | 132/245 | 172 | 0.276 | 53.9 | 51.3 | +2.6 [-4.7, +9.6] | 0.17 | 0.03 | 1.21/-1.37 | -9.79 |

</details>

<details>
<summary>Thin · first cards, tradable since 2010</summary>

| Group | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Next 2d | 87/151 | 121 | 0.170 | 57.6 | 52.0 | +5.6 [-2.7, +14.3] | 0.15 | 0.05 | 0.72/-0.88 | -4.83 |
| Next 5d | 109/199 | 158 | 0.224 | 54.8 | 51.9 | +2.9 [-3.7, +9.9] | 0.17 | -0.08 | 0.92/-1.31 | -11.12 |
| Move 1d | 2/7 | 6 | 0.008 | 28.6 | 47.0 | -18.4 [-49.0, +22.5] | -0.96 | -0.69 | 1.01/-1.37 | -1.95 |
| Move 2d | 17/23 | 22 | 0.026 | 73.9 | 51.1 | +22.9 [+5.6, +39.9] | 0.23 | 0.32 | 0.59/-0.45 | -0.76 |
| Move 5d | 55/101 | 70 | 0.114 | 54.5 | 52.8 | +1.6 [-8.6, +12.3] | 0.16 | 0.04 | 0.65/-0.71 | -4.83 |
| Move 10d | 33/62 | 52 | 0.070 | 53.2 | 53.7 | -0.5 [-12.5, +12.3] | 0.14 | -0.11 | 0.87/-1.26 | -3.90 |
| Move 20d | 89/157 | 120 | 0.177 | 56.7 | 51.0 | +5.7 [-2.5, +13.8] | 0.17 | -0.05 | 0.98/-1.40 | -11.12 |
| Commodities | 26/57 | 41 | 0.064 | 45.6 | 53.7 | -8.1 [-20.9, +7.0] | -0.10 | -0.02 | 0.63/-0.62 | -1.56 |
| Equities | 137/224 | 155 | 0.253 | 61.2 | 53.3 | +7.9 [+0.7, +14.9] | 0.24 | 0.11 | 0.85/-1.06 | -7.07 |
| Currencies | 21/46 | 39 | 0.052 | 45.7 | 46.7 | -1.0 [-15.9, +14.4] | -0.36 | -0.39 | 0.82/-1.40 | -6.16 |
| Rates | 12/23 | 20 | 0.026 | 52.2 | 44.9 | +7.2 [-11.9, +26.8] | 0.16 | -0.55 | 1.16/-2.40 | -11.12 |
| Continuation | 90/159 | 119 | 0.179 | 56.6 | 51.8 | +4.8 [-3.5, +13.5] | 0.13 | -0.05 | 0.54/-0.81 | -4.83 |
| Reversal | 106/191 | 127 | 0.215 | 55.5 | 52.1 | +3.4 [-4.5, +11.7] | 0.26 | 0.00 | 1.08/-1.39 | -11.12 |

</details>

<details>
<summary>Main · all card days, all markets</summary>

| Group | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Next 2d | 2049/3434 | 1286 | 0.687 | 59.7 | 51.0 | +8.7 [+6.4, +10.9] | 0.28 | 0.22 | 1.18/-1.22 | -13.74 |
| Next 5d | 3310/5366 | 1385 | 1.074 | 61.7 | 51.6 | +10.1 [+7.1, +13.1] | 0.41 | 0.47 | 1.50/-1.23 | -16.94 |
| Move 1d | 638/1089 | 742 | 0.218 | 58.6 | 51.3 | +7.2 [+4.0, +10.4] | 0.22 | 0.27 | 1.23/-1.13 | -13.74 |
| Move 2d | 1099/1807 | 912 | 0.362 | 60.8 | 51.1 | +9.7 [+6.9, +12.3] | 0.32 | 0.32 | 1.28/-1.18 | -13.74 |
| Move 5d | 1845/2966 | 842 | 0.594 | 62.2 | 51.6 | +10.6 [+7.5, +13.4] | 0.38 | 0.43 | 1.44/-1.25 | -16.94 |
| Move 10d | 1449/2403 | 554 | 0.481 | 60.3 | 51.2 | +9.1 [+5.3, +12.8] | 0.41 | 0.39 | 1.46/-1.29 | -16.94 |
| Move 20d | 328/535 | 155 | 0.107 | 61.3 | 51.6 | +9.7 [+3.2, +15.8] | 0.37 | 0.35 | 1.27/-1.12 | -13.46 |
| Commodities | 100/190 | 131 | 0.038 | 52.6 | 54.3 | -1.7 [-9.9, +6.5] | 0.04 | -0.02 | 0.91/-1.05 | -3.99 |
| Equities | 998/1726 | 795 | 0.345 | 57.8 | 54.7 | +3.1 [+0.1, +6.1] | 0.17 | 0.12 | 0.86/-0.91 | -7.32 |
| Currencies | 1121/2070 | 759 | 0.414 | 54.2 | 48.6 | +5.5 [+2.5, +8.7] | 0.12 | 0.25 | 1.35/-1.07 | -11.76 |
| Rates | 926/1602 | 430 | 0.321 | 57.8 | 49.8 | +8.0 [+2.2, +13.5] | 0.23 | 0.36 | 1.21/-0.87 | -6.71 |
| Volatility indices | 2214/3212 | 480 | 0.643 | 68.9 | 52.0 | +17.0 [+12.5, +21.0] | 0.89 | 0.62 | 1.72/-1.83 | -16.94 |
| Continuation | 2173/3833 | 1274 | 0.767 | 56.7 | 51.5 | +5.2 [+2.3, +7.9] | 0.16 | 0.24 | 1.06/-0.87 | -7.30 |
| Reversal | 3186/4967 | 1002 | 0.994 | 64.1 | 51.3 | +12.9 [+9.6, +16.2] | 0.58 | 0.47 | 1.60/-1.55 | -16.94 |

</details>

<details>
<summary>Thin · all card days, all markets</summary>

| Group | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Next 2d | 2180/3967 | 1358 | 0.777 | 55.0 | 50.1 | +4.9 [+3.0, +6.9] | 0.13 | 0.15 | 1.04/-0.98 | -15.94 |
| Next 5d | 3510/6077 | 1649 | 1.190 | 57.8 | 50.6 | +7.2 [+5.1, +9.2] | 0.24 | 0.33 | 1.39/-1.15 | -17.02 |
| Move 1d | 494/852 | 517 | 0.167 | 58.0 | 51.3 | +6.7 [+2.9, +10.7] | 0.27 | 0.28 | 1.28/-1.26 | -15.94 |
| Move 2d | 650/1157 | 589 | 0.227 | 56.2 | 49.9 | +6.3 [+2.5, +9.8] | 0.16 | 0.33 | 1.42/-1.17 | -17.02 |
| Move 5d | 1310/2249 | 792 | 0.440 | 58.2 | 49.5 | +8.8 [+5.9, +11.7] | 0.24 | 0.32 | 1.38/-1.19 | -13.48 |
| Move 10d | 1598/2883 | 812 | 0.565 | 55.4 | 50.5 | +5.0 [+1.9, +8.2] | 0.17 | 0.22 | 1.22/-1.05 | -11.53 |
| Move 20d | 1638/2903 | 713 | 0.568 | 56.4 | 50.9 | +5.5 [+2.9, +8.3] | 0.16 | 0.23 | 1.12/-0.97 | -11.12 |
| Commodities | 280/524 | 230 | 0.103 | 53.4 | 51.5 | +2.0 [-3.6, +7.6] | 0.11 | 0.01 | 0.85/-0.96 | -13.29 |
| Equities | 1571/2817 | 858 | 0.552 | 55.8 | 54.8 | +1.0 [-1.7, +3.6] | 0.15 | 0.05 | 0.91/-1.04 | -13.12 |
| Currencies | 2218/4075 | 1065 | 0.798 | 54.4 | 47.6 | +6.8 [+3.9, +9.5] | 0.13 | 0.32 | 1.49/-1.14 | -17.02 |
| Rates | 1027/1781 | 483 | 0.349 | 57.7 | 48.6 | +9.1 [+4.6, +13.6] | 0.23 | 0.37 | 1.27/-0.96 | -11.12 |
| Volatility indices | 594/847 | 247 | 0.166 | 70.1 | 51.8 | +18.3 [+13.1, +23.2] | 0.71 | 0.62 | 1.48/-1.39 | -9.74 |
| Continuation | 3524/6098 | 1456 | 1.194 | 57.8 | 50.0 | +7.8 [+5.5, +10.0] | 0.21 | 0.36 | 1.27/-0.92 | -12.13 |
| Reversal | 2166/3946 | 1125 | 0.773 | 54.9 | 50.9 | +4.0 [+1.5, +6.6] | 0.16 | 0.11 | 1.23/-1.33 | -17.02 |

</details>

## Results by calendar year

Years follow the issue date, including when a forecast finishes in January. Rates and size statistics are absent for a zero-card year. Each interval is the 95% range for the hit rate minus normal, in points, resampling weeks within the year.

<details>
<summary>Main · first cards in all markets</summary>

Zero scored cards and zero per week in 1931–1933, 1936, 1938–1949, 1951–1958, 1963–1966.

| Year | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1934 | 0/2 | 2 | 0.04 | 0.0 | 51.9 | -51.9 [-51.9, -51.8] | -0.38 | -0.38 | —/-0.38 | -0.64 |
| 1935 | 0/1 | 1 | 0.02 | 0.0 | 52.7 | -52.7 | -2.90 | -2.90 | —/-2.90 | -2.90 |
| 1937 | 2/2 | 2 | 0.04 | 100.0 | 51.7 | +48.3 [+48.2, +48.4] | 2.01 | 2.01 | 2.01/— | 1.37 |
| 1950 | 0/2 | 2 | 0.04 | 0.0 | 51.9 | -51.9 [-51.9, -51.9] | -0.01 | -0.01 | —/-0.03 | -0.03 |
| 1959 | 1/1 | 1 | 0.02 | 100.0 | 53.1 | +46.9 | 0.97 | 0.97 | 0.97/— | 0.97 |
| 1960 | 0/1 | 1 | 0.02 | 0.0 | 53.1 | -53.1 | -0.02 | -0.02 | —/-0.02 | -0.02 |
| 1961 | 1/1 | 1 | 0.02 | 100.0 | 53.2 | +46.8 | 1.50 | 1.50 | 1.50/— | 1.50 |
| 1962 | 0/1 | 1 | 0.02 | 0.0 | 53.1 | -53.1 | -0.92 | -0.92 | —/-0.92 | -0.92 |
| 1967 | 1/2 | 2 | 0.04 | 50.0 | 51.6 | -1.6 [-49.6, +46.4] | -0.64 | -0.64 | 0.12/-1.41 | -1.41 |
| 1968 | 8/13 | 10 | 0.25 | 61.5 | 47.1 | +14.4 [-8.6, +37.7] | 0.36 | 0.30 | 0.99/-1.02 | -2.57 |
| 1969 | 15/27 | 20 | 0.51 | 55.6 | 50.7 | +4.8 [-19.4, +27.4] | 0.19 | 0.40 | 1.64/-1.16 | -3.56 |
| 1970 | 5/9 | 8 | 0.17 | 55.6 | 51.1 | +4.4 [-37.8, +37.3] | 0.86 | 0.34 | 1.12/-0.64 | -1.45 |
| 1971 | 11/16 | 13 | 0.30 | 68.8 | 51.0 | +17.7 [-9.0, +42.4] | 0.75 | 0.77 | 1.38/-0.58 | -1.80 |
| 1972 | 29/33 | 19 | 0.62 | 87.9 | 52.7 | +35.2 [+20.4, +45.0] | 1.06 | 1.23 | 1.44/-0.39 | -0.58 |
| 1973 | 42/59 | 29 | 1.11 | 71.2 | 51.1 | +20.1 [+1.5, +34.3] | 0.83 | 0.74 | 1.40/-0.88 | -2.62 |
| 1974 | 18/27 | 13 | 0.51 | 66.7 | 51.0 | +15.7 [-12.8, +33.8] | 0.32 | 0.45 | 1.04/-0.72 | -1.94 |
| 1975 | 26/35 | 18 | 0.66 | 74.3 | 49.2 | +25.1 [-0.4, +41.4] | 0.52 | 0.43 | 0.91/-1.05 | -3.63 |
| 1976 | 28/53 | 29 | 1.00 | 52.8 | 48.1 | +4.7 [-12.3, +21.1] | 0.14 | 0.17 | 1.05/-0.94 | -4.51 |
| 1977 | 61/94 | 36 | 1.77 | 64.9 | 48.3 | +16.6 [+5.2, +27.9] | 0.30 | 0.14 | 1.03/-1.59 | -10.58 |
| 1978 | 67/109 | 35 | 2.06 | 61.5 | 49.0 | +12.4 [-1.6, +26.7] | 0.19 | 0.46 | 1.37/-1.01 | -3.75 |
| 1979 | 53/86 | 29 | 1.62 | 61.6 | 48.9 | +12.8 [-4.5, +26.5] | 0.32 | 1.10 | 2.24/-0.78 | -2.48 |
| 1980 | 47/71 | 28 | 1.34 | 66.2 | 48.9 | +17.3 [+1.0, +30.7] | 0.67 | 0.79 | 1.61/-0.87 | -3.72 |
| 1981 | 17/36 | 14 | 0.68 | 47.2 | 51.0 | -3.8 [-24.3, +28.2] | -0.31 | 0.05 | 1.09/-0.89 | -2.62 |
| 1982 | 50/67 | 19 | 1.26 | 74.6 | 50.6 | +24.0 [+5.7, +37.7] | 0.91 | 1.00 | 1.64/-0.88 | -1.97 |
| 1983 | 48/62 | 22 | 1.17 | 77.4 | 50.2 | +27.2 [+12.3, +40.0] | 0.69 | 0.64 | 1.33/-2.21 | -5.81 |
| 1984 | 54/73 | 25 | 1.35 | 74.0 | 50.3 | +23.7 [+12.3, +32.3] | 0.53 | 0.81 | 1.43/-1.00 | -4.72 |
| 1985 | 45/93 | 30 | 1.75 | 48.4 | 50.8 | -2.4 [-18.4, +14.2] | -0.08 | -0.18 | 0.85/-1.09 | -4.77 |
| 1986 | 28/48 | 18 | 0.91 | 58.3 | 50.4 | +7.9 [-13.0, +27.0] | 0.22 | 0.05 | 0.90/-1.13 | -4.38 |
| 1987 | 61/114 | 33 | 2.15 | 53.5 | 50.5 | +3.0 [-7.9, +14.5] | 0.10 | 0.08 | 1.14/-1.13 | -6.59 |
| 1988 | 25/39 | 23 | 0.74 | 64.1 | 50.6 | +13.5 [-6.2, +31.3] | 0.34 | 1.06 | 2.04/-0.70 | -2.12 |
| 1989 | 37/68 | 26 | 1.28 | 54.4 | 48.3 | +6.1 [-9.0, +22.4] | 0.10 | 0.03 | 1.07/-1.29 | -7.30 |
| 1990 | 32/74 | 28 | 1.40 | 43.2 | 50.0 | -6.8 [-21.7, +7.5] | -0.13 | -0.16 | 0.94/-1.05 | -4.19 |
| 1991 | 28/55 | 29 | 1.04 | 50.9 | 49.1 | +1.8 [-12.6, +14.4] | 0.00 | 0.32 | 1.54/-1.08 | -3.32 |
| 1992 | 44/89 | 39 | 1.68 | 49.4 | 51.1 | -1.6 [-13.8, +11.5] | 0.00 | 0.18 | 1.13/-0.80 | -7.74 |
| 1993 | 77/122 | 44 | 2.30 | 63.1 | 52.6 | +10.5 [-0.9, +22.5] | 0.21 | 0.22 | 0.96/-1.10 | -7.51 |
| 1994 | 64/114 | 42 | 2.15 | 56.1 | 51.5 | +4.7 [-4.4, +12.5] | 0.23 | 0.39 | 1.39/-0.95 | -11.76 |
| 1995 | 75/121 | 39 | 2.28 | 62.0 | 51.5 | +10.5 [-2.1, +22.3] | 0.49 | 0.72 | 1.54/-0.65 | -1.97 |
| 1996 | 78/118 | 39 | 2.23 | 66.1 | 51.3 | +14.8 [+2.6, +26.6] | 0.57 | 0.50 | 1.13/-0.72 | -2.01 |
| 1997 | 46/96 | 36 | 1.81 | 47.9 | 51.6 | -3.6 [-14.3, +7.5] | 0.00 | 0.32 | 2.02/-1.29 | -10.27 |
| 1998 | 46/81 | 28 | 1.53 | 56.8 | 50.4 | +6.3 [-8.2, +22.4] | 0.23 | 0.25 | 1.25/-1.09 | -3.08 |
| 1999 | 44/65 | 29 | 1.23 | 67.7 | 51.0 | +16.7 [+4.1, +29.9] | 0.27 | 0.21 | 0.73/-0.90 | -2.60 |
| 2000 | 64/107 | 38 | 2.02 | 59.8 | 52.1 | +7.7 [-4.3, +18.8] | 0.50 | 0.47 | 1.37/-0.90 | -2.95 |
| 2001 | 36/63 | 30 | 1.19 | 57.1 | 51.3 | +5.8 [-9.7, +21.7] | 0.15 | -0.15 | 0.97/-1.71 | -4.93 |
| 2002 | 44/78 | 29 | 1.47 | 56.4 | 52.4 | +4.1 [-10.6, +20.8] | 0.22 | 0.02 | 0.85/-1.06 | -2.79 |
| 2003 | 31/56 | 24 | 1.06 | 55.4 | 51.6 | +3.7 [-8.4, +17.0] | 0.33 | 0.21 | 1.22/-1.04 | -2.42 |
| 2004 | 34/64 | 27 | 1.21 | 53.1 | 51.5 | +1.6 [-11.4, +13.7] | 0.04 | -0.04 | 0.82/-1.01 | -5.48 |
| 2005 | 32/52 | 27 | 0.98 | 61.5 | 51.0 | +10.5 [-5.4, +24.9] | 0.27 | 0.00 | 0.79/-1.27 | -4.58 |
| 2006 | 48/79 | 34 | 1.49 | 60.8 | 50.8 | +10.0 [-3.1, +23.5] | 0.27 | 0.18 | 1.14/-1.32 | -3.92 |
| 2007 | 65/109 | 34 | 2.06 | 59.6 | 51.8 | +7.8 [-6.9, +22.3] | 0.24 | 0.29 | 1.10/-0.94 | -3.52 |
| 2008 | 59/108 | 35 | 2.04 | 54.6 | 51.6 | +3.0 [-8.4, +15.6] | 0.06 | 0.02 | 1.30/-1.53 | -5.53 |
| 2009 | 47/59 | 30 | 1.11 | 79.7 | 52.1 | +27.6 [+17.6, +36.1] | 0.70 | 0.67 | 1.04/-0.78 | -1.92 |
| 2010 | 52/96 | 32 | 1.81 | 54.2 | 52.5 | +1.6 [-9.1, +11.8] | 0.13 | -0.01 | 1.25/-1.50 | -9.93 |
| 2011 | 63/111 | 36 | 2.09 | 56.8 | 52.7 | +4.1 [-9.4, +18.2] | 0.31 | -0.07 | 1.12/-1.62 | -7.43 |
| 2012 | 45/76 | 33 | 1.41 | 59.2 | 51.3 | +7.9 [-6.1, +20.6] | 0.68 | 0.57 | 1.70/-1.14 | -3.55 |
| 2013 | 79/112 | 37 | 2.11 | 70.5 | 51.7 | +18.9 [+5.4, +28.9] | 0.49 | 0.52 | 1.12/-0.98 | -3.99 |
| 2014 | 80/142 | 36 | 2.68 | 56.3 | 51.7 | +4.7 [-8.4, +19.5] | 0.23 | 0.19 | 1.16/-1.08 | -5.97 |
| 2015 | 55/92 | 34 | 1.74 | 59.8 | 52.3 | +7.5 [-7.2, +22.6] | 0.27 | -0.29 | 1.38/-2.78 | -13.74 |
| 2016 | 61/94 | 37 | 1.77 | 64.9 | 52.3 | +12.6 [-1.5, +26.4] | 0.35 | 0.34 | 1.20/-1.24 | -3.34 |
| 2017 | 78/104 | 35 | 1.96 | 75.0 | 52.7 | +22.3 [+11.7, +31.8] | 0.46 | 0.74 | 1.28/-0.90 | -10.27 |
| 2018 | 73/132 | 36 | 2.49 | 55.3 | 52.7 | +2.6 [-14.1, +19.1] | 0.23 | -0.55 | 1.25/-2.77 | -16.94 |
| 2019 | 64/91 | 29 | 1.72 | 70.3 | 52.7 | +17.6 [+5.9, +27.9] | 0.43 | 0.48 | 1.14/-1.09 | -5.04 |
| 2020 | 59/104 | 27 | 1.96 | 56.7 | 52.6 | +4.1 [-16.3, +27.6] | 0.18 | -0.23 | 1.37/-2.34 | -9.81 |
| 2021 | 85/125 | 33 | 2.36 | 68.0 | 52.9 | +15.1 [-1.0, +28.9] | 1.03 | 1.11 | 2.05/-0.89 | -4.19 |
| 2022 | 48/75 | 31 | 1.42 | 64.0 | 52.6 | +11.4 [-4.3, +24.6] | 0.56 | 0.36 | 1.08/-0.95 | -4.06 |
| 2023 | 55/83 | 27 | 1.57 | 66.3 | 53.3 | +12.9 [-1.4, +26.2] | 0.48 | 0.34 | 1.00/-0.96 | -2.75 |
| 2024 | 83/117 | 27 | 2.21 | 70.9 | 52.6 | +18.4 [+1.3, +34.4] | 1.20 | 0.59 | 1.85/-2.49 | -13.46 |
| 2025 | 63/102 | 23 | 1.92 | 61.8 | 52.6 | +9.2 [-11.0, +30.1] | 0.57 | 0.19 | 1.52/-1.95 | -7.32 |
| 2026 | 122/162 | 32 | 3.12 | 75.3 | 53.0 | +22.3 [+12.4, +31.3] | 1.14 | 1.13 | 1.82/-0.96 | -3.96 |

</details>

<details>
<summary>Thin · first cards in all markets</summary>

Zero scored cards and zero per week in 1935, 1937–1938, 1944–1962, 2023.

| Year | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1929 | 7/11 | 10 | 0.23 | 63.6 | 59.2 | +4.4 [-26.1, +31.4] | 0.40 | 0.53 | 1.64/-1.41 | -3.16 |
| 1930 | 7/11 | 9 | 0.21 | 63.6 | 57.8 | +5.8 [-24.7, +33.7] | 0.51 | 0.44 | 1.52/-1.44 | -3.66 |
| 1931 | 4/12 | 10 | 0.23 | 33.3 | 54.7 | -21.3 [-47.2, +9.4] | -0.31 | -0.26 | 1.53/-1.15 | -2.23 |
| 1932 | 7/9 | 8 | 0.17 | 77.8 | 52.3 | +25.4 [+3.1, +47.8] | 0.28 | 0.61 | 0.93/-0.50 | -0.82 |
| 1933 | 2/5 | 5 | 0.09 | 40.0 | 51.7 | -11.7 [-51.8, +28.5] | -0.09 | -0.11 | 0.76/-0.68 | -1.83 |
| 1934 | 1/3 | 2 | 0.06 | 33.3 | 52.6 | -19.3 [-52.7, +47.5] | -1.03 | -0.51 | 0.66/-1.09 | -1.15 |
| 1936 | 2/3 | 3 | 0.06 | 66.7 | 54.2 | +12.4 [-54.4, +45.9] | 0.13 | 0.15 | 0.37/-0.28 | -0.28 |
| 1939 | 3/3 | 2 | 0.06 | 100.0 | 52.9 | +47.1 [+47.1, +47.2] | 0.17 | 0.51 | 0.51/— | 0.14 |
| 1940 | 0/1 | 1 | 0.02 | 0.0 | 52.6 | -52.6 | -1.37 | -1.37 | —/-1.37 | -1.37 |
| 1941 | 0/1 | 1 | 0.02 | 0.0 | 52.5 | -52.5 | 0.00 | 0.00 | —/— | 0.00 |
| 1942 | 1/2 | 2 | 0.04 | 50.0 | 52.1 | -2.1 [-52.1, +47.9] | -0.41 | -0.41 | 0.12/-0.95 | -0.95 |
| 1943 | 0/1 | 1 | 0.02 | 0.0 | 52.8 | -52.8 | -2.74 | -2.74 | —/-2.74 | -2.74 |
| 1963 | 2/2 | 2 | 0.04 | 100.0 | 45.7 | +54.3 [+51.5, +57.1] | 1.43 | 1.43 | 1.43/— | 1.25 |
| 1964 | 2/6 | 5 | 0.11 | 33.3 | 47.8 | -14.5 [-49.1, +19.1] | -0.16 | 0.05 | 1.26/-0.74 | -1.26 |
| 1965 | 11/12 | 9 | 0.23 | 91.7 | 48.0 | +43.6 [+22.3, +52.2] | 1.05 | 1.24 | 1.57/-2.42 | -2.42 |
| 1966 | 13/27 | 12 | 0.51 | 48.1 | 45.6 | +2.6 [-22.3, +24.8] | 0.00 | 0.30 | 1.48/-1.03 | -2.70 |
| 1967 | 31/48 | 21 | 0.91 | 64.6 | 46.5 | +18.1 [-1.9, +37.5] | 0.47 | 0.46 | 1.23/-0.93 | -2.93 |
| 1968 | 41/68 | 22 | 1.28 | 60.3 | 48.6 | +11.7 [-4.9, +29.2] | 0.32 | 0.42 | 1.18/-0.86 | -3.00 |
| 1969 | 36/53 | 24 | 1.00 | 67.9 | 49.5 | +18.5 [+2.7, +33.4] | 0.46 | 0.77 | 1.38/-0.70 | -1.84 |
| 1970 | 15/31 | 14 | 0.58 | 48.4 | 49.5 | -1.1 [-25.5, +20.3] | 0.00 | -0.81 | 1.00/-2.62 | -13.12 |
| 1971 | 26/37 | 17 | 0.70 | 70.3 | 47.4 | +22.9 [+4.9, +39.3] | 0.54 | 0.89 | 1.92/-1.45 | -5.86 |
| 1972 | 51/123 | 40 | 2.32 | 41.5 | 51.4 | -10.0 [-21.2, +1.7] | -0.07 | -0.33 | 1.23/-1.63 | -12.13 |
| 1973 | 73/152 | 43 | 2.87 | 48.0 | 48.7 | -0.7 [-10.6, +11.0] | 0.00 | 0.52 | 2.34/-1.53 | -9.31 |
| 1974 | 32/54 | 26 | 1.02 | 59.3 | 49.1 | +10.2 [-7.6, +24.6] | 0.20 | 0.26 | 0.86/-0.88 | -2.57 |
| 1975 | 55/105 | 33 | 1.98 | 52.4 | 43.8 | +8.6 [-0.8, +18.9] | 0.07 | 0.55 | 1.78/-0.83 | -2.79 |
| 1976 | 53/94 | 36 | 1.77 | 56.4 | 46.6 | +9.8 [-1.4, +20.6] | 0.33 | 0.22 | 1.35/-1.34 | -7.58 |
| 1977 | 27/48 | 22 | 0.91 | 56.3 | 48.8 | +7.4 [-11.8, +24.2] | 0.15 | -0.08 | 0.89/-1.33 | -8.20 |
| 1978 | 38/68 | 31 | 1.28 | 55.9 | 49.2 | +6.6 [-5.9, +19.1] | 0.06 | 0.22 | 0.88/-0.66 | -2.36 |
| 1979 | 30/57 | 29 | 1.08 | 52.6 | 50.3 | +2.3 [-13.8, +16.8] | 0.12 | 0.46 | 1.49/-0.81 | -1.89 |
| 1980 | 22/31 | 20 | 0.58 | 71.0 | 48.8 | +22.1 [+3.1, +39.5] | 0.63 | 0.41 | 1.04/-1.06 | -3.21 |
| 1981 | 23/54 | 31 | 1.02 | 42.6 | 48.9 | -6.3 [-20.1, +9.8] | -0.20 | -0.06 | 1.09/-0.95 | -3.44 |
| 1982 | 28/60 | 37 | 1.13 | 46.7 | 51.0 | -4.4 [-18.5, +10.1] | -0.02 | 0.09 | 0.92/-0.68 | -2.83 |
| 1983 | 35/54 | 29 | 1.02 | 64.8 | 51.6 | +13.2 [+0.1, +25.6] | 0.39 | 0.21 | 1.10/-1.32 | -9.25 |
| 1984 | 36/70 | 38 | 1.30 | 51.4 | 50.5 | +0.9 [-10.8, +13.0] | 0.05 | -0.15 | 1.00/-1.51 | -13.48 |
| 1985 | 20/40 | 20 | 0.75 | 50.0 | 48.9 | +1.1 [-17.2, +19.4] | 0.02 | 0.10 | 1.16/-0.96 | -5.27 |
| 1986 | 34/53 | 30 | 1.00 | 64.2 | 53.0 | +11.2 [-3.6, +24.2] | 0.42 | 0.31 | 1.16/-1.22 | -4.39 |
| 1987 | 74/107 | 39 | 2.02 | 69.2 | 45.9 | +23.3 [+10.6, +34.3] | 0.46 | 0.53 | 1.49/-1.70 | -9.47 |
| 1988 | 67/96 | 35 | 1.81 | 69.8 | 43.8 | +26.0 [+8.3, +41.9] | 0.65 | 0.85 | 1.77/-1.26 | -3.96 |
| 1989 | 60/98 | 36 | 1.85 | 61.2 | 51.9 | +9.4 [-3.9, +23.6] | 0.56 | -0.09 | 1.09/-2.29 | -7.30 |
| 1990 | 76/127 | 47 | 2.40 | 59.8 | 52.7 | +7.1 [-3.0, +15.7] | 0.26 | 0.33 | 1.05/-0.84 | -8.13 |
| 1991 | 86/139 | 37 | 2.62 | 61.9 | 51.6 | +10.2 [+3.2, +17.4] | 0.33 | 0.49 | 1.18/-0.69 | -5.63 |
| 1992 | 87/145 | 45 | 2.74 | 60.0 | 52.6 | +7.4 [-4.1, +18.2] | 0.30 | 0.17 | 1.09/-1.25 | -4.09 |
| 1993 | 69/105 | 32 | 1.98 | 65.7 | 51.6 | +14.1 [+3.0, +24.6] | 0.57 | 0.44 | 1.29/-1.27 | -6.46 |
| 1994 | 49/92 | 32 | 1.74 | 53.3 | 50.4 | +2.9 [-8.1, +14.3] | 0.16 | 0.33 | 1.50/-1.04 | -6.68 |
| 1995 | 49/82 | 39 | 1.55 | 59.8 | 50.0 | +9.8 [-1.8, +21.9] | 0.44 | 0.77 | 2.11/-1.20 | -3.87 |
| 1996 | 66/108 | 45 | 2.04 | 61.1 | 52.9 | +8.2 [-3.2, +19.5] | 0.17 | 0.39 | 1.12/-0.82 | -3.77 |
| 1997 | 57/93 | 38 | 1.75 | 61.3 | 52.0 | +9.3 [-0.9, +19.7] | 0.28 | 0.30 | 1.18/-1.11 | -7.10 |
| 1998 | 67/116 | 39 | 2.19 | 57.8 | 54.2 | +3.6 [-8.0, +14.4] | 0.23 | 0.22 | 1.03/-0.94 | -2.87 |
| 1999 | 52/89 | 33 | 1.68 | 58.4 | 54.9 | +3.5 [-7.4, +14.0] | 0.18 | 0.33 | 1.09/-0.80 | -8.88 |
| 2000 | 56/99 | 36 | 1.87 | 56.6 | 54.3 | +2.3 [-10.4, +14.2] | 0.19 | 0.18 | 1.05/-0.94 | -2.80 |
| 2001 | 43/91 | 41 | 1.72 | 47.3 | 53.5 | -6.2 [-18.0, +5.0] | -0.02 | -0.14 | 0.71/-0.92 | -6.83 |
| 2002 | 66/123 | 47 | 2.32 | 53.7 | 49.2 | +4.4 [-4.8, +13.2] | 0.12 | 0.21 | 1.14/-0.92 | -4.16 |
| 2003 | 85/157 | 49 | 2.96 | 54.1 | 49.2 | +4.9 [-4.8, +14.1] | 0.15 | 0.08 | 0.87/-0.89 | -13.29 |
| 2004 | 50/99 | 44 | 1.87 | 50.5 | 51.1 | -0.6 [-11.5, +9.6] | 0.02 | 0.03 | 1.09/-1.10 | -3.67 |
| 2005 | 41/86 | 33 | 1.62 | 47.7 | 52.1 | -4.4 [-12.6, +5.3] | -0.06 | 0.00 | 0.85/-0.81 | -2.76 |
| 2006 | 44/81 | 32 | 1.53 | 54.3 | 51.0 | +3.3 [-8.6, +15.9] | 0.04 | 0.00 | 0.92/-1.09 | -4.40 |
| 2007 | 53/83 | 38 | 1.57 | 63.9 | 51.4 | +12.5 [+3.1, +21.9] | 0.37 | 0.24 | 1.04/-1.16 | -3.60 |
| 2008 | 38/85 | 34 | 1.60 | 44.7 | 52.9 | -8.2 [-18.7, +3.2] | -0.19 | -0.23 | 0.98/-1.23 | -6.19 |
| 2009 | 29/57 | 29 | 1.08 | 50.9 | 50.9 | +0.0 [-16.2, +16.7] | 0.05 | -0.11 | 0.60/-0.88 | -3.17 |
| 2010 | 48/79 | 37 | 1.49 | 60.8 | 49.4 | +11.4 [+1.2, +22.8] | 0.23 | 0.18 | 0.99/-1.09 | -5.40 |
| 2011 | 57/89 | 40 | 1.68 | 64.0 | 51.8 | +12.2 [-0.9, +23.5] | 0.35 | 0.37 | 1.16/-1.04 | -3.77 |
| 2012 | 29/60 | 28 | 1.11 | 48.3 | 50.3 | -1.9 [-18.1, +13.7] | -0.14 | 0.22 | 1.23/-0.72 | -2.01 |
| 2013 | 48/69 | 29 | 1.30 | 69.6 | 52.7 | +16.9 [+1.5, +28.7] | 0.57 | 0.78 | 1.30/-0.47 | -1.24 |
| 2014 | 35/58 | 30 | 1.09 | 60.3 | 52.8 | +7.6 [-9.9, +26.4] | 0.23 | 0.22 | 0.96/-0.95 | -6.16 |
| 2015 | 27/42 | 22 | 0.79 | 64.3 | 53.3 | +11.0 [-6.8, +28.0] | 0.34 | 0.08 | 0.95/-1.48 | -9.74 |
| 2016 | 15/25 | 17 | 0.47 | 60.0 | 51.5 | +8.5 [-11.0, +28.8] | 0.43 | 0.00 | 1.07/-1.60 | -4.83 |
| 2017 | 9/15 | 9 | 0.28 | 60.0 | 53.3 | +6.7 [-20.1, +34.9] | 0.71 | 0.35 | 1.42/-1.26 | -4.29 |
| 2018 | 13/19 | 11 | 0.36 | 68.4 | 54.3 | +14.1 [-11.1, +33.6] | 0.34 | -0.24 | 0.96/-2.84 | -5.97 |
| 2019 | 9/15 | 12 | 0.28 | 60.0 | 50.6 | +9.4 [-12.4, +32.0] | 0.13 | -0.26 | 0.78/-1.83 | -3.35 |
| 2020 | 10/18 | 13 | 0.34 | 55.6 | 52.9 | +2.7 [-19.0, +23.4] | 0.10 | -1.21 | 0.47/-3.31 | -11.12 |
| 2021 | 4/7 | 5 | 0.13 | 57.1 | 54.8 | +2.4 [-54.6, +36.3] | 0.08 | 0.43 | 1.18/-0.56 | -0.88 |
| 2022 | 3/5 | 5 | 0.09 | 60.0 | 53.5 | +6.5 [-33.9, +46.7] | 1.16 | 0.06 | 1.27/-1.75 | -3.23 |
| 2024 | 1/1 | 1 | 0.02 | 100.0 | 53.6 | +46.4 | 1.59 | 1.59 | 1.59/— | 1.59 |
| 2025 | 0/3 | 3 | 0.06 | 0.0 | 54.3 | -54.3 [-54.6, -53.8] | -1.03 | -2.69 | —/-2.69 | -6.09 |
| 2026 | 9/11 | 8 | 0.21 | 81.8 | 54.9 | +26.9 [+4.2, +45.0] | 1.66 | 1.18 | 1.76/-1.39 | -2.31 |

</details>

<details>
<summary>Main · first cards on tradable markets from 2010</summary>

| Year | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2010 | 30/61 | 29 | 1.15 | 49.2 | 52.8 | -3.7 [-18.4, +10.8] | -0.02 | -0.01 | 1.00/-0.98 | -3.72 |
| 2011 | 38/72 | 32 | 1.36 | 52.8 | 53.0 | -0.2 [-12.0, +12.5] | 0.17 | -0.17 | 0.88/-1.35 | -4.62 |
| 2012 | 29/54 | 32 | 1.00 | 53.7 | 50.9 | +2.8 [-11.7, +16.2] | 0.09 | 0.29 | 1.38/-1.06 | -3.55 |
| 2013 | 44/63 | 33 | 1.19 | 69.8 | 51.7 | +18.1 [+6.8, +29.2] | 0.23 | 0.18 | 0.72/-1.11 | -3.99 |
| 2014 | 32/55 | 30 | 1.04 | 58.2 | 50.8 | +7.4 [-6.8, +24.0] | 0.23 | 0.07 | 0.81/-1.00 | -5.97 |
| 2015 | 30/58 | 34 | 1.09 | 51.7 | 52.1 | -0.4 [-17.1, +15.7] | 0.02 | -0.12 | 1.03/-1.34 | -9.79 |
| 2016 | 31/46 | 28 | 0.87 | 67.4 | 52.1 | +15.2 [-1.9, +29.7] | 0.31 | 0.29 | 0.84/-0.84 | -2.00 |
| 2017 | 46/64 | 30 | 1.21 | 71.9 | 52.8 | +19.1 [+8.3, +30.2] | 0.34 | 0.32 | 0.66/-0.57 | -2.24 |
| 2018 | 16/46 | 27 | 0.87 | 34.8 | 53.2 | -18.4 [-35.2, -0.5] | -0.16 | -0.19 | 0.81/-0.72 | -2.53 |
| 2019 | 17/34 | 22 | 0.64 | 50.0 | 53.1 | -3.1 [-24.3, +17.6] | 0.01 | -0.08 | 0.49/-0.64 | -1.87 |
| 2020 | 19/29 | 18 | 0.55 | 65.5 | 53.2 | +12.4 [-9.3, +31.4] | 0.31 | 0.23 | 1.01/-1.26 | -4.61 |
| 2021 | 22/46 | 27 | 0.87 | 47.8 | 53.6 | -5.7 [-22.2, +11.3] | -0.09 | -0.09 | 0.83/-0.93 | -2.07 |
| 2022 | 20/42 | 26 | 0.79 | 47.6 | 52.8 | -5.2 [-23.2, +10.0] | 0.00 | 0.13 | 1.18/-0.86 | -4.06 |
| 2023 | 16/29 | 19 | 0.55 | 55.2 | 54.7 | +0.4 [-17.1, +20.5] | 0.28 | 0.17 | 1.02/-0.89 | -2.57 |
| 2024 | 16/29 | 18 | 0.55 | 55.2 | 52.6 | +2.5 [-19.5, +22.8] | 0.10 | 0.21 | 1.22/-1.03 | -2.10 |
| 2025 | 21/35 | 19 | 0.66 | 60.0 | 52.8 | +7.2 [-11.2, +28.4] | 0.41 | 0.05 | 1.16/-1.63 | -7.32 |
| 2026 | 20/39 | 22 | 0.75 | 51.3 | 54.9 | -3.6 [-19.7, +10.5] | 0.15 | 0.11 | 1.14/-0.98 | -2.36 |

</details>

<details>
<summary>Thin · first cards on tradable markets from 2010</summary>

Zero scored cards and zero per week in 2023.

| Year | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2010 | 28/52 | 31 | 0.98 | 53.8 | 49.1 | +4.8 [-9.4, +20.7] | 0.15 | 0.04 | 0.89/-0.96 | -2.02 |
| 2011 | 31/53 | 32 | 1.00 | 58.5 | 52.3 | +6.2 [-7.9, +20.7] | 0.23 | -0.04 | 0.79/-1.19 | -3.77 |
| 2012 | 19/40 | 24 | 0.74 | 47.5 | 50.3 | -2.8 [-20.5, +16.0] | -0.19 | 0.01 | 0.73/-0.64 | -1.53 |
| 2013 | 20/38 | 23 | 0.72 | 52.6 | 52.6 | +0.1 [-14.1, +13.8] | 0.14 | 0.18 | 0.75/-0.49 | -1.24 |
| 2014 | 20/34 | 23 | 0.64 | 58.8 | 52.6 | +6.2 [-14.4, +28.8] | 0.23 | 0.12 | 0.78/-0.89 | -6.16 |
| 2015 | 16/29 | 18 | 0.55 | 55.2 | 53.3 | +1.9 [-16.4, +22.0] | 0.14 | -0.07 | 0.54/-0.83 | -1.91 |
| 2016 | 11/20 | 16 | 0.38 | 55.0 | 51.3 | +3.7 [-19.5, +28.3] | 0.06 | -0.30 | 0.87/-1.73 | -4.83 |
| 2017 | 4/9 | 7 | 0.17 | 44.4 | 53.4 | -8.9 [-41.3, +30.2] | -0.15 | 0.14 | 1.15/-0.66 | -1.47 |
| 2018 | 11/15 | 9 | 0.28 | 73.3 | 54.6 | +18.7 [-5.2, +36.5] | 0.37 | 0.23 | 0.87/-1.51 | -3.90 |
| 2019 | 9/15 | 12 | 0.28 | 60.0 | 50.6 | +9.4 [-12.4, +32.0] | 0.13 | -0.26 | 0.78/-1.83 | -3.35 |
| 2020 | 10/18 | 13 | 0.34 | 55.6 | 52.9 | +2.7 [-19.0, +23.4] | 0.10 | -1.21 | 0.47/-3.31 | -11.12 |
| 2021 | 4/7 | 5 | 0.13 | 57.1 | 54.8 | +2.4 [-54.6, +36.3] | 0.08 | 0.43 | 1.18/-0.56 | -0.88 |
| 2022 | 3/5 | 5 | 0.09 | 60.0 | 53.5 | +6.5 [-33.9, +46.7] | 1.16 | 0.06 | 1.27/-1.75 | -3.23 |
| 2024 | 1/1 | 1 | 0.02 | 100.0 | 53.6 | +46.4 | 1.59 | 1.59 | 1.59/— | 1.59 |
| 2025 | 0/3 | 3 | 0.06 | 0.0 | 54.3 | -54.3 [-54.6, -53.8] | -1.03 | -2.69 | —/-2.69 | -6.09 |
| 2026 | 9/11 | 8 | 0.21 | 81.8 | 54.9 | +26.9 [+4.2, +45.0] | 1.66 | 1.18 | 1.76/-1.39 | -2.31 |

</details>

<details>
<summary>Main · all card days in all markets</summary>

Zero scored cards and zero per week in 1931–1933, 1936, 1938–1949, 1951–1958, 1963–1966.

| Year | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1934 | 0/2 | 2 | 0.04 | 0.0 | 51.9 | -51.9 [-51.9, -51.8] | -0.38 | -0.38 | —/-0.38 | -0.64 |
| 1935 | 0/2 | 2 | 0.04 | 0.0 | 52.8 | -52.8 [-52.8, -52.7] | -1.75 | -1.75 | —/-1.75 | -2.90 |
| 1937 | 2/2 | 2 | 0.04 | 100.0 | 51.7 | +48.3 [+48.2, +48.4] | 2.01 | 2.01 | 2.01/— | 1.37 |
| 1950 | 2/6 | 2 | 0.11 | 33.3 | 51.9 | -18.6 [-51.9, -11.9] | -0.01 | -0.33 | 0.50/-0.99 | -1.56 |
| 1959 | 2/2 | 1 | 0.04 | 100.0 | 53.1 | +46.9 | 1.49 | 1.49 | 1.49/— | 0.97 |
| 1960 | 1/2 | 1 | 0.04 | 50.0 | 53.1 | -3.1 | 0.32 | 0.32 | 0.67/-0.02 | -0.02 |
| 1961 | 1/1 | 1 | 0.02 | 100.0 | 53.2 | +46.8 | 1.50 | 1.50 | 1.50/— | 1.50 |
| 1962 | 1/2 | 2 | 0.04 | 50.0 | 53.1 | -3.1 [-53.1, +46.9] | 0.05 | 0.05 | 1.03/-0.92 | -0.92 |
| 1967 | 1/2 | 2 | 0.04 | 50.0 | 51.6 | -1.6 [-49.6, +46.4] | -0.64 | -0.64 | 0.12/-1.41 | -1.41 |
| 1968 | 13/22 | 12 | 0.42 | 59.1 | 47.5 | +11.6 [-9.6, +25.9] | 0.28 | 0.14 | 0.89/-1.06 | -2.57 |
| 1969 | 28/49 | 24 | 0.92 | 57.1 | 50.3 | +6.9 [-17.2, +28.5] | 0.20 | 0.42 | 1.73/-1.33 | -3.56 |
| 1970 | 10/17 | 9 | 0.32 | 58.8 | 50.7 | +8.1 [-22.0, +29.0] | 0.78 | 0.36 | 1.18/-0.81 | -1.54 |
| 1971 | 19/29 | 15 | 0.55 | 65.5 | 50.8 | +14.8 [-9.2, +36.9] | 0.59 | 0.54 | 1.14/-0.58 | -1.80 |
| 1972 | 55/67 | 20 | 1.26 | 82.1 | 51.3 | +30.8 [+17.4, +43.8] | 0.70 | 1.01 | 1.39/-0.78 | -1.70 |
| 1973 | 121/151 | 31 | 2.85 | 80.1 | 50.8 | +29.4 [+12.6, +40.4] | 1.13 | 1.00 | 1.51/-1.05 | -3.11 |
| 1974 | 34/56 | 16 | 1.06 | 60.7 | 51.0 | +9.7 [-7.4, +20.5] | 0.24 | 0.27 | 0.78/-0.57 | -1.94 |
| 1975 | 54/78 | 21 | 1.47 | 69.2 | 50.1 | +19.2 [-10.3, +42.3] | 0.46 | 0.32 | 0.77/-0.75 | -3.63 |
| 1976 | 36/69 | 30 | 1.30 | 52.2 | 48.6 | +3.6 [-14.3, +22.5] | 0.14 | 0.19 | 1.08/-0.88 | -4.51 |
| 1977 | 97/156 | 37 | 2.94 | 62.2 | 48.6 | +13.5 [+3.9, +22.6] | 0.29 | 0.12 | 1.00/-1.39 | -10.58 |
| 1978 | 128/226 | 39 | 4.26 | 56.6 | 49.6 | +7.0 [-10.2, +23.3] | 0.15 | 0.28 | 1.13/-0.91 | -3.75 |
| 1979 | 96/183 | 29 | 3.45 | 52.5 | 49.8 | +2.6 [-20.4, +21.8] | 0.10 | 0.85 | 2.27/-0.75 | -2.48 |
| 1980 | 75/132 | 30 | 2.49 | 56.8 | 49.9 | +7.0 [-14.2, +27.3] | 0.23 | 0.39 | 1.32/-0.88 | -3.72 |
| 1981 | 22/49 | 15 | 0.92 | 44.9 | 51.1 | -6.2 [-27.7, +24.6] | -0.23 | 0.00 | 0.90/-0.74 | -2.62 |
| 1982 | 61/95 | 20 | 1.79 | 64.2 | 50.8 | +13.4 [-6.2, +32.8] | 0.39 | 0.62 | 1.43/-0.84 | -2.12 |
| 1983 | 71/98 | 23 | 1.85 | 72.4 | 50.1 | +22.3 [+9.1, +34.9] | 0.73 | 0.71 | 1.52/-1.61 | -5.81 |
| 1984 | 93/134 | 25 | 2.48 | 69.4 | 50.8 | +18.6 [+9.6, +26.8] | 0.45 | 0.58 | 1.15/-0.71 | -4.72 |
| 1985 | 65/147 | 33 | 2.77 | 44.2 | 50.7 | -6.5 [-19.4, +6.2] | -0.16 | -0.22 | 0.99/-1.15 | -4.77 |
| 1986 | 32/67 | 20 | 1.26 | 47.8 | 50.5 | -2.7 [-22.6, +17.8] | -0.03 | -0.25 | 0.88/-1.28 | -5.07 |
| 1987 | 144/240 | 35 | 4.53 | 60.0 | 50.4 | +9.6 [-2.0, +21.5] | 0.24 | 0.41 | 1.38/-1.08 | -6.71 |
| 1988 | 43/66 | 24 | 1.25 | 65.2 | 50.5 | +14.7 [-1.7, +28.9] | 0.39 | 0.78 | 1.51/-0.62 | -2.12 |
| 1989 | 51/101 | 28 | 1.91 | 50.5 | 49.2 | +1.3 [-14.4, +18.1] | 0.02 | 0.02 | 1.04/-1.06 | -7.30 |
| 1990 | 57/138 | 30 | 2.60 | 41.3 | 50.3 | -9.0 [-22.9, +3.6] | -0.25 | -0.27 | 0.92/-1.12 | -5.79 |
| 1991 | 43/81 | 30 | 1.53 | 53.1 | 49.5 | +3.6 [-8.5, +14.6] | 0.08 | 0.30 | 1.31/-0.96 | -3.32 |
| 1992 | 62/121 | 41 | 2.28 | 51.2 | 51.1 | +0.1 [-12.8, +12.3] | 0.05 | 0.18 | 1.06/-0.78 | -7.74 |
| 1993 | 102/162 | 45 | 3.06 | 63.0 | 52.5 | +10.5 [+0.6, +21.5] | 0.26 | 0.25 | 1.00/-1.09 | -7.51 |
| 1994 | 91/160 | 42 | 3.02 | 56.9 | 51.3 | +5.6 [-3.0, +14.2] | 0.35 | 0.38 | 1.34/-0.92 | -11.76 |
| 1995 | 94/158 | 40 | 2.98 | 59.5 | 51.7 | +7.8 [-3.1, +18.6] | 0.38 | 0.58 | 1.45/-0.73 | -2.65 |
| 1996 | 104/165 | 40 | 3.11 | 63.0 | 51.2 | +11.8 [+1.4, +22.2] | 0.41 | 0.52 | 1.22/-0.66 | -2.18 |
| 1997 | 85/163 | 39 | 3.08 | 52.1 | 51.5 | +0.7 [-7.9, +9.6] | 0.03 | 0.62 | 2.37/-1.34 | -10.27 |
| 1998 | 84/164 | 32 | 3.09 | 51.2 | 50.2 | +1.0 [-10.0, +13.8] | 0.10 | 0.11 | 1.13/-0.99 | -3.08 |
| 1999 | 63/93 | 31 | 1.75 | 67.7 | 50.8 | +16.9 [+7.6, +27.0] | 0.29 | 0.27 | 0.80/-0.85 | -2.60 |
| 2000 | 101/184 | 38 | 3.47 | 54.9 | 51.6 | +3.3 [-5.2, +12.6] | 0.26 | 0.32 | 1.36/-0.99 | -4.28 |
| 2001 | 70/130 | 31 | 2.45 | 53.8 | 51.1 | +2.7 [-11.7, +14.8] | 0.15 | -0.19 | 1.10/-1.72 | -6.65 |
| 2002 | 78/156 | 31 | 2.94 | 50.0 | 52.1 | -2.1 [-12.1, +10.9] | 0.02 | -0.03 | 0.99/-1.06 | -4.21 |
| 2003 | 52/98 | 26 | 1.85 | 53.1 | 51.4 | +1.6 [-11.5, +13.0] | 0.30 | 0.24 | 1.36/-1.02 | -2.93 |
| 2004 | 74/123 | 28 | 2.32 | 60.2 | 51.4 | +8.8 [-0.9, +18.2] | 0.44 | 0.19 | 0.91/-0.91 | -5.48 |
| 2005 | 61/95 | 30 | 1.79 | 64.2 | 51.2 | +13.0 [-1.5, +26.1] | 0.32 | 0.21 | 0.87/-0.98 | -4.58 |
| 2006 | 97/168 | 36 | 3.17 | 57.7 | 49.9 | +7.9 [-2.1, +18.9] | 0.26 | 0.25 | 1.31/-1.24 | -5.13 |
| 2007 | 130/246 | 40 | 4.64 | 52.8 | 51.3 | +1.6 [-8.6, +11.4] | 0.06 | 0.16 | 1.22/-1.09 | -4.51 |
| 2008 | 114/220 | 38 | 4.15 | 51.8 | 51.0 | +0.8 [-11.0, +16.7] | 0.05 | 0.02 | 1.61/-1.70 | -7.02 |
| 2009 | 59/82 | 31 | 1.55 | 72.0 | 52.0 | +20.0 [+9.3, +29.4] | 0.46 | 0.49 | 0.99/-0.80 | -3.63 |
| 2010 | 99/171 | 34 | 3.23 | 57.9 | 52.3 | +5.6 [-4.0, +13.8] | 0.28 | 0.21 | 1.31/-1.33 | -9.93 |
| 2011 | 110/192 | 37 | 3.62 | 57.3 | 52.7 | +4.6 [-10.6, +18.3] | 0.32 | 0.07 | 1.37/-1.68 | -9.59 |
| 2012 | 81/131 | 37 | 2.43 | 61.8 | 50.8 | +11.0 [-0.8, +22.1] | 0.43 | 0.52 | 1.42/-0.96 | -3.55 |
| 2013 | 116/175 | 39 | 3.30 | 66.3 | 50.5 | +15.8 [+2.6, +26.1] | 0.45 | 0.56 | 1.25/-0.87 | -4.15 |
| 2014 | 168/279 | 39 | 5.26 | 60.2 | 51.2 | +9.0 [-2.9, +21.5] | 0.27 | 0.40 | 1.40/-1.15 | -5.97 |
| 2015 | 126/196 | 38 | 3.70 | 64.3 | 52.2 | +12.1 [-0.8, +22.3] | 0.51 | 0.18 | 1.39/-2.00 | -13.74 |
| 2016 | 134/200 | 37 | 3.77 | 67.0 | 52.5 | +14.5 [+4.4, +23.2] | 0.47 | 0.48 | 1.28/-1.14 | -3.34 |
| 2017 | 141/179 | 36 | 3.38 | 78.8 | 52.7 | +26.0 [+17.3, +33.8] | 0.76 | 0.93 | 1.41/-0.88 | -10.27 |
| 2018 | 176/275 | 37 | 5.19 | 64.0 | 52.6 | +11.4 [-4.3, +23.6] | 0.62 | 0.14 | 1.54/-2.35 | -16.94 |
| 2019 | 106/155 | 33 | 2.92 | 68.4 | 52.7 | +15.7 [+2.6, +24.7] | 0.54 | 0.52 | 1.19/-0.95 | -5.04 |
| 2020 | 174/328 | 30 | 6.19 | 53.0 | 52.5 | +0.5 [-19.6, +26.7] | 0.17 | -0.46 | 1.51/-2.69 | -9.81 |
| 2021 | 154/220 | 34 | 4.15 | 70.0 | 52.9 | +17.1 [+3.7, +26.9] | 0.91 | 1.05 | 1.90/-0.95 | -4.19 |
| 2022 | 110/158 | 33 | 2.98 | 69.6 | 52.2 | +17.4 [0.0, +29.2] | 0.66 | 0.59 | 1.18/-0.80 | -4.06 |
| 2023 | 125/189 | 29 | 3.57 | 66.1 | 53.4 | +12.7 [-1.7, +25.6] | 0.46 | 0.43 | 1.02/-0.72 | -2.75 |
| 2024 | 186/268 | 29 | 5.06 | 69.4 | 51.9 | +17.5 [+0.6, +31.1] | 1.14 | 0.88 | 2.15/-2.01 | -13.46 |
| 2025 | 176/255 | 27 | 4.81 | 69.0 | 52.3 | +16.7 [-2.4, +28.7] | 0.76 | 0.84 | 1.85/-1.41 | -7.32 |
| 2026 | 198/269 | 33 | 5.17 | 73.6 | 53.2 | +20.4 [+10.7, +29.7] | 0.99 | 0.98 | 1.76/-1.20 | -3.96 |

</details>

<details>
<summary>Thin · all card days in all markets</summary>

Zero scored cards and zero per week in 1935, 1937–1938, 1944–1962, 2023.

| Year | Hits/cards | Weeks | /wk | Hit % | Normal % | Edge pp [95%] | Median σ | Mean σ | Gain/loss σ | Worst σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1929 | 8/12 | 10 | 0.26 | 66.7 | 59.1 | +7.6 [-25.6, +34.2] | 0.73 | 0.77 | 1.85/-1.41 | -3.16 |
| 1930 | 11/15 | 10 | 0.28 | 73.3 | 57.9 | +15.4 [-5.0, +35.3] | 0.51 | 0.52 | 1.24/-1.44 | -3.66 |
| 1931 | 6/19 | 10 | 0.36 | 31.6 | 54.6 | -23.0 [-48.1, +9.0] | -0.39 | -0.27 | 1.80/-1.22 | -2.49 |
| 1932 | 7/12 | 10 | 0.23 | 58.3 | 52.4 | +5.9 [-21.8, +37.7] | 0.05 | 0.30 | 0.93/-0.58 | -0.82 |
| 1933 | 2/7 | 5 | 0.13 | 28.6 | 51.6 | -23.0 [-51.7, +11.0] | -0.13 | -0.35 | 0.76/-0.79 | -1.83 |
| 1934 | 2/5 | 2 | 0.09 | 40.0 | 52.6 | -12.6 [-27.6, +47.5] | -0.19 | -0.16 | 0.80/-0.79 | -1.15 |
| 1936 | 2/3 | 3 | 0.06 | 66.7 | 54.2 | +12.4 [-54.4, +45.9] | 0.13 | 0.15 | 0.37/-0.28 | -0.28 |
| 1939 | 7/14 | 5 | 0.26 | 50.0 | 52.9 | -2.9 [-45.2, +39.4] | 0.02 | 0.22 | 0.79/-0.35 | -1.00 |
| 1940 | 0/1 | 1 | 0.02 | 0.0 | 52.6 | -52.6 | -1.37 | -1.37 | —/-1.37 | -1.37 |
| 1941 | 0/1 | 1 | 0.02 | 0.0 | 52.5 | -52.5 | 0.00 | 0.00 | —/— | 0.00 |
| 1942 | 2/3 | 2 | 0.06 | 66.7 | 52.1 | +14.6 [-52.1, +47.9] | 0.12 | -0.22 | 0.15/-0.95 | -0.95 |
| 1943 | 0/2 | 1 | 0.04 | 0.0 | 52.8 | -52.8 | -2.31 | -2.31 | —/-2.31 | -2.74 |
| 1963 | 2/2 | 2 | 0.04 | 100.0 | 45.7 | +54.3 [+51.5, +57.1] | 1.43 | 1.43 | 1.43/— | 1.25 |
| 1964 | 3/9 | 6 | 0.17 | 33.3 | 47.6 | -14.3 [-48.8, +8.1] | -0.33 | -0.11 | 1.31/-0.99 | -2.41 |
| 1965 | 28/34 | 10 | 0.64 | 82.4 | 48.1 | +34.2 [+9.6, +51.5] | 1.05 | 1.12 | 1.64/-1.27 | -2.42 |
| 1966 | 41/81 | 14 | 1.53 | 50.6 | 47.7 | +2.9 [-20.5, +22.4] | 0.16 | 0.43 | 1.71/-1.03 | -3.05 |
| 1967 | 66/102 | 24 | 1.92 | 64.7 | 47.0 | +17.7 [-1.9, +34.6] | 0.49 | 0.64 | 1.45/-0.88 | -2.93 |
| 1968 | 126/210 | 24 | 3.96 | 60.0 | 48.9 | +11.1 [-10.4, +31.8] | 0.30 | 0.44 | 1.34/-0.98 | -3.00 |
| 1969 | 101/158 | 25 | 2.98 | 63.9 | 49.8 | +14.2 [-3.5, +29.0] | 0.46 | 0.55 | 1.43/-1.14 | -3.56 |
| 1970 | 32/79 | 17 | 1.49 | 40.5 | 49.3 | -8.8 [-21.9, +5.6] | -0.31 | -0.82 | 0.89/-2.02 | -13.12 |
| 1971 | 48/80 | 18 | 1.51 | 60.0 | 47.7 | +12.3 [+1.4, +27.6] | 0.19 | 0.35 | 1.36/-1.13 | -5.86 |
| 1972 | 107/230 | 43 | 4.34 | 46.5 | 50.4 | -3.8 [-16.4, +7.0] | 0.00 | -0.39 | 1.06/-1.91 | -17.02 |
| 1973 | 180/315 | 45 | 5.94 | 57.1 | 50.1 | +7.1 [-1.8, +15.3] | 0.30 | 1.57 | 3.52/-1.43 | -9.31 |
| 1974 | 53/91 | 27 | 1.72 | 58.2 | 48.9 | +9.3 [-3.8, +20.5] | 0.22 | 0.20 | 0.88/-0.92 | -3.02 |
| 1975 | 98/188 | 34 | 3.55 | 52.1 | 45.0 | +7.2 [-2.9, +17.2] | 0.05 | 0.27 | 1.35/-0.91 | -3.38 |
| 1976 | 132/218 | 39 | 4.11 | 60.6 | 47.2 | +13.3 [+5.6, +21.7] | 0.39 | 0.35 | 1.22/-1.10 | -7.58 |
| 1977 | 65/130 | 26 | 2.45 | 50.0 | 49.2 | +0.8 [-11.1, +16.9] | 0.00 | -0.34 | 0.86/-1.61 | -9.67 |
| 1978 | 77/155 | 35 | 2.92 | 49.7 | 49.4 | +0.2 [-9.2, +11.4] | 0.00 | 0.04 | 0.91/-0.85 | -5.17 |
| 1979 | 78/168 | 32 | 3.17 | 46.4 | 51.2 | -4.8 [-19.9, +9.8] | -0.05 | 0.32 | 1.55/-0.80 | -3.61 |
| 1980 | 60/90 | 26 | 1.70 | 66.7 | 48.4 | +18.3 [+2.4, +32.8] | 0.46 | 0.11 | 0.88/-1.38 | -5.65 |
| 1981 | 49/113 | 32 | 2.13 | 43.4 | 50.5 | -7.1 [-17.5, +4.8] | -0.09 | 0.05 | 1.22/-0.86 | -3.44 |
| 1982 | 58/118 | 39 | 2.23 | 49.2 | 50.9 | -1.7 [-12.9, +10.4] | 0.00 | 0.10 | 0.90/-0.70 | -2.83 |
| 1983 | 71/129 | 32 | 2.43 | 55.0 | 48.5 | +6.5 [-6.7, +19.4] | 0.05 | -0.02 | 0.81/-1.01 | -9.25 |
| 1984 | 67/127 | 43 | 2.35 | 52.8 | 49.8 | +3.0 [-6.9, +11.9] | 0.07 | -0.01 | 1.01/-1.28 | -13.48 |
| 1985 | 49/91 | 24 | 1.72 | 53.8 | 48.8 | +5.0 [-8.8, +17.1] | 0.09 | 0.25 | 1.12/-0.78 | -5.27 |
| 1986 | 99/157 | 35 | 2.96 | 63.1 | 52.4 | +10.7 [-2.2, +22.9] | 0.44 | 0.50 | 1.55/-1.28 | -4.40 |
| 1987 | 168/237 | 42 | 4.47 | 70.9 | 45.0 | +25.9 [+15.1, +36.3] | 0.59 | 0.61 | 1.47/-1.51 | -9.47 |
| 1988 | 247/308 | 38 | 5.81 | 80.2 | 40.9 | +39.3 [+26.7, +48.6] | 0.88 | 1.13 | 1.62/-0.94 | -3.96 |
| 1989 | 86/151 | 36 | 2.85 | 57.0 | 51.4 | +5.5 [-6.1, +17.6] | 0.31 | -0.04 | 1.05/-1.69 | -7.30 |
| 1990 | 127/233 | 48 | 4.40 | 54.5 | 52.1 | +2.4 [-5.7, +9.9] | 0.11 | 0.25 | 1.14/-0.90 | -8.13 |
| 1991 | 145/248 | 41 | 4.68 | 58.5 | 51.9 | +6.6 [-1.8, +14.2] | 0.21 | 0.37 | 1.16/-0.78 | -5.63 |
| 1992 | 138/244 | 47 | 4.60 | 56.6 | 51.7 | +4.9 [-4.9, +14.2] | 0.17 | 0.14 | 1.02/-1.02 | -4.09 |
| 1993 | 112/197 | 33 | 3.72 | 56.9 | 50.2 | +6.7 [-3.4, +17.2] | 0.23 | 0.15 | 1.16/-1.26 | -6.46 |
| 1994 | 109/190 | 39 | 3.58 | 57.4 | 49.9 | +7.5 [-1.7, +16.2] | 0.25 | 0.20 | 1.24/-1.24 | -7.30 |
| 1995 | 125/213 | 42 | 4.02 | 58.7 | 48.2 | +10.4 [-0.3, +21.4] | 0.35 | 1.34 | 3.04/-1.07 | -3.87 |
| 1996 | 141/240 | 49 | 4.53 | 58.8 | 52.2 | +6.6 [-2.0, +15.4] | 0.15 | 0.31 | 1.01/-0.72 | -3.77 |
| 1997 | 144/277 | 46 | 5.23 | 52.0 | 50.7 | +1.3 [-7.8, +9.7] | 0.10 | 0.12 | 1.14/-0.99 | -7.10 |
| 1998 | 203/347 | 42 | 6.55 | 58.5 | 53.6 | +4.9 [-4.4, +13.2] | 0.24 | 0.27 | 1.11/-0.95 | -3.81 |
| 1999 | 117/234 | 38 | 4.42 | 50.0 | 54.7 | -4.7 [-13.5, +4.1] | 0.02 | 0.05 | 0.86/-0.80 | -8.88 |
| 2000 | 148/244 | 37 | 4.60 | 60.7 | 53.7 | +6.9 [-2.9, +16.9] | 0.27 | 0.21 | 1.06/-1.10 | -11.53 |
| 2001 | 111/228 | 46 | 4.30 | 48.7 | 53.1 | -4.5 [-14.0, +5.1] | 0.00 | -0.07 | 0.92/-1.03 | -6.83 |
| 2002 | 125/239 | 48 | 4.51 | 52.3 | 49.7 | +2.6 [-4.9, +9.6] | 0.11 | 0.15 | 1.04/-0.86 | -4.16 |
| 2003 | 156/290 | 49 | 5.47 | 53.8 | 49.2 | +4.6 [-3.6, +12.9] | 0.11 | 0.06 | 0.82/-0.88 | -13.29 |
| 2004 | 83/176 | 45 | 3.32 | 47.2 | 51.6 | -4.5 [-13.6, +4.4] | -0.01 | -0.03 | 1.01/-1.00 | -3.67 |
| 2005 | 122/225 | 41 | 4.25 | 54.2 | 51.9 | +2.3 [-6.0, +10.1] | 0.10 | 0.06 | 0.84/-0.89 | -2.82 |
| 2006 | 145/273 | 35 | 5.15 | 53.1 | 49.7 | +3.4 [-7.8, +15.3] | 0.04 | -0.03 | 0.86/-1.05 | -4.40 |
| 2007 | 181/309 | 46 | 5.83 | 58.6 | 50.6 | +8.0 [+0.8, +15.3] | 0.23 | 0.20 | 0.99/-0.93 | -3.60 |
| 2008 | 119/267 | 40 | 5.04 | 44.6 | 52.8 | -8.3 [-16.6, +0.9] | -0.17 | -0.30 | 1.03/-1.38 | -6.84 |
| 2009 | 53/97 | 32 | 1.83 | 54.6 | 51.1 | +3.5 [-10.2, +16.2] | 0.15 | -0.07 | 0.59/-0.87 | -3.17 |
| 2010 | 114/188 | 42 | 3.55 | 60.6 | 47.1 | +13.5 [+3.5, +23.4] | 0.37 | 0.61 | 1.51/-0.81 | -5.40 |
| 2011 | 132/214 | 42 | 4.04 | 61.7 | 52.3 | +9.4 [-3.0, +21.1] | 0.43 | 0.39 | 1.22/-0.97 | -3.77 |
| 2012 | 65/135 | 30 | 2.50 | 48.1 | 50.2 | -2.1 [-15.0, +11.3] | 0.00 | 0.19 | 1.09/-0.68 | -2.02 |
| 2013 | 82/127 | 35 | 2.40 | 64.6 | 52.2 | +12.4 [-2.1, +24.2] | 0.43 | 0.62 | 1.21/-0.52 | -1.75 |
| 2014 | 112/162 | 38 | 3.06 | 69.1 | 52.8 | +16.4 [+1.4, +27.3] | 0.49 | 0.52 | 1.26/-1.18 | -6.48 |
| 2015 | 78/122 | 24 | 2.30 | 63.9 | 53.5 | +10.5 [-4.2, +23.1] | 0.33 | 0.27 | 1.01/-1.02 | -9.74 |
| 2016 | 50/72 | 23 | 1.36 | 69.4 | 52.4 | +17.0 [+5.6, +29.7] | 0.47 | 0.46 | 1.15/-1.13 | -4.83 |
| 2017 | 39/50 | 15 | 0.94 | 78.0 | 54.0 | +24.0 [+5.5, +36.9] | 0.55 | 0.79 | 1.23/-0.77 | -4.29 |
| 2018 | 57/91 | 17 | 1.72 | 62.6 | 54.1 | +8.5 [-8.4, +21.5] | 0.37 | 0.26 | 1.20/-1.30 | -5.97 |
| 2019 | 30/56 | 21 | 1.06 | 53.6 | 48.0 | +5.6 [-9.8, +21.7] | 0.14 | -0.16 | 0.83/-1.40 | -3.35 |
| 2020 | 36/99 | 18 | 1.87 | 36.4 | 53.3 | -17.0 [-29.8, +0.4] | -0.38 | -1.35 | 0.73/-2.54 | -11.12 |
| 2021 | 5/14 | 7 | 0.26 | 35.7 | 54.5 | -18.8 [-48.7, +18.7] | -0.40 | -0.32 | 0.95/-1.02 | -1.89 |
| 2022 | 9/17 | 6 | 0.32 | 52.9 | 53.6 | -0.7 [-29.8, +29.9] | 0.30 | -0.17 | 1.06/-1.55 | -3.23 |
| 2024 | 2/2 | 1 | 0.04 | 100.0 | 53.6 | +46.4 | 1.53 | 1.53 | 1.53/— | 1.46 |
| 2025 | 21/37 | 7 | 0.70 | 56.8 | 54.3 | +2.4 [-31.9, +26.1] | 0.37 | -0.47 | 1.11/-2.53 | -7.32 |
| 2026 | 16/22 | 8 | 0.42 | 72.7 | 54.4 | +18.3 [+0.8, +45.2] | 0.86 | 0.89 | 1.52/-0.78 | -2.31 |

</details>
