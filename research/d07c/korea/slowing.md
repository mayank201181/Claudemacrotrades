# Does easing supply protect the rebound?

**No. Keep the crash budget unchanged.** Using the first close after flow publication, the slowing screen raised the held mean by 4.81 percentage points. It cut the earlier mean by 5.62 points. The largest peak drawdown was still 37.48% and average peak losses were slightly worse on both sides of the split.

[Advance screen](freeze.md) · [Attribution design](slowing_design.md) · [Event dates](events.csv.gz) · [All means, worst losses and counts](slowing.csv) · [Rebuild](../code/korea/slowing.py)

## Keep the same 14 training and six held signals

The [registered test](summary.csv.gz) sets aside the last 30% of each rule separately. Of nine cases with smaller combined sales on days nine and ten, their last three averaged +25.72% from the next close. That moves the 20 January 2016 episode into training. Restoring it to the original holdout gives four out of six, with **+21.75%** on those four. The other two dates drop out of the filtered average. All six already won at this horizon.

| Entry | Original split | Slower / all | Net, all | Net, slower | Difference | Subsets at least as good |
|---|---|---:|---:|---:|---:|---:|
| Tenth close | Training | 5 / 14 | +2.80% | −2.20% | −5.00 pp | 1,729 / 2,002 |
| Tenth close | Held | 4 / 6 | +15.76% | +19.19% | +3.44 pp | 4 / 15 |
| Next close | Training | 5 / 14 | +4.33% | −1.29% | −5.62 pp | 1,737 / 2,002 |
| Next close | Held | 4 / 6 | +16.93% | +21.75% | +4.81 pp | 3 / 15 |

**Mix matters.** The nine qualifying events put more weight on later years. At the next close they averaged +8.95%, against +8.11% across all 20. Simply picking five dates from training and four from the stronger held period gives a mean of +9.93% across all 30,030 combinations. The actual screen underperformed that reference. This compares the return per trade, with no allocation to cash between opportunities.

## Losses at the next-close entry

| Original split | Mean entry-to-low, all | Slower | Mean peak drawdown, all | Slower | Worst peak loss, slower |
|---|---:|---:|---:|---:|---:|
| Training | −6.22% | −8.39% | −9.80% | −11.32% | −37.48% |
| Held | −2.35% | −1.83% | −5.49% | −5.57% | −8.14% |
| Main | −5.06% | −5.48% | −8.51% | −8.77% | −37.48% |

The mean held loss from entry improved 0.52 pp. Six of 15 four-event subsets improved it at least as much. The screen retained the deepest loss from entry in both splits. None of these comparisons supports increasing leverage.

This is a post hoc decomposition of two registered entry clocks over the same signals. The enumeration holds the number of passes fixed by period and counts ties. It assumes labels are interchangeable within each period. Several early windows overlap and the six held returns were visible in the original scan. No selection, grade or execution rule changes here.
