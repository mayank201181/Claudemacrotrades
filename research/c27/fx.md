# EURAUD over the year turn

**Grade C. A real sample pattern fails both gates.** The earlier history gives 11 declines in 20 turns, close to its 49.1% matched rate. Searching the same 45 crosses on random dates produces at least 16 hits in 21 years more than half the time. The interesting feature is the switch in the USD leg carrying the average move. [Prior evidence](prior.md) gives a reason to expect fragile liquidity. The directional mechanism remains unknown.

![Annual outcomes, contributions and best hit count across 45 pairs](charts/euraud.png)

## What can be reproduced from C18

December names the turn. The entry is the first complete observed close after 25 December. The split and exit use the last close by 31 December and 8 January. The [calendar](frozen.md) follows C18 for New York. Spot returns are simple percentages unless marked log. The [annual rows](tables/fx_turns.csv) show both actual dates and fixing levels.

| Sample and clock | Down | Median | Mean | Ordinary down, matched year and length |
|---|---:|---:|---:|---:|
| 1985–2004, BIS | 11/20 | −0.21% | −0.59% | 49.1% |
| 2005–25, 17:00 New York | 16/21 | −0.84% | −1.02% | 50.9% |
| 2005–14, New York | 9/10 | −1.68% | −2.09% | 52.2% |
| 2015–25, New York | 7/11 | −0.51% | −0.05% | 49.7% |

- The [signed C18 USD legs](https://github.com/mayank201181/Claudemacrotrades/blob/5ebdd803ee0c5f39d6aea6764f5180e471320acc/research/c18/tables/turns.csv) have **21** complete W1b and W2 pairs from 2005. Undo the USD-strength signs, divide gross EURUSD by gross AUDUSD and compound across halves. The [replay](tables/fx_c18_replay.csv) agrees with remeasurement to under 0.000001 bp on each full turn.
- Both 2005–24 and 2006–25 give **15/20 and −0.874%**. Deleting any one year leaves a median between −0.874% and −0.778%. The quoted −0.58% cannot be replicated from these marks. The [rolling eight-session rate](tables/fx_ordinary.csv) is 2,815/5,446 or 51.7%, falling to 2,595/5,128 or 50.6% after removing overlap with turn returns, and 327/651 or 50.2% on disjoint dates. The non-December month-end rate rounds to 53%. The basis of the original 53% is unresolved.
- A fixed eight sessions is an approximation. New York has sixteen 8-session turns, four of 9 and one of 7. BIS has eleven of 7, six of 8, two of 9 and one of 6. The [null](tables/fx_shuffle_anchors.csv) preserves each length. The 45-pair panel requires every cross to be present. The [subsample checks](tables/fx_robustness.csv) require only EURAUD.
- The [BIS series](inputs/fx_quality_sources.csv) quotes the German history in euro units at 1.95583 DEM per euro. The European Commission hour through 1998 is unverified. BIS documents 13:15 GMT for the later ECB observations. **DEM alone through December 1997 was 5/13 lower with a +0.24% median.** The 1998 transition fell 3.95%. Omitting it gives 10/19 and −0.07%. Actual EUR in 1999–2004 was 5/6 and −1.43%. Removing the two largest declines in the whole early sample gives 9/18 and −0.02%.
- This is earlier history, with some USD legs previously visible. The initial Sydney DEM column failed a [quality audit](changes.md) after scoring. Its mechanical D is quarantined. BIS was locked as the replacement before rescoring. The [independent UK daily spot check](tables/fx_uk_crosscheck.csv), hour unverified, gives 10/20 and −0.21% early. London also shows an appreciation in 1994 (+2.58%), when the raw Sydney workbook splice produced −15.58%.
- [Other clocks](tables/fx_clocks.csv) on 2005–25 give BIS 16/21 at −0.74%, Fed H.10 noon New York 16/21 at −0.82%, RBA around 16:00 Sydney 14/21 at −0.53% and UK 15/21 at −0.89%. Each uses its local session calendar. The histories cannot be counted twice.

## Selection matters more than the exact exit

The [fresh tail](tables/fx_grade.csv) is **0.377** from the sum of 20 independent Bernoulli draws with year-specific probabilities. The exact 95% binomial interval for the observed frequency is 31.5–76.9%, versus 52.8–91.8% in the spent sample. Neither interval corrects for selection.

| [Shared-date placebo](tables/fx_placebo.csv) | 2005–25 | 2005–24 | 2006–25 |
|---|---:|---:|---:|
| Actual count and median | 16, −0.84% | 15, −0.87% | 15, −0.87% |
| Any pair reaches the count | 55.7% | 70.3% | 69.5% |
| Any one pair reaches both count and median in the same direction | 21.3% | 26.9% | 24.9% |
| Any pair reaches the brief’s 15/20 and −0.58% | — | 52.9% | 51.0% |
| EURAUD two-sided p | .026 | .040 | .039 |
| Standardized best-of-45 p | .472 | .593 | .585 |
| EURAUD BH q | .578 | .607 | .438 |

Each of 50,000 draws per sample chooses one ordinary start per year, common to all G10 legs. Both directional counts compete. The primary statistic scales excess hits by the matched variance and takes the maximum. EURAUD ranks second to EURSEK on the full panel. **Zero of 45 pass the 10% false-discovery cut.** The [full results](tables/fx_search.csv) and [histogram](tables/fx_best_histogram.csv) include both 20-year slices. The search accounts for cross and sign selection at this horizon. It cannot recover how many different calendar ideas were originally inspected.

| Mutually exclusive ends, −3 to +5 sessions | 1985–2004 lower | Median | 2005–25 lower | Median |
|---|---:|---:|---:|---:|
| Non-quarter month | 80/160 | +0.02% | 88/168 | −0.18% |
| March, June and September | 26/60 | +0.16% | 34/63 | −0.08% |
| December | 12/20 | −0.20% | 16/21 | −0.91% |

- [Each month and nested totals](tables/fx_month_summary.csv) are reported separately. The spent sample gives 50/84 across all quarters and 138/252 across all months. Among the 231 other ends, 122 fell. August by itself gives 15/21. The fixed December advantage over other quarters was 22.2 percentage points in the later years, with a [whole-year bootstrap](tables/fx_calendar_contrasts.csv) interval of 0 to 42.9 points. Early it was 16.7 points, interval −5.0 to +38.3. These comparisons share years.
- Across [all 24 date combinations](tables/fx_date_summary.csv), recent medians run from −1.33% to −0.62%, with 13–17 declines. Taking the entry one session earlier, unchanged or one later and keeping 8 January gives 16/21 in each case, medians −0.92%, −0.84%, −1.05%. Early the three counts are 12, 11 and 12 of 20. Across the full early grid, 20 medians are negative, with 8–13 declines. Holidays can make different nominal exits identical. [Dated grid](tables/fx_dates.csv).

## Does the funding story travel?

| Pair and proposed direction | Role | Early hits | Early q | Later hits | Later median | Later q |
|---|---|---:|---:|---:|---:|---:|
| EURNZD lower | Core | 14/20 | .161 | 12/21 | −0.75% | .364 |
| AUDCHF higher | Core | 13/20 | .176 | 13/21 | +0.91% | .279 |
| NZDCHF higher | Core | 14/20 | .161 | 12/21 | +0.75% | .364 |
| EURCAD lower | Oil extension | 13/20 | .176 | 14/21 | −1.07% | .215 |
| EURNOK lower | Oil extension | 12/20 | .238 | 15/21 | −1.17% | .215 |
| GBPAUD lower | Sterling control | 12/20 | .238 | 14/21 | −0.66% | .215 |

The [three closest relatives](prior.md) pair growth-sensitive currencies with more plausible European funding or defensive legs. CAD and NOK add an oil channel. Sterling is itself cyclical. **The sterling control beat every core peer on recent hit count.** Even EURNOK, with a one-sided raw p of .036, fails within the [six-pair family](tables/fx_peers.csv). The [early check](tables/fx_early_peers.csv) also has no survivor. Shared dates and legs limit replication. These are new comparisons of a story. They cannot count as six independent replications.

## The average switches legs

| Mean contribution, log bp | EURUSD or DEM equivalent | Minus AUDUSD | EURAUD | Lower | Median simple return |
|---|---:|---:|---:|---:|---:|
| 1985–2004, December | +28.4 | −20.4 | +8.0 | 8/20 | +0.13% |
| 1985–2004, January | −57.9 | −10.3 | −68.2 | 12/20 | −0.45% |
| 2005–25, December | +21.4 | −61.3 | −39.9 | 12/21 | −0.18% |
| 2005–25, January | −63.1 | −1.7 | −64.8 | 16/21 | −0.91% |

The [contributions](tables/fx_leg_summary.csv) are additive before rounding. January EUR weakness is the common feature across eras. AUDUSD still rose in 13 of 21 recent January halves, with a +0.41% median. Its near-zero **mean log contribution** reflects a left tail including −4.68% in the January 2016 AUDUSD leg. [Year-by-year legs](tables/fx_legs.csv).

### Removing contemporaneous risk

Each regression uses up to 252 session changes available at entry, minimum 180. Hold the slopes fixed against realized log moves between the actual endpoints. The early European clock uses the preceding calendar day's available marks. New York uses the last available marks through that date. No partner mark can be older than five days. These are asynchronous closes, and Yahoo commodity proxies can include rolls.

| Realized moves removed | Early residual down | Median log % | Recent residual down | Median log % |
|---|---:|---:|---:|---:|
| S&P 500 | 13/20 | −0.43 | 15/21 | −0.76 |
| Plus copper and gold | 14/20 | −0.89 | 15/21 | −0.79 |
| Plus Shanghai Composite | 10/14 | −0.87 | 15/21 | −0.74 |
| FXI instead of Shanghai | — | — | 14/21 | −0.73 |

- **Equity beta alone does not explain it.** Raw spot fell in 11/12 recent S&P advances versus 5/9 otherwise. The latter group's mean was +0.04 log %. A fitted linear hedge leaves most of the aggregate move. The joint model explains −0.066 log % of the −1.047 log % mean. Removing fitted drift as well gives a −1.15 log % median. The conditional sign split is known only after the event.
- [Original model](tables/fx_factor_summary.csv) using Yahoo throughout fits only four early joint turns. The [longer early controls](tables/fx_early_factor_summary.csv) above use [same-delivery US metals and Shanghai from December 1990](changes.md). Shanghai has enough training history in 1991–2004. Only 13 years have 100 comparable ordinary starts, with 10 negative residuals. Early China coverage cannot extend to the first six turns.
- The recent [joint residual](tables/fx_factors.csv) has a nominal one-sided matched-date p of .019. An [exploratory re-search](tables/fx_residual_search.csv) refits the same joint model at every [eligible start](tables/fx_residual_years.csv) across all 45 crosses. EURAUD's two-sided p is .027, maximum p **.501**, BH q **.243**. Zero pass 10%. This weakens the case for treating the residual as a separate calendar effect. It does not enter the grade.

## Path and financing

| Observation | Lower first | Higher first | Neither | Median band | Median adverse | Worst adverse |
|---|---:|---:|---:|---:|---:|---:|
| Early closes | 7 | 2 | 11 | 1.77% | 0.68% | 3.22% on 6 Jan 1995 |
| Recent closes | 8 | 2 | 11 | 1.41% | 0.37% | 3.87% on 8 Jan 2016 |
| Recent direct daily ranges | 13 | 4 | 4 | 1.40% | 0.92% | 3.92% on 8 Jan 2016 |

- The [band](tables/fx_paths.csv) is the trailing 20-session log standard deviation through entry times the square root of actual sessions. Intraday uses independent direct EURAUD highs and lows and its own close and volatility. The 2010 turn touched both, lower first. There were no same-day first-touch ties. Direct closes give 16/21 lower and −0.83% median. The largest absolute entry difference from the two-leg cross was 15.3 bp in 2008. The [daily paths](tables/fx_daily_paths.csv) exclude the entry day's range.
- The 2018 turn ended **−0.24% after a +3.91% adverse excursion on 3 January 2019**. The corresponding worst close was only +1.26%. The [RBA account of that session](prior.md) supports the liquidity concern.
- [By 31 December](tables/fx_path_summary.csv), 11 of the 16 eventual recent declines were already negative. December contributed 38.6% of pooled net declines on equal entry notionals across all 21, but the median share within the 16 was 24.3%. Early, only 6/11 were down at both dates. December offset 14.5% of the aggregate early decline.
- For the lower direction the static BIS policy differential gives median carry of +8.1 bp early and +5.9 bp recently. Median gross break-even cost was 21.3 and 88.2 bp respectively. A 5 bp round trip leaves +16.3 bp early (12/20 positive) and +83.2 bp recently (16/21). At 20 bp the early median is +1.3 bp, 10/20 positive. [All five stresses](tables/fx_costs.csv) omit the actual turn basis, forward points, spreads, slippage and option premia. They cannot establish executable returns.

The [24 December state and positioning](state.md) weaken the unconditional case. An 8/8 sign cell and a 1/5 nearest group can coexist because the magnitude and the recent EURAUD declines differ. The prior short EUR exposure makes short covering the clearer squeeze risk. Neither IMM leg measures the cross directly.
