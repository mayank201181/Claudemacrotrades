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

## Closing breach versus intraday touch

**A daily-close race understates the frequency of an intraday downside breach.** Hold the 30 Dec distances and starts fixed. On the 3,228 complete paths below both averages, 76 ended up classed as upper-first on closes despite having already crossed the lower level intraday. The reverse happened in 11. For the 15,281 ordinary paths those counts were 143 and 39. Historical sessions overlap and several starts can capture the same selloff. A barrier term sheet would need to specify the observed price, hours and treatment of gaps.

| 30 Dec close → 31 Dec → 31 Mar, matched as 1 + 60 later US sessions | n | Upper first | Lower first | Neither |
|---|---:|---:|---:|---:|
| All ordinary starts, daily closes | 15,281 | 34.3% | 26.2% | 39.5% |
| Below both means, daily closes | 3,228 | 39.0% | 40.5% | 20.5% |
| All ordinary starts, daily high and low | 15,281 | 36.4% | 30.7% | 32.9% |
| Below both means, daily high and low | 3,228 | 40.5% | 45.5% | 14.0% |

This comparison changes **monitoring after entry only**. All distances still come from the closing setup. There was no fresh December trigger under the separate daily high/low formation rule. The first historical start with all 61 following non-flat ranges was 29 December 1961. Of 18,659 ordinary starts, 3,378 lose range coverage, 539 of those below both means. No first bar crossed both barriers. [Every start and year split](../cases/q1_monitoring_paths.csv) · [Counts by trend and step](../cases/q1_monitoring_counts.csv)

## What the current forward and volatility imply under a flat surface

**The model puts little premium on one direction. Monitoring matters more to the probability of neither barrier paying.** At the 30 December market cut, S&P 7,331.44 against 7,818.93 / 6,893.46, with the same 31 March finish. These are model probabilities for unit payouts at expiry before discount, with no historical sample. They are separate from the realised frequencies above. A two-sided no-touch pays if both barriers survive.

| 30 Dec → 31 Dec → 31 Mar · market input held flat | Upper first | Lower first | Neither |
|---|---:|---:|---:|
| VIX3M 19.12 · 1 + 60 scheduled closes | 43.9% | 43.0% | 13.2% |
| VIX3M 19.12 · continuous, 1 + 90 calendar days | 46.5% | 46.0% | 7.5% |
| VIX 16.82 · shorter-tenor sensitivity, scheduled closes | 40.6% | 38.4% | 21.0% |
| VIX 16.82 · shorter-tenor sensitivity, continuous | 43.8% | 42.0% | 14.2% |

- The March and June 2027 ES bars ending 16:00 New York on 30 Dec were 7,385.75 and 7,468.00, with volumes of 255,971 and 219 in the hour. Log-linear interpolation to 31 March gives a **7,396.66 forward proxy**, 3.55% annualised log carry over 91 days. The delivery proxies are third Fridays adjusted to preceding cash sessions, 19 March and 17 June. The thin June mark, settlement times, discrete dividends, futures basis and the later volatility close introduce error.
- Use geometric Brownian motion under constant net carry and annualised volatility, calendar time ACT/365. Integrate the surviving normal transition on each scheduled date. Continuous monitoring uses an absorbing diffusion between the log barriers, including nights and weekends. Actual cash high/low observations cover exchange hours. Model continuous monitoring is a separate idealisation. The year-end leg has less than 0.01% breach probability under either flat input. [Probabilities by leg](../cases/q1_model.csv) retain the unconditional probability of a first hit in that leg and survival at its end.
- VIX3M aggregates option variance across strikes. Holding it flat as a diffusion coefficient omits skew, jumps and stochastic volatility. VIX is a short-tenor stress. Neither row gives a tradable price. The historical no-touch frequency and these prices cannot be differenced into expected P&L without an actual premium, matched monitoring conventions and a view on the variance risk premium.
- **Trading implication.** A long upper-first digital on the strength of 8/9 has poor support. At the 30 Dec distances the full below-both closing sample (3,767 windows) gives roughly 38 cents of gross historical payout per dollar of face vs 44 cents in the flat three-month model. All ordinary starts give 35 cents (18,659 windows). The maximum loss is premium and the maximum gain is one minus premium, ignoring discount. A fresh close above 7,405.98 would repair the failed bounce break and raise squeeze risk. It would leave the lack of incremental evidence intact. A close below 6,893.46 resolves the claim against the long.
- This supplemental check changes no formation rules or statistical selection. [22–30 Dec ES audit](../cases/q1_forward_marks.csv) · [Dated sources](../cases/q1_monitoring_sources.csv) · [Cash and volatility checks](../cases/scan_close_audit.csv) · [Computation](../code/q1_monitoring.py) · [Independent checks](../code/verify_monitoring.py). Doubling integration resolution changed results by less than 0.0001 pp. A separate image-density integral reproduces continuous hits. For 524,288 simulated paths per input the scheduled-close discrepancy was at most 0.10 pp.
