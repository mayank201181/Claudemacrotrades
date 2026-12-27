- **Japan and Hong Kong reverted against VIX through different legs.** Over 21 sessions the top-decile Nikkei VI spread narrowed 2.16 points on average as Nikkei VI fell 2.88. The bottom-decile VHSI spread narrowed 3.11 as VIX fell 4.01 and VHSI fell 0.90.
- **Full convergence was a minority outcome.** Only 48 of 124 Japanese entries reached the starting median. After the 2 August 2024 signal it widened another 36.45 points in one session.
- **Korea was the 2026 exception.** VKOSPI fell short of subsequent KOSPI 200 volatility on 143 of 219 completed starts. Its median gap was −5.51 points against +1.21 since 2019.
- **A rally with higher implied gave little warning.** It happened on 27% of up days in Seoul, Taipei and Tokyo versus 18% in the US. Later Asian cash returns held up. The indices cannot identify call demand.
- **No current state earned A or B.** Seven of 316 historical tests earned A, three involving Asia, all three relative to VIX. These are index levels. None is an executable option price or return.

## What closed the spread

At each local close subtract VIX from the last **earlier US date**, at most five calendar days old. Count fresh entries into the top or bottom tenth of the spread’s preceding three years. Fix the target at that day’s historical median. Positive contributions below move towards it. For a low spread, a fall in VIX helps and a fall in local IV hurts.

![Contributions from local volatility and VIX, complete paths and halfway times](relative.png)

| Entry | Mean narrowing by day 5 / 21 | Extra vs usual, through 2018 / since | Extra vs matches | Full hits / paths | Median sessions to full hit | P90 widening first | Grade, q |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nikkei high | 1.39 / 2.16 | 2.97 / 1.29 | 1.04 | 48 / 124 | 7 | 8.52 | A, .039 |
| VHSI low | 2.04 / 3.11 | 2.54 / 1.66 | 1.68 | 49 / 99 | 8 | 5.44 | A, .039 |
| VKOSPI high | 0.76 / 1.80 | 0.04 / 1.85 | 0.04 | 46 / 103 | 9 | 5.35 | B, .418 |
| India high | 0.80 / 2.89 | 1.84 / 0.28 | 0.12 | 24 / 43 | 13 | 9.26 | B, .158 |
| VHSI high | 1.47 / 2.89 | 1.19 / 1.84 | 1.00 | 30 / 77 | 7 | 4.18 | B, .595 |
| Nikkei low | 1.45 / 2.23 | 1.59 / 1.49 | 1.61 | 52 / 129 | 7.5 | 5.12 | B, .793 |
| VKOSPI low | 1.71 / 2.85 | 1.14 / 2.55 | 1.51 | 57 / 112 | 11 | 5.38 | B, 1.000 |
| India low | 2.44 / 4.01 | 2.88 / 2.53 | 2.52 | 56 / 120 | 10 | 6.97 | B, .598 |

- **Japan high.** The spread narrowed on 71.0% of entries against 59.2% of 1,491 eligible upper-half dates. The mean excess was 1.54 points, 1.48 excluding 2026 and 2021, 1.61 excluding 2008 and 2020, and 0.92 across 42 disjoint windows. The later matched advantage was just 0.69. The US leg subtracted 0.72 from the local decline.
- **Hong Kong low.** Narrowing occurred on 85.9% of 99 entries. The mean excess was 1.91 points, 1.52 excluding the best two years, 2.18 excluding 2008 and 2020, and 2.20 on 46 disjoint windows. Matched support covers 97 dates. A forecast of higher VHSI would have got the mean direction wrong.
- **The two legs can tell different stories even within one market.** VIX contributed more than local IV on all four low-spread samples. At the upper edge it supplied 1.68 of Korea’s 1.80 points. Excluding the best two years leaves just 0.05 excess there and −0.07 in India.
- **Pooled high spreads** beat their own upper-half means by 1.24 points on 339 distinct dates, 1.00 before 2019 and 1.36 since. They beat matches by 0.54 (A, q .063). This overlaps the four country tests.
- **Timing matters.** The VIX mark is older. A US catch-up can look like Asian mean reversion. Halfway took four sessions among hits in both A markets, yet 10% of paths widened at least about 6.08 points in Japan or 4.22 in Hong Kong first. After the 2 August 2024 entry the Japanese spread took 18 sessions to get halfway and ended only 4.99 points narrower.
- The chart measures halfway. The table measures a full touch. Widening runs to first touch or day 21 on a timeout. Times exclude misses. Missing intermediate marks exclude a path from hit statistics, while observed endpoints still count. [All entries](relative_paths.csv) · [Periods and legs](relative.csv)

## Who paid the largest premium

Premium means IV at the close less annualised root mean square log returns over the **next** 21 local cash sessions. Positive means implied exceeded subsequent realised. Index maturities around 30 calendar days do not always span 21 sessions. All gaps are in annualised volatility points.

- **Same 1,918 dates**, 25 November 2016 to 20 November 2026. VIX led at +4.74, followed by VSTOXX +4.56 and VXN +4.17. Asia ranked Nikkei +3.87, Taiwan +3.80, India +3.31, Hong Kong +2.79, Australia +1.80 and Korea +1.47. Since 2019 Taiwan edged Japan +3.95 to +3.81 on 1,517 common dates. China lacks continuous comparable history.
- Across Asia the average fraction with a positive gap was 75.3% over 4,797 dates (B, q .595). VIX at 84.2% and VXN at 79.0% earned A (both q .068). The timing test re-pairs each IV with shifted forward RV. It asks more than whether the median was positive.

![Median premiums, worst month and marks before shocks](premium.png)

| Shock | Last mark before the month | Median of starts inside the month |
|---|---|---|
| August 2015 | Nikkei −12.95, India −10.89, VXN −16.84 | Shortfall persisted at −16.50, −12.21 and −18.07 respectively |
| March 2020 | India −58.21, Australia −54.00, VIX −54.43, VHSI −13.04 | India −13.74 and Australia −15.28. VIX flipped to +6.55 and VHSI to +15.55 |
| August 2024 | Nikkei −43.23, Korea −23.01, Taiwan −18.08, Hong Kong +5.25 | All four positive at +3.92, +3.03, +3.52 and +4.31 |
| 2026 | Korea began with +3.15 at the last 2025 mark. Its 29 January start missed by 38.62. Taiwan missed by 34.62 on 28 October | Korea’s February median was −31.05, July −16.31 and August +20.50. Taiwan’s November median was −17.84 |

**Korea had the only negative 2026 median.** Its last completed start was 24 November. A −5.08 point mean deviation looked extreme (p .007) but q was .158 and one year cannot establish recurrence (C). Many consecutive starts contain the same shock. December outcomes are pending. [Each year](by_year.csv) · [Worst months](by_month.csv) · [Fixed windows](shocks.csv) · [Full and joint samples](premium.csv)

## When high implied volatility fell short

**A high mark after a sell-off did not cover the additional movement as well as usual.** Across 615 Asian dates the mean premium was 0.99 points below normal and 1.00 below matched days. The frozen prediction was higher. Its reversal gets D, with no discovery claim for the opposite direction.

| Asian state | Dates | Median vs normal | Mean excess through 2018 / since | Vs matches | Grade |
|---|---:|---:|---:|---:|:---:|
| Loss of at least two normals | 615 | 2.62 / 2.94 | −0.81 / −1.16 | −1.00 | D |
| Five-session melt-up | 636 | 2.90 / 2.94 | +0.40 / −0.28 | −0.13 | C |
| 21 sessions without a big day | 3,057 | 3.02 / 2.94 | +0.28 / −0.04 | +0.38 | C |
| Top tenth of own year | 1,282 | 3.92 / 2.88 | +0.75 / −0.68 | −0.14 | D |
| Bottom tenth | 1,916 | 2.11 / 2.88 | −0.61 / −1.25 | −2.25 | B |
| Cash and IV up | 2,241 | 3.07 / 2.94 | +0.08 / −0.18 | −0.54 | D |
| Local election or count | 22 | 3.89 / 3.06 | +3.06 / +1.79 | +1.53 | C |
| US federal election | 10 | 2.55 / 2.94 | +0.43 / −0.39 | −0.58 | C |
| Budget | 14 | 1.93 / 2.85 | +1.42 / −1.32 | −0.95 | D |
| Lunar New Year | 18 | 2.14 / 2.94 | +1.58 / −1.83 | +1.10 | C |
| Central bank | 532 | 2.83 / 2.94 | −0.18 / −0.32 | −1.00 | D |

- The top decile’s attractive median hid a negative later mean effect. Japan retained +1.95 since 2019 and Korea fell to −2.04. China 50 ETF QVIX in its top tenth **and above recent RV** was the lone outright state through the cut (+5.63, q .079). All 73 starts were after 2018. Grade B. Its last mark is stale.
- Elections look best but only nine Asian dates precede 2019. Ahead of Indian counts, the 9 May 2014, 16 May 2019 and 28 May 2024 starts returned gaps of +22.08, +10.16 and −4.20. Three cases, one-sided p .096. India’s ten February budgets averaged just +0.06 above normal.
- Event windows use the first paired close in the seven days before a known date. Coverage varies sharply. The Fed proxies for Hong Kong, and the Asian policy count includes only three Taiwan signals. [Advance notices](calendar.csv) · [Outcomes](event_outcomes.csv) · [All sparse cases](thin.csv)

## When both spot and IV rose

| Cash market | Joint rises / up days | Share of all days | Median 21-session cash vs all up days | Median IV change vs all up days | Cash round trip | Cash median less cost |
|---|---:|---:|---:|---:|---:|---:|
| KOSPI | 598 / 2,225 | 14.3% | +0.42% / +0.61% | +0.15 / −0.02 | 0.20% | +0.22% |
| KOSPI 200 | 589 / 2,206 | 14.1% | +0.46% / +0.70% | +0.17 / −0.02 | 0.20% | +0.26% |
| TAIEX | 362 / 1,342 | 14.9% | +1.44% / +1.60% | +0.74 / +0.27 | 0.20% | +1.24% |
| Nikkei 225 | 566 / 2,094 | 14.4% | +1.70% / +1.21% | +0.19 / −0.15 | 0.12% | +1.58% |
| S&P 500 | 583 / 3,191 | 10.0% | +1.08% / +1.26% | +0.30 / +0.04 | 0.12% | +0.96% |

- Across 1,224 Asian dates there was little evidence of a cash warning. Since 2019 the mean cash return was 0.13 percentage points above the up-day average. Versus matches across both eras, IV rose an extra 0.95 points and a subsequent two-normal loss was 4.6 percentage points more frequent. On disjoint windows these shrank to 0.02 points and 0.2 percentage points (q .595 and 1.000 for the primary tests).
- Even the 26 KOSPI rallies with a two-normal IV jump give a misleading −0.81% cash median. The mean excess went from −2.60 percentage points through 2018 to +1.11 since. Taiwan’s matched big-fall differential flips from +34.4 to −9.3 percentage points, with only 71 early matches.
- **The US exception is fragile.** VIX rose an extra 0.53 points after a joint rise (A, q .039), but the estimate became −0.14 on disjoint windows and −0.07 versus later matches. A volatility index alone cannot separate calls, puts, skew and quote width.
- Cash figures are log changes from descriptive marks. Some IV closes arrive later. Starting one close later, median cash after costs stayed positive for all five. [One, five and 21 sessions](spot_vol.csv) · [Cost assumptions](costs.csv)

![Frequency of joint rises and outcomes against earlier matched up days](spot_vol.png)

## The overnight exposure

**Korea lost the most apparent cover.** VKOSPI squared exceeded subsequent day-only variance on 91.5% of windows, but day plus overnight on 66.8%. Adding the gap exhausted the cushion on 1,014 of 4,114 starts. Hong Kong had a larger variance share overnight but fewer reversals of cover.

| IV series | Gap share | Day covered | Day + gap covered | Close-to-close covered |
|---|---:|---:|---:|---:|
| Nikkei VI | 38.4% | 93.9% | 85.0% | 76.4% |
| VKOSPI on KOSPI 200 | 42.4% | 91.5% | 66.8% | 67.2% |
| VHSI | 46.0% | 94.7% | 76.6% | 73.8% |
| India VIX | 22.6% | 89.7% | 78.8% | 79.9% |
| A-VIX | 2.1% | 76.1% | 75.0% | 72.1% |
| VIXTWN | 29.2% | 91.0% | 85.5% | 80.1% |
| SSE iVX | 15.8% | 72.8% | 69.6% | 69.9% |
| 50 ETF QVIX | 23.9% | 83.9% | 75.9% | 77.0% |
| VIX | 12.2% | 89.1% | 86.5% | 84.2% |
| VXN | 33.3% | 90.5% | 78.5% | 79.0% |
| VSTOXX | 9.7% | 88.2% | 85.7% | 79.7% |

- Share = sum of squared gaps divided by the sum of squared gaps and squared intraday moves on IV-paired sessions. Coverage uses complete forward windows. **A close-only hedge spans the whole next return.** A rebalance at the open comes after the gap. The close-to-close square includes twice the gap times the intraday move, 17.6% of Japanese and 22.8% of Taiwanese close-to-close variance in aggregate.
- The ASX open equalled the prior close 2,596 times in 3,495 observations. Dropping those raises its gap share to 10.3%. SPX has 868 such opens. Treat both as index construction warnings. A trailing gap share of at least half preceded a 0.31 point smaller Asian premium, fading to +0.02 on disjoint windows (B, q 1). [Full accounting](overnight.csv)

## FX and the curve

| Five-session divergence | FX jump → excess local IV change | IV jump → excess FX realised change |
|---|---:|---:|
| USDJPY and Nikkei VI | +0.19 on 688 (B) | +0.22 on 135 (C) |
| USDKRW and VKOSPI | −0.75 on 76 (D) | +0.81 on 13 (C) |
| USDTWD and VIXTWN | −0.64 on 86 (D) | +0.02 on 14 (C) |

- **Neither reliably led.** A jump means five-session FX realised up at least 50% from the prior five or local IV up at least 20%, with the other up at most 10%. Effects compare the next five sessions against all eligible quiet-follower dates. The yen result reverses to −0.09 on disjoint windows (q .908 on the primary test). Clean KRW and TWD NY closes start only in March 2024. [Five and 21 sessions](currency.csv) · [Separate clocks](currency_dates.csv)
- **VX inversion forecast a VIX fall but barely changed the average premium.** Across 888 completed inverted starts, VIX fell 3.67 points against a 0.75 rise on 4,579 nonnegative slopes. Excess against all slopes was −3.71 (A, q .039), −3.41 versus matches. Mean premium was +3.53 against +3.48 despite medians of +6.00 and +4.24 (gap test D, q 1).
- European inversion preceded a 1.74 point fall versus a 0.81 rise (622 vs 1,617, B, q .908). The FVS archive ends in March 2024. It supplies adjacent months, sometimes further out, lagged to the next available European observation. No verified free two-expiry Asian history was available. [Term bins](term.csv) · [Serial changes](vol_rolls.csv)

## Last closes through 25 December 2026

- **Japan, 25 Dec.** Nikkei VI 21.21 was in the bottom 1% of the past year’s prints but at the 54th percentile over ten years, 5.05 points below recent RV. The 63 comparable starts had a +3.33 median forward premium against +3.90 normally (C).
- **Korea, 24 Dec.** VKOSPI 41.00 was at the 14th percentile over one year and the 91st over ten, 11.44 below recent RV. Its 848 comparable starts gave +2.21 against +1.67 (D). That broad cell includes much quieter regimes. It provides little evidence that December repeated February’s shortfall.
- [Nine populated states and two empty China records](vol_state.json) · [Latest scheduled sessions, stamps and sources](today.json). SSE iVX stopped on 14 February 2018. The separate QVIX archive ends on 18 November 2026.

## How much weight to give the letters

- [Frozen design](frozen.md) · [316 tests](tests.csv) · [Two periods](periods.csv) · [Earlier evidence](prior_research.csv) · [Coverage and blind replication](completeness.md).
- Each date counts once. Effects subtract each market’s own era mean before pooling. Median comparisons use raw outcomes. Five earlier, completed non-event matches use local risk and lagged cross-market conditions. Prior dates may recur. An outcome spanning the split is excluded.
- One-sided 2,000 shared calendar shifts within eras, then Benjamini–Hochberg at 10% across all 316 rows. Eight cleared the cut. A also requires direction in both periods and superiority to matches. B meets two conditions, C is descriptive and D reverses in the later period. Totals were 7 A, 51 B, 145 C and 113 D.
- **A does not mean two independent discoveries.** Japan high and Hong Kong low had just 18 and 28 early dates. Their early rotation p-values were .584 and .583, both .002 since 2019. Rotations retaining under half the events count against the hypothesis. This also penalised Japan low, where 1,750 usable shifts alone give p .0006 versus .125 under the rule. The rule and the grades stay fixed.
- All seven As survived each feasible [class omission](class_drops.csv). Removing either equity or volatility makes the question undefined. Losing the Japanese local contribution or the Hong Kong US contribution on new disjoint dates would undermine the two strongest Asian readings. These data say nothing directly about current positioning, dealer inventories or achievable option costs.
