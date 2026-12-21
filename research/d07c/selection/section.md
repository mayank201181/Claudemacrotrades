# What survives the D07 search?

**Use the gold calendar as context. Give the 63-session yield filter little extra weight.** Among 1,000 simulated scan winners, 57 reached the score for buying every December and 129 reached the score for buying only after real yields rose. Every winner exceeded the scores for Korea and sterling. Those two results look much better when tested as if they were the only hypotheses.

[D07 ranked its headlines by judgment](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/assemble.py). There was no numerical selection rule to rerun. The [specified proxy](protocol.md) repeats the search for the strongest directional result across all 12 topics on every draw. It uses the original gross moves through 18 December 2026, including the recent years that D07b called held.

![The simulated winner distribution and scores for the three leads. Unfiltered gold comes closest to the 95th percentile.](../charts/selection.png)

## The price of choosing

| Rule on D07 dates | Events / blocks | Score | Fixed p | Best of ten p | Own topic p | Full scan p | Winner percentile | 95% MC interval |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Short synthetic EURGBP after upgrades, +30m to 17:00 NY | 23 / 14 | 1.917 | .0264 | .373 | 1 | 1 | 0.0 | 99.63–100% |
| Long KOSPI at sale 10, prior close below 50d and 200d means, +60 | 20 / 11 | 2.148 | .0054 | .188 | .828 | 1 | 0.0 | 99.63–100% |
| Long nearby gold after a net rise in the US 10y real yield over 63 sessions | 15 / 15 | 3.019 | .00027 | .002 | .016 | .130 | 87.1 | 10.88–15.14% |
| Long nearby gold, every December | 26 / 26 | 3.141 | .00031 | — | .006 | .058 | 94.3 | 4.35–7.32% |

- Both gold windows run from the last close before 22 December through the final January close. The stronger score for the unfiltered window reflects the larger sample as well as the distribution of outcomes. The two tail probabilities do not test the difference between the rules.
- **Fixed** enumerates every sign assignment for the named direction. **Ten** takes the best absolute score among one comparison per [D07 bullet](headlines.csv), substituting D07b's two changed definitions. This understates the search available before writing the ten bullets. **Topic** and **full** allow either direction and all eligible recorded comparisons in that topic or all topics. A percentile of zero means the rule beat none of the simulated winners. It says nothing about the next trade's probability of profit.
- D07's sterling bullet singled out +0.1 pp. Its exact fixed p was .188 on 17 events and its original ten-bullet p was .979. The Korean bullet used sale 11, with 16 cases and corresponding p of .0049 and .410. Both full-scan p values were 1. Scoring the [direct EURGBP archive](../uk/events.csv) on the same 23 upgrades gives 1.906, fixed p .027 and full p 1. The direct tape never entered the historical search.

[Exact fixed tails](exact_fixed.csv) · [Re-selection results](summary.csv) · [Topic winners and full-scan comparisons](topics.csv)

## How the null behaves

For each candidate sum its dated observations within July–June blocks. Divide the sum of those block totals by the square root of their sum of squares. The score rewards agreement across years, is unitless and stays bounded when outcomes have little dispersion. Under the primary wild bootstrap, flip one fair sign for each block, jointly across assets, horizons and subgroups. This keeps dependence within the block and the turn of the year together. It assumes independent, sign-symmetric blocks. Overlapping trades can cross the boundary. Setup histories and event dates stay fixed. A positive drift or seasonal effect can score well without any incremental timing skill.

| Best-of-scan upper tail, 1,000 draws each | EURGBP | KOSPI | Filtered gold | Chosen three vs top-three sum |
|---|---:|---:|---:|---:|
| July–June common signs | 1 | 1 | .130 | 1 |
| January–December common signs | 1 | 1 | .153 | 1 |
| Direction of each move only | 1 | .777 | .084 | .686 |
| Centered annual blocks drawn with replacement | 1 | 1 | .695 | .997 |

The replacement check subtracts each candidate's per-event mean, then resamples all 29 July–June vectors jointly, including missing coverage. Each draw recomputes the denominator and requires three distinct occupied source blocks. This assumes exchangeable years and allows years with unusually large moves to be absent or repeated. Coverage in the Asian hike cluster topic was insufficient in 127 replacement draws. Those draws still supplied a full-scan winner and three distinct topics.

The chosen trio scored 7.083 in aggregate against a median 7.984 for the top three distinct topics. At first, second and third place respectively, gold, Korea and sterling had p of .130, 1 and 1. The actual [three highest scoring topics](winners.csv) were short USDIDR in late December, unfiltered gold and long TAIEX before 21 December to year-end. Their sum of 9.306 was unusual with sign flips (p .002) and ordinary under resampling (p .354). All share the year-end calendar.

## Audit and replay

- [13,447 comparisons](menu.csv.gz) include 6,732 standard D07 feature splits, every unsplit and nearest set, the extra oil splits, topic-specific panels and controls. UK slope observations contribute to an OLS slope with intercept. Topic 10 uses forecast errors and paired differences in absolute error. The [coverage table](coverage.csv) records 12,213 checks against published aggregates. These are historical selection opportunities. The D07c trading variants have separate holdout tests.
- [9,731 eligible labels](ranked.csv.gz) reduce to 8,338 distinct normalized block vectors up to sign and rounding at 12 decimals. They still share observations. Exclusions comprise 3,662 other labels with fewer than three occupied blocks, 42 unidentified slopes and 12 comparisons conditioning on the sign of a move included in their own outcome. The menu covers reconstructible directional comparisons. Path extrema, editorial judgments, undated alternatives and undocumented searches are outside it.
- Rank equals the percent below plus half ties. Simulation p equals one plus the number at least as high, divided by one plus the number of draws. The table intervals are exact binomial 95% intervals for the raw full-scan exceedance probability. They measure simulation precision only. Each [draw](draws.csv.gz) retains the topic winners and scores. Draw 0 is observed. A missing topic has ID −1. [Weights](weights.csv.gz) are block signs or multiplicities indexed by starting year. [Observations](observations.csv.gz) join to the menu by ID. Direct EURGBP is an additional comparison numbered 13,447 in the results only.
- [Pinned inputs](inputs.csv) identify D07, D07b and C12 by commit and file hash. All 58 lead dates and gross moves agree with D07b to publication precision. The [Nasdaq middle-rank check](ndx.csv) used a fresh Yahoo file with the D07 normalized hash. The other rebuilt panels use the shared D07b price hashes.
- From `research/d07c`, run `python code/selection/check.py` offline. It independently re-creates the block assignments, all 4,000 selections and the fixed-rule enumeration. To rebuild the [historical menu](../code/selection/build.py), stage the shared D07b cache under `D07_WORK` and the pinned Git objects. Run `python code/selection/build.py`, then `python code/selection/resample.py`, `python code/selection/chart.py` and the offline check. The [resampling code](../code/selection/resample.py) uses NumPy PCG64 seeded with 20261221 and the method stream.
