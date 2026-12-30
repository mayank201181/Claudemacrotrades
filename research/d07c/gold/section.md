# Gold into January

**Lean long. Pass at the model price.** The yield filter picked five winners in the nine recent Decembers. The trade-off is fewer opportunities, a weak historical result at longer survey horizons and an expensive payout cap. I would consider a small 29 January 2027 XAUUSD 100% / 104% call spread only at an all-in debit of one third of width or less. At that limit the loss is 1.33% of spot notional for at most 2.67% upside, or 2R. The [joint verdict](../verdicts.md) lowers the original B to C. The primary’s unadjusted p of .00014 becomes .141 in the expanded family.

## The setup on Monday 21 December

- **The yield condition is met.** Friday 18 December’s US 10y real yield closed at 2.84%, 23 bp above 17 September and 4 bp below 18 November. Friday is the strictly prior reading for Monday’s still-unobserved GC close. The test exits on January’s last close. A later yield mark cannot reclassify this year. I would stand down if real yields close above 2.95% and GC below $3,627.70, the December extremes through Friday. This veto is discretionary.
- **The price setup is different.** GC closed at $3,677.90, below its 50- and 200-day means and down 1.76% over five sessions. In all four earlier cases with yields up over 63 sessions but down over 21, the 21-session gold z-score was above +1. Friday’s was −0.12. Monday would need a close above roughly $3,931.63 to match. The [CFTC futures report](https://www.cftc.gov/files/dea/history/fut_disagg_txt_2026.zip) for 16 December, available on 18 December, put COMEX managed money net long 106,910 contracts, the 27th percentile in three years. The [net share of open interest](../positioning.md) was 29.26%, the 49th percentile. A forced chase is a weak basis for the trade.
- **Price is the constraint.** Friday’s GVZ of 27.12 was at the 84th percentile in three years, below 33.39% trailing GC volatility. At that flat vol a 39-day spread costs 1.63% including an assumed 5 bp charge, 29.9 bp over budget. Best case is +2.37% or 1.45R. Hitting the limit at fixed 27.12 ATM requires selling the 104% strike at 29.58 vol, 2.46 points over ATM. With flat skew the lower-vol solution is 13.12. These are model hurdles. GVZ references 30-day GLD options, and the actual January XAU smile is unobserved. [Current marks and model](current.csv) · [Cboe methodology, AU07](../literature/sources.csv)

## Does the yield filter add anything?

Long nearby GC at the last close before 22 December through January end, less $0.4828/oz. Apply the prior 63-mark real-yield test to **the same Decembers** in every column. Each cell gives net wins / n and mean. The lift compares the active windows with all windows, in percentage points. D07 already examined the recent years.

| Entry years | Rising | Flat or lower | Every December | Lift | Exact label p | Rotation p |
|---|---:|---:|---:|---:|---:|---:|
| 2000–16 | 9/10 +5.16% | 3/7 +2.29% | 12/17 +3.98% | +1.18 | .176 | .294 |
| 2017–25 | 5/5 +6.19% | 2/4 +1.39% | 7/9 +4.06% | +2.14 | .040 | .111 |
| 2000–25 | 14/15 +5.51% | 5/11 +1.96% | 19/26 +4.01% | +1.50 | .046 | .077 |

![Annual net gold returns, the 126 possible five-of-nine December sets, and the yield filter’s incremental return across peers.](../charts/gold.png)

- **Capital use matters.** Five of 126 ways to select five of the nine recent December windows earned at least +6.19%. Rotating the labels to keep runs intact leaves nine possibilities and one as good, the smallest attainable p of .111. Holding zero-return cash in skipped years reduces the nine-year average contribution to +3.44% per December opportunity versus +4.06% always long. The case is stronger for concentrating risk than increasing total P&L. [Calendar comparisons](filter.csv)
- **Timing is a different test.** The [exact check of D07b’s timing test](matched_exact.csv) drew from 105 other December dates across 139 date and holding-length combinations, matched on weekday and length. Of 24,033,240 sets, 2,029,948 matched or beat the held gain, p = .0845. Fifty-six dates overlap an actual hold. The [seeded tests](primary.csv) reproduce p = .071 matched and .027 shuffled. The held mean (+6.19%) and median (+5.68%) pass H. The pair of nulls misses N. [Selection replay](../selection/summary.csv) puts the main signal at the 86th percentile against the best item across D07’s recorded scan, p = .141. The percentile falls to 29.9 when resampling centered annual blocks. The [ranking approximation](../selection/protocol.md) matters.
- **Positive neighbours are common.** All 80 close alternatives earned a positive held mean, covering 62 distinct combinations of timing and held years, but just 15 distinct sets of years. On a common 2017–25 cut, 71 had at least three observations and all 71 also beat their own unconditional December average. Of 6,125 grid rows, 3,248 of 3,250 with three or more held observations were positive. On the common cut, only 1,999 of 2,625 eligible rows beat their calendar. [Counts](plateau.csv) · [All 6,238 rows](variants.csv.gz)

## How much discretion would explain the rate result?

**Keeping the entry and exit fixed, the apparent 4% result becomes a one-in-four occurrence with just 35 choices of yield lag and threshold.** This [post hoc check](search_design.md) holds all GC returns and price screens at their actual dates. Reassign the nine annual yield histories in every possible order, moving every included rate measure together. For each choice, compare the selected years with all subsets of the same size on that calendar and price screen. Ask how often the best choice reaches the primary's one-sided tail of 5/126 or smaller.

![The probability of finding a result at least as unusual as the primary rises from 4.0% for a fixed rule to 24.9% with 35 yield choices, 73.0% with timing choices and 81.0% across the gold grid.](../charts/gold_search.png)

- Across the full grid, 293,808 of 362,880 assignments scored at least as well as the **primary**. The **best** observed row itself achieved 1/126. It too was matched by 99,452 assignments, or 27.4%. The test preserves the season by construction. It asks how much weight to place on the filter once dates and thresholds are flexible. The D07 replay addresses a different choice, selecting across topics.
- The test conditions on a previously seen period starting with the first held year. Changing Fed, dollar and volatility regimes can link rates and gold. Treating all nine yield histories as interchangeable can break those links. With the circular order preserved, one of nine rotations clears the primary threshold at fixed dates, even with 35 yield choices. Eight of nine do so when all price and timing screens are available. These comparisons do not change the grade.
- The two capped call-spread rows passing global BH both reach full width in five of five recent signal years and six of nine Decembers. On that common period **five out of 126** subsets do at least as well for either series using the actual modeled debits. They share the same five capped payouts and assumed debits, so the two tails give one piece of evidence. Their separate BH tests use each series' own split and a t-statistic against zero, which is flattered by the payout cap.

[All 6,125 existing rows](yield_trials.csv.gz) · [Menu results](yield_search.csv) · [Exact counts](yield_counts.csv) · [Capped payoffs](yield_spreads.csv) · [Code](../code/gold/search.py)

## Historical challenge

The full 1975–99 test uses daily H.15 nominal 10y minus the Philadelphia Fed Survey of Professional Forecasters’ one-year expected GNP/GDP price growth. A within-edition ratio of median forecast levels avoids changes of index base. It reproduces all 100 quarterly INFPGDP1YR readings to four decimals. A 63-calendar-day lag from quarter-end puts Q2 and Q3 at the September and December marks. Dates before 1990Q2 remain uncertain and the 1990Q2 survey was retrospective. The measure captures a much shorter inflation horizon than TIPS. [Survey vintages and outcomes](survey.csv.gz) · [Tenor checks](long_surveys.csv)

| London PM window, net | Covered years | Rising wins / n | Mean | Median |
|---|---:|---:|---:|---:|
| SPF one-year price index, 1975–99 | 25 | 6/11 | +4.03% | +0.11% |
| SPF ten-year CPI, release dates 1992–99 | 8 | 2/5 | −0.01% | −1.11% |
| Michigan five-to-ten years, 1981–99 with gaps | 17 | 1/6 | −1.91% | −1.64% |
| Blue Chip ten-year CPI, 1984–90 | 7 | 0/1 | −5.03% | −5.03% |
| Blue Chip ten-year GNP prices, 1980–82 | 3 | 0/1 | −11.96% | −11.96% |

- Excluding December 1979 (+37.97%) takes the SPF one-year mean to +0.64%. Fixed April won 5/11 with a −1.56% median. Earlier still, 1969–74 supplies only one rising case under the shorter-data convention, 1971 at +8.76%. The fitted TIPS overlap in 1999 earned +0.11% on London PM.
- **Weak identification.** Over 1999–2025 the one-year SPF proxy agreed with TIPS on 19/27 rise classifications, the ten-year SPF on 18 and Michigan on 16. Blue Chip and Michigan were [supplementary](long_survey.md), added after observing the first tests. They lack precise daily releases, share the same gold returns and cover different years. Michigan excludes the 1979 surge for stale survey inputs. A longer expectation horizon alone cannot resolve the discrepancy.
- [Prior work](../prior_research.csv) establishes seasonal patterns and short-horizon survey forecasting value. The [review](../literature/section.md) notes a weaker recent real-yield link and inflation risk premia in nominal yields. It provides no independent validation of this joint rule.

## Transfer and loss budget

Use exactly the same USD real-yield signals and dates. Every recent benchmark covers all nine 2017–25 entries. Correlated metal exposures cannot multiply the sample size.

| Asset | 2000–25 filtered wins / n | Filtered mean | 2017–25 filtered | Recent all | Recent lift, pp |
|---|---:|---:|---:|---:|---:|
| Silver nearby | 10/15 | +5.78% | 4/5 +8.03% | +4.60% | +3.43 |
| PHLX Gold/Silver miners | 13/15 | +8.81% | 5/5 +9.16% | +3.82% | +5.34 |
| GC in EUR | 13/15 | +5.30% | 5/5 +4.51% | +3.44% | +1.06 |
| GC in JPY | 14/15 | +4.96% | 5/5 +4.02% | +3.35% | +0.67 |
| GC in AUD | 13/15 | +4.51% | 5/5 +2.56% | +2.87% | −0.30 |

- **Currency matters.** GC and 17:00 New York FX have different clocks. On synchronized OANDA spot, recent lift was +2.61 pp in USD and just +0.15 pp in AUD. The fixed-April check on 13 available GC signals won 11 with a +5.25% mean. Nearby rolls, funding and staggered closes limit direct translation. [Transfers](transfer_summary.csv) · [April marks](fixed_contract.csv)
- **Close-to-close risk.** Across the 15 main signals, entry-relative MAE had median −0.82%, 10th percentile −2.94% and worst −5.03%. Eleven dipped, ten regained entry after their trough within four sessions, median one. The 2010 entry stayed underwater for 19 consecutive closes and ended −3.95% net. The worst peak-to-trough loss was −10.78% on 30 January 2026 alone, even though that trade finished +8.14% net. [Paths](paths.csv) · [Distribution](risk.csv)
- **Capped payoff.** The modeled 100/104 spread made money on 13/15 signals, averaging +1.72% of notional and +1.19R. Three entries used trailing RV20 plus three vol points before GVZ history. All five recent trades reached full width, averaging +1.92R. Only two of 15 met the proposed debit limit. The backtest prices every signal and cannot establish the performance of waiting for that price. [Model terms](options.csv) · [Expiry results](option_summary.csv)

![Gross GC paths after each signal and model call spread debits relative to the proposed price limit.](../charts/gold_paths.png)

**Grade sensitivity.** New, directly observed trades that beat both D07b nulls and retain positive held and BH results would support A if robustness holds. Losing the held mean and median while both other gates fail would cut the grade to D. Recovering either failed gate would restore B.

## Sources wanted

- The Cboe GVZ historical CSV returned HTTP 307 to a host outside the allowlist. The redirect was left untouched. The independent Yahoo index series supplied GVZ. Historical January XAU option smiles, actual crossable premiums, uniform recent April GC marks, verified early survey timestamps and real-time TIPS vintages remain unavailable.
- [Dated additional receipts](sources.csv) · [Shared receipts](../sources/market.csv.gz) · [Coverage](panels.csv) · [Rules](definitions.md) · [Replay and units](README.md)
