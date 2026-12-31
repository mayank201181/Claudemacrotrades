# How much of the S&P race can resolve by 31 March?

**The record-first claim has no expiry.** At the 30 December 2026 close of 7,331.44, an upper close above 7,818.93 implies +6.65%, and a lower close below 6,893.46 implies −5.97%. Replaying these fixed percentage distances on ordinary historical closes below both averages gives nearly even first-breach counts through the Q1 horizon. Roughly a quarter of those windows expire without a breach. This is a historical close-based comparison. Intraday barriers and risk-neutral probabilities need different inputs.

Use the study’s existing distance replay C, limited to the [requested horizon](../cases/forward_clock.csv) of 61 scheduled NYSE sessions. The first session runs from the 30 Dec close to 31 Dec. The next 60 run from the 31 Dec close to 31 Mar 2027. Both legs are pending. Start each historical replay on an eligible non-pattern close from January 1950 and require all 61 next closes by 30 December 2026. Ignore subsequent hits for ordering. The terminal columns independently measure where the last close finished. The last row restricts formation to one session before the last trading close of December, with the same 60 sessions after it. Historical exit dates can differ from 31 March.

| Ordinary start → +61 closes | n | Upper first | Lower first | Neither | Both in either order | End above upper | End below lower |
|---|---:|---:|---:|---:|---:|---:|---:|
| All dates, comparison | 18,659 | 34.7% | 24.5% | 40.7% | 2.4% | 24.9% | 10.8% |
| Below 50- and 200-session means | 3,767 | 38.2% | 37.7% | 24.1% | 7.3% | 29.0% | 16.8% |
| One session to year-end | 74 | 37.8% | 32.4% | 29.7% | 1.4% | 23.0% | 13.5% |

| First strict closing breach, counts of the original n | +1 upper / lower | +2 through +61 upper / lower | Still inside |
|---|---:|---:|---:|
| All dates, n=18,659 | 9 / 20 | 6,468 / 4,560 | 7,602 |
| Below both, n=3,767 | 9 / 16 | 1,429 / 1,405 | 908 |
| One session to year-end, n=74 | 0 / 0 | 28 / 24 | 22 |

Overlapping starts give volatile episodes many votes. The trend and the calendar rows are separate cuts. Neither conditions on a December 2026 twin. This supplementary decomposition uses the mandated calendar horizon after the main tests, with no new entry, optimisation or significance test. The 62.7% uncapped estimate counts only resolved races. At a fixed expiry the unbreached paths remain in the denominator.

[All paths and actual December legs](../cases/q1_barrier_paths.csv) · [Standard splits with counts](../cases/q1_barrier_counts.csv) · [Source receipts](../cases/common_sources.csv) · [Independent window and barrier checks](../code/q1_barriers.py)
