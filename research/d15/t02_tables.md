# 2. USDJPY around Japanese bank holidays

**The two largest yen rallies came after 31 December.** On 3 January 2008 and 3 January 2019 the holiday lows were 4.31% and 5.06% below the previous Tokyo close. The 2019 low printed at 07:36 JST, before Tokyo would normally open. USDJPY was down 2.31% by the reopening, split into −0.74% to the final New York close and −1.59% from there. Both sides of that holiday range held through month-end. Spot prints vary across venues.

- Two of 24 lows reached −4% from the last Tokyo close, against 10/735 controls. **THIN**. Independent draws from that base would produce two or more in 4.2% of samples of 24. The threshold was chosen descriptively. The ordinary windows overlap.
- The median largest absolute excursion to the first Tokyo open was 1.14% vs 1.11% over matching periods. The largest positive excursion reached 2.39% during the January 2009 reopening window.
- **Calendar ahead** · 30 Dec 2026 17:00 JST to 31 Dec 17:00 New York, then to 4 Jan 2027 09:00 JST. The first two Tokyo sessions end at 17:00 on 4 and 5 Jan. D+2 closes 6 Jan. Check range breaks through 29 Jan 17:00 New York. No 2026–27 outcome is available.
- [RBA, February 2019](https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html) links the 3 January flash move to low liquidity around the New York handover, made worse by the absence of Japanese bank market makers. This is a possible liquidity mechanism. The Golden Week and September directional stories are unknown.

## What happened after the holiday

| From reopening 09:00 JST through final January NY close | Broken vs equal-length controls |
|---|---:|
| Holiday low | 18/23 vs 487/700 |
| Holiday high | 18/23 vs 528/700 |
| Either | 22/23 vs 696/700 |
| Both | 14/23 vs 319/700 |
| Side furthest from last Tokyo close | 19/23 vs 566/700 |

A strict print beyond the low or high qualifies. The comparison runs for the same number of calendar days from 09:00 JST on the control date to 17:00 New York. The January 2000 follow-up contains a missing close. In [individual cases](t02_cases.csv), blank means unknown. The further endpoint is the side of the holiday range furthest from the last Tokyo close, with ties assigned to the low.

## Nearest to 28 December 2026 at 17:00 JST

This is a provisional comparison, two local sessions before the holiday. JPY=X closed the 07:00 UTC hour at 162.669, a 63-session high. The last 5 and 21 Tokyo closes gained 0.58% and 2.09%, spot was 1.89% and 2.08% above the means, and RV was 0.69× its prior-year median. CFTC leveraged funds were net -18,220 JPY contracts on 21 Dec, published 23 Dec, percentile 73.1. A reading above the median can still mean net short. JGB 2y and recent IV were unknown on 28 Dec. The July 30 intervention-day high proxy of 163.740 is within 1% of this Tokyo mark. Actual MoF deal levels are unavailable.

| Last Tokyo day | Distance · blocks | Dec leg | Jan leg | Closure | Low | High | Reopen → D0 | → +1 | → +2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2006-12-29 | 0.52 · 3 | +0.12% | +0.25% | +0.37% | -0.34% | +0.64% | -0.01% | -0.77% | -0.35% |
| 2024-12-30 | 0.69 · 3 | -0.44% | +0.20% | -0.24% | -1.19% | +0.06% | +0.10% | -0.01% | +0.38% |
| 2007-12-28 | 0.76 · 3 | -1.24% | -1.96% | -3.18% | -4.31% | +0.17% | -0.23% | -0.16% | -0.07% |
| 2021-12-30 | 0.77 · 3 | -0.01% | +0.19% | +0.19% | -0.15% | +0.22% | +0.35% | +0.61% | +0.47% |
| 2009-12-30 | 0.77 · 3 | +0.97% | -0.30% | +0.67% | -0.24% | +1.10% | +0.31% | -0.93% | -0.68% |

The C12 distance averages standardized squared gaps within run-up, trend, local yields, yen positioning and RV groups, then equally across available groups before taking the square root. Missing target fields drop out. Missing candidate fields cost one squared unit. Require at least three overlapping groups. JGB data on the target date were absent so only four groups were possible. [Fields and outcomes](t02_nearest.csv).

## How to read the tables

- Units are USDJPY simple %. Rising means yen weakness. Each entry gives **rises/n · median vs base rises/n · median**. Low and high are the worst intraday excursions down and up from the same start, including both endpoints. Reopening to D0, +1 and +2 mean 09:00 JST to 17:00 on that day, the next banking day and the second subsequent banking day. The split at 31 Dec uses the last NY close through that date. An early or Friday close is identified in [the ledger](t02_cases.csv). Each leg resets to its own starting mark.
- For each break, [New Year controls](t02_matched.csv) and other controls use all same-year windows with the same starting weekday and elapsed time to 09:00 JST, with no intervening Japanese closure or Christmas through D+2. New Year controls allow 30 days before year end for January comparisons. Pool unique windows. The control split is the same day offset from the start as the actual NY split. Active FX hours around 1 January can differ. A break crossing a weekend can include gaps in liquidity.
- In split tables, compare each side with all closures in that family **where that field is known**. The base for each window includes all valid observations, including flats. For split groups below six, [dates and chance calculations](t02_thin.csv) give the probability of exactly that many rises from the observed base under independent draws. These are descriptions of tiny cells.
- Pre-state uses the final local close. Use 5 and 21 simple returns, distance from 50/200 arithmetic averages, equality to the highest of 63 closes, 20 log-return sample SD relative to the previous 252 such readings’ median, and domestic/US 2y changes in bp over 5/21 closes. [C12](https://github.com/mayank201181/Claudemacrotrades/tree/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12) adapted to USDJPY orientation. US marks and release-gated TFF stop at the prior US date. Supplementary NY fields use the last preceding NY close. Full lookbacks are required. Missing Tokyo Christmas quotes limit local history.
- [C10 Tokyo indications](https://github.com/mayank201181/Claudemacrotrades/blob/6ffe732e7e52a2ab6ae8b73c67f3ea4affb04165/research/c10/iv.csv) give 477 irregular USDJPY option reports through 17 Dec 2026. Use 1m only when published no more than five days before the cutoff. **THIN**. At the 30 Dec 2024 and 2025 Tokyo closes, the latest eligible marks were 10.57 on 27 Dec 2024 and 8.78 on 29 Dec 2025. Only one per side of 10 vol. These two points cannot characterize a volatility regime. The monthly measure was unknown on 28 Dec 2026.

## New Year · 24 complete breaks

| USDJPY, % from each start | Up and median vs matched | Median low vs matched | Median high vs matched | Worst low and date JST |
|---|---:|---:|---:|---:|
| Last Tokyo 17:00 → 31 Dec NY close | 10/24 · -0.06% vs 369/735 · +0.00% | -0.46% vs -0.37% | +0.16% vs +0.36% | -1.57% · 2008-01-01 |
| 31 Dec NY close → first Tokyo 09:00 | 12/24 · +0.01% vs 379/735 · +0.03% | -0.47% vs -0.50% | +0.27% vs +0.46% | -4.35% · 2019-01-03 |
| Pre-break Tokyo 17:00 → reopen 09:00 | 10/24 · -0.06% vs 383/735 · +0.03% | -0.73% vs -0.63% | +0.32% vs +0.61% | -5.06% · 2019-01-03 |
| Reopen 09:00 → same Tokyo 17:00 | 11/24 · -0.01% vs 350/734 · -0.01% | -0.19% vs -0.19% | +0.19% vs +0.16% | -1.17% · 2016-01-04 |
| Reopen 09:00 → next Tokyo 17:00 | 12/24 · +0.02% vs 367/732 · +0.00% | -0.41% vs -0.36% | +0.49% vs +0.36% | -1.48% · 2008-01-04 |
| Reopen 09:00 → second subsequent Tokyo 17:00 | 15/24 · +0.23% vs 378/732 · +0.02% | -0.56% vs -0.51% | +0.65% vs +0.48% | -1.95% · 2015-01-07 |

### Pre-close splits

| Pre-close field | Side | N / known | Dec leg | Jan leg | Closure | Reopen → D0 | → +1 | → +2 |
|---|---|---:|---|---|---|---|---|---|
| 5 closes | >0 | 8/14 | 5/8 · +0.17% vs 7/14 · +0.06% | 4/8 · -0.05% vs 7/14 · -0.02% | 4/8 · -0.03% vs 7/14 · +0.09% | 6/8 · +0.17% vs 7/14 · +0.02% | 4/8 · +0.30% vs 6/14 · -0.06% | 6/8 · +0.42% vs 9/14 · +0.35% |
| 5 closes | ≤0 | 6/14 | 2/6 · -0.49% vs 7/14 · +0.06% | 3/6 · -0.01% vs 7/14 · -0.02% | 3/6 · +0.10% vs 7/14 · +0.09% | 1/6 · -0.05% vs 7/14 · +0.02% | 2/6 · -0.16% vs 6/14 · -0.06% | 3/6 · +0.13% vs 9/14 · +0.35% |
| 21 closes | >0 | 7/14 | 3/7 · -0.01% vs 7/14 · +0.06% | 4/7 · +0.19% vs 7/14 · -0.02% | 4/7 · +0.19% vs 7/14 · +0.09% | 4/7 · +0.10% vs 7/14 · +0.02% | 2/7 · -0.16% vs 6/14 · -0.06% | 3/7 · -0.07% vs 9/14 · +0.35% |
| 21 closes | ≤0 | 7/14 | 4/7 · +0.21% vs 7/14 · +0.06% | 3/7 · -0.23% vs 7/14 · -0.02% | 3/7 · -0.01% vs 7/14 · +0.09% | 3/7 · -0.05% vs 7/14 · +0.02% | 4/7 · +0.05% vs 6/14 · -0.06% | 6/7 · +0.59% vs 9/14 · +0.35% |
| 50-close mean | >0 | 8/14 | 3/8 · -0.22% vs 7/14 · +0.06% | 4/8 · -0.02% vs 7/14 · -0.02% | 4/8 · -0.03% vs 7/14 · +0.09% | 4/8 · +0.05% vs 7/14 · +0.02% | 3/8 · -0.08% vs 6/14 · -0.06% | 4/8 · +0.16% vs 9/14 · +0.35% |
| 50-close mean | ≤0 | 6/14 | 4/6 · +0.24% vs 7/14 · +0.06% | 3/6 · +0.19% vs 7/14 · -0.02% | 3/6 · +0.10% vs 7/14 · +0.09% | 3/6 · +0.00% vs 7/14 · +0.02% | 3/6 · +0.11% vs 6/14 · -0.06% | 5/6 · +0.94% vs 9/14 · +0.35% |
| 200-close mean | >0 THIN | 5/11 | 3/5 · +0.12% vs 6/11 · +0.12% | 4/5 · +0.20% vs 6/11 · +0.19% | 3/5 · +0.19% vs 6/11 · +0.19% | 3/5 · +0.05% vs 5/11 · -0.00% | 1/5 · -0.11% vs 4/11 · -0.11% | 3/5 · +0.14% vs 6/11 · +0.14% |
| 200-close mean | ≤0 | 6/11 | 3/6 · -0.09% vs 6/11 · +0.12% | 2/6 · -0.26% vs 6/11 · +0.19% | 3/6 · +0.10% vs 6/11 · +0.19% | 2/6 · -0.05% vs 5/11 · -0.00% | 3/6 · -0.06% vs 4/11 · -0.11% | 3/6 · +0.26% vs 6/11 · +0.14% |
| At 63-close high | Yes THIN | 3/13 | 1/3 · -0.44% vs 7/13 · +0.12% | 1/3 · -0.30% vs 6/13 · -0.23% | 1/3 · -0.24% vs 6/13 · -0.01% | 3/3 · +0.25% vs 7/13 · +0.05% | 1/3 · -0.01% vs 6/13 · -0.01% | 2/3 · +0.38% vs 8/13 · +0.38% |
| At 63-close high | No | 10/13 | 6/10 · +0.17% vs 7/13 · +0.12% | 5/10 · -0.02% vs 6/13 · -0.23% | 5/10 · +0.09% vs 6/13 · -0.01% | 4/10 · -0.01% vs 7/13 · +0.05% | 5/10 · -0.03% vs 6/13 · -0.01% | 6/10 · +0.30% vs 8/13 · +0.38% |
| 20-day RV / prior-year median | >1 THIN | 2/9 | 2/2 · +0.29% vs 6/9 · +0.21% | 1/2 · +0.05% vs 4/9 · -0.23% | 1/2 · +0.34% vs 5/9 · +0.21% | 1/2 · -0.00% vs 3/9 · -0.01% | 1/2 · +0.76% vs 3/9 · -0.16% | 2/2 · +0.84% vs 4/9 · -0.07% |
| 20-day RV / prior-year median | ≤1 | 7/9 | 4/7 · +0.12% vs 6/9 · +0.21% | 3/7 · -0.23% vs 4/9 · -0.23% | 4/7 · +0.21% vs 5/9 · +0.21% | 2/7 · -0.01% vs 3/9 · -0.01% | 2/7 · -0.42% vs 3/9 · -0.16% | 2/7 · -0.33% vs 4/9 · -0.07% |
| JPY leveraged net contracts | >0 THIN | 3/15 | 0/3 · -0.45% vs 4/15 · -0.17% | 1/3 · -0.07% vs 9/15 · +0.15% | 1/3 · -0.08% vs 6/15 · -0.08% | 1/3 · -0.06% vs 7/15 · -0.00% | 2/3 · +0.05% vs 9/15 · +0.06% | 2/3 · +0.59% vs 10/15 · +0.38% |
| JPY leveraged net contracts | ≤0 | 12/15 | 4/12 · -0.14% vs 4/15 · -0.17% | 8/12 · +0.17% vs 9/15 · +0.15% | 5/12 · -0.06% vs 6/15 · -0.08% | 6/12 · -0.00% vs 7/15 · -0.00% | 7/12 · +0.19% vs 9/15 · +0.06% | 8/12 · +0.26% vs 10/15 · +0.38% |
| Three-year net percentile | >50 THIN | 5/15 | 0/5 · -0.44% vs 4/15 · -0.17% | 3/5 · +0.09% vs 9/15 · +0.15% | 0/5 · -0.24% vs 6/15 · -0.08% | 2/5 · -0.32% vs 7/15 · -0.00% | 2/5 · -0.01% vs 9/15 · +0.06% | 3/5 · +0.38% vs 10/15 · +0.38% |
| Three-year net percentile | ≤50 | 10/15 | 4/10 · -0.06% vs 4/15 · -0.17% | 6/10 · +0.20% vs 9/15 · +0.15% | 6/10 · +0.20% vs 6/15 · -0.08% | 5/10 · -0.00% vs 7/15 · -0.00% | 7/10 · +0.19% vs 9/15 · +0.06% | 7/10 · +0.30% vs 10/15 · +0.38% |
| JGB 2y, five changes | >0 | 13/24 | 5/13 · -0.01% vs 10/24 · -0.06% | 8/13 · +0.15% vs 12/24 · +0.01% | 5/13 · -0.08% vs 10/24 · -0.06% | 5/13 · -0.01% vs 11/24 · -0.01% | 6/13 · -0.01% vs 12/24 · +0.02% | 8/13 · +0.14% vs 15/24 · +0.23% |
| JGB 2y, five changes | ≤0 | 11/24 | 5/11 · -0.11% vs 10/24 · -0.06% | 4/11 · -0.30% vs 12/24 · +0.01% | 5/11 · -0.01% vs 10/24 · -0.06% | 6/11 · +0.12% vs 11/24 · -0.01% | 6/11 · +0.06% vs 12/24 · +0.02% | 7/11 · +0.33% vs 15/24 · +0.23% |
| JGB 2y, 21 changes | >0 | 8/24 | 3/8 · -0.01% vs 10/24 · -0.06% | 3/8 · -0.07% vs 12/24 · +0.01% | 2/8 · -0.26% vs 10/24 · -0.06% | 3/8 · -0.02% vs 11/24 · -0.01% | 4/8 · +0.10% vs 12/24 · +0.02% | 6/8 · +0.14% vs 15/24 · +0.23% |
| JGB 2y, 21 changes | ≤0 | 16/24 | 7/16 · -0.22% vs 10/24 · -0.06% | 9/16 · +0.14% vs 12/24 · +0.01% | 8/16 · +0.10% vs 10/24 · -0.06% | 8/16 · -0.00% vs 11/24 · -0.01% | 8/16 · +0.02% vs 12/24 · +0.02% | 9/16 · +0.35% vs 15/24 · +0.23% |
| US 2y, five changes | >0 | 12/24 | 6/12 · +0.01% vs 10/24 · -0.06% | 7/12 · +0.12% vs 12/24 · +0.01% | 6/12 · +0.09% vs 10/24 · -0.06% | 3/12 · -0.04% vs 11/24 · -0.01% | 5/12 · -0.34% vs 12/24 · +0.02% | 6/12 · +0.02% vs 15/24 · +0.23% |
| US 2y, five changes | ≤0 | 12/24 | 4/12 · -0.35% vs 10/24 · -0.06% | 5/12 · -0.15% vs 12/24 · +0.01% | 4/12 · -0.30% vs 10/24 · -0.06% | 8/12 · +0.08% vs 11/24 · -0.01% | 7/12 · +0.05% vs 12/24 · +0.02% | 9/12 · +0.40% vs 15/24 · +0.23% |
| US 2y, 21 changes | >0 | 13/24 | 5/13 · -0.11% vs 10/24 · -0.06% | 6/13 · -0.07% vs 12/24 · +0.01% | 5/13 · -0.08% vs 10/24 · -0.06% | 6/13 · -0.01% vs 11/24 · -0.01% | 6/13 · -0.01% vs 12/24 · +0.02% | 8/13 · +0.14% vs 15/24 · +0.23% |
| US 2y, 21 changes | ≤0 | 11/24 | 5/11 · -0.01% vs 10/24 · -0.06% | 6/11 · +0.15% vs 12/24 · +0.01% | 5/11 · -0.01% vs 10/24 · -0.06% | 5/11 · -0.00% vs 11/24 · -0.01% | 6/11 · +0.06% vs 12/24 · +0.02% | 7/11 · +0.33% vs 15/24 · +0.23% |
| Within 1% of prior YTD buy-day high | Yes THIN | 1/24 | 0/1 · -0.44% vs 10/24 · -0.06% | 1/1 · +0.20% vs 12/24 · +0.01% | 0/1 · -0.24% vs 10/24 · -0.06% | 1/1 · +0.10% vs 11/24 · -0.01% | 0/1 · -0.01% vs 12/24 · +0.02% | 1/1 · +0.38% vs 15/24 · +0.23% |
| Within 1% of prior YTD buy-day high | No | 23/24 | 10/23 · -0.01% vs 10/24 · -0.06% | 11/23 · -0.07% vs 12/24 · +0.01% | 10/23 · -0.04% vs 10/24 · -0.06% | 10/23 · -0.01% vs 11/24 · -0.01% | 12/23 · +0.05% vs 12/24 · +0.02% | 14/23 · +0.14% vs 15/24 · +0.23% |
| USDJPY 1m IV, vol points | >10 THIN | 1/2 | 0/1 · -0.44% vs 1/2 · +0.01% | 1/1 · +0.20% vs 2/2 · +0.20% | 0/1 · -0.24% vs 1/2 · +0.20% | 1/1 · +0.10% vs 1/2 · +0.05% | 0/1 · -0.01% vs 0/2 · -0.22% | 1/1 · +0.38% vs 1/2 · +0.03% |
| USDJPY 1m IV, vol points | ≤10 THIN | 1/2 | 1/1 · +0.45% vs 1/2 · +0.01% | 1/1 · +0.20% vs 2/2 · +0.20% | 1/1 · +0.65% vs 1/2 · +0.20% | 0/1 · -0.00% vs 1/2 · +0.05% | 0/1 · -0.42% vs 0/2 · -0.22% | 0/1 · -0.33% vs 1/2 · +0.03% |
| Prior NY 5 closes | >0 | 14/23 | 7/14 · +0.03% vs 10/23 · -0.01% | 6/14 · -0.18% vs 11/23 · -0.07% | 6/14 · -0.16% vs 10/23 · -0.04% | 8/14 · +0.08% vs 11/23 · -0.00% | 6/14 · -0.06% vs 11/23 · -0.01% | 8/14 · +0.14% vs 14/23 · +0.14% |
| Prior NY 5 closes | ≤0 | 9/23 | 3/9 · -0.27% vs 10/23 · -0.01% | 5/9 · +0.09% vs 11/23 · -0.07% | 4/9 · -0.01% vs 10/23 · -0.04% | 3/9 · -0.03% vs 11/23 · -0.00% | 5/9 · +0.05% vs 11/23 · -0.01% | 6/9 · +0.33% vs 14/23 · +0.14% |
| Prior NY 21 closes | >0 | 12/23 | 6/12 · +0.01% vs 10/23 · -0.01% | 5/12 · -0.15% vs 11/23 · -0.07% | 5/12 · -0.14% vs 10/23 · -0.04% | 6/12 · +0.04% vs 11/23 · -0.00% | 6/12 · +0.02% vs 11/23 · -0.01% | 7/12 · +0.13% vs 14/23 · +0.14% |
| Prior NY 21 closes | ≤0 | 11/23 | 4/11 · -0.17% vs 10/23 · -0.01% | 6/11 · +0.09% vs 11/23 · -0.07% | 5/11 · -0.01% vs 10/23 · -0.04% | 5/11 · -0.00% vs 11/23 · -0.00% | 5/11 · -0.11% vs 11/23 · -0.01% | 7/11 · +0.33% vs 14/23 · +0.14% |
| Prior NY 50-close mean | >0 | 12/23 | 5/12 · -0.06% vs 10/23 · -0.01% | 6/12 · -0.02% vs 11/23 · -0.07% | 6/12 · -0.03% vs 10/23 · -0.04% | 6/12 · +0.05% vs 11/23 · -0.00% | 5/12 · -0.08% vs 11/23 · -0.01% | 6/12 · +0.04% vs 14/23 · +0.14% |
| Prior NY 50-close mean | ≤0 | 11/23 | 5/11 · -0.01% vs 10/23 · -0.01% | 5/11 · -0.07% vs 11/23 · -0.07% | 4/11 · -0.04% vs 10/23 · -0.04% | 5/11 · -0.03% vs 11/23 · -0.00% | 6/11 · +0.31% vs 11/23 · -0.01% | 8/11 · +0.33% vs 14/23 · +0.14% |
| Prior NY 200-close mean | >0 | 11/22 | 6/11 · +0.03% vs 9/22 · -0.06% | 6/11 · +0.19% vs 11/22 · +0.01% | 5/11 · -0.04% vs 10/22 · -0.03% | 6/11 · +0.05% vs 10/22 · -0.01% | 5/11 · -0.01% vs 10/22 · -0.06% | 7/11 · +0.14% vs 13/22 · +0.14% |
| Prior NY 200-close mean | ≤0 | 11/22 | 3/11 · -0.27% vs 9/22 · -0.06% | 5/11 · -0.07% vs 11/22 · +0.01% | 5/11 · -0.01% vs 10/22 · -0.03% | 4/11 · -0.06% vs 10/22 · -0.01% | 5/11 · -0.16% vs 10/22 · -0.06% | 6/11 · +0.33% vs 13/22 · +0.14% |
| Prior NY at 63-close high | Yes THIN | 3/23 | 1/3 · -0.11% vs 10/23 · -0.01% | 1/3 · -0.33% vs 11/23 · -0.07% | 1/3 · -0.43% vs 10/23 · -0.04% | 2/3 · +0.25% vs 11/23 · -0.00% | 2/3 · +0.06% vs 11/23 · -0.01% | 2/3 · +0.14% vs 14/23 · +0.14% |
| Prior NY at 63-close high | No | 20/23 | 9/20 · -0.01% vs 10/23 · -0.01% | 10/20 · +0.01% vs 11/23 · -0.07% | 9/20 · -0.03% vs 10/23 · -0.04% | 9/20 · -0.01% vs 11/23 · -0.00% | 9/20 · -0.06% vs 11/23 · -0.01% | 12/20 · +0.23% vs 14/23 · +0.14% |
| Prior NY 20-day RV / median | >1 | 8/19 | 3/8 · -0.30% vs 7/19 · -0.11% | 5/8 · +0.14% vs 10/19 · +0.09% | 4/8 · +0.10% vs 9/19 · -0.01% | 3/8 · -0.04% vs 8/19 · -0.01% | 2/8 · -0.16% vs 8/19 · -0.16% | 4/8 · +0.13% vs 10/19 · +0.14% |
| Prior NY 20-day RV / median | ≤1 | 11/19 | 4/11 · -0.01% vs 7/19 · -0.11% | 5/11 · -0.07% vs 10/19 · +0.09% | 5/11 · -0.01% vs 9/19 · -0.01% | 5/11 · -0.00% vs 8/19 · -0.01% | 6/11 · +0.05% vs 8/19 · -0.16% | 6/11 · +0.14% vs 10/19 · +0.14% |

## Golden Week · 39 complete breaks

| USDJPY, % from each start | Up and median vs matched | Median low vs matched | Median high vs matched | Worst low and date JST |
|---|---:|---:|---:|---:|
| Pre-break Tokyo 17:00 → reopen 09:00 | 10/39 · -0.44% vs 760/1410 · +0.08% | -0.98% vs -0.54% | +0.32% vs +0.58% | -2.98% · 2023-05-05 |
| Reopen 09:00 → same Tokyo 17:00 | 19/39 · -0.00% vs 692/1409 · -0.00% | -0.25% vs -0.18% | +0.19% vs +0.17% | -0.72% · 2006-05-08 |
| Reopen 09:00 → next Tokyo 17:00 | 25/39 · +0.19% vs 719/1406 · +0.01% | -0.34% vs -0.38% | +0.43% vs +0.37% | -6.25% · 2010-05-07 |
| Reopen 09:00 → second subsequent Tokyo 17:00 | 20/38 · +0.03% vs 709/1392 · +0.01% | -0.49% vs -0.53% | +0.65% vs +0.52% | -6.25% · 2010-05-07 |

### Pre-close splits

| Pre-close field | Side | N / known | Dec leg | Jan leg | Closure | Reopen → D0 | → +1 | → +2 |
|---|---|---:|---|---|---|---|---|---|
| 5 closes | >0 | 20/39 | — | — | 7/20 · -0.30% vs 10/39 · -0.44% | 11/20 · +0.05% vs 19/39 · -0.00% | 13/20 · +0.28% vs 25/39 · +0.19% | 11/20 · +0.03% vs 20/38 · +0.03% |
| 5 closes | ≤0 | 19/39 | — | — | 3/19 · -0.65% vs 10/39 · -0.44% | 8/19 · -0.03% vs 19/39 · -0.00% | 12/19 · +0.19% vs 25/39 · +0.19% | 9/18 · +0.07% vs 20/38 · +0.03% |
| 21 closes | >0 | 19/38 | — | — | 7/19 · -0.33% vs 10/38 · -0.44% | 8/19 · -0.05% vs 18/38 · -0.01% | 9/19 · -0.13% vs 24/38 · +0.17% | 9/19 · -0.22% vs 20/37 · +0.04% |
| 21 closes | ≤0 | 19/38 | — | — | 3/19 · -0.65% vs 10/38 · -0.44% | 10/19 · +0.04% vs 18/38 · -0.01% | 15/19 · +0.20% vs 24/38 · +0.17% | 11/18 · +0.28% vs 20/37 · +0.04% |
| 50-close mean | >0 | 18/35 | — | — | 7/18 · -0.30% vs 9/35 · -0.44% | 7/18 · -0.09% vs 16/35 · -0.03% | 9/18 · +0.01% vs 22/35 · +0.19% | 7/18 · -0.25% vs 17/34 · +0.00% |
| 50-close mean | ≤0 | 17/35 | — | — | 2/17 · -0.65% vs 9/35 · -0.44% | 9/17 · +0.04% vs 16/35 · -0.03% | 13/17 · +0.21% vs 22/35 · +0.19% | 10/16 · +0.44% vs 17/34 · +0.00% |
| 200-close mean | >0 | 11/18 | — | — | 3/11 · -0.26% vs 4/18 · -0.44% | 6/11 · +0.04% vs 12/18 · +0.08% | 9/11 · +0.40% vs 12/18 · +0.30% | 5/11 · -0.02% vs 9/18 · +0.00% |
| 200-close mean | ≤0 | 7/18 | — | — | 1/7 · -0.69% vs 4/18 · -0.44% | 6/7 · +0.12% vs 12/18 · +0.08% | 3/7 · -0.20% vs 12/18 · +0.30% | 4/7 · +0.17% vs 9/18 · +0.00% |
| At 63-close high | Yes THIN | 3/35 | — | — | 0/3 · -0.45% vs 9/35 · -0.44% | 2/3 · +0.08% vs 16/35 · -0.03% | 2/3 · +0.40% vs 22/35 · +0.19% | 2/3 · +0.04% vs 17/34 · +0.00% |
| At 63-close high | No | 32/35 | — | — | 9/32 · -0.38% vs 9/35 · -0.44% | 14/32 · -0.04% vs 16/35 · -0.03% | 20/32 · +0.17% vs 22/35 · +0.19% | 15/31 · -0.02% vs 17/34 · +0.00% |
| 20-day RV / prior-year median | >1 | 8/16 | — | — | 2/8 · -0.55% vs 4/16 · -0.55% | 5/8 · +0.05% vs 11/16 · +0.08% | 6/8 · +0.30% vs 10/16 · +0.30% | 4/8 · +0.00% vs 8/16 · +0.00% |
| 20-day RV / prior-year median | ≤1 | 8/16 | — | — | 2/8 · -0.55% vs 4/16 · -0.55% | 6/8 · +0.11% vs 11/16 · +0.08% | 4/8 · +0.14% vs 10/16 · +0.30% | 4/8 · -0.03% vs 8/16 · +0.00% |
| JPY leveraged net contracts | >0 | 6/23 | — | — | 2/6 · -0.33% vs 5/23 · -0.59% | 3/6 · +0.01% vs 11/23 · -0.00% | 5/6 · +0.46% vs 16/23 · +0.28% | 5/6 · +1.12% vs 13/23 · +0.04% |
| JPY leveraged net contracts | ≤0 | 17/23 | — | — | 3/17 · -0.65% vs 5/23 · -0.59% | 8/17 · -0.00% vs 11/23 · -0.00% | 11/17 · +0.14% vs 16/23 · +0.28% | 8/17 · -0.02% vs 13/23 · +0.04% |
| Three-year net percentile | >50 | 8/23 | — | — | 2/8 · -0.46% vs 5/23 · -0.59% | 4/8 · +0.02% vs 11/23 · -0.00% | 7/8 · +0.46% vs 16/23 · +0.28% | 7/8 · +1.00% vs 13/23 · +0.04% |
| Three-year net percentile | ≤50 | 15/23 | — | — | 3/15 · -0.65% vs 5/23 · -0.59% | 7/15 · -0.08% vs 11/23 · -0.00% | 9/15 · +0.14% vs 16/23 · +0.28% | 6/15 · -0.02% vs 13/23 · +0.04% |
| JGB 2y, five changes | >0 | 15/39 | — | — | 5/15 · -0.27% vs 10/39 · -0.44% | 7/15 · -0.00% vs 19/39 · -0.00% | 11/15 · +0.28% vs 25/39 · +0.19% | 9/15 · +0.07% vs 20/38 · +0.03% |
| JGB 2y, five changes | ≤0 | 24/39 | — | — | 5/24 · -0.48% vs 10/39 · -0.44% | 12/24 · +0.02% vs 19/39 · -0.00% | 14/24 · +0.11% vs 25/39 · +0.19% | 11/23 · -0.02% vs 20/38 · +0.03% |
| JGB 2y, 21 changes | >0 | 14/39 | — | — | 4/14 · -0.25% vs 10/39 · -0.44% | 5/14 · -0.10% vs 19/39 · -0.00% | 8/14 · +0.14% vs 25/39 · +0.19% | 5/14 · -0.17% vs 20/38 · +0.03% |
| JGB 2y, 21 changes | ≤0 | 25/39 | — | — | 6/25 · -0.45% vs 10/39 · -0.44% | 14/25 · +0.04% vs 19/39 · -0.00% | 17/25 · +0.19% vs 25/39 · +0.19% | 15/24 · +0.32% vs 20/38 · +0.03% |
| US 2y, five changes | >0 | 16/39 | — | — | 4/16 · -0.46% vs 10/39 · -0.44% | 6/16 · -0.02% vs 19/39 · -0.00% | 11/16 · +0.32% vs 25/39 · +0.19% | 13/16 · +0.44% vs 20/38 · +0.03% |
| US 2y, five changes | ≤0 | 23/39 | — | — | 6/23 · -0.44% vs 10/39 · -0.44% | 13/23 · +0.06% vs 19/39 · -0.00% | 14/23 · +0.14% vs 25/39 · +0.19% | 7/22 · -0.32% vs 20/38 · +0.03% |
| US 2y, 21 changes | >0 | 20/39 | — | — | 6/20 · -0.30% vs 10/39 · -0.44% | 9/20 · -0.01% vs 19/39 · -0.00% | 14/20 · +0.34% vs 25/39 · +0.19% | 13/20 · +0.23% vs 20/38 · +0.03% |
| US 2y, 21 changes | ≤0 | 19/39 | — | — | 4/19 · -0.52% vs 10/39 · -0.44% | 10/19 · +0.04% vs 19/39 · -0.00% | 11/19 · +0.14% vs 25/39 · +0.19% | 7/18 · -0.06% vs 20/38 · +0.03% |
| Within 1% of prior YTD buy-day high | Yes | 0/39 | — | — | — vs 10/39 · -0.44% | — vs 19/39 · -0.00% | — vs 25/39 · +0.19% | — vs 20/38 · +0.03% |
| Within 1% of prior YTD buy-day high | No | 39/39 | — | — | 10/39 · -0.44% vs 10/39 · -0.44% | 19/39 · -0.00% vs 19/39 · -0.00% | 25/39 · +0.19% vs 25/39 · +0.19% | 20/38 · +0.03% vs 20/38 · +0.03% |
| USDJPY 1m IV, vol points | >10 THIN | 1/2 | — | — | 0/1 · -1.40% vs 0/2 · -0.73% | 1/1 · +0.06% vs 1/2 · -0.05% | 1/1 · +0.86% vs 2/2 · +0.53% | 1/1 · +1.45% vs 2/2 · +0.92% |
| USDJPY 1m IV, vol points | ≤10 THIN | 1/2 | — | — | 0/1 · -0.07% vs 0/2 · -0.73% | 0/1 · -0.16% vs 1/2 · -0.05% | 1/1 · +0.20% vs 2/2 · +0.53% | 1/1 · +0.38% vs 2/2 · +0.92% |
| Prior NY 5 closes | >0 | 20/39 | — | — | 7/20 · -0.39% vs 10/39 · -0.44% | 11/20 · +0.05% vs 19/39 · -0.00% | 12/20 · +0.24% vs 25/39 · +0.19% | 10/20 · +0.00% vs 20/38 · +0.03% |
| Prior NY 5 closes | ≤0 | 19/39 | — | — | 3/19 · -0.44% vs 10/39 · -0.44% | 8/19 · -0.05% vs 19/39 · -0.00% | 13/19 · +0.19% vs 25/39 · +0.19% | 10/18 · +0.12% vs 20/38 · +0.03% |
| Prior NY 21 closes | >0 | 21/39 | — | — | 8/21 · -0.32% vs 10/39 · -0.44% | 11/21 · +0.04% vs 19/39 · -0.00% | 12/21 · +0.14% vs 25/39 · +0.19% | 10/20 · -0.04% vs 20/38 · +0.03% |
| Prior NY 21 closes | ≤0 | 18/39 | — | — | 2/18 · -0.54% vs 10/39 · -0.44% | 8/18 · -0.02% vs 19/39 · -0.00% | 13/18 · +0.21% vs 25/39 · +0.19% | 10/18 · +0.12% vs 20/38 · +0.03% |
| Prior NY 50-close mean | >0 | 21/38 | — | — | 8/21 · -0.27% vs 9/38 · -0.44% | 10/21 · -0.01% vs 18/38 · -0.01% | 11/21 · +0.04% vs 24/38 · +0.18% | 10/21 · -0.11% vs 20/38 · +0.03% |
| Prior NY 50-close mean | ≤0 | 17/38 | — | — | 1/17 · -0.66% vs 9/38 · -0.44% | 8/17 · -0.00% vs 18/38 · -0.01% | 13/17 · +0.21% vs 24/38 · +0.18% | 10/17 · +0.38% vs 20/38 · +0.03% |
| Prior NY 200-close mean | >0 | 21/33 | — | — | 5/21 · -0.32% vs 7/33 · -0.44% | 8/21 · -0.08% vs 16/33 · -0.00% | 14/21 · +0.20% vs 21/33 · +0.20% | 8/21 · -0.10% vs 15/33 · -0.02% |
| Prior NY 200-close mean | ≤0 | 12/33 | — | — | 2/12 · -0.63% vs 7/33 · -0.44% | 8/12 · +0.09% vs 16/33 · -0.00% | 7/12 · +0.21% vs 21/33 · +0.20% | 7/12 · +0.57% vs 15/33 · -0.02% |
| Prior NY at 63-close high | Yes THIN | 2/38 | — | — | 0/2 · -0.99% vs 9/38 · -0.44% | 1/2 · +0.11% vs 18/38 · -0.01% | 1/2 · +0.35% vs 24/38 · +0.18% | 1/2 · -0.25% vs 20/38 · +0.03% |
| Prior NY at 63-close high | No | 36/38 | — | — | 9/36 · -0.44% vs 9/38 · -0.44% | 17/36 · -0.01% vs 18/38 · -0.01% | 23/36 · +0.18% vs 24/38 · +0.18% | 19/36 · +0.05% vs 20/38 · +0.03% |
| Prior NY 20-day RV / median | >1 | 16/33 | — | — | 3/16 · -0.58% vs 7/33 · -0.44% | 7/16 · -0.05% vs 16/33 · -0.00% | 12/16 · +0.24% vs 21/33 · +0.20% | 10/16 · +0.23% vs 15/33 · -0.02% |
| Prior NY 20-day RV / median | ≤1 | 17/33 | — | — | 4/17 · -0.32% vs 7/33 · -0.44% | 9/17 · +0.04% vs 16/33 · -0.00% | 9/17 · +0.08% vs 21/33 · +0.20% | 5/17 · -0.27% vs 15/33 · -0.02% |

## September · 35 complete breaks

| USDJPY, % from each start | Up and median vs matched | Median low vs matched | Median high vs matched | Worst low and date JST |
|---|---:|---:|---:|---:|
| Pre-break Tokyo 17:00 → reopen 09:00 | 18/35 · +0.04% vs 570/1107 · +0.02% | -0.36% vs -0.45% | +0.46% vs +0.45% | -3.72% · 2022-09-22 |
| Reopen 09:00 → same Tokyo 17:00 | 14/35 · -0.04% vs 547/1107 · -0.00% | -0.21% vs -0.18% | +0.16% vs +0.16% | -1.00% · 2009-09-24 |
| Reopen 09:00 → next Tokyo 17:00 | 19/35 · +0.02% vs 586/1105 · +0.03% | -0.34% vs -0.37% | +0.36% vs +0.37% | -1.51% · 2002-09-25 |
| Reopen 09:00 → second subsequent Tokyo 17:00 | 19/35 · +0.09% vs 583/1098 · +0.05% | -0.54% vs -0.50% | +0.68% vs +0.55% | -3.41% · 2009-09-28 |

### Pre-close splits

| Pre-close field | Side | N / known | Dec leg | Jan leg | Closure | Reopen → D0 | → +1 | → +2 |
|---|---|---:|---|---|---|---|---|---|
| 5 closes | >0 | 22/35 | — | — | 11/22 · +0.03% vs 18/35 · +0.04% | 10/22 · -0.01% vs 14/35 · -0.04% | 12/22 · +0.03% vs 19/35 · +0.02% | 11/22 · -0.00% vs 19/35 · +0.09% |
| 5 closes | ≤0 | 13/35 | — | — | 7/13 · +0.04% vs 18/35 · +0.04% | 4/13 · -0.14% vs 14/35 · -0.04% | 7/13 · +0.01% vs 19/35 · +0.02% | 8/13 · +0.18% vs 19/35 · +0.09% |
| 21 closes | >0 | 23/35 | — | — | 9/23 · -0.04% vs 18/35 · +0.04% | 12/23 · +0.02% vs 14/35 · -0.04% | 12/23 · +0.01% vs 19/35 · +0.02% | 12/23 · +0.09% vs 19/35 · +0.09% |
| 21 closes | ≤0 | 12/35 | — | — | 9/12 · +0.29% vs 18/35 · +0.04% | 2/12 · -0.18% vs 14/35 · -0.04% | 7/12 · +0.21% vs 19/35 · +0.02% | 7/12 · +0.18% vs 19/35 · +0.09% |
| 50-close mean | >0 | 15/33 | — | — | 5/15 · -0.11% vs 16/33 · -0.01% | 10/15 · +0.15% vs 13/33 · -0.04% | 9/15 · +0.05% vs 19/33 · +0.05% | 10/15 · +0.43% vs 19/33 · +0.18% |
| 50-close mean | ≤0 | 18/33 | — | — | 11/18 · +0.11% vs 16/33 · -0.01% | 3/18 · -0.21% vs 13/33 · -0.04% | 10/18 · +0.06% vs 19/33 · +0.05% | 9/18 · -0.08% vs 19/33 · +0.18% |
| 200-close mean | >0 THIN | 4/14 | — | — | 3/4 · +0.49% vs 9/14 · +0.14% | 1/4 · -0.19% vs 2/14 · -0.21% | 3/4 · +0.29% vs 6/14 · -0.23% | 2/4 · +0.11% vs 4/14 · -0.34% |
| 200-close mean | ≤0 | 10/14 | — | — | 6/10 · +0.06% vs 9/14 · +0.14% | 1/10 · -0.21% vs 2/14 · -0.21% | 3/10 · -0.39% vs 6/14 · -0.23% | 2/10 · -0.46% vs 4/14 · -0.34% |
| At 63-close high | Yes THIN | 3/32 | — | — | 0/3 · -0.09% vs 15/32 · -0.01% | 2/3 · +0.02% vs 13/32 · -0.04% | 3/3 · +0.36% vs 19/32 · +0.05% | 3/3 · +0.73% vs 18/32 · +0.13% |
| At 63-close high | No | 29/32 | — | — | 15/29 · +0.04% vs 15/32 · -0.01% | 11/29 · -0.07% vs 13/32 · -0.04% | 16/29 · +0.02% vs 19/32 · +0.05% | 15/29 · +0.04% vs 18/32 · +0.13% |
| 20-day RV / prior-year median | >1 | 7/13 | — | — | 4/7 · +0.04% vs 8/13 · +0.08% | 1/7 · -0.11% vs 2/13 · -0.20% | 5/7 · +0.09% vs 6/13 · -0.11% | 4/7 · +0.48% vs 4/13 · -0.32% |
| 20-day RV / prior-year median | ≤1 | 6/13 | — | — | 4/6 · +0.14% vs 8/13 · +0.08% | 1/6 · -0.21% vs 2/13 · -0.20% | 1/6 · -0.46% vs 6/13 · -0.11% | 0/6 · -0.45% vs 4/13 · -0.32% |
| JPY leveraged net contracts | >0 | 7/23 | — | — | 3/7 · -0.01% vs 8/23 · -0.04% | 1/7 · -0.20% vs 11/23 · -0.01% | 2/7 · -0.29% vs 13/23 · +0.05% | 1/7 · -0.32% vs 13/23 · +0.09% |
| JPY leveraged net contracts | ≤0 | 16/23 | — | — | 5/16 · -0.06% vs 8/23 · -0.04% | 10/16 · +0.14% vs 11/23 · -0.01% | 11/16 · +0.15% vs 13/23 · +0.05% | 12/16 · +0.45% vs 13/23 · +0.09% |
| Three-year net percentile | >50 | 11/22 | — | — | 6/11 · +0.18% vs 8/22 · -0.04% | 2/11 · -0.09% vs 11/22 · +0.01% | 6/11 · +0.05% vs 13/22 · +0.05% | 5/11 · -0.10% vs 13/22 · +0.13% |
| Three-year net percentile | ≤50 | 11/22 | — | — | 2/11 · -0.12% vs 8/22 · -0.04% | 9/11 · +0.18% vs 11/22 · +0.01% | 7/11 · +0.06% vs 13/22 · +0.05% | 8/11 · +0.46% vs 13/22 · +0.13% |
| JGB 2y, five changes | >0 | 20/35 | — | — | 11/20 · +0.08% vs 18/35 · +0.04% | 9/20 · -0.03% vs 14/35 · -0.04% | 12/20 · +0.05% vs 19/35 · +0.02% | 10/20 · -0.03% vs 19/35 · +0.09% |
| JGB 2y, five changes | ≤0 | 15/35 | — | — | 7/15 · -0.01% vs 18/35 · +0.04% | 5/15 · -0.07% vs 14/35 · -0.04% | 7/15 · -0.09% vs 19/35 · +0.02% | 9/15 · +0.18% vs 19/35 · +0.09% |
| JGB 2y, 21 changes | >0 | 20/35 | — | — | 8/20 · -0.04% vs 18/35 · +0.04% | 9/20 · -0.03% vs 14/35 · -0.04% | 14/20 · +0.09% vs 19/35 · +0.02% | 11/20 · +0.24% vs 19/35 · +0.09% |
| JGB 2y, 21 changes | ≤0 | 15/35 | — | — | 10/15 · +0.15% vs 18/35 · +0.04% | 5/15 · -0.09% vs 14/35 · -0.04% | 5/15 · -0.20% vs 19/35 · +0.02% | 8/15 · +0.09% vs 19/35 · +0.09% |
| US 2y, five changes | >0 | 18/35 | — | — | 10/18 · +0.08% vs 18/35 · +0.04% | 8/18 · -0.01% vs 14/35 · -0.04% | 10/18 · +0.03% vs 19/35 · +0.02% | 9/18 · -0.00% vs 19/35 · +0.09% |
| US 2y, five changes | ≤0 | 17/35 | — | — | 8/17 · -0.01% vs 18/35 · +0.04% | 6/17 · -0.14% vs 14/35 · -0.04% | 9/17 · +0.01% vs 19/35 · +0.02% | 10/17 · +0.18% vs 19/35 · +0.09% |
| US 2y, 21 changes | >0 | 14/35 | — | — | 5/14 · -0.10% vs 18/35 · +0.04% | 8/14 · +0.08% vs 14/35 · -0.04% | 8/14 · +0.05% vs 19/35 · +0.02% | 8/14 · +0.26% vs 19/35 · +0.09% |
| US 2y, 21 changes | ≤0 | 21/35 | — | — | 13/21 · +0.15% vs 18/35 · +0.04% | 6/21 · -0.21% vs 14/35 · -0.04% | 11/21 · +0.01% vs 19/35 · +0.02% | 11/21 · +0.04% vs 19/35 · +0.09% |
| Within 1% of prior YTD buy-day high | Yes THIN | 1/35 | — | — | 1/1 · +0.49% vs 18/35 · +0.04% | 0/1 · -0.04% vs 14/35 · -0.04% | 0/1 · -0.11% vs 19/35 · +0.02% | 0/1 · -0.66% vs 19/35 · +0.09% |
| Within 1% of prior YTD buy-day high | No | 34/35 | — | — | 17/34 · +0.02% vs 18/35 · +0.04% | 14/34 · -0.06% vs 14/35 · -0.04% | 19/34 · +0.03% vs 19/35 · +0.02% | 19/34 · +0.13% vs 19/35 · +0.09% |
| USDJPY 1m IV, vol points | >10 THIN | 2/4 | — | — | 0/2 · -0.04% vs 1/4 · -0.02% | 1/2 · +0.22% vs 1/4 · -0.09% | 2/2 · +0.47% vs 2/4 · +0.03% | 2/2 · +1.10% vs 2/4 · +0.39% |
| USDJPY 1m IV, vol points | ≤10 THIN | 2/4 | — | — | 1/2 · +0.23% vs 1/4 · -0.02% | 0/2 · -0.19% vs 1/4 · -0.09% | 0/2 · -0.30% vs 2/4 · +0.03% | 0/2 · -0.43% vs 2/4 · +0.39% |
| Prior NY 5 closes | >0 | 18/35 | — | — | 10/18 · +0.12% vs 18/35 · +0.04% | 9/18 · +0.00% vs 14/35 · -0.04% | 11/18 · +0.03% vs 19/35 · +0.02% | 9/18 · +0.17% vs 19/35 · +0.09% |
| Prior NY 5 closes | ≤0 | 17/35 | — | — | 8/17 · -0.01% vs 18/35 · +0.04% | 5/17 · -0.11% vs 14/35 · -0.04% | 8/17 · -0.01% vs 19/35 · +0.02% | 10/17 · +0.09% vs 19/35 · +0.09% |
| Prior NY 21 closes | >0 | 19/34 | — | — | 8/19 · -0.04% vs 17/34 · +0.02% | 10/19 · +0.02% vs 13/34 · -0.06% | 9/19 · -0.01% vs 18/34 · +0.01% | 9/19 · -0.10% vs 18/34 · +0.06% |
| Prior NY 21 closes | ≤0 | 15/34 | — | — | 9/15 · +0.08% vs 17/34 · +0.02% | 3/15 · -0.14% vs 13/34 · -0.06% | 9/15 · +0.09% vs 18/34 · +0.01% | 9/15 · +0.31% vs 18/34 · +0.06% |
| Prior NY 50-close mean | >0 | 15/34 | — | — | 6/15 · -0.09% vs 17/34 · +0.02% | 9/15 · +0.13% vs 13/34 · -0.06% | 8/15 · +0.05% vs 18/34 · +0.01% | 8/15 · +0.09% vs 18/34 · +0.06% |
| Prior NY 50-close mean | ≤0 | 19/34 | — | — | 11/19 · +0.08% vs 17/34 · +0.02% | 4/19 · -0.20% vs 13/34 · -0.06% | 10/19 · +0.01% vs 18/34 · +0.01% | 10/19 · +0.04% vs 18/34 · +0.06% |
| Prior NY 200-close mean | >0 | 10/30 | — | — | 2/10 · -0.33% vs 14/30 · -0.01% | 7/10 · +0.17% vs 10/30 · -0.08% | 7/10 · +0.09% vs 15/30 · -0.00% | 7/10 · +0.60% vs 15/30 · -0.03% |
| Prior NY 200-close mean | ≤0 | 20/30 | — | — | 12/20 · +0.13% vs 14/30 · -0.01% | 3/20 · -0.17% vs 10/30 · -0.08% | 8/20 · -0.18% vs 15/30 · -0.00% | 8/20 · -0.25% vs 15/30 · -0.03% |
| Prior NY at 63-close high | Yes THIN | 1/34 | — | — | 0/1 · -0.04% vs 17/34 · +0.02% | 0/1 · -0.04% vs 13/34 · -0.06% | 1/1 · +0.12% vs 18/34 · +0.01% | 1/1 · +1.30% vs 18/34 · +0.06% |
| Prior NY at 63-close high | No | 33/34 | — | — | 17/33 · +0.04% vs 17/34 · +0.02% | 13/33 · -0.07% vs 13/34 · -0.06% | 17/33 · +0.01% vs 18/34 · +0.01% | 17/33 · +0.04% vs 18/34 · +0.06% |
| Prior NY 20-day RV / median | >1 | 17/30 | — | — | 8/17 · -0.01% vs 14/30 · -0.01% | 5/17 · -0.07% vs 10/30 · -0.08% | 10/17 · +0.09% vs 15/30 · -0.00% | 12/17 · +0.31% vs 15/30 · -0.03% |
| Prior NY 20-day RV / median | ≤1 | 13/30 | — | — | 6/13 · -0.01% vs 14/30 · -0.01% | 5/13 · -0.17% vs 10/30 · -0.08% | 5/13 · -0.09% vs 15/30 · -0.00% | 3/13 · -0.31% vs 15/30 · -0.03% |

## Yen purchases around Japanese holidays

| Purchase | ¥bn | JP holiday | Dates and Tokyo session distance |
|---|---:|---|---|
| 1992-01-17 | 6.3 | no | 1992-01-15 Coming of Age Day (+2) |
| 1992-04-27 | 73.8 | no | 1992-04-29 Greenery Day (-2) |
| 1992-04-28 | 73.1 | no | 1992-04-29 Greenery Day (-1) / 1992-05-03 Constitution Day (-3) / 1992-05-04 Substitute Holiday (-3) / 1992-05-05 Children's Day (-3) |
| 1992-04-30 | 20.0 | no | 1992-04-29 Greenery Day (+1) / 1992-05-03 Constitution Day (-2) / 1992-05-04 Substitute Holiday (-2) / 1992-05-05 Children's Day (-2) |
| 1997-12-18 | 76.4 | no | 1997-12-23 Emperor's Birthday (-3) |
| 1997-12-19 | 702.3 | no | 1997-12-23 Emperor's Birthday (-2) |
| 2022-09-22 | 2,838.2 | no | 2022-09-19 Respect for the Aged Day (+3) / 2022-09-23 Autumnal Equinox Day (-1) |
| 2024-04-29 | 5,918.5 | yes | 2024-04-29 Showa Day (0) / 2024-05-03 Constitution Day (-3) / 2024-05-04 Greenery Day (-3) / 2024-05-05 Children's Day (-3) / 2024-05-06 Substitute Holiday (-3) |
| 2024-05-01 | 3,870.0 | no | 2024-04-29 Showa Day (+2) / 2024-05-03 Constitution Day (-2) / 2024-05-04 Greenery Day (-2) / 2024-05-05 Children's Day (-2) / 2024-05-06 Substitute Holiday (-2) |
| 2024-07-11 | 3,167.8 | no | 2024-07-15 Marine Day (-2) |
| 2024-07-12 | 2,367.0 | no | 2024-07-15 Marine Day (-1) |
| 2026-04-30 | 6,278.7 | no | 2026-04-29 Showa Day (+1) / 2026-05-03 Constitution Day (-2) / 2026-05-04 Greenery Day (-2) / 2026-05-05 Children's Day (-2) / 2026-05-06 Substitute Holiday (-2) |
| 2026-05-04 | 780.2 | yes | 2026-04-29 Showa Day (+2) / 2026-05-04 Greenery Day (0) |
| 2026-05-06 | 4,675.9 | yes | 2026-04-29 Showa Day (+2) / 2026-05-06 Substitute Holiday (0) |

- [MoF daily operations](https://www.mof.go.jp/english/policy/international_policy/reference/feio/foreign_exchange_intervention_operations.csv) from April 1991 through September 2026. We checked all 142 consecutive quarterly totals against daily entries before joining prices. Filter on USD sold and JPY bought. [All 45 days](t02_interventions.csv) include three on a holiday and eleven additional days within three Tokyo sessions. Count open days through the purchase, minus for dates before, plus after. Include actual public dates, substitutes and bank closures. A plain weekend alone does not count.
- The [October](https://www.mof.go.jp/english/policy/international_policy/reference/feio/monthly/20261030e.html) and [November](https://www.mof.go.jp/english/policy/international_policy/reference/feio/monthly/20261130e.html) aggregates both show zero through 26 Nov. Later operations and pre-April 1991 are unknown. No execution prices are published. Use the NY-session high on any earlier same-year purchase date as an upper proxy. Classify within ±1% inclusive. The test uses retrospective operation dates. A qualifying past high survives any subsequent undisclosed activity, but absence of later purchases cannot be inferred.

## Coverage and clocks

- [Calendar](t02_calendar.csv) frozen before price joins. Enumerate all 37 last Tokyo business dates of 1990–2026 and the next business dates. Exclude weekends, Japan national and observed holidays and 31 Dec through 3 Jan. These sessions match **every** date in the [MoF JGB history](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/jp/mof_jgb_yields.csv) from January 1990 through November 2026. Compare every uninterrupted closure containing a weekday holiday on 29 Apr–6 May or in September with at least four calendar days between last and next sessions. An intervening open day separates episodes. Ad hoc partial days may be missing.
- Pepperstone via C12 from 1999 through 2004, then [OANDA](https://github.com/bunqii/OANDA_USDJPY_USDJPY/tree/4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5) minute OHLC through 11 Dec 2026. Use the opening print of the 00:00 UTC minute and last completed bar starting within five minutes before 08:00 UTC. Stored extreme times are UTC bar starts. Each path requires all intervening NY 17:00 closes Monday–Friday except 25 Dec and 1 Jan. For 31 Dec 2012–15 only, accept the final early mark matching the same vendor’s daily close, 18:01 UTC in 2012–13 and 19:00 UTC in 2014–15. Thin bars and gaps within days can miss live extremes. January 2002, 2005 and 2017 fail the close test at 31 Dec 2001, 31 Dec 2004 and 2 Jan 2017 respectively. Pre-1999 Tokyo times are missing.
- [22–28 Dec audit](t02_marks.csv) · Yahoo FX hourly bars use their actual UTC start, never a daily date label. Tokyo selects 07:00 UTC, New York 16:00 local. The 25 Dec Tokyo hour traded while the NY session was closed. Weekends are excluded. Tokyo and NY FX, US 2y through 28 Dec, [JGB 2y](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv) through 25 Dec with 28 Dec unknown. H.10 ends 24 Dec. CFTC report dates, MoF operations and dated IV quotes are not daily closes. No IV observations in the audit week. [Input hashes](t02_sources.csv) and [shared sources](common_sources.csv).

### 1990–98 supplement · different clock

| US noon NY on the named Japanese dates | Rise count, median vs matched |
|---|---:|
| Last Tokyo date → 31 Dec | 3/9 · +0.00% vs 108/305 · +0.00% |
| 31 Dec → reopening date | 5/8 · +0.23% vs 135/257 · +0.06% |
| Last Tokyo date → reopening date | 4/8 · +0.32% vs 128/241 · +0.08% |
| Reopen → +1 | 3/9 · -0.23% vs 151/310 · +0.00% |
| Reopen → +2 | 4/9 · +0.00% vs 148/302 · +0.00% |

[Federal Reserve H.10](https://www.federalreserve.gov/releases/h10/hist/dat00_ja.htm) via the full XML archive, NY noon on the named dates, same-length ordinary controls. First leg can be zero when both dates coincide. Exclude missing eligible US weekdays. These marks miss the Tokyo opening and intraday extremes. [Separate date-only returns](t02_noon.csv) span all years. None enter the minute sample.

### Sources wanted

Time-stamped Tokyo USDJPY through 1998, the missing NY closes, executed MoF levels, daily interventions after September, a regular dated pre-break ATM option series and 28 Dec JGB2. Cboe JYVIX request denied (403), Yahoo JYVIX unavailable (404), FRED IV queries and Dukascopy hourly probe unavailable (503). No implied-volatility estimate was substituted for missing data.
