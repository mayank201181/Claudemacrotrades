# Do concurrent alerts give a better direction?

**Keep the tab scores separate for direction.** Once agreement, disagreement and one-sided evidence are distinguished, none of 62,512 eligible block and regime tests gives a consistent direction. On exactly the same instruments and dates, fitting the weights added no benefit. Two pooled rate reversals are worth a look by the stated rule. They share 18 observations, contain no CFTC votes and both lose direction when one US curve observation is removed.

[Study](study.md) · [Score construction and fitted weights](combination.md) · [Instrument map](crosswalk.md) · [Calendar blocks](periods.md) · [Regimes](regimes.md) · [Data](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c15-regimes-data/research/c15/results/combined_checks)

## What actually coincided?

- Use retained C13 winners from CFTC, Trend including TM1, Technicals across frames, Analogs, Countries and individual Hybrid legs. Require the same market, publication day **and** entry day. The archive cannot reconstruct a complete board of unselected daily scores. Absent tabs get no vote. The clock match removes 4,323 apparent same-day combinations before spacing.
- A ten-session lock across scores and sides leaves **26,301** observations across 122 instruments and 5,397 dates, plus 100,870 separately spaced lone alerts. Of the combinations, 23,382 contain two tabs, 21,987 include Hybrid and 652 include CFTC. The exposure is heavily concentrated. CFTC uses the winning group's **net side**, which differs from the native alert direction for 163 of those 652 votes.
- All present scores set the attention level. The weighted signed score gives the side. Opposing signs can cancel. Direction-free contributors still count toward attention. **9,189** observations agree across at least two signed votes, **8,500** have opposing signs, **8,371** have just one sign and **241** have none.
- Under Count, 13,230 observations have one tab at 75+, 2,631 have two and just 65 have three or more. Of 1,797 with two or more **signed** 75+ votes, 897 agree and 900 disagree. Breadth alone gives little information on direction.

## Every method across both cuts

Entries show **consistent / eligible**, using the [design](design.md) on unconditional, inclusive and exact tests together. Levels use C13 bands from 60 upwards. Count uses 1, 2 or 3+ tabs scoring at least 75. Eligibility requires a directional reading and 20 observations over ten dates per horizon, including the comparator for a contrast. Both views use the **same** entries. The second pools sign mixes while retaining the side of each method.

<!-- methods -->
| Method | By sign mix · blocks | By sign mix · states | All mixes · blocks | All mixes · states |
| --- | ---: | ---: | ---: | ---: |
| Equal | 0 / 4,161 | 0 / 7,477 | 0 / 3,776 | 0 / 4,567 |
| Count | 0 / 3,018 | 0 / 5,554 | 0 / 2,694 | 0 / 3,432 |
| Max | 0 / 4,318 | 0 / 8,476 | 0 / 4,239 | 0 / 5,726 |
| Fitted | 0 / 2,563 | 0 / 5,050 | 0 / 2,278 | 0 / 3,653 |
| Positioning | 0 / 4,042 | 0 / 7,281 | 0 / 3,687 | 2 / 4,476 |
| Technical | 0 / 3,585 | 0 / 6,987 | 0 / 3,549 | 0 / 4,542 |
<!-- /methods -->

Equal averages the present scores, Max uses the highest, and Count sums signed qualifying votes. Positioning triples the weight of CFTC and Trend. Technical triples Technicals and Analogs. Fitted uses shrunk tab hit odds from matured observations through November 2015. Its coefficients run from 0.971 to 1.033 and are unchanged from January 2016 onwards. The other methods cover January 2005 through 16 December 2026.

The sign-mix comparison yields zero flags against a mean 0.47 across shuffled period panels and 0.72 in states. Pooling produces the two labels in 26,396 regime comparisons. **54 of 500** shuffled panels also show at least two. Both labels lose consistency against low-volatility daily starts. The 20,223 pooled period comparisons give no direction.

## Post-2015 comparison

### Same instruments and dates, different weights

**Fitting barely changed the call.** From 2016 the fitted method took the opposite side to Equal on 83 of their 14,124 shared five-session calls. That cost one hit. None of 58 pooled diagnostics on 51 distinct signed samples qualified. 57 read nothing and one was thin.

After spacing, 14,296 multi-tab observations remain alongside 56,597 lone alerts. Of 14,268 mature multi-tab observations at five sessions, all six methods give a direction on **8,087 across 2,561 dates**. Count requires at least one signed 75+ vote. Within the common set 2,084 have only one directional tab, 3,382 have agreement and 2,621 have opposing signs.

Own n counts each method’s five-session predictions before matching. Other columns hold the instruments, entries and paths fixed. Flips are directions opposite Equal. Returns are five-session medians in signal-direction σ. Flats stay in the hit denominator.

| Method | Own n | Flips | Hit | Median / daily | Date median | Halves | Shuffle joint / 5d | Stable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| Equal | 14,124 | 0 | 51.77% | 0.045 / 0.049 | 0.047 | 0.048 / 0.043 | 0.0 / 10.8 | yes |
| Count | 8,444 | 78 | 51.82% | 0.046 / 0.049 | 0.046 | 0.045 / 0.047 | 0.0 / 11.2 | yes |
| Max | 12,601 | 80 | 51.85% | 0.047 / 0.049 | 0.047 | 0.045 / 0.048 | 0.0 / 8.6 | yes |
| Fitted | 14,131 | 11 | 51.74% | 0.045 / 0.050 | 0.046 | 0.047 / 0.043 | 0.0 / 14.4 | yes |
| Positioning | 14,126 | 689 | 51.21% | 0.030 / 0.043 | 0.033 | 0.031 / 0.028 | 0.0 / 56.4 | no |
| Technical | 14,127 | 1,003 | 50.79% | 0.022 / 0.042 | 0.023 | 0.026 / 0.021 | 90.0 / 69.0 | yes |

Stable requires both halves to retain the sign at 2, 5 and 10 sessions. The two- and ten-session samples cover 8,105 observations on 2,564 dates and 8,070 on 2,557 dates. Shuffle percentiles use the same 500 C15 permutations and two-sided displacements. A zero joint percentile means the signed gaps from ordinary days lack a common sign or tie zero. Every eligible daily start has one unit of reference weight, split between long and short by the mature calls in that outcome-year. Each simulated observation keeps its actual side.

Requiring all five attention levels to reach 75 within the matched set leaves 1,441 five-session observations over 1,002 dates. Equal and Count take the same side throughout. All six methods have a zero joint percentile.

### How often is there genuine agreement?

Of 9,391 multi-tab instrument-days with any 75+ score, 7,747 have only one. 1,606 have two and 38 have three or more. Only 1,056 have at least two signed 75+ votes. 581 agree and 475 disagree. In the 3+ group, 16 agree, 20 disagree and 2 lack two signed high votes.

Of Count’s 8,444 signed five-session calls, 7,853 rely on just one directional vote at 75+. Count abstains in 463 of the 474 mature cases with opposing high votes. Its remaining 11 observations are thin.

| Five-session sample | n / dates | Hit | Median / daily | Date median | Halves | Shuffle joint / 5d | Stable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| Equal attention ≥75 | 3,169 / 1,685 | 50.93% | 0.024 / 0.049 | 0.041 | 0.027 / 0.023 | 0.0 / 68.6 | no |
| Absolute Equal signed score ≥75 | 1,092 / 844 | 50.27% | 0.009 / 0.078 | 0.019 | 0.045 / −0.017 | 59.8 / 95.2 | no |
| Count, signed 75+ votes agree | 580 / 494 | 50.17% | 0.022 / 0.083 | 0.027 | 0.075 / −0.059 | 82.0 / 79.4 | no |
| Equal, signed 75+ votes oppose | 473 / 395 | 49.47% | 0.000 / 0.000 | 0.006 | 0.000 / 0.005 | 0.0 / 0.0 | no |

- **Contemporaneous disagreement.** On 1,727 entry dates with both groups, Equal’s average daily hit rate is 49.48% for agreement and 51.63% for disagreement at five sessions. This comparison matches dates across different instruments and uses all signed votes, including those below 75.
- **Tab mix.** Hybrid enters 11,792 post-2015 baskets and supplies 7,820 signed 75+ votes. CFTC enters 461 and supplies 52. Analogs enters 4,292 and supplies no signed votes. The pre-2016 set has 12,005 multi-tab baskets, 11,855 with five-day outcomes eligible for fitting before tab-specific abstentions.
- **High percentile, weak read.** On its own 14,127 calls over 2,803 dates, Technical reached the 99.4th joint percentile because the signed medians lagged ordinary days. Its five-session median of 0.010σ versus 0.037σ daily stayed inside the daily interquartile range. The date median was 0.018σ and the halves were 0.023σ and 0.000σ. It failed sign stability and remains chance level.

## What explains the two flags?

### One overlapping rates reversal

**The reversal is worth a look under the stated rule. The extra Trend weight has little evidence of adding value.** In the lowest third of US rates volatility, a downward 60–75 composite after a run-up preceded higher yields or steeper curves. Data and seasonal screens share 18 instrument-days on 17 dates. Their union is 27 observations on 26 dates, with 20 US observations. Five-session moves rose in 18 of 21 and 21 of 24 cases respectively. Each set had one flat.

| Method and inclusive pair | n / dates | Median 2 / 5 / 10d σ | 5d date σ | 5d halves σ | Common shuffle wins | Read |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Positioning, data + run-up | 21 / 20 | 0.617 / 0.799 / 0.963 | 0.876 | 0.916 / 0.797 | 500 / 500 | Reversal |
| Equal, data + run-up | 22 / 21 | 0.486 / 0.798 / 0.622 | 0.797 | 1.034 / 0.520 | 500 / 500 | Nothing at 2d |
| Positioning, seasonal + run-up | 24 / 23 | 0.626 / 0.942 / 0.622 | 0.954 | 0.585 / 0.994 | 500 / 500 | Reversal |
| Equal, seasonal + run-up | 25 / 24 | 0.617 / 0.929 / 0.309 | 0.942 | 0.980 / 0.799 | 495 / 500 | Nothing at 10d |

All four retain the sign in both halves at every horizon. Medians are in the yield or spread quote. A positive move reverses the downward signal.

- **Three disagreements decide the weight comparison.** The methods share 20 of 21 data entries and 23 of 24 seasonal entries. Positioning adds US 5s30s on 21 July 2014 and drops US 30y on 26 May 2021 and 21 January 2025. Remove just the 2014 entry, holding the daily controls fixed, and the data case falls to 19 dates with a 2d median of 0.486σ below the 0.586σ upper quartile. The seasonal case falls to 0.562σ at 10d versus a 0.575σ upper quartile. The 2014 curve actually flattened 3 bp at five sessions.
- **No positioning input.** C13 maps Treasury futures to percentage returns. Across 3,574 multi-tab bp observations there are zero CFTC and 119 TM1 votes. These 27 entries include neither. Ten include Trend, nine momentum and one short-horizon reading. The agreement-only subsets are thin at 11 observations on ten dates and 13 on 12. Both weighting methods select identical 75–90 sets, still thin at 7/6 and 9/8. Neither pair appears at 90+.
- **Calendar dependence.** Both samples start 31 December 2009. The data case ends 24 November 2025 and the seasonal case 17 October 2025. The data case spans 19 releases, including 12 payrolls. Eight releases fall after the five-session exit. Merging overlapping dated holding intervals across markets while allowing a shared endpoint leaves 18 data windows at both five and ten sessions, and 20 then 19 seasonal windows. These counts describe overlap and retain the original distinct-date rule.
- **Market mix.** The 21 outright observations comprise US 2y (2), 5y (1), 10y (5), 30y (6), Japan 10y (3), UK 10y (2), Australia 10y (1) and euro AAA 10y (1). The six US slopes are 2s10s (2), 2s30s (1) and 5s30s (3). The seasonal case adds three BoJ and two BoE observations with unknown policy-data coverage and a US 30y ahead of the FOMC.

Rebuild with `python -m research.c15.pooled "$ROOT"` after the grids and local price replay. In `combined_checks/overlap.csv`, select `pm_band=60-75` and either `pm27` or `pm37`. The Equal columns follow the same convention. The 38 ledger rows include two Equal-only cases and nine higher-band observations.

## Lower scores and lone alerts

Neither the 17,708 eligible lone-alert comparisons nor 12,494 pooled low-level comparisons qualify. Two labels from separate sign mixes at scores below 60 meet the nominal rule. They answer a different question from the extreme-score scan. Medians below are in quote σ. Both pass the sign check in both halves at all three horizons.

| Series · sample and test | Read | n / dates | 5d / by date | 5d halves | Shuffle wins |
| --- | --- | ---: | --- | --- | ---: |
| 200007 · Equal ↓ bp, agree, local CPI <2%, central bank | Reversal | 20 / 20 | +0.562 / +0.562 | +0.917 / +0.430 | 500/500 |
| 200625 · Positioning ↑ %, disagree, rolling 2008–09, change | Reversal | 28 / 27 | −0.709 / −0.713 | −0.861 / −0.552 | 500/500 |

The second comparator contains only six observations on six dates. The first sits exactly at the minimum. There is no support here for a monotone relationship between more attention and stronger follow-through.

## Trace the numbers

The [construction note](combination.md) defines the signed scores, abstentions, clocks, publication and catalyst rules. The `combined_checks/` directory holds `breadth.csv` and `channels.csv` for coverage, `agreement.csv` by vote type, `matched.csv` for method comparisons, `same_dates.csv` for co-occurring buckets and `matched_shuffle.csv` for their selected pooled checks. All directional tests and their full diagnostics are in the [CSV grids](query.md).
